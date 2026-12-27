"""Future capture adapter for a frozen Blind26 list. No rendering upon import."""
import math
import os
from pathlib import Path
import runpy
from types import SimpleNamespace

D = Path(__file__).resolve().parent
B = SimpleNamespace(**runpy.run_path(str(D/"blind26.py")))
R = SimpleNamespace(**runpy.run_path(str(D/"phaseveilrun.py")))
SCENE_PIN = "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0"
R.verify(D/"phaseveilrun.py", "26c5c3d321596afa904aae136cd69aa58b781cdde49c5945aa44c262bf231e88")
require = R.require
NETS, names_only, read = R.NETS, R.names_only, R.read
manifest, save_manifest = R.manifest, R.save_manifest
# Each pair differs in one bit of the case number only. Order is the trace order.
TWINS = {kind: tuple((case, B.CASES[i ^ bit]) for i, case in enumerate(B.CASES) if not i & bit)
         for bit, kind in ((1, "translation"), (2, "motion"), (4, "color"))}


def scene():
    R.verify(B.RECORD, SCENE_PIN)
    doc = read(B.RECORD)
    R.verify(D/"blind26.py", doc["sha256"]["generator"])
    require(B.P._sha(B.harness().encode()) == doc["sha256"]["host"], "generated host SHA")
    require(doc["order"] == list(B.CASES) and doc["frames_per_method"] == 192, "scene layout")
    return doc


def archived():
    orchard, weight, _ = R.archived()
    return orchard, weight, scene()


def sources():
    extra = ("blind26.py", "blind26run.py", "test_blind26.py", "test_blind26run.py",
             "evidence/blind26_scene.json")
    return {**R.sources(), **{k: R.digest(D/k) for k in extra}}


def prepare(old, manifest_path, manifest_pin, tmp):
    """Compile only the C++ host in a new directory. Use prebuilt SPV from the frozen list."""
    old, tmp = Path(old).resolve(), Path(tmp).resolve()
    require(not tmp.is_relative_to(R.ROOT) and not tmp.is_relative_to(old), "separate scratch required")
    orchard, _, fixture = archived()
    R.check_orchard(old, orchard)
    pins = sources()
    rows = R.checked_manifest(manifest_path, manifest_pin)
    require(all(not tmp.is_relative_to(r["directory"]) for r in rows), "output inside method directory")
    tmp.mkdir(parents=True, exist_ok=False)
    R.copy(manifest_path, tmp/"manifest.json", manifest_pin)
    for key in (*R.INCLUDES, *(k+".spv" for k in NETS)):
        R.copy(old/key, tmp/key, orchard["generated"][key])
    for row in rows:
        folder = tmp/"methods"/row["name"]
        folder.mkdir(parents=True)
        R.copy(row["source"], folder/"v.comp", row["source_sha256"])
        for key, h in orchard["binaries"].items():
            src = row if key in R.PAIR else rows[0]
            R.copy(Path(src["directory"])/key, folder/key, row["spv_sha256"].get(key, h))
    (tmp/"surface.cpp").write_text(B.harness((old/"surface.cpp").read_text()))
    generated = R.staged(tmp, rows, orchard, fixture, manifest_pin)
    compiler = os.environ.get("CXX", "g++")
    R.invoke(compiler, "-std=c++20", "-O1", "-pthread", "-DSADE_LIGHT_AGES", "-I"+str(R.CORE),
             "-I"+str(tmp), "-Itests", "-I"+os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include"),
             tmp/"surface.cpp", R.CORE/"nr_renodx.cpp", "-l:libvulkan.so.1", "-o", tmp/"surface")
    checks = R.invoke(tmp/"surface", "--self-check").splitlines()
    require(checks == ["RCHECK 9 trajectories passed", "ACHECK 8 paired cohorts and metrics passed"], "self-check")
    require(pins == sources(), "modified inputs")
    info = dict(orchard=str(old), manifest_sha256=manifest_pin, methods=rows, generated=generated,
                sources=pins, device=orchard["device"], compiler=R.invoke(compiler, "--version").splitlines()[0],
                host=R.digest(tmp/"surface"), checks=checks)
    return R.write(tmp/"prepared.json", info)


def validate_log(log, device, names, scene):
    rows = log.splitlines()
    require(rows and rows[0] == device, "device")
    frames = len(names)*scene["frames_per_method"]
    require(rows[-1] == f"ADONE {frames} frames 8 scenes 0 locked", "frame count")
    expected = [(tag, *case.split("/"), name) for case in B.CASES for name in names
                for tag in ("RROW", "AAGE", "AROW")]
    hits = [r.split() for r in rows if r.startswith(B.TAGS)]
    require([tuple(r[:4]) for r in hits] == expected, "metric order or count")
    for tag, s, e, name, *fields in hits:
        v = list(map(float, fields))
        require(len(v) == (6 if tag == "AAGE" else 20) and all(map(math.isfinite, v)), "invalid field")
        n = scene["cases"][s+"/"+e]["n"]
        if tag == "AROW":
            require(v[2] == n and (name != "V3" or v[:2] == [0, 0]), "pair count or reference")
        if tag == "RROW":
            require(v[0] == n*3, "trajectory count")


inspect = B.bind(R.inspect, sources=sources, archived=archived)
files = B.bind(R.files, P=B, validate_log=validate_log)
capture = B.bind(R.capture, inspect=inspect, files=files)
verify_capture = B.bind(R.verify_capture, inspect=inspect, files=files)


if __name__ == "__main__":
    B.bind(R.main, prepare=prepare, inspect=inspect, capture=capture, verify_capture=verify_capture)()
