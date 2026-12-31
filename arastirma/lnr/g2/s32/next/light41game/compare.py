"""Replay of the locked GL_LIGHT1 intervention, five model candidates and native X."""
from pathlib import Path
import importlib.util,json,sys,tempfile,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'s32/next'),str(ROOT/'s32'),str(ROOT)]
BASE=ROOT/'s32/next/light32game/measure.py'
BASE_SHA='aed41e9a3e1ae80cb7a8863982ee34d28c94e104680757745142c8cc2b8a7961'
LIVE='r41'
REF='r39'
PINS={'r32':'17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063',
      'r39':'9b65f7ad2aa586ab8e7d88373edb5f6eb9fa1aff02a29798fe372386ed991fc8',
      'r41':'fe99ba33baf68ceee5f2ea4e3b8fb36fbae63c75b28fd735b9bd45fb4422eb24'}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def bind(home):
    """Specialize the recorded source in a new temporary directory, leaving the original intact."""
    if sha(BASE)!=BASE_SHA:raise ValueError('protocol drift')
    from light32game import measure as base
    text=BASE.read_text()
    for old,new in [('r32',LIVE),('r17',REF)]:
        text=text.replace(base.PINS[old],PINS[new]).replace(old,new)
    for part in ['cpu','runtime']:text=text.replace(part+'17',part+REF[1:])
    def change(k,v):
        nonlocal text
        text=base.sub(text,k,v)
    change('ROOT=Path(__file__).resolve().parents[3]','from light32game.measure import ROOT')
    change("from native import sources","from native import sources\n    check_runtime(sources)")
    change("}.get(name,'control')",",'r32':'cpu'}.get(name,'control')")
    change("for k in ('r39','s32','g32')","for k in ('r39','r32','s32','g32')")
    change('    return dict(level=folder.name,','    stats.update(extra(pred,x,l,t,n,mask))\n    return dict(level=folder.name,')
    change('    with path.open(\'x\') as f:',"""    result.update(protocol=protocol_sha,adapter=adapter_sha,live=live_tag,
                  offline=['s32','g32','r32','r39'])
    with path.open('x') as f:""")
    src=home/'bound.py'
    with src.open('x') as f:f.write(text)
    (home/'plan.md').write_bytes((HERE/'plan.md').read_bytes())
    spec=importlib.util.spec_from_file_location('light_intervention',src)
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    b.MODELS['r32']=base.MODELS['r32']
    b.PINS['r32']=PINS['r32']
    if b.PINS!={**PINS,'s32':base.PINS['s32'],'g32':base.PINS['g32']} or any(
            k!=p.stem or sha(p)!=b.PINS[k] for k,p in b.MODELS.items()):raise ValueError('wrong pins')
    def check_runtime(export):
        a=export(b.MODELS[LIVE],LIVE)
        c=export(b.MODELS['r32'],'r32')
        for key in ('runtime/cpu.cpp','runtime/model.h'):
            if a[key]!=c[key]:raise ValueError('cannot share the CPU executable')
    b.extra=extra
    b.protocol_sha=BASE_SHA
    b.adapter_sha=sha(HERE/'compare.py')
    b.live_tag=LIVE
    b.check_runtime=check_runtime
    return b

def extra(pred,x,l,t,n,mask):
    neutral=(x==n).all(2)&(t==l).all(2)
    if not neutral.any() or (neutral&mask).any():raise ValueError('bad mask')
    stats={'neutral_fraction':float(neutral.mean())}
    for name,y in pred.items():
        change=abs(y-x)
        for k,h in [('inside',mask),('neutral',neutral)]:
            total=change.sum(dtype=np.float64)
            stats[f'{name}_share_{k}']=float(change[h].sum(dtype=np.float64)/total) if total else 0.
            stats[f'{name}_delta_mae_{k}']=float(abs((y-x)-(t-l))[h].mean(dtype=np.float64))
            if k=='neutral':
                for tag,v in [('N',n),('L',l),('T',t)]:
                    stats[f'{name}_{tag}_neutral']=float(abs(y-v)[h].mean(dtype=np.float64))
    return stats

def run(out):
    if out.exists():raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=ROOT/'.work/lumen') as d:
        home=Path(d)
        b=bind(home)
        b.build(home)
        b.collect(home)
        b.analyse(home,out)

if __name__=='__main__':run(Path(sys.argv[1]))
