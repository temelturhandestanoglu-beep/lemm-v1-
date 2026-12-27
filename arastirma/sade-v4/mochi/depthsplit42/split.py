"""Audit or explicitly launch matched full-depth Spar 3 runs. No driver use by default."""
import argparse
import filecmp
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

if __package__:
    from . import build_split as bs
else:
    import build_split as bs

sys.path.insert(0,str(bs.MOCHI))
try:
    from depth42 import depth as d
    import stripe
finally:
    sys.path.pop(0)
check,sha=bs.check,bs.sha
check(Path(d.__file__)==bs.MOCHI/"depth42/depth.py" and d.bd is bs.bd and
      Path(stripe.__file__)==bs.MOCHI/"stripe.py","unexpected dependencies")
ROOT=bs.ROOT
CASES={"full":("111",),"drop":("111","011","101","110"),
       "cube":("111","011","101","110","100","010","001","000")}
NAMES=("motion","compare","dfill")
TRACE=re.compile(r"ROUTE t=(\d+) i=(\d+) mask=(\d+) mode=(\d+) slot=(\d+) before=([0-9a-f]{8}) after=([0-9a-f]{8})")
SADE="[nr] RenoDX stage: Fast 2 display rule: Sade"


def jobs(case):
    check(case in CASES,"unknown plan")
    plan=[["spar","3",s,"normal","full",s+mask] for mask in CASES[case] for s in ("stripe","bare")]
    d.jobs_checked(plan)
    return plan


def expected(frame):
    if not frame:
        return [(5,0),(0,0),(1,0),(0,1),(1,1)]
    return [(5,0),(0,frame%2),(4,frame%2),(2,frame%2),(1,frame%2)]


def filtered(mask,t,mode,before):
    # Check the active path independently of the instrumented host.
    require_bits=(1<<17) if (t or mode==5) else 0
    if t and mode!=5:
        require_bits|=4096|64
        if mode in (0,4):
            require_bits|=256|512|1
        if mode in (0,2):
            require_bits|=1<<31
        if mode==0:
            require_bits|=(1<<30)|(1<<29)|2
        if mode==4:
            require_bits|=1<<26
    tracked=(1<<17)|4096|64|256|512|1|(1<<31)|(1<<30)|(1<<29)|2|(1<<26)|1024
    check(before&tracked==require_bits,"input route bits")
    remove=0
    if t and mode==0:
        remove=256*(mask[0]=="0")+512*(mask[1]=="0")
    if t and mode==4 and mask[2]=="0":
        remove=1<<26
    return before&~remove


def routes(text,plan):
    reports={}
    common={}
    it=iter(plan)
    name=None
    for line in text.splitlines():
        if line.startswith("BLOCK_BEGIN"):
            row=next(it,None)
            check(name is None and row is not None,"wrong block count")
            name=row[-1]
            check(name in (row[2]+mask for mask in CASES["cube"]) and name not in reports,"mask")
            mask=name[-3:]
            report=reports[name]=[]
            t=-1
            stepped=False
            sade=0
        elif line==SADE:
            check(name is not None,"Sade outside run")
            sade+=1
        elif line.startswith("input "):
            check(name is not None and not stepped and len(report)==5*(t+1),"unexpected input")
            t+=1
            stepped=True
        elif line.startswith("ROUTE"):
            m=TRACE.fullmatch(line)
            check(m and name is not None and stepped and 0<=t<8,"bad route line")
            i=len(report)-t*5
            check(0<=i<5,"extra route")
            mode,slot=expected(t)[i]
            check(list(map(int,m.groups()[:5]))==[t,i,int(mask,2),mode,slot],"wrong step or mask")
            before,after=map(lambda h:int(h,16),m.groups()[5:])
            check(filtered(mask,t,mode,before)==after,"wrong flag delta")
            check(common.setdefault((t,i),before)==before,"baseline changed within run")
            report.append([t,i,mode,slot,before,after])
        elif line.startswith("call "):
            index=len(report)-t*5
            check(name is not None and stepped and
                  (index==3 if t else index==(4 if " slot=1 " in line else 2)),"wrong call phase")
        elif line.startswith("guide "):
            check(name is not None and stepped and len(report)==5*(t+1),"incomplete frame")
            stepped=False
        elif line.startswith("BLOCK_END"):
            check(name is not None and t==7 and len(report)==40 and not stepped and sade==1,"incomplete block")
            name=None
    check(name is None and len(reports)==len(plan),"missing routes")
    return reports


def preflight(model,case,trial,launch):
    check(trial in ("a","b") and case in CASES,"run id")
    identity=bs.checked()
    plan=jobs(case)
    # The inherited preflight owns its paths for this call only. Its pinned binary remains checked.
    with patch.object(d.bd,"ROOT",ROOT):
        out,env,info=d.preflight(model,case+trial,plan,launch)
    check(out==ROOT/f"{model}-{case}{trial}" and out.resolve()==out,"redirected output")
    check(set(info["pairs"])=={"spar"} and tuple(info["pairs"]["spar"][k] for k in d.b.PAIR)==
          d.b.PAIRS["spar"][1:],"unknown SPIR-V")
    check(Path(env["MESA_SHADER_CACHE_DIR"])==out/"cache","warm cache")
    check(not any(key.startswith("NR_IL_") for key in env),"environment override")
    info["argv"][0]=str(bs.OUT/"split")
    check(info["binary"]==d.bd.checked()["products"]["depth"],"original host")
    info.update(split_binary=identity["products"]["split"],split_builder=sha(bs.HERE/"build.json"),
                route_launcher=sha(Path(__file__)),case=case,trial=trial)
    return out,env,info


