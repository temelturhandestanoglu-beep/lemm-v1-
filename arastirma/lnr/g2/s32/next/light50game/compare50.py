"""R50 live and matched CPU controls in the pinned nine-frame GL_LIGHT1 replay."""
from pathlib import Path
import sys,hashlib,struct,importlib.util,tempfile,subprocess,shutil,json
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'.work/lumen/light50game'
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
PREV='9d6b2c0778a966178fb15ee064c0dc4c5b4bf4c7e50b6ea2bc09947fd8a42a8c'
PINS={
    'r42':'073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e',
    'r49':'28efedea5c0f0a0b3b7520a589de36b844c0cc4aa9c32839e597305ea07d08b2',
    'r50':'5787c535192c103d48d6b971002cb2f9e9c3e580135cb4c6f0b8ae85b0d3cb32'}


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
        raw=subprocess.check_output([home/'cpu49',models[key],'320','180'],input=x.tobytes(),timeout=45)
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


def parts(data):
    if len(data)!=48+2683*4 or struct.unpack_from('<4s3I',data)!=(b'LNG3',14,48,2683):
        raise ValueError('v14 layout')
    raw=data[48:]
    return dict(direct=digest(raw[:5108]),film=digest(raw[5108:10216]),meter=digest(raw[10216:]))


def checked_components(components):
    for k in ('direct','film'):
        if len({v[k] for v in components.values()})!=1:raise ValueError('changed expert')
    if len({v['meter'] for v in components.values()})!=3:raise ValueError('meter not distinct')


def bind(home):
    if digest((ROOT/'s32/next/light42game/compare42.py').read_bytes())!=PREV:raise ValueError('protocol')
    from light42game import compare42 as prev
    from light32game.measure import sub
    from light41game.compare import extra
    s=prev.specialize()
    for old,new in [('r42','r50'),('r39','r49')]:
        s=s.replace(prev.PINS[old],PINS[new]).replace(old,new)
    s=s.replace('cpu39','cpu49').replace('runtime39','runtime49')
    for old,new in (
        ("raw['runtime49/cpu.cpp']=raw17['runtime/cpu.cpp']","raw['runtime49/cpu.cpp']=observer(raw17['runtime/cpu.cpp'])"),
        ('    return codes(y)','    return y'),
        ('out={k:infer(home,k,x) for k in PINS}', '''fp={k:infer(home,k,x) for k in PINS}
    out={k:codes(v) for k,v in fp.items()}
    checks.update(readings(home,MODELS,x,fp,out))'''),
        ("'r50':y,**","'r50':y,'r50_cpu':floats(out['r50']),**"),
        ("for k in ('r49','r32','s32','g32')","for k in OFFLINE")):
        s=sub(s,old,new)
    script=home/'protocol.py'
    with script.open('x') as f:f.write(s)
    (home/'plan.md').write_bytes((HERE/'plan.md').read_bytes())
    spec=importlib.util.spec_from_file_location('paired50',script)
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    b.extra,b.observer,b.readings=extra,observer,readings
    b.check_runtime=lambda export:verify(export,b.MODELS)
    components={}
    for name,pin in PINS.items():
        p=ROOT/f's32/next/models/{name}.lnr'
        if name!='r42' and not p.exists():p=WORK.parent/'factor'/name/'model.lnr'
        if p.is_symlink():raise ValueError('unexpected model link')
        data=p.read_bytes()
        if digest(data)!=pin:raise ValueError('v14 weights changed')
        b.MODELS[name],b.PINS[name]=p,pin
        components[name]=parts(data)
    checked_components(components)
    b.CPU={k:('cpu' if k in PINS else 'control') for k in b.MODELS}
    b.OFFLINE=sorted(set(b.MODELS)-{'r50'})
    b.identity=dict(live='r50',offline=b.OFFLINE,components=components,cpu_route=b.CPU,
                    protocol=PREV,bound_sha=prev.sha(script),adapter=prev.sha(HERE/'compare50.py'))
    return b


def run(out):
    from client import exclusive
    WORK.mkdir(parents=True,exist_ok=True)
    out=out.absolute()
    if out.parent.resolve()!=WORK.resolve() or out.exists():raise ValueError('new local file required')
    if shutil.disk_usage(WORK).free<140*1024**2:raise OSError('low space')
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=bind(home)
        b.build(home)
        print('built',flush=True)
        with exclusive(timeout=600):b.collect(home)
        b.analyse(home,out)
        if json.loads(out.read_bytes())['aggregate'] is None:raise ValueError('incomplete pairs')


if __name__=='__main__':run(Path(sys.argv[1]))
