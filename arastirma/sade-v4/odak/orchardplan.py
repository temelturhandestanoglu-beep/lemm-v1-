"""Two fixed fits on the same 96 training tiles. No evaluation data needed."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
PAIRS=(('olive','cherry'),('plum','quince'))
KEYS=('single','fork')
PLAN={n:(key,bool(i))for pair,key in zip(PAIRS,KEYS)for i,n in enumerate(pair)}
SELECT={n:k for n,(k,_) in PLAN.items()}
buf=(D/'evidence/regiontail.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='3b62044a243ae06e759509b55b41d33a8f5340d15e3c4c23f21cd3cb170961c4'
a=json.loads(buf)
assert a['phase']==0 and len(a['terms'])==16
rows=(a['trials']['single/0'][-1],a['trials']['fork/1'][-1])
assert all(r['passed'] for r in rows)
W={k:r['w'] for k,r in zip(KEYS,rows)}
assert [len(W[k])for k in KEYS]==[22,28]
assert all(k*8192==round(k*8192)for w in W.values()for k in w)
assert all(0.<=k<=1. for w in W.values()for k in w[16:])
