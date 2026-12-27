"""Yalnız Maple'daki k çarpanını değiştiren iki geçici yerel Vulkan tanısı."""
import os,sys,hashlib,json,tempfile,shutil
from pathlib import Path
from gladesurface import D,E,ROOT,NETS,CASES,DEVICE,invoke,replace,sha,read
import gladesurface as g
import numpy as np

WORK=Path('/workspace/scratch/energycurve')
OUT=E/'energycurve.json'
VARS=('rho2','square')
RUN=('V3',*VARS)
NAMES=('V3','beech','maple',*VARS)
FRAMES=12*2*len(RUN)*len(CASES)*len(NETS)
ANCHOR='        addedC=v4_valid?0.:(clamp(g_new,0.,1.)*(1.-gap))*supportH;'
EXTRA=dict(rho2="""
        precise float rhoE=max(0.,1.-sqrt(energyR/max(energyF,1.e-12)));
        addedC*=rhoE*rhoE;""",square="""
        addedC*=addedC;""")


def variant(src,name):
    out=replace(src,ANCHOR,ANCHOR+EXTRA[name])
    assert out.replace(EXTRA[name],'')==src
    for op in ('imageStore(','imageLoad(','barrier(','texelFetch(','texture(','st_meta(','post(','pc.strength_delta'):
        assert src.count(op)==out.count(op)
    return out


def fixture(old):
    s=g.fixture(old)
    s=replace(s,'argc==10,"net V3 elm ash birch beech maple flag output"','argc==6,"net V3 rho2 square output"')
    s=replace(s,'"V3","elm","ash","birch","beech","maple","flag"','"V3","rho2","square"')
    s=replace(s,'for(int i=1;i<7;i++)','for(int i=1;i<3;i++)')
    s=replace(s,'std::ofstream out(argv[9]','std::ofstream out(argv[5]')
    s=replace(s,'for(int id=0;id<7;id++)','for(int id=0;id<3;id++)')
    s=replace(s,s[s.index('                if(id==6)'):s.index('                for(int age=0;age<6;age++)for(auto [j,start]:mask)')],'')
    s=replace(s,'if(id<6)assess','assess')
    return replace(s,'frames==672','frames==288')


def pins():
    keys=('gladesurface.py','test_gladesurface.py','gladeshader.py','evidence/gladesurface.json',
          'evidence/glade-base.txt','evidence/glade-alt.txt','gaptrace.py','../v3.sha256',
          '../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')
    p={k:sha(D/k)for k in keys}
    p['capture']=hashlib.sha256(Path(__file__).read_bytes().split(b'\n# END_CAPTURE\n')[0]).hexdigest()
    return p


def prior(folder):
    doc=read('gladesurface')
    meta=doc['capture']
    assert json.loads((folder/'record.json').read_text())==meta
    assert meta['device']==DEVICE and meta['generated']==g.generated(folder)
    for net in NETS:assert sha(folder/(net+'.bin'))==meta['files'][net]['trace']
    assert meta['generated']['maple/v.comp']==read('parity_glade')['results']['maple']['clean']
    return doc


def build(tmp,old):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    for ext in ('*.inc','*.spv'):
        for f in old.glob(ext):shutil.copyfile(f,tmp/f.name)
    (tmp/'curve.cpp').write_text(fixture((old/'after.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),
           '-I'+str(tmp),'-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'curve.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'curve')
    invoke(tmp/'curve','--self-check')
    maple=(old/'maple/v.comp').read_text()
    for name in VARS:
        d=tmp/name
        d.mkdir()
        for f in (old/'maple').glob('*.spv'):shutil.copyfile(f,d/f.name)
        src=d/'v.comp'
        src.write_text(variant(maple,name))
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
    previous=prior(old)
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
        log=invoke(tmp/'curve',tmp/(net+'.spv'),base,*[tmp/v for v in VARS],path,env=env)
        assert log.splitlines()[0]==DEVICE and 'ADONE 288 frames 4 scenes 0 locked'in log
        text=tmp/(net+'.txt')
        text.write_text(log)
        meta['files'][net]=dict(trace=sha(path),log=sha(text))
        print(net,meta['files'][net],flush=True)
    assert pins()==before and meta['generated']==g.generated(tmp)
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))

# END_CAPTURE


def digest(data):
    return hashlib.sha256(data).hexdigest()


def provenance():
    return {file:sha(D/file)for file in ('energycurve.py','test_energycurve.py','cost.py','../koruma/shadercheck.py',
                                       'evidence/cost-glade.json')}


