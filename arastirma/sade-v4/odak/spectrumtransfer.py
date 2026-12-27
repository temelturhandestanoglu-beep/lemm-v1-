"""Replay 2,304 conditions with the same three controls and colour tests."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'residualtransfer.py').read_text()
for a,b in [('residualmodel.py','spectrummodel.py'),("'flux','orient','split','equal'","'prizm','amber','iris','topaz'"),
            ('transfer_residual.json','transfer_spectrum.json'),
            ("'residualtransfer.py',","'residualtransfer.py','spectrumtransfer.py','spectrumplan.py','spectrumbasis.py','evidence/spectrumfit.json','bandbasis.py','rgbprojection.py',")]:
    assert a in src
    src=src.replace(a,b)
exec(compile(src,__file__,'exec'))
