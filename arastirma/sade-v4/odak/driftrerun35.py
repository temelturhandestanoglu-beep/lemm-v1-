"""Drift development replay. V3 and three additions run, eleven pinned controls are reused."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import driftfix34 as fix
import rerun26 as replay
import rerunlantern27 as prior

first = fix.r
D, bind, require, S = first.D, first.bind, first.require, first.S
PRIOR = (*first.CONTROL, "pinion")
EXTRA = 3
PINS = dict(plan="0980e594e686a45ba2a4877c7ed6332a32e04a2fa7c17f2a690ce60b490a4c2b",
            manifest="5755e33455e24ea8bc6ccdee3a8ae5e780d5d44320cf31890e7cfb7b2393afad",
            input="73ea0359b569833662d79199f6fc35d240cc8974b884e848feed0c55ec4411d8",
            prepared="d48f4b10e01bfcfb7228afd62bad804b15d5c2a06782a0add585c8c6f0f02104",
            record="79f06d58f5b7bc632d0060e5b992ada38a3f2b1fa667b2a61de7db43d87bd523",
            score="757998ec3294090cc71d3b250991e7b44ecde266d117d8a5f7453d594fd85cc9",
            review="c23c4a8510b2f427bb09044513d05cbe22d822ae589d232065346178f340d45e")
CODE = {"driftfix34.py": "e33d6f28d90e6695da3a9dd7cf6d98a2972248e35820d47a42dd2536b4ca67cc",
        "test_driftfix34.py": "13c878bdeaf4995e7d5efc8477c177f3c31ca346a6836f062fc827717b2bbc96"}
PATH = {k: D/"evidence"/("drift31_"+("methods" if k == "manifest" else k)+".json")
        for k in PINS if k != "plan"}
B = SimpleNamespace(**{**vars(first.B), "RECORD": PATH["input"]})


def sources():
    for k, pin in CODE.items():
        R.verify(D/k, pin)
    for k, path in PATH.items():
        R.verify(path, PINS[k])
    fix.check()
    require(first.PLAN == B.PLAN == fix.collect.__globals__["PLAN"] and
            first.PLAN_PIN == PINS["plan"], "Drift plan binding")
    original = first.sources()
    require(original == R.read(PATH["prepared"])["sources"], "original sources")
    return {**original, **CODE, **{str(p.relative_to(D)): PINS[k] for k, p in PATH.items()},
            **{k: R.digest(D/k) for k in ("driftrerun35.py", "test_driftrerun35.py")}}


def fixed():
    R.verify(PATH["manifest"], PINS["manifest"])
    rows = R.read(PATH["manifest"])
    require(tuple(row["name"] for row in rows) == PRIOR, "Drift control order")
    return rows


def scene():
    R.verify(B.RECORD, PINS["input"])
    return first.check_input(R.read(B.RECORD), PINS["manifest"])


def check_previous(previous):
    """No trace access here. Check the corrected collector's published score and its exact sources."""
    sources()
    raw = (json.dumps(previous, allow_nan=False, separators=(",", ":"))+"\n").encode()
    require(sha256(raw).hexdigest() == PINS["score"], "published Drift score")
    spec = scene()
    ref = R.read(PATH["prepared"])
    record = R.read(PATH["record"])
    review = R.read(PATH["review"])
    pins = {"methods" if k == "manifest" else k: v for k, v in PINS.items() if k not in ("review", "plan")}
    require(review["sha256"] == pins and review["candidate"] == "pinion" and review["reference"] == "V3"
            and review["traces_verified"] and review["frames"] == previous["frames"], "Drift review")
    require(previous["methods"] == fixed() == ref["methods"] and ref["host"] == previous["host"]
            and previous["manifest_sha256"] == ref["manifest_sha256"] == PINS["manifest"]
            and ref["generated"]["input.json"] == PINS["input"]
            and record == dict(**ref, prepared_sha256=PINS["prepared"], files=previous["files"]),
            "first capture identity")
    require(first.verify(previous, spec, PINS["prepared"], PINS["record"], PINS["input"]), "original checks")


def archive(old):
    old = Path(old)
    for k in ("manifest", "input", "prepared", "record"):
        R.verify(old/(k+".json"), PINS[k])
    R.verify(old.parent/"score.json", PINS["score"])
    previous = R.read(PATH["score"])
    check_previous(previous)
    require(first.verify_capture(old, PINS["prepared"]) == PINS["record"], "old raw capture")
    return previous


def archived():
    orchard, weight, _ = first.R.archived()
    require(orchard["generated"][first.L.FIXTURE] == first.L.PRIOR, "Orchard fixture identity")
    return orchard, weight, scene()


def staged(tmp, rows, orchard, spec, pin):
    R.verify(tmp/"input.json", PINS["input"])
    require(R.read(tmp/"input.json") == spec, "input changed")
    return {**B.staged(tmp, rows, orchard, spec, pin), "input.json": PINS["input"]}


def live_only(names):
    names = tuple(names)
    require(len(names) == EXTRA+1 and names[0] == "V3" and not set(names[1:]).intersection(PRIOR),
            "V3 and three live methods")
    R.names_only((*PRIOR, *names[1:]))
    return names


validate_log = bind(first.validate_log, names_only=live_only)
files = bind(first.R.files, P=B, validate_log=validate_log)
R = SimpleNamespace(**{**vars(first.R), "archived": archived, "files": files, "staged": staged,
                       "INCLUDES": (*first.R.INCLUDES, "input.json")})


