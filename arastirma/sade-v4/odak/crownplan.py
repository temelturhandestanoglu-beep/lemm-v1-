"""Frozen choices before opening any held-out measurements."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
buf=(D/'evidence/crownfit.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='d7692cde53ad18c44cff0ccc1d068fbb5852d7e4df0ee943d4967d15aa944339'
fit=json.loads(buf)
assert fit['phase']==0 and fit['tiles']==96
PAIRS=(('elm','cedar'),('pine','spruce'))
KEYS=('peak/7.46','peak/7.38')
PLAN={n:(key,bool(i))for pair,key in zip(PAIRS,KEYS,strict=True)for i,n in enumerate(pair)}
SELECT={k:v[0] for k,v in PLAN.items()}
W={}
for key in KEYS:
    row=fit['experiments'][key]['history'][-1]
    assert row['passed'] and min(row['slack'])>=0.
    w=row['weights']
    assert len(w)==21 and min(w[16:])>=0 and all(k*8192==round(k*8192)for k in w)
    W[key]=w
