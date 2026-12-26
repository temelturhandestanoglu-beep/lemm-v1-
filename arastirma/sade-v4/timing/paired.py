"""Offline screen for matched measurements. No timer, input hook or game changes."""
import csv
import json
import math
import statistics
import sys
from collections import defaultdict

KEYS='gpu driver build scene model power resolution fg cap controls'.split()
TIMES='render_ms present_ms input_to_light_ms'.split()
HEADER=['round','leg',*KEYS,'frame',*TIMES]
LEGS=('v3a','v4','v3b')
def need(ok,why):
    if not ok: raise ValueError(why)
def quant(a,q):
    return sorted(a)[math.ceil(len(a)*q)-1]
def stats(table):
    src,screen,lat=table
    def low(a):
        return 1000/statistics.mean(sorted(a,reverse=True)[:math.ceil(len(a)/100)])
    def tail(x):return quant(x,.99)
    return dict(render_fps=1000/statistics.mean(src),render_low_1=low(src),
                present_fps=1000/statistics.mean(screen),present_low_1=low(screen),
                render_p95=quant(src,.95),render_p99=tail(src),
                present_p95=quant(screen,.95),present_p99=tail(screen),
                latency_median=statistics.median(lat),latency_p95=quant(lat,.95),latency_p99=tail(lat))
def analyze(stream):
    reader=csv.DictReader(stream)
    need(reader.fieldnames==HEADER,'schema')
    blocks=defaultdict(lambda:[[],[],[]])
    settings=None
    for row in reader:
        need(None not in row and all(v is not None for v in row.values()) and all(row[k].strip() for k in HEADER if k not in TIMES),'missing or extra values')
        key=tuple(row[k] for k in KEYS)
        if settings is None:settings=key
        need(settings==key,'mismatched hardware, content, method settings or base build')
        need(row['power'] in ('1.00','2.00','3.00') and row['leg'] in LEGS,'unexpected leg or strength')
        idx=int(row['round']); need(idx>0,'round')
        block=blocks[idx,row['leg']]
        j=int(row['frame'])
        need(j==max(map(len,block)),'duplicate, missing or unordered sample')
        need(any(row[name] for name in TIMES),'blank sample')
        for seq,name in zip(block,TIMES):
            if row[name]:
                need(len(seq)==j,'gap inside a measurement stream')
                value=float(row[name])
                need(math.isfinite(value) and value>0,'nonpositive measurement')
                seq.append(value)
    rounds=sorted({i for i,l in blocks})
    need(len(rounds)>=3 and rounds==list(range(1,len(rounds)+1)),'at least three complete rounds')
    need(len(blocks)==3*len(rounds),'incomplete triplet')
    for t in blocks.values():
        need(min(len(t[0]),len(t[1]))>=1000 and len(t[2])>=100,
             'require 1000 frame intervals per stream and 100 latency samples')
    out=[]
    for i in rounds:
        a,v,b=[stats(blocks[i,leg]) for leg in LEGS]
        bad=[];uncertain=[]
        for k,val in v.items():
            fps='_fps' in k or '_low_' in k
            sign=1 if fps else -1
            x,y=sorted((a[k]*sign,b[k]*sign))
            if sign*val<x:bad.append(k)
            elif sign*val<y:uncertain.append(k)
        out.append(dict(round=i,v3a=a,v4=v,v3b=b,worse_than_both=bad,between_controls=uncertain))
    result='regression_observed' if any(t['worse_than_both'] for t in out) else (
        'inconclusive' if any(t['between_controls'] for t in out) else 'no_observed_loss_in_sample')
    return dict(status=result,metadata=dict(zip(KEYS,settings)),samples={f'{i}-{l}':list(map(len,t)) for (i,l),t in blocks.items()},comparisons=out)
if __name__=='__main__':
    with open(sys.argv[1],encoding='utf-8-sig',newline='') as f:
        print(json.dumps(analyze(f),indent=2,allow_nan=False))
