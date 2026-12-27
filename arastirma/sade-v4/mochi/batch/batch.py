"""Check or explicitly launch a private 8-frame batch. Check isolated runs separately."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import assets
import build as b
import graph as g
import wavecheck as w

check = w.require
BINARY = "9ab7fc756fe1f1f0a86ff99a2bc0d22f32ec6c96f53fb29282dbfa370ae52693"
COLUMNS = "frame calls dispatches cumulative_history changed minR maxR".split()
SPECIAL = ("BLOCK_", "call ", "frame=", "scene=", "Sade slot=", "TRAINED_")


def validate_log(text, status, model, jobs):
    """Return (frame measurements, original per-block text) in order."""
    w.validate(text, status)
    check(not re.search(r"validation (?:error|warning)|SYNC-HAZARD|fallback|bypassed|device lost", text, re.I),
          "invalid batch graph")
    lines = text.splitlines()
    label, layers = g.MODELS[model]
    steps = layers + 1
    check(jobs and lines[-1] == f"TRAINED_BATCH_PASS blocks={len(jobs)}", "batch exit")
    begins = [i for i,s in enumerate(lines) if s.startswith("BLOCK_BEGIN")]
    ends = [i for i,s in enumerate(lines) if s.startswith("BLOCK_END")]
    check(len(begins) == len(ends) == len(jobs), "block count")
    header = lines[:begins[0]]
    for marker in ("CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings",
                   f"[nr] network {label} (caller)",
                   f"model={model.title()} steps={steps} extent=320x320"):
        check(header.count(marker) == lines.count(marker) == 1, "runtime identity")
    check(f"{layers} of {layers} layers have a kernel" in header and
          sum(x.startswith("[nr] network ") for x in lines) == 1 and
          sum(x.startswith("model=") for x in lines) == 1, "network identity")
    out = []
    consumed = 0
    for index, (start, end, (_, power, scene, _)) in enumerate(zip(begins, ends, jobs)):
        check(start < end and (index == 0 or start > ends[index-1]), "nested block")
        block = lines[start:end+1]
        special = [s for s in block if s.startswith(SPECIAL)]
        consumed += len(special)
        frames = [s for s in block if s.startswith("frame=")]
        check(len(frames) == 8, "frame count")
        expected = [f"BLOCK_BEGIN index={index} strength={power} scene={scene} frames=8 live=0",
                    f"Sade slot=3 strength={power}", "scene="+scene]
        measurements = []
        for t, line in enumerate(frames):
            match = g.FRAME.fullmatch(line)
            check(match is not None, "bad frame row")
            row = list(map(int, match.groups()))
            n,c,d,h,ch,lo,hi = row
            check(n == t and c == 1 + int(t==0) and h == t and d == c*steps,
                  "calls, dispatches or history")
            check(0 < ch <= 320*320 and 0 <= lo < hi <= 255, "frame range")
            for slot in ((0,1) if t==0 else (t%2,)):
                expected.append(f"call frame={t} slot={slot} reset={int(t==0)} "
                                f"history={int(t!=0)} dispatches={steps}")
            expected.append(line)
            measurements.append(row)
        expected.append(f"BLOCK_END index={index} calls=9 history=7 live=0")
        check(special == expected, "call order, scene, strength or release")
        out.append((measurements, "\n".join(block)+"\n"))
    check(consumed+1 == sum(s.startswith(SPECIAL) for s in lines), "stray block line")
    return out


def jobs_checked(jobs):
    names = set()
    for method, power, scene, label in jobs:
        check(scene in ("stripe", "bare") and power in ("1","2","3"), "power or scene")
        check(re.fullmatch(r"[a-z0-9_]+", label) and label not in names, "duplicate or invalid block")
        check(method in b.PAIRS or (method in g.EXTRA and g.EXTRA[method]["strength"] == power),
              "unknown method or strength")
        names.add(label)
    check(names, "empty batch")
    return names


def preflight(lab, trial, model, jobs, launch):
    jobs_checked(jobs)
    check(re.fullmatch("[a-z0-9_]+",trial) and not lab.is_relative_to(b.REPO), "private trial")
    home = lab / "batch"
    exe = home / "trained_batch"
    check(not home.is_symlink() and not exe.is_symlink() and b.sha(exe) == BINARY, "changed binary")
    check(g.load(home/"build.json") == g.load(HERE/"build.json"), "changed build record")
    large = lab / "large"
    known = g.load(g.EVIDENCE/"wave40b.json")
    wd = large / ("wave-"+known["driver_sha256"][:16])
    check(g.load(wd/"verified.json") == known and all(known[k]==v for k,v in w.driver(large).items()),
          "unexpected CPU environment")
    for n in (1,2):
        check(b.sha(wd/f"range{n}.log")==b.sha(g.EVIDENCE/"range40.txt"), "range preflight")
    check(b.sha(wd/"icd.json")==known["icd_sha256"], "changed ICD")
    out = home / trial
    root = out / "assets"
    if launch:
        original = lab / "assets" / model
        assets.check_tree(original, model, runtime=True)
        out.mkdir()
        shutil.copytree(original, root, ignore=shutil.ignore_patterns("pipeline-rdna2.cache"))
    check(out.is_dir() and not out.is_symlink(),"invalid trial")
    assets.check_tree(root, model, runtime=True)
    if not launch:
        check((out/"icd.json").is_file(), "missing trial ICD")
    env = w.environment(large, large/w.DRIVER, out)
    check(b.sha(out/"icd.json")==known["icd_sha256"] and
          env.get("VK_INSTANCE_LAYERS")=="VK_LAYER_KHRONOS_validation" and
          env.get("VK_LAYER_ENABLES")=="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT",
          "validation and ICD")
    cache = wd / "cache"
    check(cache.is_dir() and not cache.is_symlink() and any(cache.iterdir()), "missing warmed private cache")
    env["MESA_SHADER_CACHE_DIR"] = str(cache)
    env["TMPDIR"] = str(out)
    command = [str(exe), str(root), model]
    common = root / "dlssnr-amd/shaders/renodx"
    original = b.directory_files(common)
    overlays = {}
    for method, power, scene, label in jobs:
        if method in b.PAIRS:
            source = lab/"build/renodx"/method
            pair = dict(zip(b.PAIR, b.PAIRS[method][1:]))
        else:
            data = g.EXTRA[method]
            source = lab / data["path"]
            pair = data["bindings"]
        check(set(pair) == set(b.PAIR) and source.resolve().is_relative_to(lab), "overlay source")
        overlay = out / "shaders" / method
        if launch and method not in overlays:
            overlay.mkdir(parents=True)
            for key in original:
                p = (source if key in b.PAIR else common) / key
                check(p.is_file() and not p.is_symlink(), "bad shader source")
                shutil.copyfile(p, overlay/key)
        check(b.directory_files(overlay) == {**original, **pair}, "wrong shader tree")
        overlays[method] = pair
        command.extend([str(overlay), power, scene, str(out/(label+".rgba"))])
    launch_info = dict(binary=BINARY, model=model, argv=command, pairs=overlays, weight=b.MODEL[model][1],
                       driver=known["driver_sha256"], cache=str(cache), env=w.MODEL_ENV, jobs=[list(x) for x in jobs])
    return out,env,launch_info


def raw_info(path, measurements):
    return dict(frame_sha256=g.check_pixels(path, 320, 320, measurements),
                rgba_sha256=b.sha(path), measurements=measurements)


def compare(row, isolated, raw):
    """Validate the old isolated job itself before comparing every matching frame."""
    old = g.load(isolated/"record.json")
    for key in ("model","method","scene","strength","driver","env","frames","size","columns"):
        check(old[key] == row[key], "wrong comparison "+key)
    check(old["files"] == row["expected_isolated_files"], "isolated shader, host or weights")
    log = isolated / "run.log"
    check(old["log_sha256"] == b.sha(log), "isolated log")
    _, _, original = g.validate_log(log.read_text(), int((isolated/"status").read_text()),
                                   row["model"], row["scene"], 8, str(row["strength"]))
    real = raw_info(isolated/"colour.rgba",original)
    check(all(old[k] == v for k,v in real.items()), "isolated raw or frame records")
    different = []
    with (isolated/"colour.rgba").open("rb") as a, raw.open("rb") as z:
        for t in range(8):
            x,y = a.read(320*320*4),z.read(320*320*4)
            check(len(x) == len(y) == 320*320*4, "short comparison")
            if x != y:
                different.append(t)
        check(not a.read(1) and not z.read(1), "long comparison")
    check(different == [t for t in range(8) if old["frame_sha256"][t] != row["frame_sha256"][t]], "hash mismatch")
    return dict(isolated=str(isolated), record_sha256=b.sha(isolated/"record.json"),
                same=not different and all(row[k] == v for k,v in real.items()),
                changed_frames=different,
                changed_rows=[t for t in range(8) if old["measurements"][t] != row["measurements"][t]])


def run(lab, trial, model, jobs, launch, matches):
    names = jobs_checked(jobs)
    check(set(matches) <= names, "unknown comparison block")
    out,env,info = preflight(lab, trial, model, jobs, launch)
    log = out/"run.log"
    if launch:
        w.save(out/"launch.json",info)
        with log.open("xb") as f:
            rc = subprocess.run(["stdbuf","-oL","-eL",*info["argv"]], env=env, cwd=out,
                                stdout=f, stderr=subprocess.STDOUT).returncode
        with (out/"status").open("x") as f:
            f.write(str(rc)+"\n")
        check(preflight(lab, trial, model, jobs, False)[2] == info, "post-check")
    check(g.load(out/"launch.json") == info, "different invocation")
    blocks = validate_log(log.read_text(), int((out/"status").read_text()), model, jobs)
    allrows = {}
    for (method,power,scene,label), (measurements,block) in zip(jobs,blocks):
        path = out/(label+".log")
        if launch:
            with path.open("x") as f:
                f.write(block)
        check(path.read_text() == block, "block log mismatch")
        files = {"trained":g.load(HERE/"build.json")["inputs"]["trained"],
                 **info["pairs"][method], b.MODEL[model][0]:info["weight"]}
        row = dict(model=model, method=method, strength=int(power), scene=scene, frames=8, size=[320,320],
                   driver=info["driver"], env=info["env"], columns=COLUMNS, block_sha256=b.sha(path),
                   expected_isolated_files=files, **raw_info(out/(label+".rgba"), measurements))
        allrows[label] = row
    record = dict(binary=BINARY, launch_sha256=b.sha(out/"launch.json"),
                  log_sha256=b.sha(log), blocks=allrows)
    if launch:
        w.save(out/"record.json",record)
    check(record == g.load(out/"record.json"), "batch record changed")
    results = {label: compare(allrows[label], path, out/(label+".rgba"))
               for label, path in matches.items()}
    print(json.dumps(dict(trial=trial, model=model, checked=len(allrows),
                          compared=results, unpaired=sorted(names-set(matches))), indent=2))
    check(all(entry["same"] for entry in results.values()), "isolated and shared runs differ")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab", type=Path)
    p.add_argument("model", choices=g.MODELS)
    p.add_argument("trial")
    p.add_argument("--job", nargs=4, required=True, action="append", metavar=("METHOD","POWER","SCENE","LABEL"))
    p.add_argument("--match", action="append", default=[], metavar="LABEL=ISOLATED_DIR")
    p.add_argument("--execute", action="store_true")
    arg = p.parse_args()
    refs = {}
    for item in arg.match:
        label, sep, raw = item.partition("=")
        check(sep and raw and label not in refs, "bad duplicate or empty match")
        refs[label] = Path(raw).resolve(strict=True)
    run(arg.lab.resolve(strict=True),arg.trial,arg.model,arg.job,arg.execute, refs)
