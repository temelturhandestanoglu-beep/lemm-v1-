"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','glademodel.py'),("'flux','orient','split','equal'","'ash','birch','beech','maple'"),
            ('transfer_residual.json','transfer_glade.json'),
            ("'residualtransfer.py',","'residualtransfer.py','gladetransfer.py','gladeplan.py','nullplan.py','evidence/sensitivity.json','evidence/gladepair.json','GLADE-PLAN.md','supportmodel.py','supportplan.py','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
