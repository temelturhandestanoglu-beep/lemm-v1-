"""Fener 27 geliştirme tekrarı. V3 ve ek yöntemler canlı, yedi eski kontrol sabit."""
import argparse
from pathlib import Path
import sys
from types import SimpleNamespace

import lanternrun27 as H
import rerun26 as replay

B, S, D, require = H.B, H.S, H.D, H.require
PRIOR = ("V3", "aspen", "plum", "variance", "bridge", "witness", "echo", "filament")
PINS = dict(manifest="a72a039c8d9bfa41018f2b9588936cb57d04a7c8d9f3b73beb096f6a90cd1f38",
            prepared="03817e196d34a122d9f4143c611170b26908b096193e093ec37f38a9a2d6dd66",
            record="22b566215e3168dbf7005dd94c793d861cf68bf44ea889f79fafc935d8244cd5",
            score="3c791a0978d016e7e2ac09c63088f62b7e53a081d7b9300729b8dcc649f2d601")
FILES = {k: D/"evidence"/("lantern27_"+label+".json") for k, label in
         (("manifest", "method"), ("record", "capture"), ("score", "score"))}
CODE = {"lanternrun27.py": "6dfbf6874d7379194d574a611ceca75868b2f697ba4fb6f4cc18695b5e0fb90e",
        "rerun26.py": "354a29cccc9caa08c56e2044504fe578e8df1b4e29bbc3520a2d6e97e27c6dd9",
        "evidence/selection27.json": "b8838edba9490bdf2e90be9b4dee3063a082389e2feba373ce0b8ff803689c2f"}
# The original manifest intentionally ends in one candidate. A development manifest
# preserves every row and uses Phaseveil's appendable list for additional methods.
R = SimpleNamespace(**{**vars(H.R), "archived": H.archived, "files": H.files, "staged": B.staged})


def sources():
    for key, pin in CODE.items():
        R.verify(D/key, pin)
    return {**H.sources(), **CODE, **{str(p.relative_to(D)): PINS[k] for k, p in FILES.items()},
            **{k: R.digest(D/k) for k in ("rerunlantern27.py", "test_rerunlantern27.py")}}


def fixed():
    for key, path in FILES.items():
        R.verify(path, PINS[key])
    rows = R.read(FILES["manifest"])
    require(tuple(m["name"] for m in rows) == PRIOR, "original control order")
    return rows


def archive(old):
    methods = fixed()
    for key in ("manifest", "prepared", "record"):
        R.verify(old/(key+".json"), PINS[key])
    R.verify(old.parent/"score.json", PINS["score"])
    require(H.verify_capture(old, PINS["prepared"]) == PINS["record"], "previous capture")
    doc, record = R.read(FILES["score"]), R.read(FILES["record"])
    require(H.verify(doc, PINS["prepared"], PINS["record"]) and
            doc["manifest_sha256"] == record["manifest_sha256"] == PINS["manifest"] and
            doc["methods"] == record["methods"] == methods and doc["host"] == record["host"] and
            doc["files"] == record["files"], "previous score provenance")
    return doc


save_manifest = H.bind(replay.save_manifest, fixed=fixed, R=R)
select = H.bind(replay.select, PRIOR=PRIOR, fixed=fixed, R=R)
lines = H.bind(replay.lines, P=B)
sentinel = H.bind(replay.sentinel, P=B, PRIOR=PRIOR, lines=lines)
capture = H.bind(replay.capture, R=R, sentinel=sentinel)
_SETUP = dict(R=R, archive=archive, select=select, PINS=PINS, sources=sources)
stage = H.bind(replay.stage, **_SETUP)
inspect = H.bind(replay.inspect, **_SETUP)


def alignment(case, spec):
    xyz, masks = H.alignment(case, spec)
    return xyz, (case, masks)


def metrics(xyz, pixels, context):
    case, masks = context
    rec = H.analyse(xyz, pixels, masks)
    rec["detail"] = H.detail(case, pixels, rec, R.read(B.RECORD))
    rec["small_steps"] = H.T.small_steps(pixels, rec["jumps"])
    return rec


