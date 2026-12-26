"""Sexton v5 on the v4 desktop and command line, without changing any v4 file.

The standard placement ("Hippocampal window") uses the v5 MixStyle models and the v5 decoder,
which keeps the training layer order but drops the v4 smoothness prior (decode5.py). Span,
survey, spectral (unknown or partial span) and the cell-sensitive rule keep their v4 models
and the v4 decoder.

  python -B sexton5.py studio [--open]          the v4 desktop app with v5 placements
  python -B sexton5.py localize <input> --out x.json --new-awake-control --pitch 20 ...
"""
from contextvars import ContextVar
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V4 = HERE.parent.parent / "v4"
V5_CODE = HERE.parent / "code"
V5_MODELS = Path(os.environ.get("SEXTON5_MODELS", r"E:\Sexton Data\v5\mix10"))
V4_MODELS = Path(r"E:\Sexton Data\v4\depth1")
ARM = "mix10"

os.environ["SEXTON4_MODELS"] = str(V5_MODELS)
sys.path.insert(0, str(V4))
sys.path.append(str(V5_CODE))
os.chdir(V4)

import localize  # noqa: E402  (v4 module, read only)
import reading  # noqa: E402  (v4 module, read only)
from engine import Model  # noqa: E402
from io4 import digest, read  # noqa: E402
from decode5 import decode  # noqa: E402

v4_members = localize.members
v4_decide = reading.decide
v4_summarize = reading.summarize
# Set for the duration of one summary when every member is a v5 model; per thread, so a v4
# reading running at the same time keeps the v4 decoder.
V5_DECODER = ContextVar("v5_decoder", default=False)


def decide(p, depth, transition, gain=1.):
    """v5 placements: the call per contact that keeps the training layer order. Other modes: v4."""
    if not V5_DECODER.get():
        return v4_decide(p, depth, transition, gain)
    q = p.copy()
    q[:, (4, 8)] *= gain
    return decode(q, depth, transition, 0., "order")


def summarize(blocks, depth, bad, members, gain, channels=None):
    token = V5_DECODER.set(all(getattr(m, "arm", None) == ARM for m in members))
    try:
        return v4_summarize(blocks, depth, bad, members, gain, channels)
    finally:
        V5_DECODER.reset(token)


def members(folder, splits, cells, span=False, survey=False, spectral=False):
    """v5 for the standard placement; v4 for every other mode."""
    if cells or span or survey or spectral:
        return v4_members(V4_MODELS, splits, cells, span, survey, spectral)
    manifest = read(V5_MODELS / "manifest.json")
    models, files = [], {}
    for fold in splits:
        keys = sorted(k for k in manifest if k.split("/")[0].rsplit("_", 1)[0] == fold)
        if not keys:
            raise RuntimeError(f"No v5 models for {fold}")
        for key in keys:
            file = V5_MODELS / key
            if digest(file) != manifest[key]:
                raise RuntimeError("Model checksum mismatch")
            m = Model(file)
            if m.split != fold or m.arm != ARM:
                raise RuntimeError("Model identity mismatch")
            models.append(m)
            files["v5/" + key] = manifest[key]
    files["v5/decode5.py"] = digest(V5_CODE / "decode5.py")
    return models, 1., files


localize.members = members
reading.decide = decide
reading.summarize = localize.summarize = summarize


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("studio", "localize"):
        raise SystemExit(__doc__)
    command = sys.argv.pop(1)
    if command == "localize":
        localize.main()
        return
    import runpy
    sys.modules["localize"] = localize
    runpy.run_path(str(V4 / "studio.py"), run_name="__main__")


if __name__ == "__main__":
    main()
