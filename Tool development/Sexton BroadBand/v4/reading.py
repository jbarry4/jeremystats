"""Report format shared by the VACC replay and desktop readers."""
import numpy as np

from decision import decide
from engine import CLASSES, Model
from features import GROUP, SAMPLES, FS, PER_BAND


def profiles(values, counts):
    """Masks preserve missing sources, contacts and intervals with too few events."""
    def avg(index, available):
        mask = values[:, :, available] > .5
        avg = (values[:, :, index] * mask).sum(0) / np.maximum(mask.sum(0), 1)
        return [round(float(v), 4) if ok else None for v, ok in zip(avg, mask.any(0))]
    return dict(gamma=[avg(i, 5) for i in range(3)], dsSource=avg(6,10), dsSink=avg(7,10),
                eventCount=int(sum(counts)), icaBlocks=int(values[:, :, 5].any(1).sum()),
                dsBlocks=int(values[:, :, 10].any(1).sum()))


def summarize(blocks, depth, bad, members, gain, channels=None):
    ps, paths = [], []
    for m in members:
        p, _ = m.predict(blocks, depth, bad)
        ps.append(p)
        paths.append(decide(p, depth, m.w["transition"], gain))
    prob = np.mean(ps, 0)
    y = decide(prob, depth, np.mean([m.w["transition"] for m in members], 0), gain)
    conf = prob[np.arange(len(y)), y]
    agreement = np.mean(np.stack(paths) == y, 0)
    f = blocks.mean(0)
    review = (conf < .5) | (agreement < 2/3) | bad
    return dict(seconds=len(blocks) * GROUP * SAMPLES / FS, depth=depth.tolist(),
                channels=list(channels) if channels is not None else list(range(1, len(y)+1)),
                bad=bad.tolist(), classes=list(CLASSES), layers=[CLASSES[j] for j in y],
                probability=prob.astype(float).round(6).tolist(), confidence=conf.astype(float).round(4).tolist(),
                agreement=agreement.round(4).tolist(), review=review.tolist(),
                theta=[None if flag or i in (0, len(y)-1) else round(float(v), 3)
                       for i, (v, flag) in enumerate(zip(f[:, PER_BAND+2], bad))],
                ripple=[round(float(v), 3) if mask else None for v, mask in
                        zip(f[:, 5*PER_BAND], f[:, 6*PER_BAND-1])])


def replay(row, folders, gain):
    members = [Model(folder/"model.npz") for folder in folders]
    return dict(unit=row["unit"], source=row["source"], split=members[0].split,
                reference=[CLASSES[i] if i >= 0 else None for i in row["y"]],
                steps=[summarize(row["x"][:i], row["depth"], row["bad"], members, gain)
                       for i in range(1, len(row["x"])+1)])
