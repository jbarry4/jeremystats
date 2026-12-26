"""VACC development training. Fixed steps, no scoring or selection on the held-out group."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import signal
import time
from types import SimpleNamespace

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
import torch
from torch.nn import functional as F

from cohort import ROOT, load, split, experiment
from engine import CLASSES, LENGTH, N_FEATURES, grid, interp, logits
from features import BANDS, PER_BAND
from io4 import atomic, code, digest, quota, read, write
from network import Transformer
from sexton.decode import transitions

STOP = False


def stop(*_):
    global STOP
    STOP = True


def pack(rows, device):
    """One shank per example. No label is propagated into a large inter-contact gap."""
    shape = (len(rows), LENGTH)
    x = np.zeros((len(rows), 5, LENGTH, rows[0]["x"].shape[-1]), "f")
    y = np.full(shape, -1, "int64")
    s = y.copy()
    valid = np.zeros(shape, bool)
    masses = []
    per_mouse = Counter(r["mouse"] for r in rows)
    per_source = Counter(r["source"] for r in rows)
    for i, r in enumerate(rows):
        d = r["depth"]
        g = grid(d)
        h = len(g)
        j = abs(g[:, None] - d).argmin(1)
        close = abs(g - d[j]) <= 22
        valid[i, :h] = True
        y[i, :h] = np.where(close, r["y"][j], -1)
        s[i, :h] = np.where(close, r["sub"][j], -1)
        blocks = interp(r["x"], d, g)
        x[i, 0, :h] = blocks.mean(0)
        x[i, 1:, :h] = blocks[np.arange(4) % len(blocks)]
        # Temper overrepresented repositories and mice with many sessions.
        mass = per_mouse[r["mouse"]] ** -.35 * per_source[r["source"]] ** -.25
        if len(d) <= 8 and r["tier"] != "D":
            mass *= .25
        masses.append(mass * {"A": 1., "B": 1., "C": .55, "D": .50}[r["tier"]]*r.get("weight",1.))
    def put(a):
        return torch.as_tensor(a, device=device)
    return put(x), put(valid), put(y), put(s), np.array(masses)/sum(masses)


def views(x, valid, weak=None):
    """Random subspans (including H3 length), correlated gain errors, lost bands and contacts."""
    b, n, _ = x.shape
    dev = x.device
    def rand(*shape):
        return torch.rand(*shape, device=dev)
    pos = torch.arange(n, device=dev)[None, :]
    width = torch.where(rand(b, 1) < .26, 32, n)
    if weak is not None:
        width = torch.where(weak[:, None], n, width)
    start = (rand(b, 1) * (valid.sum(1, keepdim=True)-width+1).clamp(min=0)).long()
    valid = valid & (pos >= start) & (pos < start + width)
    aux = x[:, :, N_FEATURES:]
    x = x[:, :, :N_FEATURES]
    z = x[:, :, :-1].reshape(b, n, len(BANDS), PER_BAND)
    keep = rand(b, 1, len(BANDS), 1) > .10
    good = (rand(b, n, 1) > .035) & (x[:, :, -1:] < .8)
    gain = torch.randn(b, n, 1, 1, device=dev) * .12
    noise = torch.randn(b, 1, len(BANDS), 1, device=dev) * .12
    keep = keep & good.unsqueeze(-1) & (z[:, :, :, -1:] > .5)
    z = torch.cat((z[:, :, :, :4] * (1+noise) + gain, z[:, :, :, 4:]), dim=-1)
    return torch.cat(((z * keep).flatten(2), (~good).float(), aux * good), dim=-1), valid


def claim_loss(out_y, out_s, mask, claims):
    """Multiple-instance weak supervision. At least one contact may support the paper target."""
    layer = out_y.float().softmax(-1)
    prob = torch.where((claims == 3)[:, None], layer[:, :, 7:11].sum(-1), layer[:, :, 3:7].sum(-1))
    sub = out_s.float().softmax(-1)
    joint = (prob + torch.where((claims == 3)[:, None], sub[:, :, 3], sub[:, :, 0])) * .5
    peak = joint.masked_fill(~mask, 0).amax(1)
    return -(peak.clamp_min(1.e-6).log() * (claims >= 0)).mean()


def fit_temperature(z, rows):
    zs, ys, weights = [], [], []
    for q, r in zip(z, rows):
        ok = r["y"] >= 0
        d = r["depth"]
        zs.append(interp(q[:len(grid(d))], grid(d), d)[ok])
        ys.append(r["y"][ok])
        weights.extend([1. / ok.sum()] * int(ok.sum()))
    scores = np.concatenate(zs).astype("d")
    truth = np.concatenate(ys)
    def nll(t):
        a = scores/t
        return np.average(logsumexp(a, 1) - a[np.arange(len(a)), truth], weights=weights)
    t = minimize_scalar(nll, bounds=(.5, 4.), method="bounded")
    if not t.success:
        raise RuntimeError("Temperature fit failed")
    return float(t.x)


@torch.no_grad()
def predict(net, rows, device):
    net.eval()
    values = []
    for i in range(0, len(rows), 64):
        x, valid, *_ = pack(rows[i:i+64], device)
        values.append(net(x[:, 0], valid)[0].float().cpu().numpy())
    return np.concatenate(values)


def provenance(a, fold, seed, parts):
    return dict(split=fold, seed=seed, steps=a.steps, batch=a.batch, lr=a.lr,
                code=code(), ledger=digest(ROOT / "ledger.json"),
                units={k: [r["key"] for r in part] for k, part in zip(("train", "cal", "dev"), parts)},
                torch=str(torch.__version__))


def run(rows, fold, seed, a):
    print("Quota", quota(), flush=True)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if dev.type != "cuda" and not a.smoke:
        raise RuntimeError("Use a GPU allocation")
    parts = split(rows, fold)
    train, cal, test = parts
    cfg = provenance(a, fold, seed, parts)
    if a.name == "align":
        from align import align
        train, cfg["alignment"] = align(train)
        print("Train offsets", cfg["alignment"])
    elif a.name=="landmark":
        cfg.update(arm=a.name)
    elif a.name == "span":
        cfg.update(arm=a.name, wide=digest(ROOT/"wide.json"))
    elif a.name == "spikes":
        cfg.update(arm=a.name, fast=digest(ROOT/"fast.json"))
    elif a.name in ("shape","revisit"):
        from later import receipts
        cfg.update(arm=a.name,resources=receipts())
    elif a.name in ("terrain","mixed","transfer","rankfield"):
        from expanded import provenance as resources
        cfg.update(arm=a.name, resources=resources(a.name))
    elif a.name != "depth1":
        cfg.update(arm=a.name, aux=digest(ROOT/"aux.json"))
    out = ROOT / ("smoke" if a.smoke else "runs") / a.name / f"{fold}_{seed}"
    if (out/"config.json").exists() and read(out/"config.json") != cfg:
        raise RuntimeError("Do not mix configurations. Set a fresh --name")
    if (out/"done.json").exists():
        for k, v in read(out/"done.json")["artifacts"].items():
            if digest(out/k) != v["sha256"]:
                raise RuntimeError("Damaged run")
        print("Already complete", out)
        return
    write(out/"config.json", cfg)
    log = out/"state.json"
    attempts = read(log)["attempts"]+1 if log.exists() else 1
    print("Starting", fold, seed, [len(p) for p in parts], dev, flush=True)
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    channels = train[0]["x"].shape[-1]
    net = Transformer(channels).to(dev)
    optim = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=.035, fused=dev.type == "cuda")
    scheduler = torch.optim.lr_scheduler.OneCycleLR(optim, a.lr, total_steps=a.steps, pct_start=.08)
    x, valid, y, sub, prob = pack(train, dev)
    claims = torch.tensor([r.get("claim", -1) for r in train], device=dev)
    weights = torch.ones(16, device=dev)
    weights[4] = weights[8] = 1.4
    idx = torch.as_tensor(rng.choice(len(train), (a.steps, a.batch), p=prob), device=dev)
    chan = torch.randint(0, 8, idx.shape, device=dev).clamp_max(4)
    chan = torch.where(chan == 4, 0, chan)
    chan = torch.where(torch.rand_like(chan, dtype=torch.float) < .1, 4, chan)
    start = 0
    state = read(log) if log.exists() else {}
    if state.get("checkpoint"):
        snap = out/state["checkpoint"]
        if digest(snap) != state["sha256"]:
            raise RuntimeError("Checkpoint hash mismatch")
        ck = torch.load(snap, map_location="cpu", weights_only=True)
        net.load_state_dict(ck["model"])
        optim.load_state_dict(ck["optim"])
        scheduler.load_state_dict(ck["sched"])
        start = ck["step"]
        torch.set_rng_state(ck["torch"])
        if dev.type == "cuda":
            torch.cuda.set_rng_state(ck["cuda"])
        rng.bit_generator.state = ck["numpy"]
    state.update(attempts=attempts, state="training")
    write(log, state)
    t0 = last = time.monotonic()
    print("Parameters", sum(p.numel() for p in net.parameters()), "resume", start, flush=True)
    for step in range(start, a.steps):
        i = idx[step]
        b, mask = views(x[i, chan[step]], valid[i], claims[i] >= 0)
        if a.name=="shape":
            # Offset the recording gain and drop the new evidence on whole probes.
            aux=b[:,:,N_FEATURES:]
            gain=torch.randn(len(b),1,device=dev)*.55
            aux[:,:,-3]+=gain*aux[:,:,-1]
            aux*=torch.rand(len(b),1,1,device=dev)>.15
        label = y[i].masked_fill(~mask, -1)
        subfield = sub[i].masked_fill(~mask, -1)
        optim.zero_grad(set_to_none=True)
        with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=dev.type == "cuda"):
            out_y, out_s = net(b, mask)
            ly = F.cross_entropy(out_y.transpose(1, 2), label, weight=weights,
                                 ignore_index=-1, reduction="none", label_smoothing=.015)
            ls = F.cross_entropy(out_s.transpose(1, 2), subfield, ignore_index=-1, reduction="none")
            loss = ((ly + .25 * ls).sum(1)/(label >= 0).sum(1).clamp_min(4)).mean()
            if a.name=="transfer":
                from registration import marginal
                stationary=(ly.sum(1)/(label>=0).sum(1).clamp_min(4)).mean()
                loss=loss+.6*(marginal(out_y,label,mask,weights)-stationary)
            if a.name in ("landmark","rankfield"):
                from landmark import location
                loss=loss+.16*location(out_y,label)
            if a.name in ("joint", "weak", "mixed"):
                loss = loss + .35 * claim_loss(out_y, out_s, mask, claims[i])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
        optim.step()
        scheduler.step()
        if step % 250 == 0 or step+1 == a.steps:
            print(f"{fold}/{seed} step {step+1}, loss {loss.item():.4f}, {time.monotonic()-t0:.1f}s")
            if not torch.isfinite(loss).item():
                raise RuntimeError("Nonfinite loss")
        if STOP or time.monotonic()-last >= 540 or step+1 == a.steps:
            quota()
            cp = out/f"checkpoint_{(state.get('slot', -1)+1)%3}.pt"
            with atomic(cp) as f:
                torch.save(dict(step=step+1, model=net.state_dict(), optim=optim.state_dict(),
                                sched=scheduler.state_dict(), numpy=rng.bit_generator.state,
                                torch=torch.get_rng_state(),
                                cuda=torch.cuda.get_rng_state() if dev.type == "cuda" else None), f)
            state.update(checkpoint=cp.name, slot=(state.get("slot", -1)+1)%3,
                         sha256=digest(cp), step=step+1, bytes=cp.stat().st_size)
            write(log, state)
            last = time.monotonic()
            if STOP:
                raise SystemExit(75)
    # No early stopping. Last step is the sole candidate.
    z = predict(net, cal, dev)
    t = fit_temperature(z, cal)
    transition = transitions([SimpleNamespace(rec=r, layer=r["y"], depth=r["depth"]) for r in train], 16)
    portable = {k: v.cpu().numpy() for k, v in net.state_dict().items() if not k.startswith("subfield.")}
    diff = []
    for r, ref in zip(cal[:8], z[:8]):
        g = grid(r["depth"])
        test_z = logits(interp(r["x"].mean(0), r["depth"], g), portable)
        diff.append(float(np.max(abs(ref[:len(g)] - test_z))))
    if not max(diff) < .001:
        raise RuntimeError(f"Torch and portable inference disagree {diff}")
    with atomic(out/"model.npz") as f:
        np.savez_compressed(f, **portable, transition=transition, classes=CLASSES,
                            temperature=t, features=channels, split=fold, seed=seed, arm=a.name,
                            provenance=digest(out/"config.json"))
    # Save only model outputs and identifiers. Scoring reads the guarded truth separately.
    with atomic(out/"predictions.npz") as f:
        np.savez_compressed(f, z=predict(net, test, dev), ids=[r["key"] for r in test])
    files = ["model.npz", "predictions.npz", "config.json", state["checkpoint"]]
    state.update(state="complete", max_export_error=max(diff), temperature=t,
                 artifacts={k: dict(sha256=digest(out/k), bytes=(out/k).stat().st_size) for k in files})
    write(log, state)
    write(out/"done.json", state)
    print("Done", fold, seed, "temperature", t, "max export error", max(diff), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--splits", nargs="+", required=True)
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    p.add_argument("--name", default="depth1")
    p.add_argument("--steps", type=int, default=1800)
    p.add_argument("--lr", type=float, default=.0012)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    if not a.name.isalnum():
        p.error("Use an alphanumeric experiment name")
    signal.signal(signal.SIGUSR1, stop)
    signal.signal(signal.SIGTERM, stop)
    print("Device", torch.cuda.get_device_name() if torch.cuda.is_available() else "cpu")
    rows = experiment(load(), a.name)
    for seed in a.seeds:
        for fold in a.splits:
            if STOP:
                raise SystemExit(75)
            run(rows, fold, seed, a)
