"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','supportmodel.py'),("'flux','orient','split','equal'","'cairn','talus','mica','shale'"),
            ('transfer_residual.json','transfer_support.json'),
            ("'residualtransfer.py',","'residualtransfer.py','supporttransfer.py','supportplan.py','nullplan.py','evidence/sensitivity.json','evidence/supportfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
