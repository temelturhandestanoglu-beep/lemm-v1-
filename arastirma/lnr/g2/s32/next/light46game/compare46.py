"""Rebind the nine-pair protocol and verify a full-frame CPU meter observer bit for bit."""
from pathlib import Path
import sys,hashlib,struct,importlib.util,tempfile,subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'.work/lumen/light46game'
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
PREV='9d6b2c0778a966178fb15ee064c0dc4c5b4bf4c7e50b6ea2bc09947fd8a42a8c'
PINS={
    'r42':'073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e',
    'r43':'f8a1a435fe85cd4db999a1af7e7c462542f3c8260d858d8e569ba638777714e0',
    'r44':'b2394667e784e03974806acd73ccba41bc71d5c86c488b845f1ebcd9789b5eac',
    'r45':'c55b7d0e7d33dda0ebd6591c3dc6a5eb6ce3b6d1efd2a60a5b8f524fa784654c',
    'r46':'ee483433dfc3c1b4b3373001c480630de062261a42119aa7de72a7cda10ab3fd'}
def digest(data):
    return hashlib.sha256(data).hexdigest()

def observer(src):
    key='ratio=clamp(ratio,0.f,1.f);'
    if src.count(key)!=1:raise ValueError('meter source changed')
    log='std::cout.write(reinterpret_cast<const char*>(&ratio),sizeof(ratio));'
    return src.replace(key,log+key+log)

def readings(home,models,x,fp,codes):
    meters={}
    for key in PINS:
        raw=subprocess.check_output([home/'cpu45',models[key],'320','180'],input=x.tobytes(),timeout=45)
        if raw[8:]!=fp[key].tobytes():raise ValueError('observer changed output')
        before,gate=struct.unpack_from('<ff',raw)
        if not np.isfinite(before) or gate!=min(1.,max(0.,before)):raise ValueError('meter')
        meters[key]=[before,gate]
    return dict(meters=meters,observer_equal=True,
                fp32={k:digest(v.tobytes()) for k,v in fp.items()},
                rgb8={k:digest(v.tobytes()) for k,v in codes.items()})

def verify(export,models):
    compiled=[export(models[k],k) for k in PINS]
    for key in ['runtime/model.h','runtime/cpu.cpp']:
        if len({f[key] for f in compiled})!=1:raise ValueError('CPU source mismatch')

def bind(home):
    if digest((ROOT/'s32/next/light42game/compare42.py').read_bytes())!=PREV:raise ValueError('protocol')
    from light42game import compare42 as prev
    s=prev.specialize()
    from light32game.measure import sub
    from light41game.compare import extra
    for old,new in [('r42','r46'),('r39','r45')]:
        s=s.replace(prev.PINS[old],PINS[new]).replace(old,new)
    s=s.replace('cpu39','cpu45').replace('runtime39','runtime45')
    for old,new in (
        ("raw['runtime45/cpu.cpp']=raw17['runtime/cpu.cpp']","raw['runtime45/cpu.cpp']=observer(raw17['runtime/cpu.cpp'])"),
        ('    return codes(y)','    return y'),
        ('out={k:infer(home,k,x) for k in PINS}', '''fp={k:infer(home,k,x) for k in PINS}
    out={k:codes(v) for k,v in fp.items()}
    checks.update(readings(home,MODELS,x,fp,out))'''),
        ("'r46':y,**","'r46':y,'r46_cpu':floats(out['r46']),**"),
        ("for k in ('r45','r32','s32','g32')","for k in OFFLINE")):
        s=sub(s,old,new)
    script=home/'protocol.py'
    with script.open('x') as f:f.write(s)
    (home/'plan.md').write_bytes((HERE/'plan.md').read_bytes())
    spec=importlib.util.spec_from_file_location('paired46',script)
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    b.extra,b.observer,b.readings=extra,observer,readings
    b.check_runtime=lambda export:verify(export,b.MODELS)
    components={}
    for name,pin in PINS.items():
        p=ROOT/f's32/next/models/{name}.lnr'
        data=p.read_bytes()
        if digest(data)!=pin or struct.unpack_from('<4s3I',data)!=(b'LNG3',14,48,2683):
            raise ValueError('v14 weights changed')
        b.MODELS[name],b.PINS[name]=p,pin
        raw=data[48:]
        components[name]=dict(direct=digest(raw[:5108]),film=digest(raw[5108:10216]),meter=digest(raw[10216:]))
    b.CPU={k:('cpu' if k in PINS else 'control') for k in b.MODELS}
    b.OFFLINE=sorted(set(b.MODELS)-{'r46'})
    b.identity=dict(live='r46',offline=b.OFFLINE,components=components,cpu_route=b.CPU,
                    protocol=PREV,bound_sha=prev.sha(script),adapter=prev.sha(HERE/'compare46.py'))
    return b

def run(out):
    if out.exists():raise FileExistsError(out)
    from client import exclusive
    WORK.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=bind(home)
        b.build(home)
        with exclusive(timeout=600):b.collect(home)
        b.analyse(home,out)

if __name__=='__main__':run(Path(sys.argv[1]))
