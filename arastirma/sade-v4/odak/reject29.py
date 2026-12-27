"""29. dizi. Özgün toplu denetimin reddini ve destek dışı RGB8 değişimlerini koru."""
import argparse
import json
from pathlib import Path
import traceback

import numpy as np

import plait29
import transportstats as transport
from summary import D, read, sha

OUT = D/"evidence/reject29.json"
ROOT = Path("/workspace/scratch")
CAPTURES = {
    "orchardsurface/tmpil6ayty9": "33acccb24d0f7f3c2c860791efc4529e6d5679ffd1824d8d02e2c2b651d9432d",
    "weight24": "92ff7b7a1a23dcb4ef0d74189a8df0e168adfc8fa713067518e4b4f7050e93da",
    "plait29": "a0b7dc4a28a9879918fd39ac598ffe4b13d472f4f67e5175422b88a58796266f",
}
PINS = {
    "test_centerstats.py": "8807f9ac53f3112f96e0206f3e91caf9937cc0bd9cc810ee90d9abb63c5b7c7f",
    "transportstats.py": "0bdf53909c796afbbfc4e2943d8f7a13d15a4c67ebc2838a40471cddb70149b3",
    "PLAIT29-PLAN.md": "02924dd044e5ae7485ad3d752ec56e87924dc71fa041944822848800c6a20ceb",
}
CHECKS = {
    "plum": ("test_centerstats.py", 98, "assert c['outside']==c['control']==c['control_total']==0"),
    "variance": ("transportstats.py", 53, "assert d['outside']==d['bare']==0"),
}
NAMES = plait29.NAMES[1:]
w = transport.w


def first_failure(doc):
    """Özgün çağrının ilk hatasını al. Başka hata veya başarı bu tanının tekrarı sayılmaz."""
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    try:
        transport.bind(plait29).verify(doc)
    except AssertionError as exc:
        end = traceback.extract_tb(exc.__traceback__)[-1]
        assert (Path(end.filename).name, end.lineno, end.line) == CHECKS["plum"]
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        here = tb.tb_frame.f_locals
        tag, = [tag for tag, row in doc["records"].items() if row is here["row"]]
        return dict(type=type(exc).__name__, file=Path(end.filename).name, line=end.lineno,
                    condition=end.line, case=tag, candidate=here["k"],
                    values={k: here["c"][k] for k in ("outside", "control", "control_total")})
    raise RuntimeError("Beklenen toplu ret oluşmadı")


def clause(which, data):
    """İki özgün satırı bağımsız değerlendir. Grup denetimine geri yazma."""
    file, line, code = CHECKS[which]
    assert (D/file).read_text().splitlines()[line-1].strip() == code
    try:
        exec(compile(code, file, "exec"), {"__builtins__": {}}, {"c": data, "d": data})
    except AssertionError:
        return False
    return True


def breakdown(pair, control, support, flags, masks, gap_byte, xyz):
    # Altı karede piksel-yaş, ardından beş gerçek zaman adımında imzalı RGB değişimi.
    drgb, bare = pair.astype(np.int16)-control
    n, full, b0, valid, zero, slot = np.moveaxis(flags[0], -1, 0)
    moved = (drgb != 0).any(-1)
    outside = moved & ~support
    reach = outside.sum(1)
    positive = outside & ~b0
    assert not (valid & ~b0).any()
    steps = np.diff(drgb, axis=0).any(-1)
    off = ~support
    def count(a):
        return int((a & outside).sum())
    example = None
    if outside.any():
        t, i = np.unravel_index(np.where(outside, abs(drgb).sum(-1), -1).argmax(), outside.shape)
        x, y, start = xyz[i].tolist()
        example = dict(x=x, y=y, frame=start+int(t), age=int(t+1), slot=int(slot[t, i]),
                       valid=bool(valid[t, i]), gap_zero=bool(b0[t, i]), gap_byte=int(gap_byte[t, i]),
                       reference=control[0, t, i].tolist(), candidate=pair[0, t, i].tolist())
    states = {k: count(v) for k, v in masks.items()}
    assert sum(states.values()) == int(outside.sum())
    return dict(changed=int(moved.sum()), outside=int(outside.sum()), channels=int((drgb[outside] != 0).sum()),
                clean=int(bare.any(-1).sum()), clean_channels=int((bare != 0).sum()), clean_total=int(abs(bare).sum()),
                ages=reach.tolist(), slots=w.wc.slots(outside, slot), states=states,
                valid_gap0=count(valid & b0), invalid_gap0=count(~valid & b0),
                valid_positive=count(valid & ~b0), invalid_positive=count(~valid & ~b0),
                positive_byte0=count(positive & (gap_byte == 0)),
                positive_byte255=count(positive & (gap_byte == 255)),
                positive_byte1_254=count(positive & (gap_byte > 0) & (gap_byte < 255)),
                new_positive=count(n), new_full=count(full), trust_zero=count(zero),
                step_both_outside=(steps & off[1:] & off[:-1]).sum(1).tolist(),
                step_end_outside=(steps & off[1:]).sum(1).tolist(),
                step_crossing=(steps & (support[1:] != support[:-1])).sum(1).tolist(),
                peak=example)


