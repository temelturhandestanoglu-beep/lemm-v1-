"""Frozen coefficients trained on phase zero only. No per-style selection."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
buf=(D/'evidence/lockfit.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='4f9dd5596002058708d7da8a24fb0b37c3c2fcc43bbb2c6f9f317cb789f15538'
fit=json.loads(buf)
IDS=fit['ids']
PLAN={'flint':('pooled',False),'slate':('pooled',True),'jasper':('relative',False),'chert':('relative',True)}
W={}
for mode,key in fit['chosen'].items():
    rec=fit['history'][mode][key][-1]
    assert rec['passed'] and key=='7.38'
    weights=[0.]*44
    for j,k in zip(IDS,rec['weights'],strict=True):
        assert k*8192==round(k*8192)
        weights[j]=k
    W[mode]=weights
