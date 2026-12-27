"""Private temporal-input diagnostic for three V4 methods. No V3 dispatch path."""
from pathlib import Path
import argparse
import filecmp
import json
import sys
import subprocess

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"batch"),str(HERE.parent/"posttap42")]
import batch as bb
import overlay as pt

g, w, b, check = bb.g, bb.w, bb.b, bb.check
LAB = pt.LAB
METHODS = (("spar","3"),("aralik","2"),("chime","1"))

def jobs():
    result=[]
    for method,power in METHODS:
        pt.check_job(method,power)
        for scene in ("stripe","bare"):
            result.append((method,power,scene,method+"_"+scene))
    bb.jobs_checked(result)
    return result

def preflight(model,trial,create):
    check(model in g.MODELS and trial in ("a","b"),"unknown model/trial")
    name="recipient42_"+model+trial
    trial_jobs=jobs()
    out,env,info=bb.preflight(LAB,name,model,trial_jobs,create)
    root=pt.OUT/name/"assets"
    check(str(out/"assets")==info["argv"][1],"stock preflight")
    proof=(pt.prepare if create else pt.verify)(root,model)
    check(proof["weight_sha256"]==info["weight"],"network weights")
    info.update(overlay=proof,stock_root=info["argv"][1])
    info["argv"][1]=str(root)
    return out,env,info,root

def run(model,trial,execute):
    out,env,info,root=preflight(model,trial,execute)
    log=out/"run.log"
    if execute:
        w.save(out/"launch.json",info)
        with log.open("xb") as f,pt.watch(root) as opened:
            rc=subprocess.run(["stdbuf","-oL","-eL",*info["argv"]],cwd=out,env=env,
                              stdout=f,stderr=subprocess.STDOUT).returncode
        w.save(out/"opened.json", opened)
        with (out/"status").open("x") as f:
            f.write(str(rc)+"\n")
        check(preflight(model,trial,False)[2]==info,"postflight")
    check(g.load(out/"launch.json")==info,"launch changed")
    measurements=bb.validate_log(log.read_text(),int((out/"status").read_text()),model,jobs())
    opened=g.load(out/"opened.json")
    selection=pt.selection(opened,env,model)
    blocks={}
    for (method,power,scene,key),(rows,_) in zip(jobs(),measurements,strict=True):
        blocks[key]=dict(method=method,power=power,scene=scene,**bb.raw_info(out/(key+".rgba"),rows))
    record=dict(model=model,trial=trial,launch=info,log_sha256=b.sha(log),
                opened=opened,selection=selection,blocks=blocks)
    if execute:
        w.save(out/"record.json",record)
    check(g.load(out/"record.json")==record,"record changed")
    return out,record

def check_pair(a,b):
    (p,one),(q,two)=a,b
    check(p!=q and (one['trial'],two['trial'])==('a','b'),"independent trials")
    for key in ('model','selection','blocks'):
        check(one[key]==two[key],"different "+key)
    for key in ("binary","model","pairs","weight","driver","env","jobs","overlay"):
        check(one["launch"][key]==two["launch"][key],"different runtime "+key)
    for label in one['blocks']:
        x,y=(folder/(label+".rgba") for folder in (p,q))
        check(not x.samefile(y) and filecmp.cmp(x,y,shallow=False),"repeat pixels")
    return dict(first=one,second=two)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("model",choices=g.MODELS)
    p.add_argument("trial",choices=("a","b","verify"))
    p.add_argument("--execute",action="store_true")
    args=p.parse_args()
    if args.trial=="verify":
        check(not args.execute,"no implicit launch")
        record=check_pair(*[run(args.model,t,False) for t in "ab"])
        w.save(HERE/(args.model+"-pilot.json"),record)
        print(args.model,"two independent trials matched")
    else:
        _,rec=run(args.model,args.trial,args.execute)
        print(json.dumps(rec["selection"]))
