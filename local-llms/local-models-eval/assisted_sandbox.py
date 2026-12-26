"""Disposable offline project workspaces. Never execute candidate code on the host."""

import json
import subprocess
import uuid
from contextlib import contextmanager
from pathlib import PurePosixPath

# Only source files cross into a clean grader. No host paths, build products,
# symlinks, candidate-created configuration hooks or test results are imported.
SOURCE = """
import json, os, sys
from pathlib import Path

def sources():
    out = {}
    size = 0
    for root, dirs, names in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in ('.git','target','bin','obj','__pycache__','.venv')]
        for name in names:
            path = Path(root) / name
            if path.suffix not in ('.py','.rs','.cs','.csproj','.toml','.lock'):
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError('unsupported file')
            size += path.stat().st_size
            if size > 2000000 or len(out) >= 300:
                raise ValueError('source snapshot too large')
            out[str(path)] = path.read_text(encoding='utf-8')
    return out
"""
RESTORE = """
for name, text in json.load(sys.stdin).items():
    path = Path(name)
    if path.resolve() == Path.cwd() or not path.resolve().is_relative_to(Path.cwd()):
        raise ValueError('bad path')
    if text is None:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text, encoding='utf-8')
"""
COMMAND = """
import json, os, signal, subprocess, sys, tempfile
with tempfile.TemporaryFile() as output:
    proc = subprocess.Popen(['bash','-c',sys.stdin.read()], stdout=output, stderr=output,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    try:
        proc.wait(timeout=180)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        print('Command timed out; use a narrower command.')
    size = output.tell()
    output.seek(0)
    data = output.read(6000)
    if size > 6000:
        output.seek(max(6000,size-1500))
        data += b'...output clipped...'+output.read(1500)
    print('exit:',proc.returncode)
    print(data.decode(errors='replace'))
"""


def docker(*args, data="", timeout=240):
    p = subprocess.run(
        ["docker", *args],
        check=False,
        input=data.encode(),
        capture_output=True,
        timeout=timeout,
    )
    if p.returncode:
        raise RuntimeError(
            f"Docker {args[0]} failed: {p.stderr.decode(errors='replace')[-1600:]}"
        )
    return p.stdout.decode(errors="replace")


def changes(original, current):
    return {
        f: current.get(f)
        for f in sorted(original.keys() | current.keys())
        if current.get(f) != original.get(f)
    }


def validate(patch):
    for name, text in patch.items():
        p = PurePosixPath(name)
        if (
            not p.parts
            or p.is_absolute()
            or ".." in p.parts
            or "\\" in name
            or str(p) != name
        ):
            raise ValueError("Unsafe patch path")
        if text is not None and not isinstance(text, str):
            raise ValueError("Invalid source")


class Workspace:
    def __init__(self, name):
        self.name = name

    def python(self, script, data=""):
        return docker(
            "exec", "-i", self.name, "python3", "-I", "-B", "-c", script, data=data
        )

    def command(self, command):
        return self.python(COMMAND, command)

    def edit(self, path, old, new):
        if not old:
            return "Provide a nonempty original fragment."
        try:
            validate({path: new})
        except ValueError:
            return "Use a relative source path under /work."
        return self.python(
            SOURCE
            + """
name, before, after = json.load(sys.stdin)
p = Path(name)
if not p.is_file() or not p.resolve().is_relative_to(Path.cwd()) or p.stat().st_size>1000000:
    print('Not a regular project file')
else:
    text=p.read_text(encoding='utf-8')
    n=text.count(before)
    if n==1:
        p.write_text(text.replace(before,after), encoding='utf-8')
        print('Saved', name)
    else:
        print('Expected one exact match, got',n)
""",
            json.dumps([path, old, new]),
        )

    def files(self):
        return json.loads(self.python(SOURCE + "\nprint(json.dumps(sources()))"))

    def restore(self, patch):
        validate(patch)
        self.python(SOURCE + RESTORE, json.dumps(patch))


@contextmanager
def workspace(image):
    name = "assisted-" + uuid.uuid4().hex
    try:
        docker(
            "run",
            "-d",
            "--rm",
            "--name",
            name,
            "--user",
            "10001:10001",
            "--network",
            "none",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--cpus",
            "4",
            "--memory",
            "4g",
            "--pids-limit",
            "256",
            "--tmpfs",
            "/tmp:rw,nosuid,size=512m,mode=1777",
            "--log-driver",
            "none",
            "-w",
            "/work",
            image,
            "sleep",
            "infinity",
        )
        yield Workspace(name)
    finally:
        subprocess.run(
            ["docker", "rm", "-f", name], check=False, capture_output=True, timeout=30
        )
