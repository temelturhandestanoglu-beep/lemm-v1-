#!/usr/bin/env python3
"""R12: two SRV inputs, independent temporal midpoint, inherited R11-R7 oracle.
The source-pair trace is scoped to the synthetic fixture; no NeuralHub or AMD claim.
"""
import argparse,copy,hashlib,importlib.util,json
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]/"backbuffer-r11"/"verify.py"
spec=importlib.util.spec_from_file_location("r11_oracle",BASE)
r11=importlib.util.module_from_spec(spec);spec.loader.exec_module(r11)
def need(ok,reason):
    if not ok:raise ValueError(reason)
def validate(summary,rows):
    need(type(summary) is dict and summary.get("schema")=="Lemmylevni.TemporalR12.1","R12 schema")
    for key in ("twoSourceSRV","temporalHalfBlend"):
        need(summary.get(key) is True,"missing source-pair scope "+key)
    need(type(summary.get("sourcePairs")) is int and summary["sourcePairs"]>0 and
         summary["sourcePairs"]==summary.get("gpuDispatches"),"pair/dispatch count")
    filtered=[];input_count=0;dispatches=0
    for i,row in enumerate(rows):
        op=row.get("op")
        if op in ("temporal-input-prev","temporal-input-next"):
            input_count+=1
            continue
        if op=="compute-dispatch":
            need(i>=3 and i+2<len(rows),"temporal source event boundary")
            prev,next_frame=rows[i-2],rows[i-1]
            need(rows[i-3].get("op")=="fence" and
                 prev.get("op")=="temporal-input-prev" and
                 next_frame.get("op")=="temporal-input-next" and
                 rows[i+1].get("op")=="backbuffer-pixel" and
                 rows[i+2].get("op")=="present","input pair GPU fence/present order")
            need(type(row.get("cycle")) is int and row["cycle"]>0,"input cycle")
            need(prev.get("cycle")==row["cycle"]-1 and
                 next_frame.get("cycle")==row["cycle"]+1,"source temporal age")
            for src in (prev,next_frame):
                need(all(src.get(k)==row.get(k) for k in
                         ("chain","gen","queue","width","height","submitted","completed")),
                     "cross-chain/cross-generation/stale-fence source")
                need(src.get("completed",0)>=src.get("submitted",0)>0,
                     "source still in flight")
            dispatches+=1
        filtered.append(dict(row))
    need(dispatches==summary["sourcePairs"] and input_count==dispatches*2,
         "temporal input event count")
    for i,row in enumerate(filtered,1):row["seq"]=i
    inherited=dict(summary)
    inherited.update(schema="Lemmylevni.BackbufferR11.1",events=len(filtered))
    result=r11.validate(inherited,filtered)
    result.update(twoSourceSRV=True,temporalHalfBlend=True,sourcePairs=dispatches,
                  privateNeuralHub=False,onScreenDisplayed=False)
    return result
def fixture():
    s,rows=r11.fixture();out=[]
    for row in rows:
        if row.get("op")=="compute-dispatch":
            a=dict(row);a.update(op="temporal-input-prev",cycle=row["cycle"]-1)
            b=dict(row);b.update(op="temporal-input-next",cycle=row["cycle"]+1)
            out.extend((a,b))
        out.append(dict(row))
    for i,row in enumerate(out,1):row["seq"]=i
    s.update(schema="Lemmylevni.TemporalR12.1",twoSourceSRV=True,
             temporalHalfBlend=True,sourcePairs=s["gpuDispatches"],events=len(out))
    return s,out
def selftest():
    r11.selftest()
    s,rows=fixture();validate(s,rows)
    mutations=[
      ("false SRV flag","summary",lambda v:v.update(twoSourceSRV=False)),
      ("false blend flag","summary",lambda v:v.update(temporalHalfBlend=False)),
      ("forged source pair count","summary",lambda v:v.update(sourcePairs=v["sourcePairs"]+1)),
      ("missing previous source","rows",lambda v:v.pop(next(i for i,e in enumerate(v) if e.get("op")=="temporal-input-prev"))),
      ("missing next source","rows",lambda v:v.pop(next(i for i,e in enumerate(v) if e.get("op")=="temporal-input-next"))),
      ("reversed source roles","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-next").update(op="temporal-input-prev")),
      ("stale next source age","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-next").update(cycle=99)),
      ("wrong previous queue","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-prev").update(queue=99)),
      ("wrong next generation","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-next").update(gen=99)),
      ("unfinished previous source fence","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-prev").update(completed=0)),
      ("duplicated previous input","rows",lambda v:v.insert(next(i for i,e in enumerate(v) if e.get("op")=="temporal-input-prev"),dict(next(e for e in v if e.get("op")=="temporal-input-prev")))),
      ("temporal cross-chain","rows",lambda v:next(e for e in v if e.get("op")=="temporal-input-next").update(chain="Z")),
    ]
    for name,place,fn in mutations:
        a,b=copy.deepcopy((s,rows));fn(a if place=="summary" else b)
        try:validate(a,b)
        except (ValueError,KeyError,IndexError):pass
        else:raise AssertionError("R12 verifier wrongly accepted "+name)
    print("R12 positive, %d/%d adversarial mutants rejected, inherited R11/R10/R9/R7"%(len(mutations),len(mutations)))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--summary",type=Path);parser.add_argument("--events",type=Path)
    a=parser.parse_args()
    if a.self_test:return selftest()
    need(a.summary is not None and a.events is not None,"missing evidence")
    data=a.events.read_bytes()
    summary=json.loads(a.summary.read_text(encoding="utf-8-sig"))
    rows=[json.loads(row) for row in data.splitlines()]
    result=validate(summary,rows);result["events_sha256"]=hashlib.sha256(data).hexdigest()
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("R12_VERIFY_REJECTED",repr(e));raise SystemExit(17)
