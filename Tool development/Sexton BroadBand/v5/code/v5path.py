"""Shared paths for Sexton v5. The v4 code and store are read in place and never written."""
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V4CODE = Path(os.environ["SEXTON4_CODE"]).resolve()
OUT = Path(os.environ["SEXTON5_ROOT"]).resolve()
if str(V4CODE) not in sys.path:
    sys.path.insert(0, str(V4CODE))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
