"""Development replay of the 16 Blind26 conditions with six cached controls and live V3."""
import argparse
from pathlib import Path
import sys
from types import SimpleNamespace

import rerun26 as replay
import scoreblind26 as z

B, H, S, D, require = z.b, z.h, z.s, z.D, z.require
PRIOR = ("V3", "aspen", "plum", "variance", "bridge", "witness", "echo")
PINS = dict(manifest=z.PIN, prepared=z.PRE,
            record="886a106c6409e3dbd30c5f4b4559300ea39a1f240b7385447372e08278718b48",
            score="794a51338821ac3faad5c30d4621c64d3fa0520cb9a475e516ea4c4a0c9e158e")
FILES = {"manifest": "blind26_method", "record": "blind26_capture", "score": "scoreblind26"}
# The renderer and the device-free verifier use exactly the Blind26 scene and log layout.
R = SimpleNamespace(**{**vars(H.R), "archived": H.archived, "files": H.files})


def sources():
    names = ("rerun26.py", "rerunblind26.py", "test_rerunblind26.py")
    return {**z.sources(), **{k: R.digest(D/k) for k in names},
            **{"evidence/"+v+".json": PINS[k] for k, v in FILES.items()}}


def fixed():
    for key, name in FILES.items():
        R.verify(D/("evidence/"+name+".json"), PINS[key])
    rows = z.read(FILES["manifest"])
    require(tuple(m["name"] for m in rows) == PRIOR, "original control order")
    return rows


def archive(old):
    # The initial run stored its score in evidence only. Its raw record remains in old.
    methods = fixed()
    for k in ("manifest", "prepared", "record"):
        R.verify(old/(k+".json"), PINS[k])
    require(H.verify_capture(old, PINS["prepared"]) == PINS["record"], "previous capture")
    doc = z.read(FILES["score"])
    record = z.read(FILES["record"])
    require(z.verify(doc) and doc["record_sha256"] == PINS["record"]
            and doc["methods"] == record["methods"] == methods
            and doc["host"] == record["host"] and doc["files"] == record["files"],
            "fixed score provenance")
    return doc


# Rebind in private scopes, without changing the original Phaseveil or Blind26 modules.
save_manifest = B.bind(replay.save_manifest, fixed=fixed, R=R)
select = B.bind(replay.select, PRIOR=PRIOR, fixed=fixed, R=R)
lines = B.bind(replay.lines, P=B)
sentinel = B.bind(replay.sentinel, P=B, PRIOR=PRIOR, lines=lines)
capture = B.bind(replay.capture, R=R, sentinel=sentinel)
_SETUP = dict(R=R, archive=archive, select=select, PINS=PINS, sources=sources)
stage = B.bind(replay.stage, **_SETUP)
inspect = B.bind(replay.inspect, **_SETUP)


def with_small_steps(xyz, pixels, groups):
    rec = S.analyse(xyz, pixels, groups)
    totals = rec["small_steps"] = {}
    for name, pair in pixels.items():
        checks = z.dev.new(pixels["V3"], pair)
        for k in ("step", "colour"):
            require(checks[k] == rec["jumps"][name]["scene"][k]["new"], "unstable count")
        totals[name] = {k: v for k, v in checks.items() if k.endswith("_any")}
    return rec


_METRICS = SimpleNamespace(analyse=with_small_steps, alignment=B.bind(S.alignment, P=B),
                           check_rows=S.check_rows)
_records = B.bind(replay.analyse, R=R, P=B, S=_METRICS, PRIOR=PRIOR, PINS=PINS, sources=sources,
                  lines=lines, sentinel=sentinel)


