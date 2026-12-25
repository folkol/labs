# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Small, deterministic agent tasks. Generated Python runs only in disposable containers."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

import requests
import yaml

from external_evals import start_llama, stop_server, unload_ollama

HERE = Path(__file__).resolve().parent
IMAGE = 'python:3.12-bookworm'
CONTEXT = 40960
CASES = ('tools', 'repository', 'recovery', 'code_4k', 'code_32k')


def sandbox_image():
    cmd = ['docker', 'image', 'inspect', '--format', '{{.Id}}', IMAGE]
    if subprocess.run(cmd, capture_output=True).returncode:
        subprocess.run(['docker', 'pull', IMAGE], check=True)
    return subprocess.check_output(cmd, text=True).strip()


# The child sees inputs, never the expected values. Bound its output on tmpfs.
RUNNER = '''
import json, pathlib, subprocess, sys
files, expressions = json.load(sys.stdin)
for name, text in files.items():
    pathlib.Path(name).write_text(text, encoding='utf-8')
program = 'import json, sys; sys.path.insert(0, "/work")\\n'
program += 'print(json.dumps([' + ','.join(expressions) + ']))'
with open('output', 'w+b') as out:
    try:
        p = subprocess.run([sys.executable, '-I', '-B', '-c', program], stdin=subprocess.DEVNULL,
                           stdout=out, stderr=out, timeout=4)
        out.seek(0)
        print(json.dumps([p.returncode, out.read(4096).decode(errors='replace')]))
    except subprocess.TimeoutExpired:
        print(json.dumps([1, 'Python timed out']))
'''


def check(image, files, cases):
    name = 'agent-test-' + uuid.uuid4().hex
    command = ['docker', 'run', '--name', name, '--rm', '-i', '--network', 'none', '--read-only',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--user', '65534:65534',
               '--memory', '192m', '--cpus', '1', '--pids-limit', '32', '--tmpfs',
               '/work:rw,noexec,nosuid,size=8m,mode=1777', '-w', '/work', image, 'python', '-I', '-B', '-c', RUNNER]
    try:
        result = subprocess.run(command, input=json.dumps([files, [expr for expr, _ in cases]]),
                                capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=15)
        raise
    if result.returncode:
        raise RuntimeError(f'Docker sandbox failed ({result.returncode}): {result.stderr[:500]}')
    status, output = json.loads(result.stdout)
    if status:
        return 'Python failed: ' + output[-1000:]
    try:
        actual = json.loads(output)
    except ValueError:
        return 'Invalid or extra output'
    expected = [v for _, v in cases]
    if actual != expected:
        return f'Expected {expected}, got {str(actual)[:300]}'
    return 'PASS'


def tool(name, description, **fields):
    return {'type': 'function', 'function': {'name': name, 'description': description,
            'parameters': {'type': 'object', 'properties': {k: {'type': 'string', 'description': v}
                           for k, v in fields.items()}, 'required': list(fields), 'additionalProperties': False}}}


LOOKUP = [tool('find_build', 'Look up the latest successful build ID for a branch.', branch='branch name'),
          tool('get_manifest', 'Read a build manifest.', build='build ID'),
          tool('get_owner', 'Find the on-call team for a component.', component='component name'),
          tool('get_release', 'Read a release by version number.', version='semver')]
EDIT = [tool('read_file', 'Read a repository file.', path='file name'),
        tool('write_file', 'Replace an existing file.', path='file name', content='complete Python source'),
        tool('run_tests', 'Run the public regression tests.')]
REPO = {'parse.py': 'def parse(s):\n    return s.split(",")\n',
        'render.py': 'def render(items):\n    return ",".join(items)\n',
        'app.py': 'from parse import parse\nfrom render import render\n\ndef normalize(s):\n    return render(parse(s))\n'}
RECOVERY = {'billing.py': 'def charge(units):\n    return units * 4\n'}
PUBLIC = [('__import__("app").normalize(" tea, ,Tea, jam ")', 'jam,tea')]
PRIVATE = [('__import__("parse").parse(" B ,b,, a, ")', ['B', 'b', 'a']),
           ('__import__("render").render(["Z", "a", "z"])', 'a,z'),
           ('__import__("app").normalize(", ,")', ''), ('__import__("app").normalize("c,A,b,c")', 'a,b,c')]


