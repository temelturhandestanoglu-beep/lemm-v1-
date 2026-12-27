"""Freeze the two training-only solutions and two treatments of common motion."""
import json,hashlib
from pathlib import Path
data=(Path(__file__).resolve().parent/'evidence/spectrumfit.json').read_bytes()
assert hashlib.sha256(data).hexdigest()=='3cbbb58714e62807e88358976b65080aa983bb412adefa2573cf64c9878952a1'
fit=json.loads(data)
assert fit['chosen']=={'32':'7.46','44':'7.34'} and fit['tiles']==96
W={}
for dim,limit in fit['chosen'].items():
    row=fit['history'][dim][limit][-1]
    assert row['passed'] and len(row['weights'])==int(dim)
    W[int(dim)]=row['weights']
PLAN={'prizm':(32,False),'amber':(44,False),'iris':(32,True),'topaz':(44,True)}
