"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','boughmodel.py'),("'flux','orient','split','equal'","'hazel','holly','aspen','rowan'"),
            ('transfer_residual.json','transfer_bough.json'),
            ("'residualtransfer.py',","'residualtransfer.py','boughtransfer.py','boughplan.py','nullplan.py','evidence/sensitivity.json','evidence/boughfit.json','evidence/branchfit.json','BOUGH-PLAN.md','supportmodel.py','supportplan.py','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
