"""Repeat the fixed 2,304 conditions with the unmodified three-control comparison."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [("residualmodel.py","invariantmodel.py"),("'flux','orient','split','equal'","'netgain','potential','bend','combined'"),
            ('transfer_residual.json','transfer_invariant.json'),("'residualtransfer.py',","'residualtransfer.py','invarianttransfer.py','invarianttrain.py','evidence/invariantweights.json',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
