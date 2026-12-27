"""Blind Phaseveil capture. Freeze an explicit list, prepare the host, then run separately."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
from types import SimpleNamespace

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
CORE = ROOT/"third_party/mochizuki/windows/src/core"
V3 = ROOT/"third_party/mochizuki/windows/shaders/renodx-fast/il.comp"
P = SimpleNamespace(**runpy.run_path(str(D/"phaseveil.py")))
CONTROLS = ("V3", "aspen", "plum", "variance")
PAIR = ("renodx_il_sade.spv", "renodx_il_sade_ga.spv")
NETS = ("base", "alt")
INCLUDES = ("fast217_fixture.inc", "lab.inc", "reversal.inc", "stage.inc")
PINS = {
    "evidence/surface_orchard.json": "3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c",
    "evidence/weightstats.json": "975764538f3e89bee04993193f229eef961f69bdfc94749f42fc38efadf533f2",
    "evidence/phaseveil_scene.json": "a0a2e19d909a5994bb2caddcb501b1c1b30bc7dd622064c4031f9fd76d5e447d",
    "../v3.sha256": "216a48bdbcad78f89dcad4da1b2d7032efd2e791b229acbf45a3e1e48f3e4036",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path, expected):
    require(digest(path) == expected, f"SHA-256 mismatch for {path}")


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, doc):
    path = Path(path).resolve()
    require(not path.is_relative_to(ROOT), "output must be outside checkout")
    with path.open("x") as f:
        json.dump(doc, f, indent=2, allow_nan=False)
        f.write("\n")
    return digest(path)


def archived():
    for name, h in PINS.items():
        verify(D/name, h)
    orchard, weight = [read(D/"evidence"/(k+".json"))["capture"] for k in ("surface_orchard", "weightstats")]
    for group in (orchard, weight):
        for name, h in group["sources"].items():
            if name == "capture":
                data = (D/"orchardsurface.py").read_bytes().split(b"\n# END_CAPTURE\n")[0]
                require(sha256(data).hexdigest() == h, "Orchard capture source")
            else:
                verify(D/name, h)
    for line in (D/"../v3.sha256").read_text().splitlines():
        h, name = line.split(maxsplit=1)
        verify(ROOT/name, h)
    require(orchard["binaries"] == read(D/"evidence/freshgate.json")["binaries"], "V3 binaries")
    require(orchard["device"] == weight["device"], "different archived devices")
    scene = read(P.RECORD)
    verify(D/"phaseveil.py", scene["sha256"]["generator"])
    require(sha256(P.harness().encode()).hexdigest() == scene["sha256"]["host"], "host text")
    return orchard, weight, scene


def check_orchard(old, capture):
    require(read(old/"record.json") == capture, "Orchard record")
    files = {str(p.relative_to(old)): digest(p) for p in old.rglob("*")
             if p.is_file() and p.suffix in (".comp", ".spv", ".cpp", ".inc")}
    require(files == capture["generated"], "Orchard input tree")
    for net in NETS:
        verify(old/(net+".bin"), capture["files"][net]["trace"])
        verify(old/(net+".txt"), capture["files"][net]["log"])


def names_only(names):
    names = tuple(names)
    require(names[:4] == CONTROLS, f"expected prefix {CONTROLS}")
    require(len(names) == len(set(names)), "duplicate method")
    for name in names:
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name) and not name.endswith("_clean"),
                f"unsafe or ambiguous method label {name}")
    return names


def method(name, directory, source, binaries):
    folder = Path(directory).resolve(strict=True)
    src = Path(source).resolve(strict=True)
    local = {p.name: digest(p) for p in folder.glob("*.spv")}
    require(set(PAIR) <= set(local) <= set(binaries), f"{name}: missing pair or unexpected SPV")
    if name in CONTROLS:
        require(set(local) == set(binaries), f"{name}: expected the full V3 support set")
    for k, v in local.items():
        if k not in PAIR or name == "V3":
            require(v == binaries[k], f"{name}: changed SPV {k}")
    return dict(name=name, directory=str(folder), source=str(src), source_sha256=digest(src),
                spv_sha256={k: local[k] for k in PAIR})


def manifest(paths, sources=None):
    """Ordered (name, directory) pairs. Nonstandard source paths may be given by name."""
    orchard, weight, _ = archived()
    paths = list(paths)
    names = names_only(k for k, _ in paths)
    sources = sources or {}
    require(set(sources) <= set(names), "unknown source override")
    rows = []
    for name, path in paths:
        src = sources.get(name, V3 if name == "V3" else Path(path)/"v.comp")
        row = method(name, path, src, orchard["binaries"])
        if name == "V3":
            require(row["source_sha256"] == digest(V3), "V3 source")
        elif name in CONTROLS:
            for archive in (orchard, weight):
                if name+"/v.comp" in archive["generated"]:
                    for key, h in {"v.comp": row["source_sha256"], **row["spv_sha256"]}.items():
                        require(h == archive["generated"][name+"/"+key], f"{name}: archived {key}")
        rows.append(row)
    return rows


def save_manifest(paths, out, sources=None):
    return write(out, manifest(paths, sources))


def checked_manifest(path, pin):
    verify(path, pin)
    rows = read(path)
    require(isinstance(rows, list), "manifest must be a list")
    actual = manifest([(r["name"], r["directory"]) for r in rows], {r["name"]: r["source"] for r in rows})
    require(actual == rows, "method list or content changed since freeze")
    return rows


def invoke(*args, env=None):
    p = subprocess.run(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode or re.search(r"Validation Error|SYNC-HAZARD|VUID-|\bERROR\b", p.stdout):
        raise RuntimeError(f"{args[0]} exited {p.returncode}\n{p.stdout[-3000:]}")
    return p.stdout


def sources():
    files = list(PINS)+["phaseveilrun.py", "test_phaseveilrun.py", "phaseveil.py",
                        "../isik/after.cpp", "../denge/reversal.inc", "../../../tests/reno_gpu216_vk.cpp"]
    tracked = {s: digest(D/s) for s in files}
    for path in sorted([CORE/"nr_renodx.cpp", *CORE.rglob("*.hpp")]):
        tracked[os.path.relpath(path, D)] = digest(path)
    return tracked


def copy(source, target, pin):
    with Path(source).open("rb") as f, target.open("xb") as out:
        shutil.copyfileobj(f, out)
    verify(target, pin)


def staged(tmp, rows, orchard, scene, manifest_pin):
    """Reconstruct all required hashes independently of the files copied into tmp."""
    expected = {"surface.cpp": scene["sha256"]["host"], "manifest.json": manifest_pin}
    for name in (*INCLUDES, *(net+".spv" for net in NETS)):
        expected[name] = orchard["generated"][name]
    for row in rows:
        stem = "methods/"+row["name"]+"/"
        expected[stem+"v.comp"] = row["source_sha256"]
        for k, h in {**orchard["binaries"], **row["spv_sha256"]}.items():
            expected[stem+k] = h
    actual = {str(p.relative_to(tmp)): digest(p) for p in tmp.rglob("*")
              if p.is_file() and (p.suffix in (".spv", ".comp", ".cpp", ".inc") or p.name == "manifest.json")}
    require(actual == expected, "staged source, network, or SPV set changed")
    return expected


def prepare(old, manifest_path, manifest_pin, tmp):
    """Prepare a *new* host-only directory, never calling a network or compiling GLSL."""
    old, tmp = Path(old).resolve(), Path(tmp).resolve()
    require(not tmp.is_relative_to(ROOT) and not tmp.is_relative_to(old), "use separate scratch directory")
    pins = sources()
    orchard, _, scene = archived()
    check_orchard(old, orchard)
    rows = checked_manifest(manifest_path, manifest_pin)
    for row in rows:
        require(not tmp.is_relative_to(row["directory"]), "output inside method directory")
    tmp.mkdir(parents=True, exist_ok=False)
    copy(manifest_path, tmp/"manifest.json", manifest_pin)
    for k in (*INCLUDES, *(net+".spv" for net in NETS)):
        copy(old/k, tmp/k, orchard["generated"][k])
    for row in rows:
        folder = tmp/"methods"/row["name"]
        folder.mkdir(parents=True)
        copy(row["source"], folder/"v.comp", row["source_sha256"])
        for key, h in orchard["binaries"].items():
            src_dir = row["directory"] if key in PAIR else rows[0]["directory"]
            copy(Path(src_dir)/key, folder/key, row["spv_sha256"].get(key, h))
    text = P.harness((old/"surface.cpp").read_text())
    (tmp/"surface.cpp").write_text(text)
    generated = staged(tmp, rows, orchard, scene, manifest_pin)
    compiler = os.environ.get("CXX", "g++")
    invoke(compiler, "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES", "-I"+str(CORE),
           "-I"+str(tmp), "-Itests", "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
           tmp/"surface.cpp", CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    checks = invoke(tmp/"surface", "--self-check").splitlines()
    require(checks == ["RCHECK 9 trajectories passed", "ACHECK 6 paired cohorts and metrics passed"], "self-check")
    require(pins == sources(), "sources changed during preparation")
    info = dict(orchard=str(old), manifest_sha256=manifest_pin, methods=rows, generated=generated, sources=pins,
                device=orchard["device"], compiler=invoke(compiler, "--version").splitlines()[0],
                host=digest(tmp/"surface"), checks=checks)
    return write(tmp/"prepared.json", info)


def inspect(tmp, prepared_pin):
    """Validate the frozen inputs and the linked binary before any device call."""
    tmp = Path(tmp).resolve()
    verify(tmp/"prepared.json", prepared_pin)
    config = read(tmp/"prepared.json")
    require(config["sources"] == sources(), "source change since preparation")
    verify(tmp/"surface", config["host"])
    orchard, _, scene = archived()
    check_orchard(Path(config["orchard"]), orchard)
    rows = checked_manifest(tmp/"manifest.json", config["manifest_sha256"])
    require(rows == config["methods"] and config["device"] == orchard["device"], "configuration")
    generated = staged(tmp, rows, orchard, scene, config["manifest_sha256"])
    require(generated == config["generated"], "wrong staged list")
    return config


def validate_log(log, device, names, scene):
    lines = log.splitlines()
    require(lines and lines[0] == device, "device mismatch")
    frames = len(names)*scene["frames_per_method"]
    require(lines[-1] == f"ADONE {frames} frames 6 scenes 0 locked", "frame count")
    expected = [(tag, *case.split("/"), name) for case in scene["order"] for name in names
                for tag in ("RROW", "AAGE", "AROW")]
    rows = [line.split() for line in lines if line.startswith(P.TAGS)]
    require([tuple(r[:4]) for r in rows] == expected, "incomplete or reordered log")
    for tag, s, e, name, *fields in rows:
        vals = list(map(float, fields))
        require(len(vals) == (6 if tag == "AAGE" else 20) and all(map(math.isfinite, vals)), "invalid row")
        count = scene["cases"][s+"/"+e]["n"]
        if tag == "AROW":
            require(vals[2] == count and (name != "V3" or vals[:2] == [0, 0]), "pair count or reference")
        elif tag == "RROW":
            require(vals[0] == count*3, "trajectory count")


def files(tmp, net, config):
    names = [m["name"] for m in config["methods"]]
    path, log = tmp/(net+".bin"), tmp/(net+".txt")
    scene = read(P.RECORD)
    validate_log(log.read_text(), config["device"], names, scene)
    require(path.stat().st_size == scene["bytes_per_method"]*len(names), "byte count")
    cases = {case: {k: sha256(v).hexdigest() for k, v in zip(names, block, strict=True)}
             for case, block in P.blocks(path, names)}
    require(list(cases) == scene["order"], "case order")
    return dict(trace=digest(path), log=digest(log), cases=cases)


def capture(tmp, prepared_pin):
    """Only this explicit command can execute networks. Both run serially."""
    tmp = Path(tmp).resolve()
    config = inspect(tmp, prepared_pin)
    paths = [tmp/"methods"/r["name"] for r in config["methods"]]
    require(not (tmp/"record.json").exists() and not any((tmp/(k+s)).exists()
            for k in NETS for s in (".bin", ".txt")), "use a fresh prepared directory")
    env = {k: v for k, v in os.environ.items() if not k.startswith("NR_IL_") and k != "SADE_HUE_TEST"}
    env.update(NR_RDX_DIRECT_READBACK="1", LP_NUM_THREADS="1")
    outputs = {}
    for net in NETS:
        log = invoke(tmp/"surface", tmp/(net+".spv"), *paths, tmp/(net+".bin"), env=env)
        with (tmp/(net+".txt")).open("x") as out:
            out.write(log)
        outputs[net] = files(tmp, net, config)
        require(config == inspect(tmp, prepared_pin), "input change during capture")
        print(net, outputs[net]["trace"], flush=True)
    record = dict(**config, prepared_sha256=prepared_pin, files=outputs)
    return write(tmp/"record.json", record)


def verify_capture(tmp, prepared_pin):
    tmp = Path(tmp).resolve()
    config = inspect(tmp, prepared_pin)
    results = {k: files(tmp, k, config) for k in NETS}
    require(read(tmp/"record.json") == dict(**config, prepared_sha256=prepared_pin, files=results),
            "capture record mismatch")
    return digest(tmp/"record.json")


def pairs(args):
    rows = []
    for spec in args:
        name, sep, path = spec.partition("=")
        require(name and sep and path, "expected NAME=PATH")
        rows.append((name, Path(path)))
    require(len(rows) == len(dict(rows)), "duplicate label")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest")
    m.add_argument("out", type=Path)
    m.add_argument("methods", nargs="+", metavar="NAME=DIR")
    m.add_argument("--source", action="append", default=[], metavar="NAME=FILE")
    build = sub.add_parser("prepare")
    build.add_argument("orchard", type=Path)
    build.add_argument("manifest", type=Path)
    build.add_argument("manifest_sha256")
    build.add_argument("out", type=Path)
    for command in ("inspect", "run", "verify"):
        p = sub.add_parser(command)
        p.add_argument("directory", type=Path)
        p.add_argument("prepared_sha256")
    a = parser.parse_args()
    if a.cmd == "manifest":
        print(save_manifest(pairs(a.methods), a.out, dict(pairs(a.source))))
    elif a.cmd == "prepare":
        print(prepare(a.orchard, a.manifest, a.manifest_sha256, a.out))
    elif a.cmd == "inspect":
        print(inspect(a.directory, a.prepared_sha256)["checks"])
    elif a.cmd == "run":
        print(capture(a.directory, a.prepared_sha256))
    elif a.cmd == "verify":
        print(verify_capture(a.directory, a.prepared_sha256))


if __name__ == "__main__":
    main()
