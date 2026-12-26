"""Evaluate NVIDIA distance without silently treating a Sade strength as a native preset."""
import argparse
import json
from pathlib import Path
import numpy as np
from compare import MATCH, comparable, compare, read_png, registration, require

def validate(a,b,c,d):
    # Isolate backend effect, method effect, and research delta in three comparisons.
    comparable(a,b)
    comparable(b,c)
    comparable(c,d)
    require(a['network']=='ngx' and a['method']=='single','native anchor')
    require(b['network'] in ('standard','optimized') and b['method']=='single','Mochi anchor')
    require(b['network']==c['network']==d['network'],'different AMD networks')
    require(c['method'].startswith('v3-') and d['method']=='v4-'+c['method'][-1],'wrong Sade generation')

def compute(paths,roi=None):
    desc=[json.loads(p.read_text(encoding='utf-8')) for p in paths]
    validate(*desc)
    images=[read_png(p.parent/d['png'],(d['width'],d['height']),d['png_sha256']) for p,d in zip(paths,desc)]
    ngx,mochi,v3,v4=images
    # Direct cross-method distances are target distances. They do not isolate backend differences.
    registration(mochi,v3); registration(v3,v4)
    common={k:desc[0][k] for k in MATCH}
    common.update(network=desc[1]['network'],power=int(desc[-1]['method'][-1]))
    blocks={}
    for label,field in [('single',mochi),('v3',v3),('v4',v4)]:
        blocks[label]=compare(ngx,field,dict(roi=roi) if roi else {})
    def l1(x,y):
        return abs(x.astype(np.int16)-y).sum(dtype=np.int64)
    return dict(common=common,outputs=[d['png_sha256'] for d in desc],against_native=blocks,
                changed_channels=int(np.count_nonzero(v3!=v4)),
                l1_delta_codes=int(l1(v4,ngx)-l1(v3,ngx)),
                versus_single_codes=int(l1(v4,ngx)-l1(mochi,ngx))), [
        z.astype(np.int16)-ngx for z in [mochi,v3,v4]]

def scan(path):
    # One continuous take. Start a new file on cuts, resets and input format changes.
    spec=json.loads(path.read_text(encoding='utf-8'))
    rows=spec['frames']
    require(type(rows) is list and len(rows)>=2,'expected a sequence')
    records=[]; previous=None
    for row in rows:
        require(isinstance(row,list) and len(row)==4,'expected ngx, single, V3, V4')
        rec,r=compute([path.parent/item for item in row],spec.get('roi'))
        now=rec['common']
        if previous is not None:
            old=records[-1]['common']
            require(now['frame']==old['frame']+1,'non-consecutive')
            for k in ('scene','width','height','network','power','settings','family','stage','history'):
                require(now[k]==old[k],'different take or profile: '+k)
            # Residual frame differences in screen space. No claim of ghost localization.
            rec['residual_change']=[float(np.mean(abs(x-y))) for x,y in zip(r,previous)]
        records.append(rec)
        previous=r
    return dict(frames=records,worse_than_v3=sum(m['l1_delta_codes']>0 for m in records),
                worse_than_single=sum(m['versus_single_codes']>0 for m in records),
                changed_channels=sum(m['changed_channels'] for m in records),
                temporal_worse=sum(m['residual_change'][2]>m['residual_change'][1] for m in records[1:]))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('manifest',type=Path)
    print(json.dumps(scan(p.parse_args().manifest),allow_nan=False,indent=1))
