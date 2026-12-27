"""Yarı taşımanın geçerlilik eşiğindeki iki yerel tanısı."""
import stillpair as sp
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import energycurve as ec
import numpy as np

WORK=Path('/workspace/scratch/pairage')
OUT=E/'pairage.json'
VARS=('partial','aged')
PROBE='observe'
RUN=('V3',*VARS)
SERIES=(*RUN,PROBE)
NAMES=('V3','beech','halfway',*VARS)
FRAMES=12*2*len(SERIES)*len(CASES)*len(NETS)
ANCHOR=sp.ANCHOR
PLAN='3f290d64c7436b6d25315da2b4b774fafdfb06d7dc53024ae3d2d11f2ac5ccc8'
GATE='pc.strength_delta==1.0 && in_group() && v4_gap==0. && g_new>0. && length(g_moves*pc.mscale)<.25 && v4_change==0.'
HEAD="""            if ("""+GATE+""") {
                vec3 goalPA=clamp(g_first,0.,1.), goalQA=clamp(g_both,0.,1.);
                float wPA=.5*clamp(g_used,0.,1.);
"""
END="""                first=mix(first,goalPA,wPA);
                o=mix(o,goalQA,wPA);
            }
"""
EXTRA=dict(partial=HEAD+END,aged=HEAD+"""
                float dPA=(255.*.5)*max(v4_abs(goalPA-first),v4_abs(goalQA-o));
                wPA*=g_new*inversesqrt(g_new*g_new+dPA*dPA);
"""+END)
TRACE="""
    if (!in_group()) return vec3(1.);
    uvec2 locPA=gl_GlobalInvocationID.xy;
    if (locPA.y==0u && locPA.x<256u) return vec3(locPA.x,255u-locPA.x,locPA.x^85u)/255.;
    float uPA=clamp(g_used,0.,1.);
    bool enabledPA="""+GATE+""";
    if (!(uPA>=0. && uPA<=1. && g_new>=0. && g_new<=1.)) return vec3(1.);
    uint bitsPA=uint(enabledPA)+2u*uint(v4_valid)+4u*uint(g_new>0.)+8u*uint(g_new==1.)
                 +16u*uint(uPA>0.)+32u*uint(uPA==1.)+64u*pc.slot;
    return vec3(float(bitsPA),roundEven(255.*uPA),roundEven(255.*g_new))/255.;
"""


