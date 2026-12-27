"""Lantern27 için dondurma, hazırlama, yakalama, doğrulama ve RGB8 puanlama."""
from hashlib import sha256
from inspect import getsource
from pathlib import Path
import runpy
import sys
from types import FunctionType, SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
PINS = {
    "phaseveil.py": "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4",
    "phaseveilrun.py": "26c5c3d321596afa904aae136cd69aa58b781cdde49c5945aa44c262bf231e88",
    "phaseveilscore.py": "f22d2566185568c955fee3a0a063a4db499f96ce76aada1a1d76111a6b92a803",
    "replayblind26.py": "dcc51d95fb25f882517a640ac6a4d5670659bca60c25e61b2543b8611a571c97",
    "evidence/blind26_method.json": "b9baf236c1c36afa062e877d81bd48afe112b91d259bc05c5b4110319120cad4",
    "blind26.py": "defb575fb1e146f2d2115db4a187dbf1774c877cca5d2384fc67198e02140096",
    "evidence/lantern27_input.json": "071db0e8874ae64ba97d98783676c0b1f6be530647e6d79f646bc42989cd0aee",
}
FIXTURE = "fast217_fixture.inc"
PRIOR = "66e034e4d38843650568543452fb928b856029f9197b8f7b2783d0c3a30da05b"


def load(file):
    return SimpleNamespace(**runpy.run_path(str(D/file)))


def check_pins():
    for name, pin in PINS.items():
        if sha256((D/name).read_bytes()).hexdigest() != pin:
            raise ValueError("SHA-256 mismatch "+name)


check_pins()
R, S, T = map(load, ("phaseveilrun.py", "phaseveilscore.py", "replayblind26.py"))
require, NETS, read = R.require, R.NETS, R.read
R.verify(D/"lantern27.py", read(D/"evidence/lantern27_input.json")["sha256"]["generator"])
B = load("lantern27.py")
require((B.W, B.H, B.LENGTH, B.AGES, B.MARGIN) == (400, 224, 20, 6, 5), "fixture size")
QUIET = (B.LENGTH-1)*(B.H-2*B.MARGIN)*(B.W-B.MARGIN-330)*3
CONTROLS = {r["name"]: r for r in read(D/"evidence/blind26_method.json")}


def bind(fn, **changes):
    """Use a private scope without modifying any module."""
    f = FunctionType(fn.__code__, dict(fn.__globals__, **changes), fn.__name__, fn.__defaults__, fn.__closure__)
    f.__kwdefaults__ = fn.__kwdefaults__
    return f


def adapt(fn, old, new, **bindings):
    """Change exactly one dimension in the pinned source of an existing function."""
    src = getsource(fn)
    require(src.count(old) == 1, "template drift "+fn.__name__)
    scope = dict(fn.__globals__, **bindings)
    exec(compile(src.replace(old, new), "<lantern27 "+fn.__name__+">", "exec"), scope)
    return scope[fn.__name__]


def scene():
    check_pins()
    doc = read(B.RECORD)
    R.verify(D/"lantern27.py", doc["sha256"]["generator"])
    require(sha256(B.harness().encode()).hexdigest() == doc["sha256"]["host"], "host text")
    pins = doc["sha256"]
    require(doc["fixture"] == "lantern27" and doc["quiet_start"] == 330 and
            pins["fixture"] == sha256(B.fixture().encode()).hexdigest() and
            pins["fast"] == R.digest(B.FAST) and pins["blind26"] == PINS["blind26.py"] and
            pins["phaseveil"] == PINS["phaseveil.py"], "generated includes")
    require(doc["order"] == list(B.CASES) == list(doc["cases"]), "scene order")
    require(doc["size"] == [B.W, B.H] and doc["frames"] == B.LENGTH and
            doc["paired_ages"] == B.AGES and doc["margin"] == B.MARGIN, "scene geometry")
    n = sum(item["n"] for item in doc["cases"].values())
    require(doc["frames_per_method"] == len(B.CASES)*B.LENGTH*2 and doc["centers"] == n and
            doc["paired_observations"] == n*B.AGES and doc["bytes_per_method"] == n*36, "coverage")
    return doc


def archived():
    orchard, weight, _ = R.archived()
    require(orchard["generated"][FIXTURE] == PRIOR, "reference fixture")
    return orchard, weight, scene()


