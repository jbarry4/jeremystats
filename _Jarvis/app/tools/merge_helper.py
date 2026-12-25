# -*- coding: utf-8 -*-
"""Clear the pile of conflicts a pull leaves behind, without losing anything.

Run it from anywhere inside the repository while a merge (or a pull) is
stopped on conflicts:

    python3 _Jarvis/app/tools/merge_helper.py          see what it would do
    python3 _Jarvis/app/tools/merge_helper.py --apply  do it

Written 2026-12-25 after a pull stopped on 386 conflicts. Nearly all of them
were pictures, PDFs and data files that two people had both regenerated, plus
Finder's .DS_Store. git cannot merge a picture, so every one of those needed
a click. This sorts them:

  Junk (.DS_Store, __pycache__, *.pyc)   taken out of git; nobody's work.
  Pictures, PDFs, data, Office files     the incoming version is kept at the
                                         path, and YOUR version is saved next
                                         to it as "name (mine).png", so you
                                         can compare and keep either.
                                         Nothing is thrown away.
  Code and text                          left alone. Those are real edits by
                                         two people, and a person (or GitHub
                                         Desktop's Copilot) should merge them.

After --apply, finish the code/text ones if any are listed, then commit
the merge (GitHub Desktop: "Continue merge"; terminal: git commit --no-edit).
Only the standard library; works on macOS and Windows.
"""
import argparse
import os
import subprocess
import sys

JUNK_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".svg", ".webp",
    ".pdf", ".ps", ".eps",
    ".pptx", ".ppt", ".docx", ".doc", ".xlsx", ".xls", ".xlsm",
    ".npz", ".npy", ".mat", ".h5", ".hdf5", ".pkl", ".pickle", ".pt", ".pth",
    ".dat", ".bin", ".ncs", ".nev", ".nse", ".sps", ".mp4", ".avi", ".mov",
    ".zip", ".gz", ".7z", ".fig", ".mlx", ".parquet", ".feather",
}


def git(*args, raw=False, check=True):
    r = subprocess.run(["git", "-c", "core.longpaths=true"] + list(args),
                       capture_output=True, check=False)
    if check and r.returncode != 0:
        sys.exit("git %s failed: %s" % (" ".join(args[:2]),
                                        r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout if raw else r.stdout.decode("utf-8", "replace")


def unmerged():
    """{path: {stage: sha}} for every conflicted path."""
    out = {}
    for rec in git("ls-files", "-u", "-z", raw=True).split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        _mode, sha, stage = meta.split()
        out.setdefault(path.decode("utf-8", "replace"), {})[int(stage)] = sha.decode()
    return out


def is_junk(path):
    parts = path.replace("\\", "/").split("/")
    return parts[-1] in JUNK_NAMES or "__pycache__" in parts or path.endswith(".pyc")


def blob(sha):
    return git("cat-file", "-p", sha, raw=True)


def is_binary(path, stages):
    if os.path.splitext(path)[1].lower() in BINARY_EXT:
        return True
    for sha in stages.values():
        if b"\0" in blob(sha)[:8000]:
            return True
    return False


def mine_name(path):
    stem, ext = os.path.splitext(path)
    return stem + " (mine)" + ext


def write(path, data):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".merge-helper.tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="do it (default: only show)")
    a = ap.parse_args()

    top = git("rev-parse", "--show-toplevel").strip()
    os.chdir(top)
    gitdir = git("rev-parse", "--git-dir").strip()
    # In a rebase, "ours" is the branch being rebased onto (incoming) and
    # "theirs" is your commit: the other way round from a merge.
    rebasing = any(os.path.isdir(os.path.join(gitdir, d)) for d in ("rebase-merge", "rebase-apply"))
    MINE, INCOMING = (3, 2) if rebasing else (2, 3)

    paths = unmerged()
    if not paths:
        print("No conflicts here. Nothing to do.")
        return
    junk, pics, text = [], [], []
    for p, st in sorted(paths.items()):
        (junk if is_junk(p) else pics if is_binary(p, st) else text).append(p)

    print("%d conflicted files: %d junk, %d pictures/data, %d code/text\n"
          % (len(paths), len(junk), len(pics), len(text)))
    kept_mine = []
    for p in junk:
        print("  junk      " + p)
        if a.apply:
            git("rm", "-q", "--cached", "--ignore-unmatch", "--", p)
            if os.path.isfile(p):
                os.remove(p)
    for p in pics:
        st = paths[p]
        mine, inc = st.get(MINE), st.get(INCOMING)
        if inc is None:
            what = "keep yours (the other side deleted it)"
        elif mine is None or mine == inc:
            what = "take incoming"
        else:
            what = "take incoming, yours saved as " + os.path.basename(mine_name(p))
        print("  picture   %s  ->  %s" % (p, what))
        if not a.apply:
            continue
        if inc is None:
            write(p, blob(mine))
        else:
            if mine is not None and mine != inc:
                write(mine_name(p), blob(mine))
                kept_mine.append(mine_name(p))
            write(p, blob(inc))
        git("add", "--", p)
    for p in text:
        print("  YOU       " + p)

    print()
    if not a.apply:
        print("Nothing changed yet. Run again with --apply to do the above.")
        return
    if kept_mine:
        print("%d of your versions were saved next to the incoming ones, named \"(mine)\"."
              % len(kept_mine))
        print("They are not committed. Keep the one you want, delete the other.")
    if text:
        print("%d code/text files still need a person (listed as YOU above)." % len(text))
        print("Resolve them in GitHub Desktop or your editor, then commit the merge.")
    else:
        print("All conflicts cleared. Commit the merge: GitHub Desktop \"Continue merge\","
              " or: git commit --no-edit")


if __name__ == "__main__":
    main()