def capture(model,case,trial,launch=False):
    out,env,info=preflight(model,case,trial,launch)
    log,status=out/"run.log",out/"status"
    if launch:
        d.w.save(out/"launch.json",info)
        with log.open("xb") as sink:
            code=subprocess.run(["stdbuf","-oL","-eL",*info["argv"]],env=env,cwd=out,
                                stdout=sink,stderr=subprocess.STDOUT).returncode
        with status.open("x") as f:
            f.write(str(code)+"\n")
        check(preflight(model,case,trial,False)[2]==info,"inputs changed")
    check(json.loads((out/"launch.json").read_text())==info,"launch changed")
    plan=jobs(case)
    text=log.read_text()
    records=d.validate_log(text,int(status.read_text()),model,plan)
    traces=routes(text,plan)
    obs=[f"OBS t={t} i={i} mode={mode} slot={slot} flags={before:08x}"
         for rows in traces.values() for t,i,mode,slot,before,_ in rows]
    check(obs==[l for l in text.splitlines() if l.startswith("OBS ")],"counterpart observation")
    same={}
    for row in plan:
        key=row[-1]
        rec=records[key]
        raw=d.verify_raw(out,row,rec["measurements"])
        check(all(raw["depth_frame_sha256"]),"guide missing")
        control=(raw["frame_sha256"][0],raw["depth_sha256"])
        check(same.setdefault(row[2],control)==control,"reset or guide changed")
        rec.update(**raw,route=traces[key],mask=key[-3:])
    result=dict(model=model,case=case,launch_sha256=sha(out/"launch.json"),status_sha256=sha(status),
                log_sha256=sha(log),blocks=records)
    if launch:
        d.w.save(out/"record.json",result)
    check(json.loads((out/"record.json").read_text())==result,"record changed")
    return out,result


def exposure(first,second,mask):
    pair=[]
    for scene in ("stripe","bare"):
        for suffix in (".rgba",".rgba.r32"):
            a,b=(p/(scene+mask+suffix) for p in (first,second))
            check(not a.samefile(b) and filecmp.cmp(a,b,shallow=False),"repeat bytes")
        pair.append(stripe.read_rgba(first/(scene+mask+".rgba"))[0])
    return pair


def contrasts(metrics):
    out={name:[] for name in NAMES}
    for i,name in enumerate(NAMES):
        for key in metrics:
            other=key[:i]+"0"+key[i+1:]
            if key[i]=="1" and other in metrics:
                out[name].append(dict(on=key,off=other,
                                     on_minus_off={k:round(v-metrics[other][k],8)
                                                   for k,v in metrics[key].items()}))
    return out


def score(model,case,trials):
    (a,r),(b,s)=trials
    d.compare(r,s)
    check(sha(stripe.HOST)==stripe.PIN,"geometry")
    ref=exposure(a,b,"111")
    methods={}
    for mask in CASES[case]:
        pair=exposure(a,b,mask)
        report=stripe.analyse(pair,ref)
        first=report["ages"][0]
        row=report["summary"]
        # The reference for these two relative counts is the unmasked Spar route.
        row["new_colour_vs_111"]=row.pop("new_colour")
        row["new_halo_vs_111"]=row.pop("new_halo")
        row["first_trail"]=round(first["trail"]/first["n"],8)
        row["first_reverse"]=round(first["reverse"]/first["n"],8)
        row["first_mae"]=round(first["absolute"]/(3*first["n"]),8)
        methods[mask]=dict(summary=row,texture={k:{u:v for u,v in values.items() if "v3" not in u}
                                               for k,values in report["texture"].items()},
                           changed_pixels_vs_111={scene:int((im!=old).any(-1).sum())
                                                  for scene,im,old in zip(("stripe","bare"),pair,ref)},
                           ages=[{k:v for k,v in x.items() if k!="vs_v3"} for x in report["ages"]])
    totals={k:{u:v[u] for u in ("first_trail","first_reverse","first_mae","trail","reverse","mae",
                                "chroma_rms","temporal_rms","halos","new_colour_vs_111")}
            for k,v in ((key,m["summary"]) for key,m in methods.items())}
    return dict(model=model,case=case,method="spar",strength=3,policy="full",bit_order=NAMES,
                records=[sha(p/"record.json") for p in (a,b)],methods=methods,contrasts=contrasts(totals))


def run(model,case,execute=False):
    trials=[]
    for trial in ("a","b"):
        out=ROOT/f"{model}-{case}{trial}"
        if out.exists():
            check((out/"record.json").is_file(),"incomplete trial "+str(out))
        trials.append(capture(model,case,trial,execute and not out.exists()))
        print("validated",out,flush=True)
    result=score(model,case,trials)
    path=ROOT/f"{model}-{case}.json"
    if execute:
        d.w.save(path,result)
    check(json.loads(path.read_text())==json.loads(json.dumps(result)),"report changed")
    print(path,sha(path),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=d.MODELS)
    p.add_argument("case",choices=CASES)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--plan",action="store_true")
    a=p.parse_args()
    if a.plan:
        check(not a.execute,"plan only")
        print(json.dumps(jobs(a.case)))
    else:
        run(a.model,a.case,a.execute)