def sources():
    check_pins()
    extra = ("../../../tests/fast217.cpp", "lantern27.py", "test_lantern27.py", "lanternrun27.py", "test_lanternrun27.py")
    return {**R.sources(), **S.sources(), **PINS, **{k: R.digest(D/k) for k in extra}}


def names_only(names):
    names = R.names_only(names)
    require(all(k in CONTROLS for k in names[:-1]) and names[-1] not in CONTROLS, "one new method last")
    return names


def validate_methods(rows):
    names = names_only(row["name"] for row in rows)
    for name, row in zip(names[:-1], rows[:-1], strict=True):
        expect = CONTROLS[name]
        require(all(row[k] == expect[k] for k in ("source_sha256", "spv_sha256")), "control changed "+name)
    return rows


def manifest(paths, sources=None):
    return validate_methods(R.manifest(paths, sources))


save_manifest = bind(R.save_manifest, manifest=manifest)
checked_manifest = bind(R.checked_manifest, manifest=manifest)


def copy(source, target, pin):
    if target.name != FIXTURE:
        return R.copy(source, target, pin)
    require(pin == PRIOR, "fixture input")
    R.verify(source, pin)
    with target.open("x") as f:
        f.write(B.fixture())
    R.verify(target, read(B.RECORD)["sha256"]["fixture"])


_runtime = dict(archived=archived, sources=sources, staged=B.staged, checked_manifest=checked_manifest)
prepare = adapt(R.prepare, "ACHECK 6 paired", f"ACHECK {len(B.CASES)} paired", P=B, copy=copy, **_runtime)
inspect = bind(R.inspect, **_runtime)
_check_log = adapt(R.validate_log, "frames 6 scenes", f"frames {len(B.CASES)} scenes", P=B)


def validate_log(log, device, names, scene):
    require(tuple(scene["order"]) == B.CASES and scene["frames_per_method"] == len(B.CASES)*40, "scene order")
    _check_log(log, device, names, scene)
    for row in log.splitlines():
        if row.startswith("AROW "):
            require(float(row.split()[18]) == QUIET, "quiet band")


files = bind(R.files, P=B, validate_log=validate_log)
capture = bind(R.capture, inspect=inspect, files=files)
verify_capture = bind(R.verify_capture, inspect=inspect, files=files)
geometry = adapt(S.geometry, "t.max() <= 6", "t.max() <= P.LENGTH-P.AGES", P=B)
check_rows = adapt(S.check_rows, "quiet_n = 11*", "quiet_n = (P.LENGTH-1)*", P=B)
alignment = bind(S.alignment, P=B)
analyse = bind(S.analyse, geometry=geometry, _pool=bind(S._pool, P=B))
_runner = SimpleNamespace(NETS=NETS, verify_capture=verify_capture, names_only=names_only,
                          validate_log=validate_log, read=read)
_collect = bind(S.collect, P=B, R=_runner, sources=sources, analyse=analyse,
                alignment=alignment, check_rows=check_rows)


TWINS = {"lighting": tuple(("flare/"+event, "shadow/"+event) for event in B.EVENTS)}


def detail(case, pixels, rec, spec):
    """Break out same-start dark and line edges using the frozen physical selectors."""
    result = {}
    for axis in ("x", "y"):
        groups = result[axis] = {}
        for label, edges in B.detail_pairs(case, axis).items():
            pin = spec["cases"][case]["detail"][axis][label]
            require(len(edges) == pin["n"] and S.digest(edges) == pin["sha256"], "physical pair SHA")
            if label == "all":
                require(len(edges) == rec["edges"][axis]["pairs"], "all pairs")
                continue
            i, j = edges.T
            stats = {}
            for method, pair in pixels.items():
                f = S.edge_values(pair, i, j)
                if method == "V3":
                    unchanged = ~f["new"]
                stats[method] = dict(**{k: v.sum(1).tolist() for k, v in f.items()},
                                     added=(f["new"] & unchanged).sum(1).tolist())
            groups[label] = dict(pairs=len(i), stats=stats)
    return result