def select(rows):
    require(len(rows) == len(PRIOR)+EXTRA and rows[:len(PRIOR)] == fixed(), "frozen prefix or count")
    active = [rows[0], *rows[len(PRIOR):]]
    live_only(row["name"] for row in active)
    for row in active[1:]:
        require(set(row["spv_sha256"]) == set(R.PAIR) and all(re.fullmatch("[a-f0-9]{64}", v)
                for v in (row["source_sha256"], *row["spv_sha256"].values())), "method hashes")
    return active


def save_manifest(paths, target, overrides=None):
    sources()
    paths = list(paths)
    live_only(["V3", *(name for name, _ in paths)])
    return bind(replay.save_manifest, fixed=fixed, R=R)(paths, target, overrides)


lines = bind(replay.lines, P=B)
sentinel = bind(replay.sentinel, P=B, PRIOR=PRIOR, lines=lines)
capture = bind(replay.capture, R=R, sentinel=sentinel)
_setup = dict(R=R, archive=archive, select=select, PINS=PINS, sources=sources)
stage = bind(replay.stage, **_setup)
inspect = bind(replay.inspect, **_setup)


def checked_rows(rows):
    select(rows)
    return rows


def verify(doc, previous):
    check_previous(previous)
    spec = scene()
    names, live = doc["names"], doc["live"]
    require(doc["purpose"] == "development" and doc["previous"] == PINS
            and doc["input_sha256"] == PINS["input"] and doc["plan_sha256"] == PINS["plan"]
            and doc["manifest_sha256"] == first.json_pin(doc["methods"]), "development identity")
    require(live == [r["name"] for r in select(doc["methods"])] and names == [*PRIOR, *live[1:]]
            and doc["cached"] == list(PRIOR[1:]), "merged method order")
    require(doc["host"] == previous["host"] and doc["cached_files"] == previous["files"]
            and tuple(doc["files"]) == R.NETS, "capture identity")
    frames = len(R.NETS)*spec["frames_per_method"]
    require(doc["frames"] == frames*len(live) == 2304 and
            doc["combined_frames"] == frames*len(names) == 8640, "live or combined frames")
    merged = {}
    for net in R.NETS:
        fresh = doc["files"][net]["cases"]
        require(tuple(fresh) == B.CASES, "fresh case order")
        cases = {}
        for case in B.CASES:
            tag = net+"/"+case
            old, rec = previous["records"][tag], doc["records"][tag]
            require(replay.unchanged(old, rec), "cached result changed "+tag)
            require(list(fresh[case]) == live and fresh[case]["V3"] == old["sha"]["V3"], "V3 SHA "+tag)
            cases[case] = {**old["sha"], **fresh[case]}
            for axis in ("x", "y"):
                for label in ("line", "dark"):
                    for stats in rec["detail"][axis][label]["stats"].values():
                        require(all(len(v) == B.AGES for v in stats.values()), "detail age count")
        merged[net] = dict(cases=cases)
        earlier = first.paired_rows(previous["twins"][net])
        current = first.paired_rows(doc["twins"][net])
        for (old, pair), (row, _) in zip(earlier, current, strict=True):
            require((row["left"], row["right"]) == pair, "guide direction")
            # New methods can raise a bare-control warning. Preserve every old flag and report new ones.
            prefix = [k for k in row["unmatched_bare"] if k in PRIOR]
            require(replay.unchanged(old, dict(row, unmatched_bare=prefix)), "cached guide twin changed")
            first.verify_phases(row, names, spec["cases"][row["left"]])

    # Keep both identities. The original scene is tied to the OLD method list.
    # The merged schema counts each method once, including the live V3 only once.
    def original_input(data, manifest_pin):
        require(manifest_pin == doc["manifest_sha256"] and data == spec, "method or input")
        return first.check_input(data, PINS["manifest"])

    check = bind(first._base_verify, check_input=original_input, sources=sources, validate_methods=checked_rows)
    view = dict(doc, files=merged, frames=doc["combined_frames"])
    return check(view, spec, doc["prepared_sha256"], doc["record_sha256"], PINS["input"])


_H = SimpleNamespace(alignment=first.alignment, analyse=first.analyse, detail=first.detail,
                     T=first.L.T, scene=scene, twin_rows=first.twin_rows)
alignment = bind(prior.alignment, H=_H)
metrics = bind(prior.metrics, H=_H, B=B, R=R)
_metrics = SimpleNamespace(alignment=alignment, analyse=metrics, check_rows=first.check_rows)
_records = bind(replay.analyse, R=R, P=B, S=_metrics, PRIOR=PRIOR, PINS=PINS, sources=sources,
                lines=lines, sentinel=sentinel)


def with_inputs(*args):
    data = _records(*args)
    return dict(**data, input_sha256=PINS["input"], plan_sha256=R.digest(B.PLAN),
                combined_frames=len(data["names"])*len(R.NETS)*scene()["frames_per_method"])


analyse = bind(prior.analyse, B=B, H=_H, S=S, R=R, PRIOR=PRIOR, _records=with_inputs, verify=verify)
score = bind(replay.score, R=R, inspect=inspect, analyse=analyse)
run = bind(replay.run, R=R, sources=sources, stage=stage, inspect=inspect, capture=capture, score=score)


def main(argv):
    if argv == ["check"]:
        check_previous(R.read(PATH["score"]))
        print("OK", len(PRIOR), PINS["input"], PINS["score"])
        return
    args = prior.parse(argv)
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
