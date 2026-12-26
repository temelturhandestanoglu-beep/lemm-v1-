"""Validate internal controls and the stored baseline without any candidate module."""
import sys,json,hashlib
from pathlib import Path
import holdout as h
import numpy as np
def main():
    src=Path(__file__).resolve().parent
    d=json.loads((src/'previous.json').read_text())
    assert hashlib.sha256((src/'holdout.py').read_bytes()).hexdigest()==d['hash']['holdout']
    assert len(d['snapshots'])==168 and len(d['clips'])==12 and d['motion_steps']==576
    assert d['rois']=={'point':15,'strip':123,'patch':1161}
    x=h.material('ripple',0,0)
    for op in h.OPERATORS:
        raw,target=h.edits(x,op)
        for slot in (0,1):
            a,b=h.pair(x,op,slot,raw[1-slot])
            np.testing.assert_allclose(h.f(b,op),target,rtol=0,atol=1e-13)
    for r in d['snapshots']:
        for j in r['metrics'].values():
            assert j['far_peak']<1e-11
        assert r['metrics']['v3']['halo']==0
        if r['state']=='marked':
            assert r['metrics']['both']==r['metrics']['v3']
    s=d['summary']
    assert s['patch_B_hidden']['inside']==s['patch_B_rim']['inside']
    assert s['point_B_hidden']['halo']['raw']['mean']>0
    for m in ('v3','both','raw','blend'):
        assert s['motion_fixed']['temporal'][m]['max'] < 1e-10
    for m in ('v3','raw','blend'):
        assert s['motion_integer']['temporal'][m]['max'] < 1e-10
    print('PASS. Paired-input, area, halo, metadata, rest and exact-motion controls.')
if __name__=='__main__':main()
