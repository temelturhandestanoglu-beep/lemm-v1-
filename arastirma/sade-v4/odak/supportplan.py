"""The static centre stays fixed to isolate phase reconstruction and rejection."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
data=(D/'evidence/supportfit.json').read_bytes()
assert hashlib.sha256(data).hexdigest()=='a0e731b17d665cbab2928c61a099f525a8b61e7b7a63d3c4d36b7342bb002502'
slots=json.loads(data)['slots']
W=[slots[j]['weights']['all'] for j in ('0','1')]
VAR=[slots[j]['models'] for j in ('0','1')]
assert all(len(w)==8 and all(k*8192==round(k*8192)for k in w) for w in W)
PLAN={'cairn':('identity',False),'talus':('learned',False),'mica':('identity',True),'shale':('learned',True)}
