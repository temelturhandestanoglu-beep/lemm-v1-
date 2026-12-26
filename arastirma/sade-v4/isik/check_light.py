"""Verify dimensions, case counts and algebraic controls in a light.py capture."""
from pathlib import Path
import hashlib,json,sys
import numpy as np

p=Path(sys.argv[1] if len(sys.argv)>1 else 'light.json')
d=json.loads(p.read_text())
assert d['hash']['light']==hashlib.sha256(Path(__file__).with_name('light.py').read_bytes()).hexdigest()
assert d['methods'][:3]==['v3','hybrid','xgate']
assert d['counts']==dict(streams=44,stream_steps=1760,stream_scored=1408,
                        history_pairs=40,history_steps=1120,history_diffs=240)
assert len(d['series'])==11 and len(d['history'])==5
for kind in ('series','history'):
    for scene,runs in d[kind].items():
        assert len(runs)==(2 if kind=='series' else 4)
        for row in runs.values():
            for name,values in row.items():
                n=(32 if name=='phase' else 64) if kind=='series' else (12 if name=='six' else 2 if name.startswith('frame') else 1)
                assert values['n']==n
                rms,frame,peak=np.array([values[k] for k in ('rms','max_frame','peak')])
                assert len(rms)==len(d['methods']) and np.isfinite(peak).all()
                assert np.all((rms>=0)&(rms<=frame+1e-10)&(frame<=peak+1e-10))
                if kind=='history':
                    i=0 if scene in ('dark','low') else 1 if scene in ('high','lit') else 2
                    assert abs(rms[i]-rms[2])<1e-10
                if kind=='series' and scene in ('dark','lit'):
                    i=0 if scene=='dark' else 1
                    assert abs(rms[i]-rms[2])<1e-10
            if kind=='history':
                mse=np.mean([np.square(row['frame'+str(j)]['rms']) for j in range(6)],axis=0)
                np.testing.assert_allclose(mse,np.square(row['six']['rms']),atol=1e-10)
                for j in range(2,6):assert max(row['frame'+str(j)]['peak'][:3])<1e-10
        for key in next(iter(runs.values())):
            np.testing.assert_allclose(d['mean_'+kind][scene][key],
                np.mean([r[key]['rms'] for r in runs.values()],0),atol=1e-10,rtol=0)
print('PASS',p,d['methods'])
