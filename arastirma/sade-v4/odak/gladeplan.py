"""Frozen choices before opening any held-out measurements."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
buf=(D/'evidence/gladepair.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='b8bcd65189b91d7234e52b610067b9f2ba0c45d09bb0910878597d24c08471af'
fit=json.loads(buf)
assert fit['phase']==0 and fit['tiles']==96
PAIRS=(('ash','birch'),('beech','maple'))
KEYS=('joint/7.46','balance/7.43')
PLAN={n:(key,bool(i))for pair,key in zip(PAIRS,KEYS,strict=True)for i,n in enumerate(pair)}
SELECT={k:v[0] for k,v in PLAN.items()}
W={}
for key in KEYS:
    row=fit['experiments'][key]['history'][-1]
    assert row['passed'] and min(row['slack'])>=0.
    w=row['weights']
    assert len(w)==(20 if key.startswith("joint/") else 22) and all(k*8192==round(k*8192)for k in w)
    W[key]=w
