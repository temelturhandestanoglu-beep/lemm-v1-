"""Check or explicitly run an isolated, fixed 1.00 single-pass diagnostic."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np

if __package__:
    from . import build_direct as b
else:
    import build_direct as b

check, sha = b.check, b.sha
w = b.helper("wavecheck.py", "5060c9fa32c3daf77ba371b722726f7a1b94aaa4d118b19a3e9a0c6b4ab0974c")
assets = b.helper("assets.py", "1915f535b7f545f6fd008ac7688d304e8070919be1f5ced9f72f341f931e48fd")
WAVE = "8bc2690533e56afa4b74ac38e1c00f341a8cab7e1bc65d267444f4eed8c734c0"
RANGE = "772b3eafd6a98ef357662532c433755f97654fd9c44c298cf6c6b1e6dcded6f1"
BUILD = "83514e247f53c787205c526913ee992b073a7a977bb79bfea6efadd3474f790f"
RENODX = Path(assets.BASE) / "shaders/renodx"
CACHE = Path(assets.BASE) / "pipeline-rdna2.cache"
MODELS = {"small":("CC_SMALL_FP8",76), "silver":("CC_SILVER_AARDWOLD",152)}
PRIVATE = {"small":"173ff7b9cb72131472cd7bda3465e3d81deb1b35615e18b1679fe7b25962040d",
           "silver":"ba6d764aee882fb328f7a18e9c53865f331b129a99ed352f64f53d494b10ad0e"}
SCENES = ("stripe","bare")
COLUMNS = "frame calls dispatches cumulative_history changed minR maxR".split()
FRAME = re.compile(r"frame=(\d+) calls=(\d+) dispatches=(\d+) cumulative_history=(\d+) changed=(\d+) R=(\d+)\.\.(\d+)")
FINAL = "DIRECT_PASS calls=8 resets=1 history=7 live=0"


def destination(model, scene, trial):
    check(model in MODELS and scene in SCENES and re.fullmatch("[a-z0-9_]+",trial), "invalid trial")
    out = b.ROOT / f"{model}-{scene}-{trial}"
    check(out.resolve() == out, "redirected trial")
    return out


def validate_log(text, status, model, scene):
    check(scene in SCENES and model in MODELS, "unknown input")
    w.validate(text, status)
    check(not re.search(r"validation (?:error|warning)|SYNC-HAZARD|fallback|bypassed|device lost|"
                        r"Interleaved|Fast 2|RenoDX fast|Sade slot|TRAINED_|BLOCK_", text, re.I),
          "unexpected fast path or validation failure")
    label, layers = MODELS[model]
    steps = layers + 1
    lines = text.splitlines()
    check(lines[-1] == FINAL, "bad exit")
    prefix = f"DIRECT mode=0 passes=1 sade=0 reuse=0 strength=1 scene={scene} frames=8 live=0"
    for key in ("CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings",
                f"[nr] network {label} (caller)", f"model={model.title()} steps={steps} extent=320x320",
                "[nr] RenoDX stage: 320x320 (network 320x320), SDR (legacy codec), frame format 37", prefix):
        check(lines.count(key) == 1 and lines.index(key) <= lines.index(prefix), "missing identity "+key)
    check(sum(line.startswith("[nr] network ") for line in lines) == 1 and
          sum(line.startswith("model=") for line in lines) == 1 and
          f"{layers} of {layers} layers have a kernel" in lines, "incorrect network")
    rows = []
    expected = [prefix]
    for t, line in enumerate(x for x in lines if x.startswith("frame=")):
        match = FRAME.fullmatch(line)
        check(match is not None, "bad frame row")
        row = list(map(int, match.groups()))
        check(row[:4] == [t,1,steps,t] and 0 < row[4] <= 320*320 and
              0 <= row[5] < row[6] <= 255, "calls, history or range")
        rows.append(row)
        expected.extend([f"call frame={t} slot=0 reset={int(t==0)} history={int(t!=0)} dispatches={steps}",line])
    expected.append(FINAL)
    check(len(rows) == 8 and [line for line in lines if line.startswith(("DIRECT","frame=","call ","scene="))]
          == expected, "sequence, slot, reset or release error")
    return rows


def planes(scene, t):
    check(scene in SCENES and 0 <= t < 8, "bad scene or frame")
    y,x = np.indices((320,320))
    stripe = (scene == "stripe") & (x >= 32+8*t) & (x < 56+8*t) & (y > 20) & (y < 300)
    rgba = np.empty((320,320,4),dtype=np.uint8)
    rgba[...,:3] = 32 + np.stack((x,y,x^y),axis=-1)%32
    rgba[stripe,:3] = [240,190,100]
    rgba[...,3] = 255
    motion = np.zeros((320,320,2),dtype="<f2")
    if t:
        motion[stripe,0] = -8
    return rgba, motion


def frame_info(path, rows, scene):
    check(len(rows) == 8 and path.stat().st_size == 8*320*320*4, "invalid RGBA length")
    outputs, inputs = [], []
    with path.open("rb") as f:
        for t, row in enumerate(rows):
            pixels, motion = planes(scene,t)
            inputs.append([hashlib.sha256(x).hexdigest() for x in (pixels,motion)])
            data = f.read(320*320*4)
            actual = np.frombuffer(data,dtype="u1").reshape(pixels.shape)
            check(np.all(actual[...,3]==255), "invalid alpha")
            changed = int(np.count_nonzero(np.any(actual!=pixels,axis=2)))
            check(row[0]==t and row[4:] == [changed, int(actual[...,0].min()), int(actual[...,0].max())],
                  "RGBA and frame row disagree")
            outputs.append(hashlib.sha256(data).hexdigest())
        check(not f.read(1), "trailing RGBA")
    return dict(rgba_sha256=sha(path), frame_sha256=outputs, reconstructed_rgba_mv_sha256=inputs)


def inventory(root, source=False):
    check(root.is_dir() and not root.is_symlink(), "missing assets")
    result = {}
    for f in root.rglob("*"):
        check(not f.is_symlink(), "linked asset")
        if f.is_dir():
            continue
        rel = f.relative_to(root)
        check(f.stat().st_nlink == 1 and f.is_file(), "non-private asset")
        if rel == CACHE:
            check(sha(f) == assets.LLVMP_CACHE_HEADER, "pipeline cache")
            continue
        if source and rel.parent == RENODX and rel.name.startswith("renodx_il"):
            continue
        result[rel.as_posix()] = sha(f)
    return result


def prerequisites(model):
    check(sha(b.HERE/"build.json")==BUILD, "build record")
    binary = b.checked()["products"]["direct"]
    large = b.LAB / "large"
    path = b.MOCHI / "evidence/wave40b.json"
    check(sha(path)==WAVE and sha(b.MOCHI/"evidence/range40.txt")==RANGE, "wrong wave evidence")
    known = json.loads(path.read_text())
    wd = large / ("wave-"+known["driver_sha256"][:16])
    check(json.loads((wd/"verified.json").read_text()) == known and known["env"] == w.MODEL_ENV and
          all(known[k]==v for k,v in w.driver(large).items()), "driver or LLVM mismatch")
    check(sha(wd/"icd.json") == known["icd_sha256"] and
          all(sha(wd/f"range{n}.log")==RANGE for n in (1,2)), "memory or ICD evidence")
    original = b.LAB / "assets" / model
    assets.check_tree(original, model, runtime=True)
    files = inventory(original, source=True)
    check(len(files) == 126 and assets.common_hash(files)==PRIVATE[model] and
          not any("renodx_il" in key for key in files) and
          files.get(assets.BASE+"/"+assets.MODELS[model][0])==assets.MODELS[model][1], "wrong stock asset")
    return binary, wd, known, original, files


def preflight(model, scene, trial, launch):
    out = destination(model,scene,trial)
    binary, wd, known, original, files = prerequisites(model)
    root = out / "assets"
    if launch:
        out.mkdir()
        shutil.copytree(original,root,ignore=shutil.ignore_patterns("pipeline-rdna2.cache","renodx_il*"))
        # Seed a separate private shader cache. No shared runtime files are updated.
        cache = wd/"cache"
        check(cache.is_dir() and not cache.is_symlink() and not any(f.is_symlink() for f in cache.rglob("*")),
              "invalid private cache")
        shutil.copytree(cache,out/"cache")
    else:
        check(out.is_dir() and sha(out/"icd.json")==known["icd_sha256"], "missing capture or ICD")
    check(inventory(root) == files, "unexpected shader, weights or runtime files")
    large = b.LAB / "large"
    env = w.environment(large,large/w.DRIVER,out)
    check(sha(out/"icd.json")==known["icd_sha256"] and
          env.get("VK_INSTANCE_LAYERS")=="VK_LAYER_KHRONOS_validation" and
          env.get("VK_LAYER_ENABLES")=="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT",
          "ICD or validation")
    env["TMPDIR"] = env["XDG_RUNTIME_DIR"] = str(out)
    check(not any(k.startswith(("SADE_","MOCHI_")) for k in env), "method overrides")
    argv = list(map(str, [b.OUT/"direct",root,root/RENODX,model,scene,out/"colour.rgba"]))
    info = dict(model=model,scene=scene,method="direct",strength=1,frames=8,env=w.MODEL_ENV,
                driver=known["driver_sha256"],wave=WAVE,build=BUILD,launcher=sha(Path(__file__)),
                argv=argv,files={"direct":binary, assets.MODELS[model][0]:assets.MODELS[model][1]},
                private_assets_sha256=assets.common_hash(files), asset_count=len(files))
    return out, env, info


def run(model, scene, trial, launch=False):
    out, env, info = preflight(model,scene,trial,launch)
    log, status = out/"run.log", out/"status"
    if launch:
        w.save(out/"launch.json",info)
        with log.open("xb") as sink:
            rc = subprocess.run(["stdbuf","-oL","-eL",*info["argv"]], env=env, cwd=out,
                                stdout=sink,stderr=subprocess.STDOUT).returncode
        with status.open("x") as f:
            f.write(str(rc)+"\n")
        check(preflight(model,scene,trial,False)[2] == info, "changed inputs during run")
    for name in ("launch.json","status","run.log","colour.rgba",*([] if launch else ["record.json"])):
        file = out/name
        check(not file.is_symlink() and file.is_file() and file.stat().st_nlink==1, "invalid run file "+name)
    check(json.loads((out/"launch.json").read_text())==info, "invocation changed")
    rows = validate_log(log.read_text(),int(status.read_text()),model,scene)
    rec = dict(**info,size=[320,320],columns=COLUMNS,measurements=rows,log_sha256=sha(log),
               launch_sha256=sha(out/"launch.json"),status_sha256=sha(status),
               **frame_info(out/"colour.rgba",rows,scene))
    if launch:
        w.save(out/"record.json",rec)
    check(json.loads((out/"record.json").read_text())==rec, "record changed")
    print(out,rec["rgba_sha256"],flush=True)
    return rec


def compare(first, second):
    check(first["argv"][-1] != second["argv"][-1], "same trial")
    for key in ("model","scene","method","strength","frames","driver","env","files",
                "build","launcher","private_assets_sha256","measurements","rgba_sha256",
                "reconstructed_rgba_mv_sha256","frame_sha256"):
        check(first[key]==second[key],"repeat differs "+key)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=MODELS)
    p.add_argument("scene",choices=SCENES)
    p.add_argument("trial")
    p.add_argument("--execute",action="store_true")
    p.add_argument("--compare",metavar="OTHER_TRIAL")
    args = p.parse_args()
    if args.compare is not None:
        check(args.compare != args.trial,"distinct trials required")
        other = run(args.model,args.scene,args.compare)
    record = run(args.model,args.scene,args.trial,args.execute)
    if args.compare is not None:
        compare(record,other)
        print("Two separate captures match in all eight frames.")
