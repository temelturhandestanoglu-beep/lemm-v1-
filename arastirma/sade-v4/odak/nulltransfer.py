"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","nullmodel.py"),("'flux','orient','split','equal'","'basalt','lumen','helium','horizon'"),
            ('transfer_residual.json','transfer_nullspace.json'),("'residualtransfer.py',","'residualtransfer.py','nulltransfer.py','bandmodel.py','bandplan.py','nullplan.py','evidence/sensitivity.json','transportfit.py','bandbasis.py','bandfit.py','tonaltrain.py','evidence/bandfit.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
