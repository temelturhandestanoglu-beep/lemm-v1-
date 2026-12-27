"""Score the older Canopy and its three unaltered streams with four extra methods."""
import hashlib,json,sys,runpy
from types import SimpleNamespace,FunctionType
from summary import D,E,sha,read
import orchardpaired as paired

def api():
    prior=SimpleNamespace(**runpy.run_path(str(D/'canopy.py')),hashlib=hashlib)
    scenes=dict(paired.SCENES,canopy=prior)
    def sources(tag):
        pins=FunctionType(paired.sources.__code__,dict(vars(paired),SCENES=scenes))(tag)
        return {**pins,'orchardcanopy.py':sha(D/'orchardcanopy.py')}
    env=dict(vars(paired),SCENES=scenes,sources=sources)
    return tuple(FunctionType(f.__code__,env)for f in (paired.run,paired.check))

def check(doc):
    api()[1]('canopy',doc)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun' in sys.argv:
        doc=api()[0]('canopy')
        (E/'canopy_orchard.json').write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
    check(read('canopy_orchard'))