def twin_rows(blocks, names, spec):
    """Only lighting differs. A different frame rate has a different cohort."""
    rows = []
    for left, right in TWINS["lighting"]:
        a, b = spec["cases"][left], spec["cases"][right]
        require(all(a[k] == b[k] for k in ("n", "address_sha256", "masks_sha256", "layers_sha256",
                                            "groups", "starts")), "lighting pairing")
        require(all(a["frames_sha256"][k] != b["frames_sha256"][k] for k in ("event", "control")),
                "missing light difference")
        scores = {}
        for name, x, y in zip(names, blocks[left], blocks[right], strict=True):
            require(x.shape[2] == a["n"], "twin shape")
            scores[name] = T.effect(x, y)
        rows.append(dict(left=left, right=right, n=a["n"], scores=scores))
    return {"lighting": rows}


def verify(doc, prepared_pin, record_pin):
    spec = scene()
    require(doc["prepared_sha256"] == prepared_pin and doc["record_sha256"] == record_pin and
            doc["sources"] == sources() and doc["strength"] == 3., "score provenance")
    rows = validate_methods(doc["methods"])
    names = [m["name"] for m in rows]
    require(doc["names"] == names and doc["frames"] == len(NETS)*len(names)*spec["frames_per_method"],
            "methods or frame count")
    require(tuple(doc["records"]) == tuple(net+"/"+case for net in NETS for case in B.CASES) and
            tuple(doc["twins"]) == tuple(doc["files"]) == NETS, "record order")
    for net in NETS:
        for case in B.CASES:
            rec = doc["records"][net+"/"+case]
            require(rec["sha"] == doc["files"][net]["cases"][case] and tuple(rec["sha"]) == tuple(names) and
                    rec["n"] == spec["cases"][case]["n"] and rec["patches"] > 0, "block identity")
            for axis, parts in spec["cases"][case]["detail"].items():
                for label in ("line", "dark"):
                    group = rec["detail"][axis][label]
                    require(group["pairs"] == parts[label]["n"] and list(group["stats"]) == names,
                            "detail groups")
            for name in names:
                require(rec["means"][name] == S.means(rec["scores"][name]["all"], rec["n"]), "means")
                for k in ("step", "colour"):
                    small = rec["small_steps"][name][k+"_any"]
                    big = rec["jumps"][name]["scene"][k]["new"]
                    require(len(small) == len(big) == 5 and all(0 <= y <= x <= rec["n"]
                            for x, y in zip(small, big)), "step counts")
        require(tuple(doc["twins"][net]) == tuple(TWINS), "twin set")
        for row, (left, right) in zip(doc["twins"][net]["lighting"], TWINS["lighting"], strict=True):
            require((row["left"], row["right"], row["n"]) == (left, right, spec["cases"][left]["n"])
                    and list(row["scores"]) == names, "lighting identity")
            for scores in row["scores"].values():
                require(set(scores) == {"event", "bare", "residual"}, "twin fields")
                for key, z in scores.items():
                    limit = 510 if key == "residual" else 255
                    require(0 <= z["peak"] <= limit and 0 <= z["opponent_peak"] <= 2*limit and
                            len(z["mae_units"]) == len(z["changed"]) == len(z["squared"]) == 6 and
                            len(z["moving"]) == 5, "twin ranges")
    return True


def collect(directory, prepared_pin, record_pin):
    path = Path(directory).resolve()
    spec = scene()
    doc = _collect(path, prepared_pin, record_pin)
    names = doc["names"]
    doc["twins"] = {}
    for net in NETS:
        blocks = dict(B.blocks(path/(net+".bin"), names))
        for case, block in blocks.items():
            rec = doc["records"][net+"/"+case]
            pixels = dict(zip(names, block, strict=True))
            require(rec["sha"] == {k: S.digest(v) for k, v in pixels.items()}, "raw block changed")
            rec["detail"] = detail(case, pixels, rec, spec)
            rec["small_steps"] = T.small_steps(pixels, rec["jumps"])
        doc["twins"][net] = twin_rows(blocks, names, spec)
    require(verify_capture(path, prepared_pin) == record_pin, "capture changed")
    verify(doc, prepared_pin, record_pin)
    return doc


def main():
    if sys.argv[1:2] == ["score"]:
        # Keep Phaseveil's exclusive output and exact score replay protocol.
        args = sys.argv
        try:
            sys.argv = [args[0]+" score", *args[2:]]
            bind(S.main, collect=collect)()
        finally:
            sys.argv = args
    else:
        bind(R.main, save_manifest=save_manifest, prepare=prepare, inspect=inspect,
             capture=capture, verify_capture=verify_capture)()


if __name__ == "__main__":
    main()