def verify(doc, previous):
    """Keep the original scorer's dimensions, order, range checks and old observations."""
    names, live = doc["names"], doc["live"]
    require(doc["purpose"] == "development" and doc["strength"] == 3.
            and doc["previous"] == PINS and doc["sources"] == sources(), "development provenance")
    require(names == [m["name"] for m in doc["methods"]] and live == [m["name"] for m in select(doc["methods"])]
            and names == [*PRIOR, *live[1:]] and doc["cached"] == list(PRIOR[1:]), "method order")
    require(doc["frames"] == len(live)*2*192 and doc["host"] == previous["host"]
            and doc["cached_files"] == previous["files"], "capture identity")
    require(tuple(doc["records"]) == tuple(net+"/"+case for net in H.NETS for case in B.CASES),
            "condition order")
    for tag, rec in doc["records"].items():
        net, case = tag.split("/", 1)
        cached = previous["records"][tag]
        require(replay.unchanged(cached, rec), "previous data changed "+tag)
        fresh = doc["files"][net]["cases"][case]
        require(list(fresh) == live and fresh["V3"] == cached["sha"]["V3"]
                and rec["sha"] == {**cached["sha"], **fresh} and rec["n"] == 8486, "sample SHA")
        for key in ("sha", "scores", "means", "host_rows", "small_steps", "jumps"):
            require(list(rec[key]) == names, "missing or reordered scores")
        require(tuple(rec["contrasts"]) == tuple(a+"/"+b for i, b in enumerate(names) for a in names[:i]),
                "comparison order")
        for name in names:
            require(rec["means"][name] == S.means(rec["scores"][name]["all"], rec["n"]), "metrics")
            for key in ("step", "colour"):
                small = rec["small_steps"][name][key+"_any"]
                over = rec["jumps"][name]["scene"][key]["new"]
                require(len(small) == len(over) == 5 and all(a >= b for a, b in zip(small, over)), "small steps")
    require(tuple(doc["twins"]) == H.NETS, "twin networks")
    for net in H.NETS:
        require(tuple(doc["twins"][net]) == tuple(H.TWINS), "intervention order")
        for kind, pairs in H.TWINS.items():
            old_rows = previous["twins"][net][kind]
            rows = doc["twins"][net][kind]
            for row, earlier, (one, two) in zip(rows, old_rows, pairs, strict=True):
                require(replay.unchanged(earlier, row), "cached twins changed")
                require((row["left"], row["right"], row["n"], row["switched"]) == (one, two, 8486, 5120)
                        and list(row["scores"]) == names, "twin identity")
                for result in row["scores"].values():
                    fields = {"event", "bare", "residual"}
                    if kind == "translation":
                        fields.update(("crossed", "internal"))
                    require(set(result) == fields, "missing effect")
                    for k, stats in result.items():
                        require(0 <= stats["peak"] <= (510 if k == "residual" else 255)
                                and len(stats["moving"]) == 5 and all(len(stats[m]) == 6 for m in
                                ("mae_units", "changed", "squared")), "twin range")
    return True


def analyse(old, out, cfg, previous, files):
    # Includes split-by-case alignment and masks, all AROW/AAGE/RROW comparisons and
    # identical previous results (with additional dictionary entries for new methods).
    doc = _records(old, out, cfg, previous, files)
    for rec in doc["records"].values():
        rec["small_steps"] = rec.pop("small_steps")
    twins = doc["twins"] = {}
    for net in H.NETS:
        path = net+".bin"
        data = {}
        for case, (a, original), (b, fresh) in zip(B.CASES, B.blocks(old/path, PRIOR),
                                                  B.blocks(out/path, doc["live"]), strict=True):
            require(case == a == b, "twin order")
            entries = (fresh[0], *original[1:], *fresh[1:])
            sha = {n: S.digest(v) for n, v in zip(doc["names"], entries, strict=True)}
            require(sha == doc["records"][net+"/"+case]["sha"], "changed twin data")
            data[case] = entries
        twins[net] = z.twin_rows(data, doc["names"])
    verify(doc, previous)
    return doc


score = B.bind(replay.score, R=R, inspect=inspect, analyse=analyse)
run = B.bind(replay.run, R=R, sources=sources, stage=stage, inspect=inspect, capture=capture, score=score)


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", allow_abbrev=False)
    m.add_argument("out", type=Path)
    m.add_argument("methods", nargs="*", metavar="NAME=DIR")
    m.add_argument("--source", action="append", default=[], metavar="NAME=FILE")
    for cmd in ("run", "verify"):
        p = sub.add_parser(cmd)
        p.add_argument("archive", type=Path)
        p.add_argument("manifest", type=Path)
        p.add_argument("pin")
        p.add_argument("out", type=Path)
    if argv[:1] == ["manifest"]:
        argv = [s[2:] if s.startswith("--") and "=" in s and not s.startswith("--source=") else s
                for s in argv]
    return parser.parse_args(argv)


def main(argv):
    a = parse(argv)
    if a.cmd == "manifest":
        print(save_manifest(R.pairs(a.methods), a.out, dict(R.pairs(a.source))))
        return
    old, out = a.archive.resolve(), a.out.resolve()
    R.verify(a.manifest, a.pin)
    if a.cmd == "run":
        print("score", run(old, a.manifest, a.pin, out))
    else:
        print("score", score(old, out, a.pin, True))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(sys.argv[1:])
