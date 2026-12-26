"""Few-shot summary from bench5 results (mean of the three hash draws).

python fewshot5.py <results dir> <suffix> [out.json] [few prefix] [zero-shot prefix]
suffix "" reads m10f{k}d{d}.json and mzs{k}d{d}.json; "o" reads the order-decoded m10f{k}d{d}o.json.
The prefixes default to m10f and mzs (MixStyle, published frame); pf and pzs are the physiological frame.
"""
import json
from pathlib import Path
import sys

import numpy as np


def get(results, name, proto):
    block = json.loads((results / f"{name}.json").read_text())["protocols"][proto]
    return block["all"]["all"], block.get("calibrated_k4", {}).get("all", {})


def main(results, suffix, few_prefix="m10f", zero_prefix="mzs"):
    out = {}
    for k in (4, 8):
        for proto in ("new_lab_ibl", "new_lab_allen"):
            few = [get(results, f"{few_prefix}{k}d{d}{suffix}", proto) for d in range(3)]
            zero = [get(results, f"{zero_prefix}{k}d{d}{suffix}", proto) for d in range(3)]
            w = [f[0]["within1"] for f in few]
            out[f"v5 MixStyle|k={k}|{proto}"] = dict(
                zero_shot=round(float(np.mean([z[0]["within1"] for z in zero])), 1),
                zero_plus_offset=round(float(np.mean([z[1]["calibrated"] for z in zero])), 1),
                few_shot=round(float(np.mean(w)), 1), few_shot_range=[min(w), max(w)],
                few_plus_offset=round(float(np.mean([f[1]["calibrated"] for f in few])), 1),
                few_cell_recall=round(float(np.mean([f[0]["cell_recall"] for f in few])), 1),
                zero_cell_recall=round(float(np.mean([z[0]["cell_recall"] for z in zero])), 1),
                probes=[f[0]["probes"] for f in few])
    return out


if __name__ == "__main__":
    res = main(Path(sys.argv[1]), sys.argv[2], *sys.argv[4:6])
    for key, v in res.items():
        print(f"{key:36s} zero {v['zero_shot']:5.1f} (+offset {v['zero_plus_offset']:5.1f})  few {v['few_shot']:5.1f} "
              f"{v['few_shot_range']} (+offset {v['few_plus_offset']:5.1f})  cell recall {v['zero_cell_recall']:5.1f} -> {v['few_cell_recall']:5.1f}")
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(res, indent=1))
