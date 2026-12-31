"""Extract human-readable short results without data, paths or machine identifiers."""
import gzip
import json
from pathlib import Path
import sys

from prepare import sha


def summarize(path):
    log = json.loads(gzip.decompress(path.read_bytes()))
    bounds = {}
    for key in ("A", "B"):
        for name in ("hidden", "gate", "delta", "y"):
            values = [case["cpu"][key][name] for case in log["cases"]]
            bounds.setdefault(key,{})[name] = dict(
                n=sum(v["count"] for v in values), p99_upper=max(v["p99"] for v in values),
                maximum=max(v["maximum"] for v in values), passed=all(v["passed"] for v in values))
    panels = {}
    for group in ("train","dev"):
        cases = [case for case in log["cases"] if case["id"].startswith(group)]
        by_measure = {}
        for measure in ("mae","texture","surface_jump23","ghost1","reverse1","edge_bright","edge_dark"):
            mask = ("edge" if measure.startswith("edge") else measure)+"_n"
            values = {key:[case["scores"][key] for case in cases] for key in ("A","B")}
            if any(a[mask]!=b[mask] for a,b in zip(values["A"],values["B"],strict=True)):
                raise ValueError("Mask disagreement")
            total = sum(v[mask] for v in values["A"])
            common = sum(v[mask] > 0 for v in values["A"])
            weighted = {k:sum(v[mask]*v[measure] for v in rows if v[mask])/total if total else None
                        for k,rows in values.items()}
            by_measure[measure] = dict(n=total, scenes=common, **weighted)
        panels[group] = dict(scene_variants=len(cases), pixels=sum(
            case["shape"][0]//2 * case["shape"][1] * case["shape"][2] for case in cases),
            weighted=by_measure)
    pairs = []
    for pair in log["pairs"]:
        sample = pair["sample"]
        pairs.append(dict(order=pair["order"], resolution=[sample["A"]["w"],sample["A"]["h"]],
                          median=pair["median"], saving=pair["saving"],
                          first={k:r["frames"][0]["total_ms"] for k,r in sample.items()},
                          compile={k:r["compile_ms"] for k,r in sample.items()}))
    return dict(record=sha(path), pre=log["prereg"], model=log["model"], utc=log["utc"],
                device=log["pairs"][0]["sample"]["A"]["device"], seconds=log["elapsed"],
                threads=log["threads"], warmup=log["warmup"], measured=log["measured"],
                comparisons=len(log["cases"]), frames=sum(v["shape"][0] for v in log["cases"]),
                parity=log["parity"], bounds=bounds, panels=panels,
                pairs=pairs, summary=log["summary"], passed=log["passed"])


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), allow_nan=False, indent=2))
