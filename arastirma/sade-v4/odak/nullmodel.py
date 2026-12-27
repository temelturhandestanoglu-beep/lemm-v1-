"""Hold the channel differences fixed before the limiter at constant X,Q and no history."""
from pathlib import Path
from types import FunctionType
import runpy
import hashlib
D=Path(__file__).resolve().parent
src=D/'bandmodel.py'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='ab622f03e9f4cb5712a043373670f9a6085bb934fd7ae0faae618d468053bb96'
env=runpy.run_path(str(src))
plan=runpy.run_path(str(D/'nullplan.py'))
dims,groups,plans=(plan[k] for k in ('dims','groups','plans'))
# Rebind the frozen motion calculation with only the new independent static estimate.
env.update(groups=groups,plans=plans)
def bind(name):
    ref=env[name]
    fn=FunctionType(ref.__code__,env,name,ref.__defaults__,ref.__closure__)
    fn.__kwdefaults__=ref.__kwdefaults__
    env[name]=fn
    return fn
pic=bind('pic')
batch=bind('batch')