def variant(src,name):
    if name==PROBE:return replace(src,'    return base+clamp(y,-reach,reach);',TRACE)
    out=replace(src,ANCHOR,EXTRA[name]+ANCHOR)
    assert out.replace(EXTRA[name],'')==src
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','v4_picture('):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    s=g.fixture(old)
    s=replace(s,'argc==10,"net V3 elm ash birch beech maple flag output"','argc==7,"net V3 partial aged observe output"')
    s=replace(s,'"V3","elm","ash","birch","beech","maple","flag"','"V3","partial","aged","observe"')
    s=replace(s,'for(int i=1;i<7;i++)','for(int i=1;i<4;i++)')
    s=replace(s,'std::ofstream out(argv[9]','std::ofstream out(argv[6]')
    s=replace(s,'for(int id=0;id<7;id++)','for(int id=0;id<4;id++)')
    s=replace(s,'if(id==6)','if(id==3)')
    s=replace(s,'if(id<6)assess','if(id<3)assess')
    return replace(s,'frames==672','frames==384')


def pins():
    keys=('stillpair.py','evidence/stillpair.json','gladesurface.py','energycurve.py','gladeshader.py','evidence/gladesurface.json',
          'evidence/glade-base.txt','evidence/glade-alt.txt','gaptrace.py','../v3.sha256',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['plan']=sha(D/'PAIRAGE-PLAN.md')
    assert p['plan']==PLAN
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


def build(tmp,old):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    for ext in ('*.inc','*.spv'):
        for f in old.glob(ext):shutil.copyfile(f,tmp/f.name)
    (tmp/'pair.cpp').write_text(fixture((old/'after.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),
           '-I'+str(tmp),'-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'pair.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'pair')
    invoke(tmp/'pair','--self-check')
    beech=(old/'beech/v.comp').read_text()
    assert ec.digest(beech.encode())==read('parity_glade')['results']['beech']['clean']
    for name in SERIES[1:]:
        d=tmp/name
        d.mkdir()
        for f in (old/'beech').glob('*.spv'):shutil.copyfile(f,d/f.name)
        src=d/'v.comp'
        src.write_text(variant(beech,name))
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=d/('renodx_il_sade'+suffix+'.spv')
            invoke('glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                   '-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)


def capture(base,old):
    WORK.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    before=pins()
    previous=ec.prior(old)
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    binaries={f.name:sha(f)for f in base.glob('*.spv')}
    assert binaries==previous['capture']['binaries']
    build(tmp,old)
    meta=dict(device=DEVICE,pins=before,binaries=binaries,generated=g.generated(tmp),files={},
              compiler=invoke('glslangValidator','--version').splitlines()[0])
    print('compiled',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    for net in NETS:
        path=tmp/(net+'.bin')
        log=invoke(tmp/'pair',tmp/(net+'.spv'),base,*[tmp/v for v in SERIES[1:]],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 384 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        meta['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,meta['files'][net],flush=True)
    assert pins()==before and meta['generated']==g.generated(tmp)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))

# END_CAPTURE

TAGS=sp.TAGS
COMPARE=(('V3','beech'),('V3','halfway'),('beech','halfway'),('partial','aged'),*((a,b)for a in NAMES[:3]for b in VARS))


def provenance():
    return {k:sha(D/k)for k in ('pairage.py','test_pairage.py','test_stillpair.py','evidence/pairlimit.json',
                              'evidence/onsettrace.json','evidence/parity_glade.json','../koruma/shadercheck.py')}


def rowmap(net,lines,prior):
    own=g.selected(lines,RUN)
    previous=g.selected(prior['log'][net],NAMES[:2])
    assert previous==g.selected((E/f'glade-{net}.txt').read_text().splitlines(),NAMES[:2])
    half=g.selected(read('stillpair')['log'][net],('V3','halfway'))
    for k,v in g.selected(lines,('V3',)).items():assert v==previous[k]==half[k]
    return {**previous,**half,**own}


def costs(tmp,old):
    from cost import check
    beech=(old/'beech/v.comp').read_text()
    out={}
    for name in ('beech',*VARS):
        folder=(tmp if name in VARS else old)/name
        if name in VARS:assert (folder/'v.comp').read_text()==variant(beech,name)
        methods=out[name]={}
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            asm=invoke('spirv-dis',spv).encode()
            info=check.inspect(spv.read_bytes(),asm)
            methods['vulkan'+suffix]={**info['counts'],'sha256':info['sha256']}
    return out


def blocks(path):
    data=np.fromfile(path,dtype=np.uint8)
    assert data.size==len(SERIES)*36*sum(g.SIZES.values())
    for case in CASES:
        m=g.SIZES[case]
        size=len(SERIES)*36*m
        block,data=data[:size],data[size:]
        yield case,block.reshape(len(SERIES),2,6,m,3)
    assert not data.size


def observe(probe,flags):
    code,u,n=np.moveaxis(probe,-1,0)
    assert code.max()<128
    gate,valid,nplus,nfull,uplus,ufull,slot=[(code&(1<<j))!=0 for j in range(7)]
    for j,bit in [(0,nplus),(1,nfull),(3,valid),(5,slot)]:
        np.testing.assert_array_equal(bit,flags[...,j])
    assert not (gate&(~flags[...,2]|~nplus)).any() and not gate[1].any()
    assert not (valid&~ufull).any()
    for byte,plus,full in [(u,uplus,ufull),(n,nplus,nfull)]:
        assert not (full&~plus).any() and (byte[full]==255).all() and (byte[~plus]==0).all()
    return (gate&uplus)[0]


def strata(probe,flags,metrics,pixels):
    # 7 tam işaret, önceki geçerlilik ve sıfır boşluk. Yuvarlanmış u,n yalnız özet.
    code,u,n=np.moveaxis(probe[0],-1,0)
    key=code.astype(np.int32)+256*flags[0,...,2].astype(np.int32)
    key[1:]+=128*flags[0,:-1,:,3].astype(np.int32)
    changed={name:(pixels[name][0]!=pixels['beech'][0]).any(-1) for name in VARS}
    diff={name:(pixels[name][0]!=pixels['halfway'][0]).any(-1) for name in VARS}
    rows=[]
    for i,line in enumerate(key):
        for j in np.unique(line).tolist():
            m=line==j
            bit=lambda k:(j>>k)&1
            def vals(f):
                step=[int(f[k][i-1,m].sum())for k in ('movement','away','toward')] if i else [0]*3
                return [int(f['absolute'][i,m].sum()),*step]
            rows.append(dict(age=i+1,slot=bit(6),prev=bit(7)if i else -1,valid=bit(1),gate=bit(0),b0=bit(8),
                             nclass=bit(2)+bit(3),uclass=bit(4)+bit(5),count=int(m.sum()),
                             nsum=int(n[i,m].sum()),usum=int(u[i,m].sum()),
                             changed=[int(changed[k][i,m].sum()) for k in VARS],
                             vs_half=[int(diff[k][i,m].sum()) for k in VARS],
                             scores={name:vals(f)for name,f in metrics.items()}))
    return rows


def old_windows(archive,xyz,metrics):
    x,y,t=xyz.T
    out={}
    for method in ('beech','halfway'):
        p=archive['contrasts']['V3/'+method]['worst_step']['patch']
        region=(abs(x-p['x'])<=2)&(abs(y-p['y'])<=2)&(t==p['frame']+1-p['age'])
        assert region.sum()==25
        sums={k:int(f['movement'][p['age']-2,region].sum())for k,f in metrics.items()}
        assert sums[method]-sums['V3']==p['delta']
        out[method]=dict(patch=p,sse=sums)
    return out


def analyse(case,raw,prior,repeat,archive):
    xyz=g.coordinates(case)
    flags,_,_=g.planes(prior[-1],xyz)
    valid=flags[0,...,3]
    possible=observe(raw[-1],flags)
    masks=sp.stage(valid)
    np.testing.assert_array_equal(raw[0],prior[0])
    np.testing.assert_array_equal(raw[0],repeat[0])
    pixels=dict(V3=raw[0],beech=prior[g.NAMES.index('beech')],halfway=repeat[sp.RUN.index('halfway')])
    pixels.update(dict(zip(VARS,raw[1:3],strict=True)))
    metrics={n:sp.fields(v)for n,v in pixels.items()}
    scores={n:sp.reduce_metrics(f,masks)for n,f in metrics.items()}
    hashes={n:ec.digest(v.tobytes())for n,v in pixels.items()}
    for name in NAMES[:3]:
        assert hashes[name]==archive['sha'][name] and scores[name]==archive['scores'][name]
    changes={}
    for name in VARS:
        diff=pixels[name]!=pixels['beech']
        changes[name]=dict(control=int(diff[1].sum()),outside=int(diff[0][~possible].sum()),
                           changed=diff[0].any(-1).sum(1).tolist(),
                           vs_half=(pixels[name][0]!=pixels['halfway'][0]).any(-1).sum(1).tolist())
    contrasts={a+'/'+b:sp.contrast(metrics[a],metrics[b],valid,xyz,masks)for a,b in COMPARE}
    spots={}
    for d in contrasts.values():
        for tag in ('worst','worst_step'):
            for p in d[tag].values():
                x,y=p['x'],p['y']
                label=f'{x}/{y}'
                if label in spots:continue
                i,=np.where((xyz[:,0]==x)&(xyz[:,1]==y))[0]
                traces={m:(arr[0,:,i].astype(int)-arr[1,:,i]).tolist()for m,arr in pixels.items()}
                probe=raw[-1,0,:,i]
                spots[label]=dict(start=int(xyz[i,2]),valid=valid[:,i].tolist(),e=traces,
                                  gate=(probe[:,0]&1).tolist(),slot=(probe[:,0]>>6).tolist(),
                                  u_byte=probe[:,1].tolist(),n_byte=probe[:,2].tolist())
    return dict(n=len(xyz),sha=hashes,v3_channels=raw[0].size,valid=valid.sum(1).tolist(),
                possible=possible.sum(1).tolist(),transitions={k:z.sum(1).tolist()for k,z in masks.items()},
                scores=scores,changes=changes,contrasts=contrasts,spots=spots,
                at_old=old_windows(archive,xyz,metrics),strata=strata(raw[-1],flags,metrics,pixels))


def collect(tmp,old,half):
    previous=ec.prior(old)
    archive=read('stillpair')
    assert archive['capture']==json.loads((half/'record.json').read_text())
    meta=json.loads((tmp/'record.json').read_text())
    assert meta['pins']==pins()and meta['generated']==g.generated(tmp)
    data=dict(sources=provenance(),capture=meta,frames=FRAMES,strength=3.,extra=EXTRA,
              costs=costs(tmp,old),log={},records={})
    for net in NETS:
        trace,log=tmp/(net+'.bin'),tmp/(net+'.txt')
        orig=half/(net+'.bin')
        assert sha(orig)==archive['capture']['files'][net]['trace']
        assert meta['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,previous)
        for (case,raw),(k,ref),(h,repeat)in zip(blocks(trace),g.blocks(old/(net+'.bin')),ec.blocks(orig),strict=True):
            assert k==case==h
            key=net+'/'+case
            data['records'][key]=analyse(case,raw,ref,repeat,archive['records'][key])
    return data


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if len(args)==2 and sys.argv[1]=='--capture':capture(*args)
    elif len(args)==3 and sys.argv[1]=='--collect':
        data=collect(*args)
        from test_pairage import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('pairage.py --capture V3 OLD | --collect NEW OLD HALF')
