"""Presentation helpers shared by the profile reports and Windows README."""
import json
from pathlib import Path


EXTERNAL = ('ifeval', 'gsm8k', 'humaneval', 'mbpp')


def low_profiles(path, rows):
    # Only use a sibling from the same platform, never a Windows score on Linux.
    if path.name in ('results-high.json', 'results-linux-high.json'):
        sibling = path.with_name(path.name.replace('-high.', '-low.'))
        rows = json.loads(sibling.read_text(encoding='utf-8')) if sibling.exists() else []
    return {r['name']: r for r in rows}


def unsupported(result):
    details = result.get('details') or {}
    return 'thinking-off evaluation is not supported' in (details.get('error') or '')


def comparison(row, task, low):
    """Return the recorded result and monitor reading, without editing raw scores."""
    result = row['tasks'].get(task, {})
    details = result.get('details') or {}
    if task in EXTERNAL and result.get('score') is None and unsupported(result):
        other = low.get(row['name'], {})
        candidate = other.get('external_thinking', {}).get(task, {})
        meta = candidate.get('details') or {}
        if (other.get('gguf') == row.get('gguf') and meta.get('reasoning_effort') == 'low'
                and meta.get('samples') == details.get('samples') and candidate.get('score') is not None):
            return candidate, other.get('external_thinking_vram', {}).get(task, {})
    return result, row.get('vram', {}).get(task, {})


def memory_notes(rows):
    readings = [(row['name'], label + suffix, info) for row in rows
                for field, suffix in [('vram', ''), ('external_thinking_vram', ' (thinking on)')]
                for label, info in row.get(field, {}).items()]
    if not readings:
        return []
    spills = [(model, label, info) for model, label, info in readings if info.get('spill')]
    lines = ['', '## VRAM', '',
             f'**16K suite:** The GPU/bus monitor flagged {len(spills)} of {len(readings)} recorded trial summaries '
             'for possible paging. Short trials may have no reading. This check does not cover the context grid.']
    for model, label, info in spills:
        lines.append(f"- **{model} / {label}**: GPU {info['sm_pct']}%, bus {info['bus_mbs']/1000:.1f} GB/s")
    lines += ['', '**Separate [Windows llama-server grid](CONTEXT-GRID.md#windows-results), December 2026:** '
              'At 64K occupied, Nanbeige took 8.1 s at 144K maximum and 1,092 s at 160K. '
              'At 208K maximum Windows reported 29.6 GiB dedicated and 9.4 GiB shared GPU memory. '
              'At 32K occupied, Qwen3.8 went from 5.5 s at 128K maximum to 355 s at 256K. '
              'These slowdowns are consistent with memory pressure, not direct measurements of bus traffic.']
    return lines


def show(value):
    return '—' if value is None else str(value)


def pair(a, b):
    return show(a) if a == b else f'{show(a)} / {show(b)}'


def comparison_turn(row, low):
    speed = row['speed']
    turn = speed['turn_no_thinking_low']
    if turn is None and speed.get('decode_effort') == 'low':
        other = low.get(row['name'], {})
        candidate = other.get('speed', {})
        if other.get('gguf') == row.get('gguf') and candidate.get('reasoning_effort') == 'low':
            return candidate.get('turn_medium')
    return turn


