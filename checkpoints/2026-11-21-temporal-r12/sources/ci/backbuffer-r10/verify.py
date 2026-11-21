#!/usr/bin/env python3
"""R10 dynamic-scene evidence gate: imports the unchanged R9/R7 lifecycle oracles."""
import argparse,copy,hashlib,importlib.util,json
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]/"backbuffer-r9"/"verify.py"
spec=importlib.util.spec_from_file_location("r9_oracle",BASE)
r9=importlib.util.module_from_spec(spec);spec.loader.exec_module(r9)
def need(ok,what):
    if not ok:raise ValueError(what)
def validate(s,rows):
    need(type(s)==dict and s.get("schema")=="Lemmylevni.BackbufferR10.1","schema")
    need(s.get("realTextureUpload") is True and s.get("movingSpriteOcclusionHUD") is True,"scene scope")
    for k in ("sceneFrames","uploadedVerifiedPixels"):
        need(type(s.get(k)) is int and s[k]>=0,"scene integer "+k)
    need(s["sceneFrames"]==s.get("backbufferPixels")==s.get("presents"),"scene/Presents mismatch")
    need(s["uploadedVerifiedPixels"]==s.get("verifiedPixels"),"scene coverage")
    original=dict(s);original["schema"]="Lemmylevni.BackbufferR9.1"
    answer=r9.validate(original,rows)
    answer["sceneFrames"]=s["sceneFrames"]
    answer["gpuUploadVerifiedPixels"]=s["uploadedVerifiedPixels"]
    answer["onScreenDisplayed"]=False
    return answer
def fixture():
    s,rows=r9.r7.synthetic()
    last={};out=[]
    for row in rows:
        key=(row["chain"],row["gen"])
        if row["op"]=="open":last[key]=0
        if row["op"]=="present":
            last[key]+=1
            x=dict(row);x["op"]="fence";x["submitted"]+=last[key];x["completed"]=x["submitted"]
            out.append(x)
            y=dict(x);y["op"]="backbuffer-pixel";out.append(y)
        x=dict(row);x["submitted"]+=last[key];x["completed"]+=last[key];out.append(x)
    for i,row in enumerate(out,1):row["seq"]=i
    area=sum(x["width"]*x["height"] for x in out if x["op"]=="backbuffer-pixel")
    n=s["presentsA"]+s["presentsB"]
    s.update(schema="Lemmylevni.BackbufferR10.1",
        actualSwapchainBackbuffer=True,fullFrameReadback=True,onScreenDisplayed=False,
        privateModel=False,rx9070xt=False,backbufferPixels=n,presents=n,
        verifiedPixels=area,sceneFrames=n,uploadedVerifiedPixels=area,
        realTextureUpload=True,movingSpriteOcclusionHUD=True,
        resizes=s["resizeA"]+s["resizeB"],bAfterA=s["afterA"],events=len(out))
    return s,out
def selftest():
    r9.selftest() # preserves R9's 12 original negative mutations
    s,rows=fixture();validate(s,rows)
    mutants=[
        ("texture upload fabricated",lambda x:x.update(realTextureUpload=False)),
        ("motion fabricated",lambda x:x.update(movingSpriteOcclusionHUD=False)),
        ("scene frame short",lambda x:x.update(sceneFrames=x["sceneFrames"]-1)),
        ("scene frame inflated",lambda x:x.update(sceneFrames=x["sceneFrames"]+1)),
        ("pixel coverage short",lambda x:x.update(uploadedVerifiedPixels=x["uploadedVerifiedPixels"]-1)),
        ("pixel coverage inflated",lambda x:x.update(uploadedVerifiedPixels=x["uploadedVerifiedPixels"]+1)),
        ("physical display false claim",lambda x:x.update(onScreenDisplayed=True)),
        ("model false claim",lambda x:x.update(privateModel=True)),
    ]
    for name,mutate in mutants:
        a,b=copy.deepcopy((s,rows));mutate(a)
        try:validate(a,b)
        except (ValueError,KeyError):pass
        else:raise AssertionError("R10 accepted mutation "+name)
    print("R10 positive + 8/8 scene mutations rejected; inherited 12/12 R9 mutations")
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--summary",type=Path);p.add_argument("--events",type=Path);a=p.parse_args()
    if a.self_test:return selftest()
    need(a.summary and a.events,"missing path")
    raw=a.events.read_bytes()
    s=json.loads(a.summary.read_text(encoding="utf-8-sig"))
    rows=[json.loads(x) for x in raw.splitlines()]
    r=validate(s,rows);r["events_sha256"]=hashlib.sha256(raw).hexdigest()
    print(json.dumps(r,sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("R10_VERIFY_REJECTED",repr(e));raise SystemExit(17)
