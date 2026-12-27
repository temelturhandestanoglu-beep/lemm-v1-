"""Beech geçişlerinde ortak yarı adım için 1 ve 2 kod sınırı."""
import stillpair as sp
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import energycurve as ec
import numpy as np

WORK=Path('/workspace/scratch/pairlimit')
OUT=E/'pairlimit.json'
VARS=('limit1','limit2')
RUN=('V3',*VARS)
NAMES=('V3','beech','halfway',*VARS)
FRAMES=12*2*len(RUN)*len(CASES)*len(NETS)
ANCHOR=sp.ANCHOR
GATE=sp.GATE
PLAN='d794074a2deb8f33af05509630f854098e853fb0e309af9802e9c6b3db959fb8'
MARK='## Ölçüm sonuçları'
LIMITS={'limit1':1,'limit2':2}
EXTRA={name:GATE+"""
                vec3 pLimit=clamp(g_first,0.,1.), qLimit=clamp(g_both,0.,1.);
                float spanLimit=255.*max(v4_abs(pLimit-first),v4_abs(qLimit-o));
                float wLimit=BOUND/max(2.*BOUND,spanLimit);
                first=mix(first,pLimit,wLimit);
                o=mix(o,qLimit,wLimit);
            }
""".replace('BOUND',str(limit)+'.')for name,limit in LIMITS.items()}


def plan():
    initial=(D/'PAIRLIMIT.md').read_text().split(MARK)[0]
    assert ec.digest(initial.encode())==PLAN
    return PLAN


def variant(src,name):
    out=replace(src,ANCHOR,EXTRA[name]+ANCHOR)
    assert out.replace(EXTRA[name],'')==src
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','v4_picture('):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    s=ec.fixture(old)
    return replace(replace(s,'V3 rho2 square output','V3 limit1 limit2 output'),
                   '"V3","rho2","square"','"V3","limit1","limit2"')


def pins():
    keys=('stillpair.py','evidence/stillpair.json','gladesurface.py','energycurve.py','gladeshader.py','evidence/gladesurface.json',
          'evidence/glade-base.txt','evidence/glade-alt.txt','gaptrace.py','../v3.sha256',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['plan']=plan()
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
    for name in VARS:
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
        log=invoke(tmp/'pair',tmp/(net+'.spv'),base,*[tmp/v for v in VARS],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 288 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        meta['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,meta['files'][net],flush=True)
    assert pins()==before and meta['generated']==g.generated(tmp)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))

# END_CAPTURE

TAGS=sp.TAGS
COMPARE=(('V3','beech'),('V3','halfway'),('beech','halfway'),*((a,b)for a in NAMES[:3]for b in VARS))


def provenance():
    return {k:sha(D/k)for k in ('pairlimit.py','test_pairlimit.py','test_stillpair.py',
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


def analyse(case,raw,prior,repeat,archive):
    xyz=g.coordinates(case)
    flags,_,_=g.planes(prior[-1],xyz)
    n,_,b0,valid,_,_=np.moveaxis(flags[0],-1,0)
    possible=n&b0&valid
    masks=sp.stage(valid)
    np.testing.assert_array_equal(raw[0],prior[0])
    np.testing.assert_array_equal(raw[0],repeat[0])
    pixels=dict(V3=raw[0],beech=prior[g.NAMES.index('beech')],halfway=repeat[sp.RUN.index('halfway')])
    pixels.update(dict(zip(VARS,raw[1:],strict=True)))
    metrics={n:sp.fields(v)for n,v in pixels.items()}
    scores={n:sp.reduce_metrics(f,masks)for n,f in metrics.items()}
    hashes={n:ec.digest(v.tobytes())for n,v in pixels.items()}
    for name in NAMES[:3]:
        assert hashes[name]==archive['sha'][name] and scores[name]==archive['scores'][name]
    changes={}
    for name in VARS:
        diff=pixels[name]!=pixels['halfway']
        changes[name]=dict(control=int(diff[1].sum()),outside=int(diff[0][~possible].sum()),
                           changed=diff[0].any(-1).sum(1).tolist())
    contrasts={a+'/'+b:sp.contrast(metrics[a],metrics[b],valid,xyz,masks)for a,b in COMPARE}
    # Aynı koordinatta asıl ve sınırlı yöntemlerin hata geçmişleri.
    spots={}
    for d in contrasts.values():
        for tag in ('worst','worst_step'):
            for p in d[tag].values():
                x,y=p['x'],p['y']
                label=f'{x}/{y}'
                if label in spots:continue
                i,=np.where((xyz[:,0]==x)&(xyz[:,1]==y))[0]
                traces={m:(arr[0,:,i].astype(int)-arr[1,:,i]).tolist()for m,arr in pixels.items()}
                spots[label]=dict(start=int(xyz[i,2]),valid=valid[:,i].tolist(),e=traces)
    return dict(n=len(xyz),sha=hashes,v3_channels=raw[0].size,valid=valid.sum(1).tolist(),
                possible=possible.sum(1).tolist(),transitions={k:z.sum(1).tolist()for k,z in masks.items()},
                scores=scores,changes=changes,contrasts=contrasts,spots=spots)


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
        assert lines[0]==DEVICE and lines[-1]=='ADONE 288 frames 4 scenes 0 locked'
        own=data['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rowmap(net,own,previous)
        for (case,raw),(k,ref),(h,repeat)in zip(ec.blocks(trace),g.blocks(old/(net+'.bin')),ec.blocks(orig),strict=True):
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
        from test_pairlimit import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('pairlimit.py --capture V3 OLD | --collect NEW OLD HALF')
