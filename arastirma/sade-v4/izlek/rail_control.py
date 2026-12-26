"""The existing sweep computes counts against Guarded and V3. Preserve both controls."""
from pathlib import Path
import importlib.util
def module(path):
    spec=importlib.util.spec_from_file_location('colour_branch',path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
D=Path(__file__).resolve().parent
axis=module(D/'axis.py')
old=module(D.parent/'omuz/candidates.py')
def pic(*args,**kwargs):
    return dict(guarded=old.pic(*args,**kwargs)['guarded'],**axis.pic(*args,second=0.,**kwargs))
