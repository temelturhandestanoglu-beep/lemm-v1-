"""Use the same shader basis as the reference-only fit."""
from pathlib import Path
import runpy, json
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'fitshader.py'))
weights=json.loads((D/'evidence/gradweights.json').read_text())
for name,rec in weights.items():
    body=g['code']
    for w,(p0,p1,p2,p3) in zip(('1.','day','noise','day*noise'),rec['coef'],strict=True):
        body+=f'    d+={w}*({p0}*a+{p2}*b+vec3({p1}*ma+{p3}*mb));\n'
    g['emit'](name,g['cut'](g['centre'],'    ridge=mix','    vec3 shortF=',body))
