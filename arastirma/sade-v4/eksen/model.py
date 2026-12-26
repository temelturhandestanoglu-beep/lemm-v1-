"""Use the derivatives of the fixed group, without any neighbour colour samples in the response."""
from pathlib import Path
import runpy,json
D=Path(__file__).resolve().parent
s=runpy.run_path(str(D/'center.py'))
models=json.loads((D/'evidence/joint.json').read_text())['models']
response=s['response']
original=response.__globals__['coeff']
try:
    response.__globals__['coeff']=list(zip(*[v['rounded']for v in models.values()]))
    for i,name in enumerate(models):s['create'](name,response(i))
finally:
    response.__globals__['coeff']=original