_METRICS = SimpleNamespace(analyse=metrics, alignment=alignment, check_rows=H.check_rows)
_records = H.bind(replay.analyse, R=R, P=B, S=_METRICS, PRIOR=PRIOR, PINS=PINS, sources=sources,
                  lines=lines, sentinel=sentinel)


def checked_rows(rows):
    select(rows)
    return rows


# Apply every original score check to the combined address blocks. Count only
# freshly rendered frames. The new and cached file maps remain separate on disk.
_verify = H.adapt(H.verify, "len(NETS)*len(names)*", 'len(NETS)*len(doc["live"])*',
                  validate_methods=checked_rows, sources=sources)


def verify(doc, previous):
    require(doc["purpose"] == "development" and doc["previous"] == PINS, "development only")
    require(previous == R.read(FILES["score"]), "prior score changed")
    names, live = doc["names"], doc["live"]
    require(live == [m["name"] for m in select(doc["methods"])] and names == [*PRIOR, *live[1:]]
            and doc["cached"] == list(PRIOR[1:]), "method order")
    require(doc["host"] == previous["host"] and doc["cached_files"] == previous["files"] and
            tuple(doc["files"]) == R.NETS, "capture identity")
    combined = {}
    for net in R.NETS:
        fresh = doc["files"][net]["cases"]
        require(tuple(fresh) == B.CASES, "fresh order")
        cases = {}
        for case in B.CASES:
            tag = net+"/"+case
            rec = doc["records"][tag]
            old = previous["records"][tag]
            require(replay.unchanged(old, rec), "previous data changed "+tag)
            require(list(fresh[case]) == live and fresh[case]["V3"] == old["sha"]["V3"], "V3 SHA "+tag)
            cases[case] = {**old["sha"], **fresh[case]}
            for key in ("sha", "scores", "means", "peaks", "regressions", "host_rows", "jumps", "small_steps"):
                require(list(rec[key]) == names, "missing or reordered "+key)
            require(tuple(rec["contrasts"]) == tuple(a+"/"+b for i, b in enumerate(names) for a in names[:i]),
                    "comparison order")
            for axis in ("x", "y"):
                for label in ("line", "dark"):
                    for stats in rec["detail"][axis][label]["stats"].values():
                        require(all(len(v) == B.AGES for v in stats.values()), "edge age count")
        combined[net] = dict(cases=cases)
        for earlier, row in zip(previous["twins"][net]["lighting"], doc["twins"][net]["lighting"], strict=True):
            require(replay.unchanged(earlier, row), "cached twins changed")
    return _verify(dict(doc, files=combined), doc["prepared_sha256"], doc["record_sha256"])


def analyse(old, out, cfg, previous, files):
    doc = _records(old, out, cfg, previous, files)
    for rec in doc["records"].values():
        for field in ("detail", "small_steps"):
            rec[field] = rec.pop(field)
    scene = H.scene()
    doc["twins"] = {}
    for net in R.NETS:
        path = net+".bin"
        data = {}
        for case, (a, original), (b, fresh) in zip(B.CASES, B.blocks(old/path, PRIOR),
                                                  B.blocks(out/path, doc["live"]), strict=True):
            require(case == a == b, "lighting order")
            entries = (fresh[0], *original[1:], *fresh[1:])
            sha = {n: S.digest(block) for n, block in zip(doc["names"], entries, strict=True)}
            require(sha == doc["records"][net+"/"+case]["sha"], "changed lighting blocks")
            data[case] = entries
        doc["twins"][net] = H.twin_rows(data, doc["names"], scene)
    verify(doc, previous)
    return doc


score = H.bind(replay.score, R=R, inspect=inspect, analyse=analyse)
run = H.bind(replay.run, R=R, sources=sources, stage=stage, inspect=inspect, capture=capture, score=score)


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
    args = parse(argv)
    if args.cmd == "manifest":
        print(save_manifest(R.pairs(args.methods), args.out, dict(R.pairs(args.source))))
        return
    old, out = args.archive.resolve(), args.out.resolve()
    R.verify(args.manifest, args.pin)
    if args.cmd == "run":
        print("score", run(old, args.manifest, args.pin, out))
    else:
        print("score", score(old, out, args.pin, True))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(sys.argv[1:])
