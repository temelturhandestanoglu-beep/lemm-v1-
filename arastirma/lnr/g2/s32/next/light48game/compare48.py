"""Rebind the pinned meter protocol to three models differing only in the film branch."""
from pathlib import Path
import hashlib,sys,importlib.util,tempfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'.work/lumen/light48game'
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
PREV='22fce1c7006567155d45988c115ddfd58b440164e578c6e5f55160be969a19ab'
PINS={'r42':'073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e',
      'r47':'f03da09ac30a152f566b7bf2788f64bd5fa7d74d17a97e3fad949fe10bc81c62',
      'r48':'1a8423a848bdb1da01e12ff08e08ec19940786e3c66abedabfddf8252d928990'}

def adapter(home):
    data=(ROOT/'s32/next/light46game/compare46.py').read_bytes()
    if hashlib.sha256(data).hexdigest()!=PREV:raise ValueError('protocol drift')
    s=data.decode()
    s=s[:s.index('PINS={')]+'PINS='+repr(PINS)+'\n'+s[s.index('def digest'):]
    s=s.replace('HERE=Path(__file__).resolve().parent','').replace('light46game','light48game')
    for a,b in [('r45','r47'),('r46','r48'),('cpu45','cpu47'),('runtime45','runtime47'),('compare46.py','compare48.py')]:
        s=s.replace(a,b)
    script=home/'adapter.py'
    with script.open('x') as f:f.write(s)
    spec=importlib.util.spec_from_file_location('film_replay',script)
    a=importlib.util.module_from_spec(spec)
    a.HERE=HERE
    spec.loader.exec_module(a)
    b=a.bind(home)
    for table in (b.CPU,b.PINS,b.MODELS):
        for key in ('s32','g32'):del table[key]
    b.OFFLINE[:]=['r42','r47']
    b.identity['meter_protocol']=PREV
    parts=b.identity['components']
    if b.PINS!=PINS or len({v['film'] for v in parts.values()})!=3 or len({(v['meter'],v['direct']) for v in parts.values()})!=1:
        raise ValueError('expected only film variation')
    return b

def run(out):
    if out.exists():raise FileExistsError(out)
    from client import exclusive
    WORK.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=adapter(home)
        b.build(home)
        with exclusive(timeout=600):b.collect(home)
        b.analyse(home,out)

if __name__=='__main__':run(Path(sys.argv[1]))
