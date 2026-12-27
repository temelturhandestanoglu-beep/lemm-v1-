"""Two trained colour laws, each with and without the signed projection of the residual."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
PAIRS=(('hazel','holly'),('aspen','rowan'))
KEYS=('short','broad')
PLAN={n:(k,bool(i))for pair,k in zip(PAIRS,KEYS)for i,n in enumerate(pair)}
SELECT={n:k for n,(k,_) in PLAN.items()}
buf=(D/'evidence/boughfit.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='ba5c25e4bed93d257f5bc0ec9d40ed24c249bd3ca4c3d4ea5bba1c5ec7d5013d'
a=json.loads(buf)
b=json.loads((D/'evidence/branchfit.json').read_text())
assert a['tiles']==b['tiles']==96 and a['phase']==b['phase']==0
assert b['freeze']['selected']=='broad'
rows=(a['trials']['slope/12'][-1],b['trials']['broad'][-1])
assert all(r['passed'] for r in rows)
W={k:r['weights']for k,r in zip(KEYS,rows)}
assert hashlib.sha256(json.dumps(W['broad']).encode()).hexdigest()=='b940571bedb174ad7ae2102341b576a36edfed4d3c9c62b5c9fb7f9e020fdada'
assert [len(W[k])for k in KEYS]==[18,28]
assert all(k*8192==round(k*8192)for w in W.values()for k in w)
assert all(0.<=k<=1. for w in W.values()for k in w[-6:])
