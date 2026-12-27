"""Harbor geliştirme tekrarı. V3 ve ek yöntemler çalışır, on eski kontrol korunur."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import harbor28fix as F
import rerun26 as replay
import rerunlantern27 as previous_runner

D, L, S, bind, require = F.D, F.L, F.S, F.bind, F.require
PRIOR = (*F.H.CONTROL, "shuttle")
INPUT = D/"evidence/harbor28_input.json"
PREPARED = D/"evidence/harbor28_prepared.json"
BASE = dict(manifest=F.METHOD_PIN, plan=F.PLAN_PIN,
            input="d37ee0b14b58f5ce0acc823a8bcff48b0b4b83d772d566c92e64bb24e47022ca",
            prepared="e2c560dcb7e2f86cca9898ec4554bc286a587b82424b5679b243b4ce638d1e3a")
CODE = {"rerun26.py": "354a29cccc9caa08c56e2044504fe578e8df1b4e29bbc3520a2d6e97e27c6dd9",
        "rerunlantern27.py": "89202d1f04bba13e22ac6ebd86fb8389af5388a522819c5e9717219a2b9b90e3",
        "harbor28fix.py": "dc47a223361e9353f135c4e698a2775975c18ec927d62aabdcf430aa2a5f1744"}
B = SimpleNamespace(**{**vars(F.B), "RECORD": INPUT})


def sources():
    for key, pin in CODE.items():
        F.R.verify(D/key, pin)
    F.R.verify(INPUT, BASE["input"])
    F.R.verify(PREPARED, BASE["prepared"])
    original = F.sources()
    require(original == F.R.read(PREPARED)["sources"], "original source pins")
    return {**original, **CODE, str(INPUT.relative_to(D)): BASE["input"],
            str(PREPARED.relative_to(D)): BASE["prepared"],
            **{k: F.R.digest(D/k) for k in ("harborrun29.py", "test_harborrun29.py")}}


def fixed():
    F.R.verify(F.METHODS, BASE["manifest"])
    F.R.verify(PREPARED, BASE["prepared"])
    rows = F.R.read(F.METHODS)
    prep = F.R.read(PREPARED)
    require(tuple(m["name"] for m in rows) == PRIOR and rows == prep["methods"]
            and prep["manifest_sha256"] == BASE["manifest"] and
            prep["generated"]["input.json"] == BASE["input"], "frozen control identity")
    return rows


def scene():
    F.R.verify(INPUT, BASE["input"])
    return F.check_input(F.R.read(INPUT), BASE["manifest"])


def archived():
    orchard, weight, _ = F.R.archived()
    require(orchard["generated"][L.FIXTURE] == L.PRIOR, "Orchard fixture")
    return orchard, weight, scene()


def staged(tmp, rows, orchard, spec, pin):
    F.R.verify(tmp/"input.json", BASE["input"])
    return {**B.staged(tmp, rows, orchard, spec, pin), "input.json": BASE["input"]}


# The prior implementation freezes exactly eleven methods. Append only on a
# private Phaseveil manifest, never change either original module.
files = bind(F.R.files, P=B, validate_log=F.H.validate_log)
R = SimpleNamespace(**{**vars(F.R), "archived": archived, "files": files, "staged": staged,
                       "INCLUDES": (*F.R.INCLUDES, "input.json")})
_save_manifest = bind(replay.save_manifest, fixed=fixed, R=R)
select = bind(replay.select, PRIOR=PRIOR, fixed=fixed, R=R)
lines = bind(replay.lines, P=B)
sentinel = bind(replay.sentinel, P=B, PRIOR=PRIOR, lines=lines)
capture = bind(replay.capture, R=R, sentinel=sentinel)


def save_manifest(paths, target, overrides=None):
    sources()
    return _save_manifest(paths, target, overrides)


def old_pins(record_sha, score_sha):
    for h in (record_sha, score_sha):
        require(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h), "explicit SHA-256 required")
    return dict(**BASE, record=record_sha, score=score_sha)


def check_previous(previous, pins):
    # The original score command writes exactly this compact encoding.
    data = (json.dumps(previous, allow_nan=False, separators=(",", ":"))+"\n").encode()
    require(sha256(data).hexdigest() == pins["score"], "previous score SHA")
    require(F.verify(previous, scene(), pins["prepared"], pins["record"], pins["input"]) and
            previous["methods"] == fixed() and previous["host"] == R.read(PREPARED)["host"],
            "original results")


def archive(old, pins, score_file=None):
    """No source-only operation calls this. Check both final pins before touching traces."""
    score_file = old.parent/"score.json" if score_file is None else Path(score_file)
    for key in ("input", "manifest", "prepared", "record"):
        R.verify(old/(key+".json"), pins[key])
    R.verify(score_file, pins["score"])
    prior = R.read(score_file)
    check_previous(prior, pins)
    require(F.verify_capture(old, pins["prepared"]) == pins["record"], "old capture SHA")
    record = R.read(old/"record.json")
    require(prior["files"] == record["files"] and prior["host"] == record["host"]
            and prior["methods"] == record["methods"], "control record")
    return prior


def checked_rows(rows):
    select(rows)
    return rows


# Only the freshly rendered frame count differs. All other limits are unchanged.
_check = L.adapt(L.verify, "len(NETS)*len(names)*", 'len(NETS)*len(doc["live"])*',
                 validate_methods=checked_rows, sources=sources, scene=scene, B=B, TWINS=F.H.TWINS)


def verify(doc, previous, record_sha, score_sha):
    pins = old_pins(record_sha, score_sha)
    check_previous(previous, pins)
    names, live = doc["names"], doc["live"]
    require(doc["purpose"] == "development" and doc["previous"] == pins and
            doc["input_sha256"] == BASE["input"] and doc["plan_sha256"] == BASE["plan"], "provenance")
    require(live == [r["name"] for r in select(doc["methods"])] and names == [*PRIOR, *live[1:]] and
            doc["cached"] == list(PRIOR[1:]), "method order")
    require(doc["host"] == previous["host"] and doc["cached_files"] == previous["files"] and
            tuple(doc["files"]) == R.NETS, "capture identity")
    merged = {}
    for net in R.NETS:
        fresh = doc["files"][net]["cases"]
        require(tuple(fresh) == B.CASES, "fresh cases")
        cases = {}
        for case in B.CASES:
            tag = net+"/"+case
            old, rec = previous["records"][tag], doc["records"][tag]
            require(replay.unchanged(old, rec), "cached result changed "+tag)
            require(list(fresh[case]) == live and fresh[case]["V3"] == old["sha"]["V3"], "V3 SHA "+tag)
            cases[case] = {**old["sha"], **fresh[case]}
            for key in ("sha", "scores", "means", "peaks", "regressions", "host_rows", "jumps", "small_steps"):
                require(list(rec[key]) == names, "missing or reordered "+key)
            require(list(rec["contrasts"]) == [a+"/"+b for j, b in enumerate(names) for a in names[:j]],
                    "contrast order")
            require(all(row["AROW"][14] == F.H.QUIET for row in rec["host_rows"].values()), "quiet samples")
            for axis in ("x", "y"):
                for label in ("line", "dark"):
                    for stats in rec["detail"][axis][label]["stats"].values():
                        require(all(len(v) == B.AGES for v in stats.values()), "edge age count")
        merged[net] = dict(cases=cases)
        for old, row in zip(previous["twins"][net]["lighting"], doc["twins"][net]["lighting"], strict=True):
            require(replay.unchanged(old, row), "cached lighting changed")
    return _check(dict(doc, files=merged), doc["prepared_sha256"], doc["record_sha256"])


_H = SimpleNamespace(alignment=F.alignment, analyse=F.H.analyse, detail=F.detail, T=L.T,
                     scene=scene, twin_rows=F.H.twin_rows)
alignment = bind(previous_runner.alignment, H=_H)
metrics = bind(previous_runner.metrics, H=_H, B=B, R=R)
_METRICS = SimpleNamespace(alignment=alignment, analyse=metrics, check_rows=F.H.check_rows)


def runner(record_sha, score_sha, score_file=None):
    """Bind the supplied final capture and score hashes without changing global state."""
    pins = old_pins(record_sha, score_sha)

    def previous(old):
        return archive(old, pins, score_file)

    scope = dict(R=R, archive=previous, select=select, PINS=pins, sources=sources)
    stage = bind(replay.stage, **scope)
    inspect = bind(replay.inspect, **scope)
    records = bind(replay.analyse, R=R, P=B, S=_METRICS, PRIOR=PRIOR, PINS=pins, sources=sources,
                   lines=lines, sentinel=sentinel)

    def with_inputs(*args):
        return dict(**records(*args), input_sha256=BASE["input"], plan_sha256=BASE["plan"])

    def validate(doc, earlier):
        return verify(doc, earlier, record_sha, score_sha)

    analyse = bind(previous_runner.analyse, B=B, H=_H, S=S, R=R, PRIOR=PRIOR,
                   _records=with_inputs, verify=validate)
    score = bind(replay.score, R=R, inspect=inspect, analyse=analyse)
    run = bind(replay.run, R=R, sources=sources, stage=stage, inspect=inspect, capture=capture, score=score)
    return SimpleNamespace(stage=stage, inspect=inspect, analyse=analyse, score=score, run=run,
                           verify=validate, archive=previous)


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    m = sub.add_parser("manifest", allow_abbrev=False)
    m.add_argument("out", type=Path)
    m.add_argument("methods", nargs="*", metavar="NAME=DIR")
    m.add_argument("--source", action="append", default=[], metavar="NAME=FILE")
    for cmd in ("run", "verify"):
        a = sub.add_parser(cmd, allow_abbrev=False)
        a.add_argument("archive", type=Path)
        a.add_argument("manifest", type=Path)
        a.add_argument("pin")
        a.add_argument("out", type=Path)
        a.add_argument("--old-record-sha", required=True)
        a.add_argument("--old-score-sha", required=True)
        a.add_argument("--old-score-file", type=Path)
    if argv[:1] == ["manifest"]:
        argv = [s[2:] if s.startswith("--") and "=" in s and not s.startswith("--source=") else s
                for s in argv]
    return p.parse_args(argv)


def main(argv):
    a = parse(argv)
    if a.cmd == "check":
        sources()
        scene()
        require(F.checked_manifest(F.METHODS, BASE["manifest"]) == fixed(), "manifest changed")
        print("OK", len(PRIOR), BASE["input"])
        return
    if a.cmd == "manifest":
        print(save_manifest(R.pairs(a.methods), a.out, dict(R.pairs(a.source))))
        return
    old, out = a.archive.resolve(), a.out.resolve()
    R.verify(a.manifest, a.pin)
    job = runner(a.old_record_sha, a.old_score_sha, a.old_score_file)
    if a.cmd == "run":
        print("score", job.run(old, a.manifest, a.pin, out))
    else:
        print("score", job.score(old, out, a.pin, True))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main(sys.argv[1:])
