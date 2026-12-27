"""Nine frames, fixed first stripe, independent block launches and paired replay."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess

import build_offset as host
from offset_inputs import BUILD, CLOCK, COUNT, D, SCENES, reference, validate
import batch as proof
import build as b
import graph as g
import wavecheck as w
import assets

check=w.require
BINARY="3c59e13011351a4aee49c5d5009e50ef53ebc2c9d8dab0d3b154b08fc10a998d"
INPUTS="2faf855b07eeb92e55749fd9fc8ed776a6ff808874028697cc67203f1f2e12d1"
SPECIAL=(*proof.SPECIAL,"source ")


def jobs_checked(jobs):
    proof.jobs_checked(jobs)
    balance=Counter((name,power,scene) for name,power,scene,_ in jobs)
    for name,power,_ in balance:
        check(balance[name,power,"stripe"]==balance[name,power,"bare"],"unpaired offset trial")


def validate_log(text, status, model, jobs):
    """Return (frame measurements, original per-block text) in order."""
    w.validate(text, status)
    check(not re.search(r"validation (?:error|warning)|SYNC-HAZARD|fallback|bypassed|device lost", text, re.I),
          "invalid batch graph")
    lines = text.splitlines()
    label, layers = g.MODELS[model]
    steps = layers + 1
    check(jobs and lines[-1] == f"TRAINED_OFFSET_PASS blocks={len(jobs)}", "batch exit")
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
        check(len(frames) == COUNT, "frame count")
        expected = [f"BLOCK_BEGIN index={index} strength={power} scene={scene} frames=9 live=0",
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
            expected.append(f"source frame={t} original={CLOCK[t]} reset={int(t==0)}")
            for slot in ((0,1) if t==0 else (t%2,)):
                expected.append(f"call frame={t} slot={slot} reset={int(t==0)} "
                                f"history={int(t!=0)} dispatches={steps}")
            expected.append(line)
            measurements.append(row)
        expected.append(f"BLOCK_END index={index} calls=10 history=8 live=0")
        check(special == expected, "call order, scene, strength or release")
        out.append((measurements, "\n".join(block)+"\n"))
    check(consumed+1 == sum(s.startswith(SPECIAL) for s in lines), "stray block line")
    return out


def preflight(lab, trial, model, jobs, launch):
    jobs_checked(jobs)
    check(re.fullmatch("[a-z0-9_]+",trial) and not lab.is_relative_to(b.REPO), "private trial")
    home = lab / "offset41"
    exe = home / "trained_offset"
    check(not home.is_symlink() and not exe.is_symlink() and b.sha(exe) == BINARY, "changed binary")
    check(g.load(home/"build.json")==BUILD and BUILD["products"]["trained_offset"]==BINARY,
          "changed build record")
    check(b.sha(D/"inputs.json")==INPUTS and g.load(D/"inputs.json")==reference(lab),"input proof")
    check(b.sha(Path(proof.__file__))=="a824f35c99d04ecf06b6b10c2870913c339ccd188c470ec03d0ca08d3563e300",
          "changed control harness")
    check(b.sha(Path(host.__file__))==BUILD["program"],"changed build script")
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
    launch_info = dict(binary=BINARY, inputs=INPUTS, script=b.sha(Path(__file__)), model=model, argv=command, pairs=overlays, weight=b.MODEL[model][1],
                       driver=known["driver_sha256"], cache=str(cache), env=w.MODEL_ENV, jobs=[list(x) for x in jobs])
    return out,env,launch_info


def unchanged(path, value, write):
    if write:
        with path.open("x") as f:
            f.write(value)
    check(path.is_file() and not path.is_symlink() and path.read_text()==value,"changed log")


def run(lab, trial, model, jobs, launch=False):
    out,env,info=preflight(lab, trial, model, jobs, launch)
    log=out/"run.log"
    if launch:
        w.save(out/"launch.json",info)
        with log.open("xb") as f:
            rc=subprocess.run(["stdbuf","-oL","-eL",*info["argv"]],env=env,cwd=out,
                              stdout=f,stderr=subprocess.STDOUT).returncode
        with (out/"status").open("x") as f:
            f.write(str(rc)+"\n")
        check(preflight(lab,trial,model,jobs,False)[2]==info,"post-check")
    check(g.load(out/"launch.json")==info,"different invocation")
    blocks=validate_log(log.read_text(),int((out/"status").read_text()),model,jobs)
    ref=g.load(D/"inputs.json")
    results={}
    seen={}
    for (method,power,scene,label),(measurements,block) in zip(jobs,blocks,strict=True):
        path=out/(label+".log")
        unchanged(path,block,launch)
        raw=out/(label+".rgba")
        trace=validate(out/(label+".rgba.inputs"),scene,ref)
        pixels=proof.raw_info(raw,measurements)
        key=(method,power,scene)
        if key in seen:
            check(pixels==seen[key],"offset repeat mismatch")
        seen[key]=pixels
        results[label]=dict(model=model,method=method,strength=int(power),scene=scene,frames=COUNT,
                            size=[320,320],driver=info["driver"],env=info["env"],columns=proof.COLUMNS,
                            block_sha256=b.sha(path),input_sha256=trace,
                            files={"trained_offset":BINARY,**info["pairs"][method],
                                   b.MODEL[model][0]:info["weight"]},**pixels)
    for (name,power,scene),a in seen.items():
        if scene=="stripe":
            check(a["rgba_sha256"]!=seen[name,power,"bare"]["rgba_sha256"],"identical event and control")
    record=dict(binary=BINARY,launch_sha256=b.sha(out/"launch.json"),inputs=INPUTS,
                clock=list(CLOCK),log_sha256=b.sha(log),blocks=results)
    if launch:
        w.save(out/"record.json",record)
    check(record==g.load(out/"record.json"),"offset record changed")
    print(json.dumps(dict(trial=trial,model=model,checked=len(results),record_sha256=b.sha(out/"record.json"),
                          rgba={k:v["rgba_sha256"] for k,v in results.items()}),indent=2))
    return record


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("model",choices=g.MODELS)
    p.add_argument("trial")
    p.add_argument("--job",nargs=4,required=True,action="append",metavar=("METHOD","POWER","SCENE","LABEL"))
    p.add_argument("--execute",action="store_true")
    args=p.parse_args()
    run(args.lab.resolve(strict=True),args.trial,args.model,args.job,args.execute)
