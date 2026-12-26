"""Summarize the pan logs. Uncovered RMS is never averaged over empty masks."""
from pathlib import Path
from statistics import mean
import math,json
here=Path(__file__).resolve().parent
ids=('V3','raw','blend','axis','soft')
speeds=(.125,.25,.375,.5,.625,.75,1.,2.)
cols='fg bg temporal stop during distance band control opened count n'.split()
def read():
    rows={v:{} for v in ids}
    for n in ['base','alt']:
        p=(here/'evidence'/f'pan-{n}.txt').read_text().splitlines()
        assert p[0]=='PSTART '+n and len(p)==42 and p[-1]=='PDONE 1056 frames'
        for ln in p[1:-1]:
            tag,s,m,*data=ln.split()
            k=(n,float(s))
            assert tag=='PROW' and k[1] in speeds and k not in rows[m]
            z=dict(zip(cols,map(float,data),strict=True))
            assert all(math.isfinite(v) and v>=0 for v in z.values()) and z['count']<=z['n']
            if m=='V3':assert not z['fg'] and not z['bg']
            else:assert z['fg'] and z['bg']
            if z['n']==0:
                assert k[1]<.25
                z['opened']=None
            z['area']=100*z['count']/z['n'] if z['n'] else None
            rows[m][k]=z
    for m,d in rows.items():
        assert len(d)==16
        assert all(z['n']==rows['V3'][k]['n'] for k,z in d.items())
    return rows
def summary(rows,scope):
    sets=[k for k in rows['V3'] if scope=='all' or (k[1]<1)==(scope=='fractional')]
    s={}
    for key in ('temporal','stop','during','distance','band','control','opened','area'):
        keys=[k for k in sets if rows['V3'][k][key]!=None]
        s[key]={'count':len(keys)}
        for m,r in rows.items():
            vals=[r[k][key] for k in keys]
            s[key][m]=dict(mean=mean(vals),maximum=max(vals),above_v3=sum(r[k][key]>rows['V3'][k][key] for k in keys),
                            below_raw=sum(r[k][key]<rows['raw'][k][key] for k in keys))
    return s
if __name__=='__main__':
    r=read()
    out={s:summary(r,s) for s in ['fractional','integer','all']}
    for k,z in out['fractional'].items():
        print(k,z['count'],*[m+' '+format(z[m]['mean'],'.5f')+'/'+str(z[m]['above_v3']) for m in ids])
    (here/'evidence/pan.json').write_text(json.dumps(out,allow_nan=False,indent=2)+'\n')
