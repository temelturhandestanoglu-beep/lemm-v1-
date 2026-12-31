"""Fixed nine-pair GL_LIGHT1 replay with separate v14 and v13 CPU executables."""
import hashlib,importlib.util,struct,sys,tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'.work/lumen/light42game'
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
BASE=ROOT/'s32/next/light32game/measure.py'
BASE_SHA='aed41e9a3e1ae80cb7a8863982ee34d28c94e104680757745142c8cc2b8a7961'
SCORE=ROOT/'s32/next/light41game/compare.py'
SCORE_SHA='9f081c0a7241c551f2ffd46e78168a9b285adffe17e13567f8b555bbaed0cfa7'
PINS={'r32':'17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063',
      'r39':'9b65f7ad2aa586ab8e7d88373edb5f6eb9fa1aff02a29798fe372386ed991fc8',
      'r42':'073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e'}
CPU={'r42':'cpu','r39':'cpu39','r32':'cpu39','s32':'control','g32':'control'}
VERSIONS={'r42':14,'r39':13,'r32':13}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def specialize():
    if sha(BASE)!=BASE_SHA or sha(SCORE)!=SCORE_SHA:raise ValueError('protocol drift')
    from light32game import measure as base
    s=BASE.read_text()
    for old,new in [('r32','r42'),('r17','r39')]:
        s=s.replace(base.PINS[old],PINS[new]).replace(old,new)
    s=s.replace('runtime17','runtime39').replace('cpu17','cpu39')
    for k,v in (
        ('ROOT=Path(__file__).resolve().parents[3]','from light32game.measure import ROOT'),
        ('from native import sources','from native import sources\n    check_runtime(sources)'),
        ("{'r42':'cpu','r39':'cpu39'}.get(name,'control')","CPU[name]"),
        ("for k in ('r39','s32','g32')","for k in ('r39','r32','s32','g32')"),
        ('    return dict(level=folder.name,','    stats.update(extra(pred,x,l,t,n,mask))\n    return dict(level=folder.name,'),
        ("    with path.open('x') as f:","    result.update(identity)\n    with path.open('x') as f:")):
        s=base.sub(s,k,v)
    return s

def verify_cpu(export,models):
    files={k:export(models[k],k) for k in VERSIONS}
    for key in ('runtime/cpu.cpp','runtime/model.h'):
        if files['r39'][key]!=files['r32'][key]:raise ValueError('v13 source mismatch')
    if files['r39']['runtime/model.h']==files['r42']['runtime/model.h']:
        raise ValueError('unexpected shared model header')

def bind(home):
    script=home/'protocol.py'
    with script.open('x') as f:f.write(specialize())
    (home/'plan.md').write_bytes((HERE/'plan.md').read_bytes())
    spec=importlib.util.spec_from_file_location('light_pair',script)
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    from light41game.compare import extra
    b.extra=extra
    b.CPU=CPU
    b.MODELS['r32']=ROOT/'s32/next/models/r32.lnr'
    b.PINS['r32']=PINS['r32']
    b.check_runtime=lambda export:verify_cpu(export,b.MODELS)
    if set(b.MODELS)!=set(CPU) or {k:sha(p) for k,p in b.MODELS.items()}!=b.PINS:
        raise ValueError('weights changed')
    for k,v in VERSIONS.items():
        if b.PINS[k]!=PINS[k] or struct.unpack_from('<4sI',b.MODELS[k].read_bytes())!=(b'LNG3',v):
            raise ValueError('wrong model identity')
    b.identity=dict(live='r42',offline=['s32','g32','r32','r39'],versions=VERSIONS,
                    cpu_route=CPU,protocol=BASE_SHA,scoring=SCORE_SHA,bound_sha=sha(script),
                    adapter=sha(HERE/'compare42.py'))
    return b

def run(out):
    if out.exists():raise FileExistsError(out)
    from client import exclusive
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=bind(home)
        b.build(home)
        print('built',flush=True)
        with exclusive(timeout=600):
            b.collect(home)
        b.analyse(home,out)

if __name__=='__main__':run(Path(sys.argv[1]))
