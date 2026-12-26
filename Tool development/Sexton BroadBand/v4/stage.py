"""Send code and the existing access policy only. No shard transfer."""
import argparse
import io
from pathlib import Path
import re
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--jarvis", required=True)
    ap.add_argument("--snapshot",help="Stage immutable siblings under a named run directory")
    ap.add_argument("--key", type=Path, default=Path.home() / ".ssh/id_ed25519")
    a = ap.parse_args()
    if not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp", a.jarvis):
        raise ValueError("Expected the absolute Jarvis_temp directory")
    if not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu", a.host):
        raise ValueError("Expected a VACC login host")
    v3 = HERE.parent / "v3"
    files = list(HERE.glob("*.py")) + [HERE / "job.sh"]
    files += [v3 / p for p in ("EXCLUDED_MUTANTS.csv", "public_exclusions.csv", "test_set.json")]
    files += [v3 / "sexton" / p for p in ("__init__.py", "data.py", "cfg.py", "guards.py", "labels.py", "decode.py")]
    files += [v3 / "sexton" / p for p in ("httpfile.py","util.py","nwb.py","sources/__init__.py",
                                        "sources/ibl.py","sources/allen.py")]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for p in files:
            if not p.is_file() or p.is_symlink():
                raise ValueError(p)
            b = p.read_bytes()
            if p.suffix == ".sh":
                b = b.replace(b"\r\n", b"\n")
            header = tarfile.TarInfo(p.relative_to(HERE.parent).as_posix())
            header.size = len(b)
            tf.addfile(header, io.BytesIO(b))
    command = ("set -eu; umask 077; cd " + a.jarvis + "; "
               "used=$(mmlsquota -g pi-jbarry4 --block-size 1G gpfs3tmp | awk '/^gpfs3tmp /{print $3}'); "
               'test "$used" -lt 895; mkdir -p sexton_v4/logs; cd sexton_v4; '
               's=$(mktemp -d .code.XXXXXX); tar xzf - -C "$s"; '
               'rsync -a --delay-updates "$s/" ./; echo "Staged in $PWD, snapshot $s, quota $used GB"')
    if a.snapshot:
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,40}",a.snapshot):
            raise ValueError("Expected a short snapshot label")
        command=command.split("rsync -a")[0]+(
           'mkdir -p stages; target=stages/'+a.snapshot+
           '; test ! -e "$target"; mv -T -n "$s" "$target"; test ! -e "$s"; '
           'echo "Staged $target in $PWD, quota $used GB"')
    subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-i", str(a.key),
                    a.host, command], input=buf.getvalue(), check=True)


if __name__ == "__main__":
    main()