def combine(parts):
    total = {k: sum(p[k] for p in parts) for k, v in parts[0].items() if type(v) is int}
    for k in ("ages", "slots", "step_both_outside", "step_end_outside", "step_crossing"):
        total[k] = np.sum([p[k] for p in parts], axis=0).tolist()
    total["states"] = {k: sum(p["states"][k] for p in parts) for k in w.cs.STATES}
    total["failed_cases"] = [p["case"] for p in parts if not p["clause_pass"]]
    total["clause_pass"] = not total["failed_cases"]
    return total


def audit(doc, old, weight, new):
    rows = {}
    prior = read("weightstats")
    for net in plait29.NETS:
        def image(root):
            return w.wc.unpack(np.fromfile(root/(net+".bin"), np.uint8))
        streams = zip(w.old.blocks(old/(net+".bin")), image(weight), image(new), strict=True)
        for (case, ref), (wc, var), (nc, methods) in streams:
            assert case == wc == nc
            key = net+"/"+case
            row, diffs = doc["records"][key], doc["differences"][key]
            assert w.wc.digest(ref[-1]) == row["marker"]
            assert w.wc.digest(var[-1]) == prior["records"][key]["sha"]["variance"]
            assert np.array_equal(ref[4], methods[0])
            xyz = w.old.coordinates(case)
            flags, _, _, wall = w.old.planes(ref[-1], xyz)
            early, slot, masks = w.cs.ec.groups(flags, wall)
            gap_byte = ref[-1][0, ..., 2]
            condition = rows[key] = {}
            for name, pair in zip(NAMES, methods[1:], strict=True):
                assert w.wc.digest(pair) == row["sha"][name]
                result = condition[name] = {}
                for label, control, on, saved in (("plum", methods[0], early | wall, row["changes"][name]),
                                                  ("variance", var[-1], early, diffs[name])):
                    out = breakdown(pair, control, on, flags, masks, gap_byte, xyz)
                    if label == "plum":
                        assert out["outside"] == sum(saved["pixels"])-sum(
                            sum(map(sum, v)) for v in saved["parts"].values())
                        assert out["channels"] == saved["outside"]
                        assert (out["clean_channels"], out["clean_total"]) == (saved["control"], saved["control_total"])
                    else:
                        assert out["changed"] == sum(map(sum, saved["moved"]))
                        assert out["outside"] == saved["outside"] and out["clean"] == saved["bare"]
                        assert saved["control"] == w.wc.digest(control)
                    out.update(case=key, clause_pass=clause(label, saved))
                    result[label] = out
    assert tuple(rows) == tuple(doc["records"]) == tuple(doc["differences"])
    summary = {}
    for name in NAMES:
        totals = {k: combine([r[name][k] for r in rows.values()]) for k in CHECKS}
        assert not all(v["clause_pass"] for v in totals.values())
        summary[name] = dict(decision="rejected", **totals)
    return dict(cases=rows, candidates=summary)


def collect(root):
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    for k, h in PINS.items():
        assert sha(D/k) == h, k
    paths = [root/k for k in CAPTURES]
    for k, h in CAPTURES.items():
        assert sha(root/k/"record.json") == h, k
    d = transport.bind(plait29).collect(*paths)
    error = first_failure(d)
    rejected = audit(d, *paths)
    assert error["candidate"] == "twill" and error["case"] == "base/dark/rise"
    return dict(status="rejected", verified=False, error=error,
                identities=dict(script=sha(D/"reject29.py"), record_sha256=CAPTURES,
                                source_sha256=PINS, checks={k: list(v) for k, v in CHECKS.items()}),
                **d, rejection=rejected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    d = collect(args.root)
    if args.save:
        with OUT.open("x") as f:
            json.dump(d, f, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            f.write("\n")
    else:
        assert d == json.loads(OUT.read_text()), "Ret tanısı tekrarlanamadı"
    print("Grup reddedildi", d["error"])
    for name, row in d["rejection"]["candidates"].items():
        print(name, "destek dışı piksel-yaş", *(row[k]["outside"] for k in CHECKS))


if __name__ == "__main__":
    main()
