"""Harbor28. Freeze one candidate before generating any fixture arrays."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import harbor28 as B
import lanternrun27 as L

D, R, S, bind, require = B.D, L.R, L.S, L.bind, L.require
NETS = R.NETS
PLAN = D/"evidence/harbor28_plan.json"
CONTROL = ("V3", "aspen", "plum", "variance", "bridge", "witness", "echo", "filament", "rivet", "tenon")
PINS = {
    "evidence/lantern27_method.json": "a72a039c8d9bfa41018f2b9588936cb57d04a7c8d9f3b73beb096f6a90cd1f38",
    "evidence/fener27b_score.json": "246b744302d278da191d0839bd6221823572265f2f1c05de021a43c3cbc3b0e7",
    "evidence/fener27b_record.json": "ead43a01ba7778504490c70ca16b44b69a885affd119a13b0b41ed6565647c21",
    "evidence/rivet27stats.json": "655ddd65b95e5f91919fcc639c426e9e649eaf23b3f8fe65370271db17d3f9a3",
    "lantern27.py": "05a548c0d3ad52fec610c0d4bc0c7eac2b50642f7cda8bb9d41286494ba181c1",
    "lanternrun27.py": "6dfbf6874d7379194d574a611ceca75868b2f697ba4fb6f4cc18695b5e0fb90e",
    "../denge/reversal.inc": "f4cbce69460e1d682732d204c0d34e2d492ed46b5d343f388945ecb807d2dc7c",
    "../isik/after.cpp": "6f49dd501494b56ead2fe0d7bacbbe7b0990333a9e887dd9f7ed8c35cfc1ccf1",
}
QUIET = (B.LENGTH-1)*(B.H-2*B.MARGIN)*(B.W-B.MARGIN-330)*3
TWINS = {"lighting": tuple(("beam/"+k, "shade/"+k) for k in B.EVENTS)}


def fixed():
    for key, pin in PINS.items():
        R.verify(D/key, pin)
    base = R.read(D/"evidence/lantern27_method.json")
    score = R.read(D/"evidence/fener27b_score.json")
    record = R.read(D/"evidence/fener27b_record.json")
    stats = R.read(D/"evidence/rivet27stats.json")["capture"]["generated"]
    require(score["record_sha256"] == PINS["evidence/fener27b_record.json"] and
            score["methods"][:8] == base and score["files"] == record["files"], "previous controls")
    extra = [m for m in record["methods"] if m["name"] in CONTROL[8:]]
    require(extra == [m for m in score["methods"] if m["name"] in CONTROL[8:]], "added controls")
    for row in extra:
        for key, pin in {"v.comp": row["source_sha256"], **row["spv_sha256"]}.items():
            require(stats[row["name"]+"/"+key] == pin, "old source or SPV")
    rows = base+extra
    require(tuple(row["name"] for row in rows) == CONTROL, "control names")
    return rows


def plan():
    """Static recipe only. No coordinates, masks, frames, shader execution or model outputs."""
    files = ("harbor28.py", "harbor28run.py", "test_harbor28.py")
    pins = {**L.sources(), **PINS, **{k: R.digest(D/k) for k in files}}
    return dict(fixture="harbor28", size=[B.W, B.H], frames=B.LENGTH, ages=B.AGES, fps=[24, 48],
                cases=list(B.CASES), camera=list(B.CAM), strength=3., margin=B.MARGIN, quiet=QUIET,
                controls=fixed(), append=1, sources=pins,
                host=sha256(B.harness().encode()).hexdigest(), cpu=sha256(B.harness(cpu=True).encode()).hexdigest(),
                fixture_include=sha256(B.fixture().encode()).hexdigest())


def sources():
    expected = plan()
    require(R.read(PLAN) == expected, "recipe changed")
    return {**expected["sources"], str(PLAN.relative_to(D)): R.digest(PLAN)}


def names_only(names):
    names = R.names_only(names)
    require(names[:-1] == CONTROL and len(names) == 11, "ten controls, one candidate last")
    return names


def validate_methods(rows):
    names_only(m["name"] for m in rows)
    require(rows[:-1] == fixed(), "control identities or order")
    return rows


def manifest(paths, sources=None):
    """Explicit eleven rows for replaying an existing manifest."""
    return validate_methods(R.manifest(paths, sources))


def save_manifest(paths, target, overrides=None):
    sources()
    paths = list(paths)
    require(len(paths) == 1 and set(overrides or {}) <= {paths[0][0]}, "one new method required")
    old = fixed()
    src = {m["name"]: m["source"] for m in old}
    rows = manifest([(m["name"], m["directory"]) for m in old]+paths, {**src, **(overrides or {})})
    return R.write(target, rows)


checked_manifest = bind(R.checked_manifest, manifest=manifest)
geometry = L.adapt(S.geometry, "t.max() <= 6", "t.max() <= P.LENGTH-P.AGES", P=B)
check_rows = L.adapt(S.check_rows, "quiet_n = 11*", "quiet_n = (P.LENGTH-1)*", P=B)
_align = bind(S.alignment, P=B)
analyse = bind(S.analyse, geometry=geometry, _pool=bind(S._pool, P=B))
detail = bind(L.detail, B=B)
twin_rows = bind(L.twin_rows, TWINS=TWINS)
_check_log = L.adapt(R.validate_log, "frames 6 scenes", "frames 4 scenes", P=B)


def alignment(case, entry):
    xyz, masks = _align(case, entry)
    x, _, t = xyz.T
    sx = np.stack([B.screen_x(B.parts(case)[1], x, i) for i in range(B.LENGTH)])
    screen = sx[t+np.arange(B.AGES)[:, None], np.arange(len(t))]
    require(S.digest(screen.astype("<i4")) == entry["tracked_screen_x_sha256"] and
            screen.min() >= B.MARGIN and screen.max() < B.W-B.MARGIN, "tracked screen coordinates")
    return xyz, masks


def validate_log(log, device, names, scene):
    require(tuple(scene["order"]) == B.CASES and scene["frames_per_method"] == 224, "scene order")
    _check_log(log, device, names, scene)
    for row in log.splitlines():
        if row.startswith("AROW "):
            require(float(row.split()[18]) == QUIET, "quiet band")


def check_input(spec, manifest_pin):
    recipe = plan()
    require(spec["fixture"] == recipe["fixture"] and spec["size"] == recipe["size"] and
            spec["frames"] == B.LENGTH and spec["paired_ages"] == B.AGES and spec["margin"] == B.MARGIN and
            spec["address"] == "world" and spec["fps"] == recipe["fps"] and spec["quiet_start"] == 330,
            "fixture dimensions")
    require(spec["order"] == recipe["cases"] == list(spec["cases"]), "fixture layout")
    require(spec["manifest_sha256"] == manifest_pin and spec["plan_sha256"] == R.digest(PLAN), "input binding")
    hashes = spec["sha256"]
    require(hashes["host"] == recipe["host"] and hashes["cpu"] == recipe["cpu"] and
            hashes["fixture"] == recipe["fixture_include"] and hashes["generator"] == R.digest(D/"harbor28.py")
            and hashes["scene"] == sha256(B.SCENE.encode()).hexdigest() and hashes["fast"] == B.L.FAST_PIN and
            hashes["phaseveil"] == L.PINS["phaseveil.py"] and hashes["blind26"] == L.PINS["blind26.py"] and
            hashes["reversal"] == PINS["../denge/reversal.inc"], "fixture SHA")
    n = sum(row["n"] for row in spec["cases"].values())
    require(spec["frames_per_method"] == 224 and n == spec["centers"] and spec["bytes_per_method"] == n*36
            and spec["paired_observations"] == n*B.AGES, "input coverage")
    return spec


def _runtime(directory, spec):
    """Keep the original runner and score modules unchanged. Pin the new input in prepared.json."""
    tmp = Path(directory).resolve()
    path = tmp/"input.json"
    P = SimpleNamespace(**{**vars(B), "RECORD": path})

    def archived():
        orchard, weight, _ = R.archived()
        require(orchard["generated"][L.FIXTURE] == L.PRIOR, "fixture source")
        return orchard, weight, spec

    def copy(src, dest, pin):
        if dest.name != L.FIXTURE:
            return R.copy(src, dest, pin)
        R.verify(src, L.PRIOR)
        require(pin == L.PRIOR, "fixture reference")
        with dest.open("x") as f:
            f.write(B.fixture())
        R.verify(dest, spec["sha256"]["fixture"])

    def staged(root, rows, orchard, scene, pin):
        require(root.resolve() == tmp and scene == check_input(spec, pin), "input location")
        generated = B.staged(root, rows, orchard, scene, pin)
        require(R.read(path) == scene, "modified input")
        return {**generated, "input.json": R.digest(path)}

    def initial(root, rows, orchard, scene, pin):
        R.write(path, scene)
        return staged(root, rows, orchard, scene, pin)

    scope = dict(archived=archived, sources=sources, checked_manifest=checked_manifest)
    build = L.adapt(R.prepare, "ACHECK 6 paired", "ACHECK 4 paired", P=P, copy=copy, staged=initial, **scope)
    inspect = bind(R.inspect, staged=staged, **scope)
    files = bind(R.files, P=P, validate_log=validate_log)
    capture = bind(R.capture, inspect=inspect, files=files)
    verify_capture = bind(R.verify_capture, inspect=inspect, files=files)
    runner = SimpleNamespace(NETS=NETS, verify_capture=verify_capture, names_only=names_only,
                             validate_log=validate_log, read=R.read)
    collect = bind(S.collect, P=P, R=runner, sources=sources, analyse=analyse,
                   alignment=alignment, check_rows=check_rows)
    return SimpleNamespace(build=build, inspect=inspect, capture=capture, verify_capture=verify_capture,
                           files=files, collect=collect)


def ready(directory, prepared_pin):
    directory = Path(directory).resolve()
    R.verify(directory/"prepared.json", prepared_pin)
    config = R.read(directory/"prepared.json")
    R.verify(directory/"input.json", config["generated"]["input.json"])
    spec = check_input(R.read(directory/"input.json"), config["manifest_sha256"])
    return _runtime(directory, spec), spec


def prepare(old, method, pin, directory):
    """First command that may open the input scene. The caller must have frozen the method list."""
    before = sources()
    rows = checked_manifest(method, pin)
    folder = Path(directory).resolve()
    require(not folder.exists() and not folder.is_relative_to(R.ROOT) and
            not folder.is_relative_to(Path(old).resolve()) and
            all(not folder.is_relative_to(Path(r["directory"])) for r in rows), "new scratch only")
    spec = B.check()
    spec.update(manifest_sha256=pin, plan_sha256=R.digest(PLAN))
    check_input(spec, pin)
    require(before == sources() and rows == checked_manifest(method, pin), "input changed during fixture check")
    return _runtime(folder, spec).build(old, method, pin, folder)


def inspect(directory, prepared_pin):
    return ready(directory, prepared_pin)[0].inspect(directory, prepared_pin)


def capture(directory, prepared_pin):
    return ready(directory, prepared_pin)[0].capture(directory, prepared_pin)


def verify_capture(directory, prepared_pin):
    return ready(directory, prepared_pin)[0].verify_capture(directory, prepared_pin)


def verify(doc, spec, prepared_pin, record_pin, input_pin):
    check_input(spec, doc["manifest_sha256"])
    require(doc["input_sha256"] == input_pin and doc["plan_sha256"] == R.digest(PLAN), "input provenance")
    check = bind(L.verify, scene=lambda: spec, sources=sources, validate_methods=validate_methods,
                 NETS=NETS, TWINS=TWINS, B=B)
    require(check(doc, prepared_pin, record_pin), "score checks")
    names = doc["names"]
    for tag, rec in doc["records"].items():
        for key in ("sha", "scores", "means", "peaks", "regressions", "host_rows", "jumps", "small_steps"):
            require(list(rec[key]) == names, "method order "+tag+"/"+key)
        require(list(rec["contrasts"]) == [a+"/"+b for j, b in enumerate(names) for a in names[:j]],
                "pair order")
        require(all(row["AROW"][14] == QUIET for row in rec["host_rows"].values()), "quiet samples")
    return True


def collect(directory, prepared_pin, record_pin):
    tmp = Path(directory).resolve()
    runtime, spec = ready(tmp, prepared_pin)
    doc = runtime.collect(tmp, prepared_pin, record_pin)
    names = doc["names"]
    doc.update(twins={}, input_sha256=R.digest(tmp/"input.json"), plan_sha256=R.digest(PLAN))
    for net in NETS:
        blocks = dict(B.blocks(tmp/(net+".bin"), names))
        for case, block in blocks.items():
            rec = doc["records"][net+"/"+case]
            pixels = dict(zip(names, block, strict=True))
            require(rec["sha"] == {k: S.digest(v) for k, v in pixels.items()}, "changed raw block")
            rec["detail"] = detail(case, pixels, rec, spec)
            rec["small_steps"] = L.T.small_steps(pixels, rec["jumps"])
        doc["twins"][net] = twin_rows(blocks, names, spec)
    require(verify_capture(tmp, prepared_pin) == record_pin, "changed capture")
    verify(doc, spec, prepared_pin, record_pin, R.digest(tmp/"input.json"))
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    manifest_parser = sub.add_parser("manifest")
    manifest_parser.add_argument("out", type=Path)
    manifest_parser.add_argument("method", metavar="NAME=DIR")
    manifest_parser.add_argument("--source", metavar="NAME=FILE")
    build = sub.add_parser("prepare")
    build.add_argument("orchard", type=Path)
    build.add_argument("manifest", type=Path)
    build.add_argument("pin")
    build.add_argument("out", type=Path)
    for cmd in ("inspect", "run", "verify", "score"):
        p = sub.add_parser(cmd)
        p.add_argument("directory", type=Path)
        p.add_argument("prepared_pin")
        if cmd == "score":
            p.add_argument("record_pin")
            dest = p.add_mutually_exclusive_group(required=True)
            dest.add_argument("--out", type=Path)
            dest.add_argument("--verify", type=Path)
    a = parser.parse_args()
    if a.cmd == "plan":
        sources()
        print(R.digest(PLAN))
    elif a.cmd == "manifest":
        print(save_manifest(R.pairs([a.method]), a.out, dict(R.pairs([a.source] if a.source else []))))
    elif a.cmd == "prepare":
        print(prepare(a.orchard, a.manifest, a.pin, a.out))
    elif a.cmd == "inspect":
        print(inspect(a.directory, a.prepared_pin)["checks"])
    elif a.cmd == "run":
        print(capture(a.directory, a.prepared_pin))
    elif a.cmd == "verify":
        print(verify_capture(a.directory, a.prepared_pin))
    else:
        doc = collect(a.directory, a.prepared_pin, a.record_pin)
        data = (json.dumps(doc, allow_nan=False, separators=(",", ":"))+"\n").encode()
        if a.out:
            with a.out.open("xb") as f:
                f.write(data)
        else:
            require(a.verify.read_bytes() == data, "score replay mismatch")
        print(len(doc["records"]), doc["frames"], sha256(data).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()