def compile_stats(tmp,old):
    from cost import check
    cc=check.Compiler('libshaderc.so.1')
    mode=cc.compile_options_set_optimization_level
    cc.compile_options_set_optimization_level=lambda opts,unused:mode(opts,2)
    programs={}
    maple=(old/'maple/v.comp').read_text()
    for name in ('beech','maple',*VARS):
        folder=(tmp if name in VARS else old)/name
        f=folder/'v.comp'
        if name in VARS:assert f.read_text()==variant(maple,name)
        includes={}
        src=check.expand(check.read(f).decode(),ROOT/check.FAST,includes).encode()
        binary,asm=cc.compile(src,['LEMMY_SADE'])
        cc.validate(binary)
        meta=check.inspect(binary,asm)
        perf={**meta['counts'],'sha256':meta['sha256']}
        if name not in VARS:assert perf==read('cost-glade')[name]['perf']
        programs[name]=dict(source=sha(f),includes=includes,perf=perf)
        for suffix in ('','_ga'):
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            assembly=invoke('spirv-dis',spv).encode()
            meta=check.inspect(spv.read_bytes(),assembly)
            programs[name]['vulkan'+suffix]={**meta['counts'],'sha256':meta['sha256']}
    return programs


def blocks(path):
    data=np.fromfile(path,dtype=np.uint8)
    assert data.size==36*len(RUN)*sum(g.SIZES.values())
    for case in CASES:
        n=g.SIZES[case]
        end=36*len(RUN)*n
        yield case,data[:end].reshape(len(RUN),2,6,n,3)
        data=data[end:]
    assert not data.size


def rows(net,lines,doc):
    current=g.selected(lines,RUN)
    previous=g.selected(doc['log'][net],NAMES[:3])
    for k,v in g.selected(lines,('V3',)).items():assert v==previous[k]
    ref=g.selected((E/f'glade-{net}.txt').read_text().splitlines(),NAMES[:3])
    assert previous==ref
    return {**previous,**current}


def analyse(case,raw,prior,old):
    xyz=g.coordinates(case)
    flags,on,weight=g.planes(prior[-1],xyz)
    prior_rgb={n:prior[g.NAMES.index(n)]for n in NAMES[:3]}
    np.testing.assert_array_equal(raw[0],prior_rgb['V3'])
    pixel={**prior_rgb,**dict(zip(VARS,raw[1:],strict=True))}
    groups=g.groups(on,flags[0,:,:,2])
    metrics={n:g.errors(v)for n,v in pixel.items()}
    scores={n:g.measure(v,groups)for n,v in metrics.items()}
    counts={k:int(m.sum())for k,m in groups.items()}
    assert old['counts']==counts
    for n in NAMES[:3]:assert scores[n]==old['scores'][n]
    changes={}
    comparisons={}
    for name in VARS:
        for a in NAMES[:3]:
            key=a+'/'+name
            comparisons[key]=g.compare(metrics[a],metrics[name],on,xyz)
            diff=pixel[a]!=pixel[name]
            changes[key]=dict(control=int(diff[1].sum()),off=int(diff[0][~on].sum()),
                              changed=diff[0].any(2).sum(1).tolist())
    return dict(v3_channels=raw[0].size,sha={n:digest(v.tobytes())for n,v in pixel.items()},counts=counts,
                on=on.sum(1).tolist(),scores=scores,peak={n:int(t['peak'].max())for n,t in metrics.items()},
                changes=changes,contrasts=comparisons)


def collect(tmp,old):
    previous=prior(old)
    meta=json.loads((tmp/'record.json').read_text())
    assert meta['pins']==pins() and meta['generated']==g.generated(tmp)
    doc=dict(sources=provenance(),capture=meta,frames=FRAMES,strength=3.,extra=EXTRA,
             costs=compile_stats(tmp,old),log={},records={})
    for net in NETS:
        trace=tmp/(net+'.bin')
        log=tmp/(net+'.txt')
        assert meta['files'][net]==dict(trace=sha(trace),log=sha(log))
        lines=log.read_text().splitlines()
        assert lines[0]==DEVICE and lines[-1]=='ADONE 288 frames 4 scenes 0 locked'
        own=doc['log'][net]=[l for l in lines if l.startswith(g.TAGS)]
        assert len(own)==36
        rows(net,own,previous)
        for (case,raw),(k,ref)in zip(blocks(trace),g.blocks(old/(net+'.bin')),strict=True):
            assert k==case
            key=net+'/'+case
            doc['records'][key]=analyse(case,raw,ref,previous['records'][key])
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=4:raise SystemExit('energycurve.py --capture V3 OLD | --collect NEW OLD')
    args=[Path(a).resolve()for a in sys.argv[2:]]
    if sys.argv[1]=='--capture':capture(*args)
    elif sys.argv[1]=='--collect':
        data=collect(*args)
        from test_energycurve import verify
        verify(data)
        OUT.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        print(data['frames'],sha(OUT))
    else:raise SystemExit('Geçersiz işlem')
