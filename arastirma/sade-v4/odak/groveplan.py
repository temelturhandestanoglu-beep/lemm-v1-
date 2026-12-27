"""Locked phase-zero coefficients. The order is the one used in the original fits."""
from pathlib import Path
import hashlib,json

D=Path(__file__).resolve().parent
buf=(D/'evidence/sparsegrey.json').read_bytes()
assert hashlib.sha256(buf).hexdigest()=='e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a'
fit=json.loads(buf)
assert fit['phase']==0 and fit['tiles']==96
PLAN={'reed':(8,False),'willow':(8,True),'larch':(16,False),'alder':(16,True)}
ACTIVE='m0 m1 b_plain_g b_curve_b m13 m21 b_soft_r b_dark_g s_root4 s_clip64 b_min s_hinge t_curve_b s_soft_b a_dark_b b_root4'.split()
W={}
for width in (8,16):
    for level in ('7.46','7.38'):
        row=fit['methods'][f'free/{width}/{level}']['attempts'][-1]
        assert row['passed'] and min(row['slack'])>=0 and row['active']==ACTIVE[:width]
    W[width]=row['weights']
    assert len(W[width])==width+1 and all(k*8192==round(k*8192) for k in W[width])
