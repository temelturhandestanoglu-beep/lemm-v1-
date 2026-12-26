"""Verify the 22 x 5 readback markers emitted with reversal.inc and SADE_LIGHT_AGES."""
import json, math, sys
from pathlib import Path
from statistics import mean
COLS='paths first last fade grow cross away tv back monotone turned flipped reborn late reborn2 away2 away3 away4 away5 away6'.split()
def check(path):
    rows={k:{} for k in ('AROW','RROW','AAGE')}
    for line in Path(path).read_text().splitlines():
        if not line.startswith(('AROW ','RROW ','AAGE ')):continue
        key,s,g,m,*values=line.split()
        k=s,g,m
        assert k not in rows[key]
        d=rows[key][k]=list(map(float,values))
        assert all(math.isfinite(v) and v>=0 for v in d)
    a,b,r=rows['AROW'],rows['AAGE'],rows['RROW']
    assert len(r)==110 and r.keys()==a.keys()==b.keys()
    groups={}
    for (s,g,m),v in r.items():
        k=s,g,m
        ar=a[k];age=b[k]
        assert len(age)==6 and len(ar)==20
        z=dict(zip(COLS,v,strict=True))
        assert z['paths']==3*ar[2]>0
        def near(x,y):assert abs(x-y)<1e-10,(path,k,x,y)
        near(z['first'],ar[3]);near(z['first'],age[0]);near(z['last'],age[-1])
        near(mean(age),ar[5]);near(z['away'],z['grow']+z['cross'])
        near(z['fade']-z['grow'],(z['first']-z['last'])/5)
        near(z['tv'],z['fade']+z['grow']+2*z['cross'])
        near(z['away'],mean(v[-5:]))
        assert z['back']<=z['away']+1e-10 and z['tv']<=ar[11]+1e-10
        for i in range(5):
            assert z['away'+str(i+2)]>=age[i+1]-age[i]-1e-10
        for col in COLS[9:15]:
            assert z[col]<=1
            near(round(z[col]*z['paths'])/z['paths'],z[col])
        for col in ('reborn','reborn2','flipped','late'):
            assert z['monotone']+z[col]<=1+1e-10
        for col in ('reborn','reborn2'):
            assert z[col]<=z['turned']+z['flipped']+1e-10
        scope='walk' if g.startswith('walk') else 'light'
        for group in (scope,s+'_'+scope,g):
            groups.setdefault(group,{}).setdefault(m,[]).append(z)
    out={}
    for key,methods in groups.items():
        assert len(methods)==5
        out[key]={m:{c:mean(row[c] for row in table) for c in COLS[1:]}
                  for m,table in methods.items()}
    return out
if __name__=='__main__':
    assert len(sys.argv)>1
    print(json.dumps({str(f):check(f) for f in sys.argv[1:]},allow_nan=False,indent=2))