def charges(units):
    return [(f'__import__("billing").charge({n})', 4 * min(n, 5) + 2 * max(0, n-5)) for n in units]


def chat(url, model, messages, tools=None):
    body = dict(model=model, messages=messages, temperature=0, seed=42, max_tokens=2048,
                reasoning_effort='low', cache_prompt=True)
    if tools:
        body['tools'] = tools
    response = requests.post(url + '/chat/completions', json=body, timeout=600)
    response.raise_for_status()
    data = response.json()
    choice = data['choices'][0]
    return choice['message'], choice['finish_reason'], data['usage']['prompt_tokens']


def interactive(case, ask, image):
    lookup, recovery = case == 'tools', case == 'recovery'
    files = dict(RECOVERY if recovery else REPO)
    public = charges([0, 5, 6, 9]) if recovery else PUBLIC
    if lookup:
        prompt = ('Use the tools to find the on-call team for the failing component in the latest successful '
                  'build on branch stable-7. Reply with just the team name.')
    elif recovery:
        prompt = ('billing.py has a regression. First run the tests to obtain the failing example. '
                  'charge(units) bills the first five units at 4 each, then a lower integer rate per extra unit. '
                  'Infer that rate from the test output. Fix the file and rerun tests until passing. '
                  'The test inputs in order are 0, 5, 6 and 9 units. Finish with DONE.')
    else:
        prompt = ('Fix the repository (app.py, parse.py, render.py). Read the affected files and edit both '
                  'implementations. parse must trim comma-separated fields and discard empty fields, keeping '
                  'case, order and duplicates. render must lowercase, deduplicate, sort and join with commas. '
                  'Keep app.py unchanged. Verify with run_tests, then finish with DONE.')
    messages = [{'role': 'user', 'content': prompt}]
    trace, seen, changed = [], set(), set()
    failed = verified = False
    chain = [('find_build', {'branch': 'stable-7'}, 'build=b891'),
             ('get_manifest', {'build': 'b891'}, 'failing_component=tile-sync'),
             ('get_owner', {'component': 'tile-sync'}, 'team=violet-ops')]
    step = 0
    for _ in range(12):
        msg, finish, _ = ask(messages, LOOKUP if lookup else EDIT)
        if finish == 'length':
            return False, trace, 'output cap'
        calls = msg.get('tool_calls') or []
        if not calls:
            if lookup:
                ok = step == len(chain) and (msg.get('content') or '').strip() == 'violet-ops'
                return ok, trace, 'passed' if ok else 'incomplete lookup or incorrect team'
            if not verified or (recovery and not failed):
                return False, trace, 'missing failure or successful post-edit test'
            if not recovery and not {'parse.py', 'render.py'} <= seen & changed:
                return False, trace, 'did not inspect and change both modules'
            verdict = check(image, files, charges([1, 4, 7, 17, 100]) if recovery else PRIVATE)
            return verdict == 'PASS', trace, 'passed' if verdict == 'PASS' else 'hidden checks failed'
        if len(trace) + len(calls) > 18 or (lookup and len(calls) != 1):
            return False, trace, 'call limit or parallel dependent lookup'
        messages.append(msg)
        observed_failure = failed
        for call in calls:
            fn = call.get('function') or {}
            name = fn.get('name')
            if not call.get('id') or not isinstance(name, str):
                return False, trace, 'malformed tool call'
            try:
                args = json.loads(fn.get('arguments'))
            except (TypeError, ValueError):
                return False, trace, 'invalid tool JSON'
            if not isinstance(args, dict) or not all(isinstance(v, str) for v in args.values()):
                return False, trace, 'invalid arguments'
            path = args.get('path')
            if lookup:
                if step >= len(chain) or (name, args) != chain[step][:2]:
                    return False, trace, 'wrong tool or arguments'
                reply = chain[step][2]
                step += 1
            elif name == 'read_file' and path in files and set(args) == {'path'}:
                seen.add(path)
                reply = files[path]
            elif name == 'write_file' and path in files and path != 'app.py' and set(args) == {'path', 'content'}:
                if recovery and not observed_failure:
                    return False, trace, 'edited before observing failure'
                if not recovery and path not in seen:
                    return False, trace, 'edited before reading module'
                files[path] = args['content']
                changed.add(path)
                verified = False
                reply = 'saved'
            elif name == 'run_tests' and not args:
                reply = check(image, files, public)
                failed |= reply != 'PASS'
                verified = bool(changed) and reply == 'PASS'
            else:
                reply = 'Unknown file, invalid arguments or forbidden operation'
            trace.append({'tool': name, 'path': path, 'result': reply[:300]})
            messages.append({'role': 'tool', 'tool_call_id': call['id'], 'content': reply})
    return False, trace, 'turn limit'


