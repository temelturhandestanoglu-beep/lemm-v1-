"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","bandmodel.py"),("'flux','orient','split','equal'","'sector','canal','ellipse','quartz'"),
            ('transfer_residual.json','transfer_band.json'),("'residualtransfer.py',","'residualtransfer.py','bandtransfer.py','transportfit.py','bandbasis.py','bandfit.py','bandplan.py','tonaltrain.py','evidence/bandfit.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
