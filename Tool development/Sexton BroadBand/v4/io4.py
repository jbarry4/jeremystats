"""Atomic outputs and provenance for the Jarvis workspace."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent


def digest(file):
    with Path(file).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def code():
    files = list(HERE.glob("*.py")) + list(HERE.glob("*.sh"))
    files.extend((HERE.parent / "v3/sexton").glob("*.py"))
    files.extend((HERE.parent / "v3/sexton/sources").glob("*.py"))
    return {str(p.relative_to(HERE.parent).as_posix()): digest(p) for p in sorted(files)}


@contextmanager
def atomic(file):
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, prefix=file.name + ".", suffix=".part", delete=False) as f:
        yield f
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, file)


def write(file, value):
    with atomic(file) as out:
        out.write(json.dumps(value, sort_keys=True, indent=1, allow_nan=False).encode("utf8"))


def read(file):
    return json.loads(Path(file).read_bytes())


def quota():
    from sexton.guards import temp_used_gb
    used = temp_used_gb()
    if used is None or not 0 <= used < 895:
        raise RuntimeError(f"Cannot reserve 5 GB under the 900 GB stop. Usage {used}")
    return used
