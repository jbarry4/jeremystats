"""Local checks of the v5 pitch option on synthetic rows. No real data is read.

python -I -B check_pitch5.py "<...>/Sexton BroadBand" <scratch folder>
"""
import os
import sys
import types
from pathlib import Path

sys.dont_write_bytecode = True

BASE = Path(sys.argv[1])          # .../Sexton BroadBand
SCRATCH = Path(sys.argv[2])
os.environ["SEXTON4_CODE"] = str(BASE / "v5" / "base_v4_vacc")
os.environ["SEXTON5_ROOT"] = str(SCRATCH / "store5")
sys.path.insert(0, str(BASE / "v3"))          # the sexton package (decode)
sys.path.insert(0, str(BASE / "v5" / "code"))

stub = types.ModuleType("cohort")
stub.ROOT = SCRATCH
stub.load = stub.split = stub.experiment = None
sys.modules["cohort"] = stub

import numpy as np
import torch

import train5
import train as v4
import engine
import net5
from pitch5 import grid5, probabilities5, pooled, token_labels, length

rng = np.random.default_rng(0)


def row(i, pitch, n, source):
    d = (np.arange(n) * pitch + rng.uniform(0, 500)).astype("f")
    x = rng.normal(size=(3, n, 85)).astype("f")
    for b in range(7):
        x[:, :, b * 12 + 11] = 1.          # band present
    x[:, :, -1] = 0.                       # no bad contacts
    cuts = np.sort(rng.choice(np.arange(1, n), 6, replace=False))
    y = np.zeros(n, "int64")
    for k, c in enumerate(cuts):
        y[c:] = (k + 1) % 16
    y[:2] = -1
    sub = (y % 11).astype("int64")
    return dict(key=f"k{i}", mouse=f"m{i % 7}", source=source, tier="A", fold=i % 5, depth=d, x=x, y=y, sub=sub)


rows20 = [row(i, 20., 109, "ibl") for i in range(6)]
rows40 = [row(i + 6, 40., 96, "allen_vbn") for i in range(6)]
rows = rows20 + rows40

# 1. The pitch-40 network keeps v4's kernels and stem.
old = np.stack([k for k in (lambda d: [-abs(d) / 3, -abs(d + 6) / 6, -abs(d - 6) / 6, d * 0])(
    np.arange(104)[None, :] - np.arange(104)[:, None])]).astype("f")
assert np.array_equal(net5.bias(4, 40)[:4], old), "bias changed"
assert np.array_equal(net5.bias(4), engine.bias()), "bias differs from engine"
b20 = net5.bias(4, 20)
assert b20.shape == (4, 208, 208)
# physical equivalence: token distance 2 at 20 um == distance 1 at 40 um
assert np.allclose(b20[:, 10, 12], net5.bias(4, 40)[:, 5, 6])
assert np.allclose(b20[:, 30, 18], net5.bias(4, 40)[:, 15, 9])
print("1 kernels ok")

# 2. pack5 at 40 um is v4.pack; pooling is the identity on 40 um probes.
dev = torch.device("cpu")
a = v4.pack(rows40, dev)
b = train5.pack5(rows40, dev, 40., True)
assert all(torch.equal(p, q) for p, q in zip(a[1:4], b[1:4])), "pooled labels differ"
print("2 pool on 40 um probes, max input diff", float((a[0] - b[0]).abs().max()))
c = v4.pack(rows20, dev)
e = train5.pack5(rows20, dev, 40., True)
print("  pool on 20 um probes changes inputs by", float((c[0] - e[0]).abs().max()))
g = engine.grid(rows20[0]["depth"])
manual = 0.5 * rows20[0]["x"][:, 2] + 0.25 * rows20[0]["x"][:, 1] + 0.25 * rows20[0]["x"][:, 3]
assert np.allclose(e[0][0, 1:, 1].numpy(), manual[np.arange(4) % 3], atol=1e-5), "triangle weights"

