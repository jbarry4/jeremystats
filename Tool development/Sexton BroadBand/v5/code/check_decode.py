"""decode5.decode with a gain of exactly 1 in its own loop must equal engine.path.

python -I -B check_decode.py "<...>/Sexton BroadBand"
"""
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
BASE = Path(sys.argv[1])
sys.path.insert(0, str(BASE / "v5" / "base_v4_vacc"))
sys.path.insert(0, str(BASE / "v5" / "code"))

import numpy as np
import decode5
import engine

rng = np.random.default_rng(1)
t = rng.dirichlet(np.ones(16) * .2, 16) * .05 + np.eye(16) * .95
t /= t.sum(1, keepdims=True)
same = 0
for k in range(200):
    n = int(rng.integers(10, 120))
    d = np.cumsum(rng.choice([20., 40., 80.], n)).astype("f")
    p = rng.dirichlet(np.ones(16) * .3, n)
    a = engine.path(p, d, t)
    b = decode5.decode(p, d, t, 1.0 + 1e-15)    # forces the custom loop; the gain is still 1 in float64
    same += np.array_equal(a, b)
print("custom loop equals engine.path on", same, "of 200")
g = decode5.decode(p, d, t, 3.)
print("gain 3 changes", int((g != a).sum()), "of", len(a), "calls on the last probe")
o = decode5.decode(p, d, t, 0., "order")
s = decode5.decode(p, d, t, 0., "scale")
print("order mode gain 0:", decode5.shape(o, a, d, t), "scale mode gain 0:", decode5.shape(s, a, d, t),
      "gain 1:", decode5.shape(a, a, d, t))
assert same == 200 and decode5.shape(o, a, d, t)["rare"] == 0
print("ALL OK")