def agent_table(rows):
    if not any(row.get('agents_low') for row in rows):
        return []
    lines = ['', '### Agent tests', '',
             '**Smoke tests, not a software engineering ranking.** A pass means the model completed one small task '
             'within the call and token limits. Each model gets one `low` attempt, shared across profiles. '
             'Times include tools and Docker checks.', '',
             '- **Tool chain:** make three dependent calls and return the correct team name.',
             '- **Repository:** fix two Python modules that parse and format comma-separated strings. Pass public and hidden tests.',
             '- **Recovery:** use a failing test to infer a billing rule, edit the code, rerun and pass hidden checks.',
             '- **Code 4K / 32K:** find three rules in a synthetic manual and implement the same one-line arithmetic '
             'function at both lengths. This tests retrieval, not understanding a large repository. '
             '[Scoring details](EVAL-GUIDE.md#agent-tests).', '',
             '| Model | Tool chain | Repository | Recovery | Code 4K | Code 32K |', '|---|' + '---:|' * 5]
    for row in rows:
        cells = []
        for key in ('tools', 'repository', 'recovery', 'code_4k', 'code_32k'):
            result = row.get('agents_low', {}).get(key)
            if result is None:
                cells.append('—')
            else:
                status = 'Pass' if result['passed'] else '**Fail**'
                cells.append(f"{status} {result['seconds']:.1f}s")
        lines.append('| ' + ' | '.join([row['name'], *cells]) + ' |')
    return lines


def update_readme(path, low, high):
    text = path.read_text(encoding='utf-8')
    start, end = '<!-- windows-results -->', '<!-- /windows-results -->'
    before, remainder = text.split(start, 1)
    _, after = remainder.split(end, 1)
    lines = ['', '## Windows results', '',
             'Pairs are **low / high**; equal values appear once. Qwen3.8 uses `xhigh` for high. '
             'A dash means no measurement, not zero.', '', '### Speed', '',
             'Mode applies to TTFT, decode (512-token cap) and the comparison edit. '
             'Glimmer and Mistral Nano cannot disable thinking, so both profiles use `low` for comparison. '
             'TTFT includes reasoning tokens. Edit on shows the requested profile.', '',
             '| Model | Mode | TTFT (ms) | Decode (tok/s) | Comparison edit (s) | Edit on (s) |', '|---|---|---:|---:|---:|---:|']
    pairs = [(low[r['name']], r) for r in high]
    for a, b in pairs:
        speeds = [a['speed'], b['speed']]
        cells = [pair(*(s[k] for s in speeds)) for k in ('ttft_ms_mean', 'tok_per_s_mean')]
        cells.append(pair(*((comparison_turn(r, low) or {}).get('seconds_mean') for r in (a, b))))
        cells.append(pair(*((s['turn_medium'] or {}).get('seconds_mean') for s in speeds)))
        mode = pair(*('low' if s.get('decode_effort') == 'low' else 'off' for s in speeds))
        lines.append('| ' + ' | '.join([a['name'], mode, *cells]) + ' |')
    tasks = ['json_extract', 'constraints', 'math_word', 'coding', 'reasoning', 'fix_it', 'summarize', 'rewrite_tone', 'triage']
    lines += ['', '### Local quality', '', 'Best of three, 0–100. The last three tasks use an LLM judge.', '',
              '| Model | JSON | Constraints | Math | Coding | Reasoning | Fix | Summary | Tone | Triage |',
              '|---|' + '---:|' * len(tasks)]
    for a, b in pairs:
        cells = [pair(*(r['tasks'].get(t, {}).get('score') for r in (a, b))) for t in tasks]
        lines.append('| ' + ' | '.join([a['name'], *cells]) + ' |')
    lines += ['', '### External benchmarks', '',
              'Percent correct, **off / low / high**. For Glimmer and Mistral Nano, only **low / high** '
              'are available; use `low` as their comparison score. Each benchmark has 20 samples.', '',
              '| Model | Modes | IFEval | GSM8K | HumanEval | MBPP |', '|---|---|---:|---:|---:|---:|']
    for a, b in pairs:
        modes = [a['tasks'], a['external_thinking'], b['external_thinking']]
        if all(unsupported(a['tasks'].get(t, {})) for t in EXTERNAL):
            modes.pop(0)
        label = 'off / low / high' if len(modes) == 3 else 'low / high'
        cells = [' / '.join(show(m.get(t, {}).get('score')) for m in modes) for t in EXTERNAL]
        lines.append('| ' + ' | '.join([a['name'], label, *cells]) + ' |')
    lines += agent_table(high)
    path.write_text(before + start + '\n'.join(['', *lines, '', end]) + after, encoding='utf-8')
