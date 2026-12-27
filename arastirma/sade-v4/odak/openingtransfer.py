"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","openingmodel.py"),("'flux','orient','split','equal'","'joint','radial','collar','rebuild'"),
            ('transfer_residual.json','transfer_opening.json'),("'residualtransfer.py',","'residualtransfer.py','openingtransfer.py','residualmodel.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