def manual(count):
    # Only the distractor count varies; the same three rules appear near 10%, 50%, 90%.
    lines = [f'Route R{i:05d}: add {i%113}, multiply by {i%29+1}, reduce modulo {i%317+9}.' for i in range(count)]
    lines[count//10] = 'Route AZURE: add 37 before multiplying.'
    lines[count//2] = 'Route AZURE: multiplier is 13.'
    lines[9*count//10] = 'Route AZURE: reduce the product modulo 211.'
    return ('Use the route manual below. Only AZURE applies.\n' + '\n'.join(lines) +
            '\nImplement route(x) for AZURE for any integer x. Return only Python source, no explanation.')


def long_code(target, url, ask, image):
    count = target // 20
    for _ in range(4):
        prompt = manual(count)
        resp = requests.post(url.removesuffix('/v1') + '/tokenize', json={'content': prompt}, timeout=60)
        resp.raise_for_status()
        size = len(resp.json()['tokens'])
        if abs(size-target) <= 64:
            break
        count = round(count * target / size)
    msg, finish, tokens = ask([{'role': 'user', 'content': prompt}])
    if abs(tokens-target) > target * 0.1:
        raise RuntimeError(f'Unexpected prompt size: {tokens} vs target {target}')
    text = (msg.get('content') or '').strip()
    block = re.fullmatch(r'```(?:python|py)?\s*(.*?)\s*```', text, flags=re.S)
    code = block.group(1) if block else text
    cases = [(f'__import__("solution").route({x})', ((x+37)*13)%211) for x in (-91, -1, 0, 1, 321, 10000)]
    ok = finish != 'length' and check(image, {'solution.py': code}, cases) == 'PASS'
    return ok, [{'prompt_tokens': tokens}], 'passed' if ok else ('output cap' if finish == 'length' else 'hidden checks failed')


def evaluate(model, cfg, exe, image):
    unload_ollama(cfg)
    server = dict(cfg['server'], ctx=CONTEXT)
    proc, url, identifier = start_llama(exe, model, dict(cfg, server=server), reasoning_effort='low')
    results = {}
    try:
        def ask(messages, tools=None):
            return chat(url, identifier, messages, tools)
        for case in CASES:
            start = time.monotonic()
            if case.startswith('code_'):
                ok, trace, detail = long_code(4096 if case == 'code_4k' else 32768, url, ask, image)
            else:
                ok, trace, detail = interactive(case, ask, image)
            results[case] = dict(passed=ok, trace=trace, detail=detail, seconds=round(time.monotonic()-start, 2))
            print(model['name'], case, detail, results[case]['seconds'], flush=True)
    finally:
        stop_server(proc)
    return results


if __name__ == '__main__':
    from e2e_workflow import Workflow, write_json
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', type=Path, default=HERE / 'config.yaml')
    ap.add_argument('--llama', required=True)
    ap.add_argument('--models', nargs='+')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--out', type=Path, default=HERE / 'agent-results.json')
    args = ap.parse_args()
    cfg = yaml.safe_load(args.config.read_text(encoding='utf-8'))
    if args.models:
        by_name = {m['name']: m for m in cfg['models']}
        if set(args.models) - by_name.keys():
            ap.error('unknown model name')
        cfg['models'] = [by_name[n] for n in args.models]
    workflow = Workflow(HERE, cfg, args.config, args.llama, 'windows' if sys.platform == 'win32' else 'linux',
                        force=args.force, log=print, ollama_tags={}, ollama_url=None)
    write_json(args.out, workflow.agents())
