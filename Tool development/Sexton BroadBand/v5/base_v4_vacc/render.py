"""Self-contained evidence view. No external resources or network requests."""
import json
from io4 import HERE, atomic, read, digest


def render(out, examples, reports=None):
    atlas = read(HERE.parent/"v3/ds_review/data/atlas.json")
    payload = json.dumps(dict(examples=examples, reports=reports, atlas=atlas), separators=(",", ":"), allow_nan=False)
    html = (HERE/"viewer.html").read_text(encoding="utf8").replace("__PAYLOAD__", payload.replace("<", "\\u003c"))
    html = html.replace("<!--ANATOMY-->", (HERE/"anatomy.html").read_text(encoding="utf8"))
    html = html.replace("/*ATLAS*/", (HERE/"atlas.js").read_text(encoding="utf8"))
    with atomic(out) as f:
        f.write(html.encode("utf8"))


if __name__ == "__main__":
    base = HERE / "results"
    manifest = read(base / "manifest.json")
    def verified(name):
        if digest(base/name) != manifest[name]:
            raise ValueError("Changed report")
        return read(base/name)
    suffixes = (".json", "_calibrated.json")
    examples = [verified("replay_"+s+suffix) for suffix in suffixes for s in ("ibl", "allen")]
    cases = read(base/"evidence.json")["cases"]
    for example in examples:
        for step, traces in zip(example["steps"], cases[example["unit"]], strict=True):
            step.update(traces)
    for kind in ("span","base"):
        examples.append(read(base/("example_"+kind+".json")))
    groups = [{k: v for k, v in verified("report"+suffix)["groups"].items()
               if k in ("ibl_paired", "allen_paired", "folds_full", "folds_lfp")} for suffix in suffixes]
    groups.append(read(base/"timing.json"))
    render(HERE/"Sexton v4.html", examples, groups)