# 3. pitch 20 packing.
x, valid, y, s, prob = train5.pack5(rows, dev, 20., False)
assert x.shape == (12, 5, 208, 85), x.shape
for i, r in enumerate(rows20):
    h = len(grid5(r["depth"], 20.))
    assert h == 109 and valid[i].sum() == 109
    assert np.array_equal(y[i, :h].numpy(), r["y"]), "20 um labels"
for i, r in enumerate(rows40):
    h = len(grid5(r["depth"], 20.))
    assert h in (191, 192), h      # float rounding can add one token past the last contact, as in v4
    assert (y[6 + i, 191:h] == -1).all()
    yy = y[6 + i, :191].numpy()
    assert np.array_equal(yy[::2], r["y"]), "contact tokens"
    mids = yy[1::2]
    agree = r["y"][:-1] == r["y"][1:]
    assert np.array_equal(mids[agree], r["y"][:-1][agree]) and (mids[~agree] == -1).all(), "midpoint rule"
print("3 pitch-20 packing ok; labeled tokens", int((y >= 0).sum()), "of", int(valid.sum()))

# 4. token_labels at 40 um equals the v4 rule.
for r in rows:
    g = engine.grid(r["depth"])
    j = abs(g[:, None] - r["depth"]).argmin(1)
    ref = np.where(abs(g - r["depth"][j]) <= 22, r["y"][j], -1)
    assert np.array_equal(token_labels(g, r["depth"], r["y"], 40.), ref)
print("4 v4 label rule ok")

# 5. Network, views, MixStyle and a backward pass at pitch 20.
torch.manual_seed(0)
net = net5.Net(85, pitch=20.)
assert net.stem.in_features == 85 * 7
xb, vb = x[:, 0], valid
bv, mask = train5.views5(xb, vb, torch.zeros(12, dtype=torch.bool), 20.)
bv = train5.mixstyle(bv, mask, 1.0, .1, torch.zeros(12, dtype=torch.long))
out_y, out_s, _ = net(bv, mask)
assert out_y.shape == (12, 208, 16)
loss = torch.nn.functional.cross_entropy(out_y.transpose(1, 2), y.masked_fill(~mask, -1), ignore_index=-1)
loss.backward()
print("5 forward/backward ok, loss", round(float(loss), 3))

# 6. The pitch-40 Net equals the v4 network on the same weights.
torch.manual_seed(1)
n40 = net5.Net(85).eval()
w = {k: v.detach().numpy() for k, v in n40.state_dict().items() if not k.startswith("subfield.")}
r = rows40[0]
g = engine.grid(r["depth"])
xi = engine.interp(r["x"].mean(0), r["depth"], g)
with torch.no_grad():
    zt = n40(torch.as_tensor(xi)[None], torch.ones(1, len(g), dtype=torch.bool))[0][0].numpy()
zn = engine.logits(xi, w)
print("6 pitch-40 net vs portable engine max diff", float(abs(zt - zn).max()))
assert abs(zt - zn).max() < 1e-3

# 7. predict, temperature and probabilities at both pitches.
z20 = train5.predict(net.eval(), rows, dev, False, 20., False)
t20 = train5.fit_temperature5(z20, rows, 20.)
p = probabilities5(z20[0][:109], rows20[0]["depth"], t20, 20.)
assert p.shape == (109, 16) and np.allclose(p.sum(1), 1, atol=1e-5)
z40 = train5.predict(n40, rows, dev)
assert np.array_equal(probabilities5(z40[3][:len(engine.grid(rows[3]["depth"]))], rows[3]["depth"], 1.3),
                      engine.probabilities(z40[3][:len(engine.grid(rows[3]["depth"]))], rows[3]["depth"], 1.3))
print("7 predict / temperature / probabilities ok, t20", round(t20, 3))
print("settings at defaults keep the old keys:",
      "pitch" not in train5.settings(types.SimpleNamespace(**{k: 0 for k in (
          "steps", "batch", "lr", "width", "heads", "layers", "drop", "pnorm", "stretch", "jitter", "mix", "dann",
          "tta", "wd", "base", "fewshot", "draw", "fewweight", "pseudo", "ptau", "pweight", "mixalpha", "mixcross",
          "dsu", "hmix")}, pitch=40., pool=False)))
print("ALL OK")
