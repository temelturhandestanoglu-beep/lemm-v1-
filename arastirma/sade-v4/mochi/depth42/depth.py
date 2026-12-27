"""Audit or explicitly launch Small/Silver depth controls at integer strength."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np

if __package__:
    from . import build_depth as bd
else:
    import build_depth as bd


check,sha = bd.check,bd.sha
b = bd.helper("build.py",bd.SOURCE["build.py"])
w = bd.helper("wavecheck.py","5060c9fa32c3daf77ba371b722726f7a1b94aaa4d118b19a3e9a0c6b4ab0974c")
assets = bd.helper("assets.py","1915f535b7f545f6fd008ac7688d304e8070919be1f5ced9f72f341f931e48fd")
WAVE = "8bc2690533e56afa4b74ac38e1c00f341a8cab7e1bc65d267444f4eed8c734c0"
RANGE = "772b3eafd6a98ef357662532c433755f97654fd9c44c298cf6c6b1e6dcded6f1"
BUILD = "5d89f45e245c48a1d04fa4635f8dd37b2fe99993934a479817f72e0f92cab683"
PAIRS = "025f53024b300d2582df5da6c40e60b93217db9aaf57fcc81fef6769401a74a7"
UPSTREAM = "5e9f5731daf0f64c2a6de12c8b767a40a18659474eb162493edc090dffdda845"
check(sha(bd.MOCHI/"pairs41.json")==PAIRS,"unknown shader bindings")
sys.path.insert(0,str(bd.MOCHI))
try:
    g = bd.helper("graph.py","cf6fdfdbcac9fa7f2d223b52f8c720879eb57bd2fcc0c08f2d5074dc87def7ee")
finally:
    sys.path.pop(0)
check(g.EXTRA==json.loads((bd.MOCHI/"pairs41.json").read_text()),"graph table")
upstream = bd.MOCHI/"upstream42/pairs42.json"
check(sha(upstream)==UPSTREAM,"unverified upstream bindings")
new = json.loads(upstream.read_text())
check(set(new)=={"gauss42","spline42","expand42"} and not (set(new)&(set(g.EXTRA)|set(b.PAIRS)))
      and all(row["path"]=="upstream42/"+key and row["strength"]=="3" and
              set(row["bindings"])==set(b.PAIR) for key,row in new.items()),"upstream table")
EXTRA = {**g.EXTRA,**new}
MODELS = {"small":("CC_SMALL_FP8",76), "silver":("CC_SILVER_AARDWOLD",152)}
MAPS = ("none","normal","inverted","wrong","gap")
POLICIES = ("gain","full")
COLUMNS = "frame calls dispatches cumulative_history changed minR maxR".split()
FRAME = re.compile(r"frame=(\d+) calls=(\d+) dispatches=(\d+) cumulative_history=(\d+) changed=(\d+) R=(\d+)\.\.(\d+)")
DEPTH_LOG = "[nr] RenoDX stage: Interleaved reads the game's depth (VkFormat 100, 320x320, layout 1 -> 1)"
MODE_LOG = "[nr] RenoDX stage: Interleaved depth preference on (depth mode 1)"
STAGE_LOG = "[nr] RenoDX stage: 320x320 (network 320x320), SDR (legacy codec), frame format 37"
SPECIAL = ("BLOCK_","Sade slot","scene=","GUIDE","input ","call ","guide ","frame=","TRAINED_")


def jobs_checked(jobs):
    check(bool(jobs),"empty run")
    labels = set()
    for method,power,scene,guide,policy,label in jobs:
        check(power in ("1","2","3") and scene in ("stripe","bare"),"strength or scene")
        check(guide in MAPS and policy in POLICIES,"depth settings")
        check(method in b.PAIRS or (method in EXTRA and EXTRA[method]["strength"]==power),
              "unsupported method or strength")
        check(re.fullmatch("[a-z0-9_]+",label) and label not in labels,"invalid label")
        labels.add(label)


def schedule(power,guide,policy):
    check(power in ("1","2","3") and guide in MAPS and policy in POLICIES,"depth plan")
    result = []
    for t in range(8):
        present = guide!="none" and not (guide=="gap" and t==3)
        bound = present and (policy=="full" or power=="3")
        path = (2 if t and result[-1]["bound"] else 1) if bound else 0
        result.append(dict(t=t,present=int(present),bound=int(bound),used=int(path==2),path=path))
    return result


def planes(t,scene,guide):
    check(t in range(8) and scene in ("stripe","bare") and guide in MAPS,"depth input")
    y,x = np.ogrid[:320,:320]
    def shape(start):
        return (scene=="stripe") & (x>=start) & (x<start+24) & (y>=21) & (y<300)
    stripe = shape(32+8*t)
    rgb = 32+np.stack(np.broadcast_arrays(x%32,y%32,(x^y)%32),axis=-1).astype("u1")
    rgb[stripe] = [240,190,100]
    depth = None
    if guide!="none" and (guide!="gap" or t!=3):
        fg = shape(88-8*t) if guide=="wrong" else stripe
        depth = np.where(fg,.25,.75).astype("<f4")
        if guide=="inverted":
            depth = 1-depth
    return rgb,depth


def validate_log(text,status,model,jobs):
    jobs_checked(jobs)
    w.validate(text,status)
    check(not re.search(r"validation (?:error|warning)|SYNC-HAZARD|fallback|bypassed|device lost|NR_IL_",text,re.I),
          "invalid graph or environment")
    label,layers = MODELS[model]
    lines = text.splitlines()
    begins = [i for i,line in enumerate(lines) if line.startswith("BLOCK_BEGIN")]
    ends = [i for i,line in enumerate(lines) if line.startswith("BLOCK_END")]
    check(len(begins)==len(ends)==len(jobs),"wrong number of blocks")
    for key in ("CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings",
                f"[nr] network {label} (caller)",f"model={model.title()} steps={layers+1} extent=320x320"):
        check(lines.count(key)==1 and lines.index(key)<begins[0],"model header")
    check(f"{layers} of {layers} layers have a kernel" in lines[:begins[0]] and
          sum(line.startswith("[nr] network ") for line in lines)==1 and
          sum(line.startswith("model=") for line in lines)==1,"graph identity")
    steps = layers+1
    expected,results = [],{}
    read_count = 0
    for i,(job,start,end) in enumerate(zip(jobs,begins,ends)):
        _,power,scene,guide,policy,key = job
        check(start<end and (not i or start>ends[i-1]),"overlapping blocks")
        block = lines[start:end+1]
        rows = [line for line in block if line.startswith("frame=")]
        plan = schedule(power,guide,policy)
        read = int(any(x["bound"] for x in plan))
        read_count += read
        check(len(rows)==8 and block.count(MODE_LOG)==block.count(STAGE_LOG)==1 and
              block.count(DEPTH_LOG)==read,"depth view or stage mismatch")
        expected.extend([f"BLOCK_BEGIN index={i} strength={power} scene={scene} frames=8 live=0",
                         f"Sade slot=3 strength={power}","scene="+scene,
                         f"GUIDE map={guide} policy={policy} inverted={int(guide=='inverted')}"])
        measurements = []
        for t,(state,frame) in enumerate(zip(plan,rows)):
            expected.append(f"input t={t} depth={state['present']}")
            for slot in ((0,1) if t==0 else (t%2,)):
                expected.append(f"call frame={t} slot={slot} reset={int(t==0)} history={int(t!=0)} dispatches={steps}")
            expected.append(f"guide t={t} readback={state['present']} bound={state['bound']} "
                            f"used={state['used']} path={state['path']}")
            match = FRAME.fullmatch(frame)
            check(match is not None,"frame row")
            row = list(map(int,match.groups()))
            calls = 2 if t==0 else 1
            check(row[:4]==[t,calls,calls*steps,t] and 0<row[4]<=320*320 and 0<=row[5]<row[6]<=255,
                  "calls, dispatch, history or range")
            measurements.append(row)
            expected.append(frame)
        expected.append(f"BLOCK_END index={i} calls=9 history=7 live=0")
        results[key] = dict(measurements=measurements,guide=plan,
                            block_sha256=sha256(("\n".join(block)+"\n").encode()).hexdigest())
    expected.append(f"TRAINED_DEPTH_PASS blocks={len(jobs)}")
    check(lines[-1]==expected[-1] and [line for line in lines if line.startswith(SPECIAL)]==expected,
          "depth path, frame order, runtime counters or exit mismatch")
    check(text.count("Interleaved reads the game's depth")==read_count and
          text.count("Interleaved depth preference")==len(jobs),"unexpected depth trace")
    return results


def verify_raw(out,job,rows):
    _,_,scene,guide,_,label = job
    raw = out/(label+".rgba")
    z = out/(label+".rgba.r32")
    check(all(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1 for p in (raw,z))
          and len(rows)==8 and raw.stat().st_size==8*320*320*4,"invalid capture")
    colours,depths = [],[]
    with raw.open("rb") as rgb,z.open("rb") as depth:
        for t,row in enumerate(rows):
            image = rgb.read(320*320*4)
            actual = np.frombuffer(image,"u1").reshape(320,320,4)
            src,expected = planes(t,scene,guide)
            changed = int(np.any(actual[...,:3]!=src,axis=-1).sum())
            check(row[0]==t and row[4:]==[changed,int(actual[...,0].min()),int(actual[...,0].max())]
                  and np.all(actual[...,3]==255),"wrong RGBA, scene or frame range")
            colours.append(sha256(image).hexdigest())
            if expected is None:
                depths.append(None)
            else:
                data = depth.read(320*320*4)
                check(data==expected.tobytes(),f"wrong depth pixels at frame {t}")
                depths.append(sha256(data).hexdigest())
        check(not rgb.read(1) and not depth.read(1),"trailing image")
    return dict(frame_sha256=colours,depth_frame_sha256=depths,depth_sha256=sha(z),rgba_sha256=sha(raw))


def pins():
    check(sha(bd.HERE/"build.json")==BUILD,"build identity")
    binary = bd.checked()["products"]["depth"]
    large = bd.LAB/"large"
    path = bd.MOCHI/"evidence/wave40b.json"
    check(sha(path)==WAVE and sha(bd.MOCHI/"evidence/range40.txt")==RANGE,"wave or range evidence")
    known = json.loads(path.read_text())
    wd = large/("wave-"+known["driver_sha256"][:16])
    check(json.loads((wd/"verified.json").read_text())==known and known["env"]==w.MODEL_ENV and
          all(known[k]==v for k,v in w.driver(large).items()),"driver or LLVM")
    check(sha(wd/"icd.json")==known["icd_sha256"] and
          all(sha(wd/f"range{n}.log")==RANGE for n in (1,2)),"ICD or memory checks")
    return binary,wd,known


def preflight(model,trial,jobs,launch):
    jobs_checked(jobs)
    check(model in MODELS and re.fullmatch("[a-z0-9_]+",trial),"private experiment")
    binary,wd,known = pins()
    out = bd.ROOT/f"{model}-{trial}"
    check(out.resolve()==out,"redirected trial")
    root = out/"assets"
    if launch:
        orig = bd.LAB/"assets"/model
        assets.check_tree(orig,model,runtime=True)
        out.mkdir()
        shutil.copytree(orig,root,ignore=shutil.ignore_patterns("pipeline-rdna2.cache"))
        cache = wd/"cache"
        check(cache.is_dir() and not cache.is_symlink() and not any(f.is_symlink() for f in cache.rglob("*")),
              "invalid cache")
        shutil.copytree(cache,out/"cache")
    else:
        check(sha(out/"icd.json")==known["icd_sha256"],"missing trial ICD")
    assets.check_tree(root,model,runtime=True)
    large = bd.LAB/"large"
    env = w.environment(large,large/w.DRIVER,out)
    check(sha(out/"icd.json")==known["icd_sha256"] and
          env.get("VK_INSTANCE_LAYERS")=="VK_LAYER_KHRONOS_validation" and
          env.get("VK_LAYER_ENABLES")=="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT" and
          not any(k.startswith(("NR_IL_","SADE_","MOCHI_")) for k in env),"validation or ICD")
    env["TMPDIR"] = env["XDG_RUNTIME_DIR"] = str(out)
    argv = [str(bd.OUT/"depth"),str(root),model]
    base = root/"dlssnr-amd/shaders/renodx"
    stock = b.directory_files(base)
    check(len(stock)==43,"wrong stock shader count")
    pairs = {}
    for method,power,scene,guide,policy,label in jobs:
        overlay = out/"shaders"/method
        if method not in pairs:
            if method in b.PAIRS:
                src = bd.LAB/"build/renodx"/method
                binding = dict(zip(b.PAIR,b.PAIRS[method][1:]))
            else:
                src = bd.LAB/EXTRA[method]["path"]
                binding = EXTRA[method]["bindings"]
            check(set(binding)==set(b.PAIR) and src.resolve()==src and
                  all(sha(src/k)==v for k,v in binding.items()),"wrong SPIR-V pair")
            if launch:
                overlay.mkdir(parents=True)
                for name in stock:
                    shutil.copyfile((src if name in binding else base)/name,overlay/name)
            check(overlay.resolve()==overlay and b.directory_files(overlay)=={**stock,**binding},"shader root")
            pairs[method]=binding
        argv.extend([str(overlay),power,scene,guide,policy,str(out/(label+".rgba"))])
    info = dict(model=model,argv=argv,build=BUILD,binary=binary,launcher=sha(Path(__file__)),pairs=pairs,
                driver=known["driver_sha256"],env=w.MODEL_ENV,weight=assets.MODELS[model][1],
                wave=WAVE,bindings=PAIRS,upstream=UPSTREAM,jobs=[list(job) for job in jobs])
    return out,env,info


def run(model,trial,jobs,launch=False):
    out,env,info = preflight(model,trial,jobs,launch)
    log,status = out/"run.log",out/"status"
    if launch:
        w.save(out/"launch.json",info)
        with log.open("xb") as sink:
            code = subprocess.run(["stdbuf","-oL","-eL",*info["argv"]],env=env,cwd=out,
                                  stdout=sink,stderr=subprocess.STDOUT).returncode
        with status.open("x") as f:
            f.write(str(code)+"\n")
        check(preflight(model,trial,jobs,False)[2]==info,"inputs changed during capture")
    check(json.loads((out/"launch.json").read_text())==info,"different invocation")
    records = validate_log(log.read_text(),int(status.read_text()),model,jobs)
    repeats = {}
    for job in jobs:
        method,power,scene,guide,policy,label = job
        rec = records[label]
        raw = verify_raw(out,job,rec["measurements"])
        check(all(bool(h)==bool(r["present"]) for h,r in zip(raw["depth_frame_sha256"],rec["guide"])),
              "depth presence mismatch")
        rec.update(model=model,method=method,scene=scene,strength=int(power),map=guide,policy=policy,
                   frames=8,size=[320,320],columns=COLUMNS,driver=info["driver"],env=w.MODEL_ENV,
                   files={"depth":info["binary"],**info["pairs"][method],assets.MODELS[model][0]:info["weight"]},
                   **raw)
        key = tuple(job[:-1])
        check(repeats.setdefault(key,(raw,rec["measurements"]))==(raw,rec["measurements"]),"repeat mismatch")
    result = dict(model=model,build=BUILD,launch_sha256=sha(out/"launch.json"),status_sha256=sha(status),
                  log_sha256=sha(log),blocks=records)
    if launch:
        w.save(out/"record.json",result)
    check(json.loads((out/"record.json").read_text())==result,"record changed")
    return out,result


def compare(a,b):
    check(a["model"]==b["model"] and list(a["blocks"])==list(b["blocks"]),"repeat jobs")
    for label,row in a["blocks"].items():
        prior = b["blocks"][label]
        check({k:v for k,v in row.items() if k!="block_sha256"}==
              {k:v for k,v in prior.items() if k!="block_sha256"},"repeat differs "+label)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=MODELS)
    p.add_argument("trial")
    p.add_argument("--job",nargs=6,required=True,action="append",
                   metavar=("METHOD","POWER","SCENE","MAP","POLICY","LABEL"))
    p.add_argument("--execute",action="store_true")
    p.add_argument("--compare",metavar="PRIOR_TRIAL")
    arg = p.parse_args()
    if arg.compare is not None:
        check(arg.compare!=arg.trial,"separate trials required")
        old = run(arg.model,arg.compare,arg.job)[1]
    out,rec = run(arg.model,arg.trial,arg.job,arg.execute)
    print(out)
    for name,row in rec["blocks"].items():
        print(name,row["rgba_sha256"],"path",[s["path"] for s in row["guide"]])
    if arg.compare is not None:
        compare(rec,old)
        print("Independent trials match.")
