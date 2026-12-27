"""Frozen single-observation weights shared by the CPU and GLSL emitters."""
from pathlib import Path
import json
import hashlib

DATA=(Path(__file__).resolve().parent/'evidence/gapfit.json').read_bytes()
assert hashlib.sha256(DATA).hexdigest()=='77acf90b68cbeba698a9e6f31fc8c6ce6e22f2b4ab018362070169e7a774588f'
SLOTS=json.loads(DATA)['slots']
PARENTS=('helium','horizon')
PLAN={'zircon':('helium',False),'opal':('horizon',False),'galena':('helium',True),'umber':('horizon',True)}
W=[{p:SLOTS[str(s)]['weights']['all'][p]['compact']for p in PARENTS}for s in (0,1)]
assert all(len(w)==8 and all(v*8192==round(v*8192)for v in w)for slot in W for w in slot.values())
