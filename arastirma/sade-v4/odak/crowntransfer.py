"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','crownmodel.py'),("'flux','orient','split','equal'","'elm','cedar','pine','spruce'"),
            ('transfer_residual.json','transfer_crown.json'),
            ("'residualtransfer.py',","'residualtransfer.py','crowntransfer.py','crownplan.py','nullplan.py','evidence/sensitivity.json','evidence/crownfit.json','CROWN-PLAN.md','supportmodel.py','supportplan.py','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
