"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","tonalmodel.py"),("'flux','orient','split','equal'","'timbre','ochre','vellum','agate'"),
            ('transfer_residual.json','transfer_tonal.json'),("'residualtransfer.py',","'residualtransfer.py','tonaltransfer.py','jointfit.py','jointmodel.py','tonaltrain.py','evidence/tonalanchor.json','evidence/tonalfit.json','evidence/jointweights.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
