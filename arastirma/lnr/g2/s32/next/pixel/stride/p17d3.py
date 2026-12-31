"""P17D3, alternate local sampling footprint with the exact original P17 bytes."""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
import sys
from engine import native_pixel,runner,diagnose

MODEL=runner.ROOT/'s32/next/pixel/models/p17.lnr'
SHA='3b8da5b4f8059a6e1ecc0540f69656dd52842756b317dff556f1eb86985dfafb'
LABEL='p17d3'
WORK=runner.ROOT/'.work/pixel/stride/.tmp'

def adapt(src):
    out=src.copy()
    cpu=src['runtime/cpu.cpp']
    old='return src[clamp(y+j,0,h-1)*w+clamp(x+i,0,w-1)];'
    new='return src[clamp(j+3*y,0,h-1)*w+clamp(i+3*x,0,w-1)];'
    out['runtime/cpu.cpp']=runner.unique(cpu,old,new)
    gl=src['game/filter.h']
    if (gl.count('tap(q+ivec2(')!=49 or gl.count('tap(')!=50 or
        gl.count('texelFetch(X,q,0)')!=1 or gl.count('clamp(p,ivec2(0),textureSize(X,0)-1)')!=1):
        raise ValueError('unexpected P17 shader sampling sites')
    out['game/filter.h']=gl.replace('tap(q+ivec2(','tap(q+3*ivec2(')
    return out

def check(model,label):
    if label!=LABEL or runner.sha(Path(model))!=SHA:
        raise ValueError('P17D3 requires registered P17 parameters and a separate label')

def sources(model=MODEL,label=LABEL):
    check(model,label)
    return adapt(native_pixel.sources(model,label))

def local_sources(model=MODEL,label=LABEL):
    check(model,label)
    return adapt(runner.local_sources(model,label))

def isolate(original):
    # Load a distinct module object. The existing runner and diagnostic globals stay intact.
    spec=spec_from_file_location(original.__name__+'_stride3',original.__file__)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def components():
    engine=isolate(runner)
    engine.WORK=WORK
    engine.SETTINGS=dict(runner.SETTINGS,sampling_step=3,extent_pixels=90,
        edge='clamp after integer offset scaling',generator=runner.sha(Path(__file__)))
    engine.local_sources=local_sources
    d=isolate(diagnose)
    d.e=engine
    return engine,d

def run(out):
    if out.exists():raise FileExistsError(out)
    engine,d=components()
    home=engine.install(MODEL,LABEL)
    print(engine.verify(home)['package'],flush=True)
    result=d.run(home)
    if result['spec']['name']!=LABEL or result['spec']['sha256']!=SHA:
        raise ValueError('candidate identity changed')
    with out.open('xb') as f:f.write(engine.encode(result))
    print('passed',result['passed'],'ticks',result['summary']['tick'],
          'active',max(r['credited_s']for r in result['active']),flush=True)
    for row in result['samples']:
        print(row['ordinal'],row['max_rgb8']['all'],row['visible_center'],row['passed'])
    return result['passed']

if __name__=='__main__':
    raise SystemExit(0 if run(Path(sys.argv[1])) else 2)
