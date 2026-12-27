"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","jointmodel.py"),("'flux','orient','split','equal'","'plane','facet','rivet','relief'"),
            ('transfer_residual.json','transfer_jointfit.json'),("'residualtransfer.py',","'residualtransfer.py','jointtransfer.py','jointfit.py','evidence/jointweights.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
