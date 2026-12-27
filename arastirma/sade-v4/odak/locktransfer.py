"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','lockmodel.py'),("'flux','orient','split','equal'","'flint','slate','jasper','chert'"),
            ('transfer_residual.json','transfer_lock.json'),
            ("'residualtransfer.py',","'residualtransfer.py','locktransfer.py','lockplan.py','nullplan.py','evidence/sensitivity.json','evidence/lockfit.json','lockops.py','supportmodel.py','supportplan.py','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
