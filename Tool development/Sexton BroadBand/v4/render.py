"""Self-contained evidence view. No external resources or network requests."""
import json
from io4 import HERE, atomic, read, digest


def render(out, examples, reports=None):
    atlas = read(HERE/"results/volume.json")
    if atlas["atlas"]!=read(HERE/"results/anatomy.json")["sha256"]:
        raise RuntimeError("The viewer volume is from a different atlas")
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
    negative=read(base/"offtarget.json")
    for example in negative["cases"]:
        check=read(base/("manifest_terrain.json" if example["arm"]=="terrain" else "manifest.json"))
        if any(check[k+"/done.json"]!=v for k,v in example["receipt"].items()):
            raise ValueError("Unverified example model")
        examples.append(example)
    groups = [{k: v for k, v in verified("report"+suffix)["groups"].items()
               if k in ("ibl_paired", "allen_paired", "folds_full", "folds_lfp")} for suffix in suffixes]
    groups.append(read(base/"timing.json"))
    tests={}
    for split,arms in (("source","depth1_terrain"),("folds","depth1_span_terrain")):
        table=read(base/("all_"+split+"_"+arms+".json"))["results"]
        review=read(base/("terrain_"+split+"_review.json"))
        if table["terrain"]["inputs"]!=review["inputs"]:
            raise ValueError("Unmatched survey results")
        tests[split]={}
        for label in ("new_no_hippocampus","short_no_hippocampus","cortex_only","thalamus_only"):
            part=review["groups"][label]
            if part["counts"]["hippocampus"]["negative"]!=part["records"]:
                raise ValueError("Expected negative reference")
            if label=="new_no_hippocampus" and part["records"]!=negative["count"]:
                raise ValueError("Probe count changed")
            tests[split][label]=dict(review=part,**{k:table[k]["groups"][label] for k in ("terrain","depth1")})
    groups.append(tests)
    render(HERE/"Sexton v4.html", examples, groups)
