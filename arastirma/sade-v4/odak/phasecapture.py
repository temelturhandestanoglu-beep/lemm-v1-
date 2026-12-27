"""Observe half-precision inputs at full spatial resolution without changing history writes."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import FunctionType
import sys,os,json,hashlib
import numpy as np
import wallcapture as wc
import pairweight as pw
from gaptrace import invoke,replace
from summary import D,sha,read

a=wc.a
NETS=wc.NETS
CASES=tuple(a.CASES)
FIELDS=dict(X='b.rgb',N='nT.rgb',O='otherT',I='pc.slot==0u?clamp(b.rgb,0.,1.):g_into',R='g_raw.rgb')
NAMES=('variance',*(k+s for k in FIELDS for s in ('lo','hi')),'flags')
SHAPE=(4,len(NAMES),2,12,216,384,3)
TARGET='        imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));'
OBS="""
        if(in_group()){
            vec4 nT=now_at(g_place[0]);
            vec3 sourceT,otherT;
            seen_at(g_place[0],sourceT,otherT);
"""
FLAGS="""
            uint bitsT=uint(g_new>0.) | (uint(g_new==1.)<<1u) | (uint(v4_gap==0.)<<2u)
                | (uint(v4_valid)<<3u) | (uint(nT.a==0.)<<4u) | (pc.slot<<5u)
                | (uint(nT.a>=.999)<<6u) | 128u;
            o=vec3(float(bitsT)/255.,clamp(nT.a,0.,1.),clamp(own_at(g_place[0]).a,0.,1.));
"""
BYTE="""
            vec3 valT=EXPRESSION;
            uvec3 bitsT=uvec3(packHalf2x16(valT.rg), packHalf2x16(valT.gb),packHalf2x16(valT.br));
            o=vec3((bitsT>>SHIFT)&uvec3(255u))/255.;
"""
TAIL="""
        }else o=vec3(0.);
"""


def variants(src):
    assert src.count(TARGET)==1
    def instrument(body):
        return replace(src,TARGET,OBS+body+TAIL+TARGET)
    outputs={'variance':src}
    for k,expr in FIELDS.items():
        for s,shift in (('lo','0u'),('hi','8u')):
            outputs[k+s]=instrument(BYTE.replace('EXPRESSION',expr).replace('SHIFT',shift))
    outputs['flags']=instrument(FLAGS)
    assert tuple(outputs)==NAMES and len(set(outputs.values()))==len(NAMES)
    return outputs


def laws(src):
    v=pw.laws(src)['variance']
    assert hashlib.sha256(v.encode()).hexdigest()==read('weightstats')['capture']['generated']['variance/v.comp']
    return variants(v)


def harness(src):
    h=wc.harness(src)
    for old,new in (
        ('argc==7,"net plum plain full phase output"','argc==15,"net paired observations output"'),
        ('"plum","plain","full","phase"',','.join('"'+s+'"'for s in NAMES)),
        ('i=0;i<4;i++','i=0;i<12;i++'),('argv[6]','argv[14]'),('id<4','id<12'),
        ('frames==384','frames==1152'),
        ('            assess(mask,names[id],a,b,ref,bare);','            if(id==0)assess(mask,names[id],a,b,ref,bare);')):
        h=replace(h,old,new)
    i=h.index('                for(int age=0;age<6;age++)for(auto [j,start]:mask)')
    j=h.index('            out.write(',i)
    return h[:i]+"""                for(const auto& frame:r->rgb){
                    require(frame.size()==W*H*3,"frame size");
                    bytes.insert(bytes.end(),frame.begin(),frame.end());
                }
            }
"""+h[j:]


def unpack(lo,hi):
    assert lo.dtype==hi.dtype==np.uint8 and lo.shape==hi.shape
    val=(lo.astype('<u2')+(hi.astype('<u2')<<8)).view('<f2')
    assert np.isfinite(val).all()
    return val


def centres(data,xyz):
    x,y,t=xyz.T
    return data[:,t[None,:]+np.arange(6)[:,None],y[None,:],x[None,:]]


def blocks(path):
    assert path.stat().st_size==int(np.prod(SHAPE))
    return np.memmap(path,mode='r',dtype=np.uint8,shape=SHAPE)


def decode(raw):
    z=dict(zip(NAMES,raw,strict=True))
    return {**{k:unpack(z[k+'lo'],z[k+'hi'])for k in FIELDS},'flags':z['flags'],'variance':z['variance']}


def sources():
    return {**pw.sources(),**{p:sha(D/p)for p in ('PHASEOBS-PLAN.md','phasecapture.py','test_phasecapture.py',
           'evidence/weightstats.json')}}


def verify_file(path,prior,net):
    target=read('weightstats')
    rows={}
    for raw,(case,flag) in zip(blocks(path),a.blocks(prior),strict=True):
        obs=decode(raw)
        xyz=a.coordinates(case)
        y=centres(obs['variance'],xyz)
        assert hashlib.sha256(y.tobytes()).hexdigest()==target['records'][net+'/'+case]['sha']['variance']
        flags=a.planes(flag[-1],xyz)[0]
        bits=centres(obs['flags'],xyz)[...,0]
        assert np.all(bits>=128)
        for j in range(6):
            np.testing.assert_array_equal((bits>>j)&1,flags[...,j])
        assert np.array_equal(centres(obs['X'],xyz)[0],centres(obs['X'],xyz)[1])
        f=centres(obs['R'],xyz).astype(float)-centres(obs['I'],xyz).astype(float)
        assert np.array_equal(f.astype('f2'),centres(obs['N'],xyz))
        rows[case]={k:hashlib.sha256(v.tobytes()).hexdigest()for k,v in obs.items()}
    return rows


def capture(old,tmp):
    pins=sources()
    func=FunctionType(wc.prepare.__code__,dict(vars(wc),NAMES=NAMES,laws=laws,harness=harness))
    func(old,tmp)
    info=dict(sources=pins,generated=a.generated(tmp),device=a.DEVICE,
              compiler=invoke('glslangValidator','--version').splitlines()[0],host=sha(tmp/'surface'))
    for suffix in ('v.comp','renodx_il_sade.spv','renodx_il_sade_ga.spv'):
        k='variance/'+suffix
        assert info['generated'][k]==read('weightstats')['capture']['generated'][k]
    (tmp/'compiled.json').write_text(json.dumps(info,indent=1))
    def single(net):
        env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
        env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
        path=tmp/(net+'.bin')
        log=invoke(tmp/'surface',tmp/(net+'.spv'),*[tmp/n for n in NAMES],path,env=env)
        text=tmp/(net+'.txt')
        text.write_text(log)
        assert log.splitlines()[0]==a.DEVICE and log.splitlines()[-1]=='ADONE 1152 frames 4 scenes 0 locked'
        print(net,sha(path),flush=True)
        return dict(trace=sha(path),log=sha(text))
    with ThreadPoolExecutor(max_workers=2)as pool:
        info['files']=dict(zip(NETS,pool.map(single,NETS),strict=True))
    assert a.generated(tmp)==info['generated'] and pins==sources()
    (tmp/'record.json').write_text(json.dumps(info,indent=1))
    for net in NETS:verify_file(tmp/(net+'.bin'),old/(net+'.bin'),net)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Original and observation directories required')
    capture(*(Path(x).resolve()for x in sys.argv[1:]))
