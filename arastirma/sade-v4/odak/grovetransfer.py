"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','grovemodel.py'),("'flux','orient','split','equal'","'reed','willow','larch','alder'"),
            ('transfer_residual.json','transfer_grove.json'),
            ("'residualtransfer.py',","'residualtransfer.py','grovetransfer.py','groveplan.py','nullplan.py','evidence/sensitivity.json','evidence/sparsegrey.json','GROVE-PLAN.md','supportmodel.py','supportplan.py','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
