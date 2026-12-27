"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","flowmodel.py"),("'flux','orient','split','equal'","'drift','traverse','axial','margin'"),
            ('transfer_residual.json','transfer_flow.json'),("'residualtransfer.py',","'residualtransfer.py','flowtransfer.py','transportfit.py','agreementfit.py','tonaltrain.py','evidence/agreementfit.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
