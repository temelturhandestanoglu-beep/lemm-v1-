"""2.00 diagnostic, one signed-vector rotation, no trained weights or image access."""
import hashlib,json,sys,subprocess,argparse
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'two'))
import probe as p
import two as t
F=p.F
zone=Path('/workspace/scratch/mochi40/arc42')
sh=t.sha

def project(fresh,now,old,stored,trust):
    dot=lambda x,y:np.sum(x*y,axis=-1,keepdims=True)
    noise=F(3/255**2)
    tang=np.cross(old,now)/(noise+F(.5)*(dot(old,old)+dot(now,now))+abs(dot(old,now)))
    turn=tang/(1+np.sqrt(1+dot(tang,tang)))
    other=stored+(2/(1+dot(turn,turn)))*np.cross(turn,stored+np.cross(turn,stored))
    u=(1-trust)*fresh+trust*other
    r=(1-trust)*np.sqrt(dot(fresh,fresh))+trust*np.sqrt(dot(stored,stored))
    m=dot(u,u)
    z=u*r/np.sqrt(np.maximum(m,noise*F(1.e-6)))
    fallback=np.where(trust>F(.5),other,fresh)
    return np.where(trust>=1,other,np.where(trust<=0,fresh,np.where(m>noise*F(1.e-6),z,fallback)))

def estimate(x,fresh,own,other,trust,mv):
    xy=F(16.5)+mv
    valid=(np.isfinite(mv)&(abs(mv)<=64)&(xy>=0)&(xy<32)).all(-1,keepdims=True)
    confidence=p.half(np.clip(trust[:,:1],0,1))
    a=np.where(valid&(confidence>0),confidence,F(0))
    f=fresh[:,0]
    return project(f,p.half(f),np.where(a>0,own[:,0],F(0)),np.where(a>0,other[:,0],F(0)),a)

def bank():
    ref=json.loads((t.HERE/'probe.json').read_text())
    for key,digest in ref['sources'].items():t.require(sh(t.HERE/key)==digest,'changed '+key)
    results={}
    for case in p.CASES:
        h=hashlib.sha256()
        data=np.empty((2,2,2,p.T,p.N,3),F)
        for i,law in enumerate(ref['laws']):
            for j in range(2):
                for k,(args,slot,target) in enumerate(p.stimuli(case,law,j)):
                    x,f=args[:2]
                    for a in (*args,target):h.update(np.asarray(a,dtype='<f4').tobytes())
                    h.update(bytes([slot]))
                    data[0,i,j,k]=target
                    data[1,i,j,k]=p.compose(x[:,0],f[:,0],estimate(*args),slot)
        t.require(np.isfinite(data).all() and h.hexdigest()==ref['cases'][case]['input_sha'],'input bank')
        m=p.measure(x[:,0],*data)
        results[case]=dict(input_sha=h.hexdigest(),arc=m,**ref['cases'][case]['results'])
    return results

def source():
    base=t.source('rota')
    old=(t.HERE/'display.glsl').read_text()
    t.require(base.count(old)==1,'source changed')
    return base.replace(old,(D/'arc.glsl').read_text())

def run(verify):
    if verify:t.require(zone.is_dir(),'no private build')
    else:zone.mkdir()
    src=zone/'arc.comp'
    if verify:t.require(src.read_text()==source(),'source mismatch')
    else:src.write_text(source())
    for path,flags in zip(t.SPV,([],['-DNR_STYLE_GRADE_CLOSED']),strict=True):
        if not verify:
            subprocess.run(['glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                            '-I'+str(t.FAST),src,'-o',zone/path],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',zone/path],check=True)
    report=dict(domain='CPU development, not an inference',strength='2',
                source=sh(src),bindings={k:sh(zone/k) for k in t.SPV},
                files={z.name:sh(z) for z in (Path(__file__),D/'arc.glsl',t.HERE/'probe.json')},cases=bank())
    out=D/'results.json'
    if verify:t.require(json.loads(out.read_text())==report,'results changed')
    else:
        with out.open('x') as file:json.dump(report,file,sort_keys=True,allow_nan=False,indent=2);file.write('\n')
    for k,v in report['cases'].items():
        print(k,*[round(v[a]['mae'],4) for a in ('hold','aralik','arc')])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    run(parser.parse_args().verify)
