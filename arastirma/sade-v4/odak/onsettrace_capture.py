"""Cedar'ın çıktı yolundaki iki katkıyı ve işaretlerini geçici bir kopyayla oku."""
from pathlib import Path
import json,os,sys,shutil,tempfile
import occupancy_capture as oc
from summary import D,ROOT,E,sha,read
from gaptrace import invoke,replace

WORK=Path('/workspace/scratch/onsettrace')
NETS=('base','alt')
PAGES=('f_lo','f_hi','other_lo','other_hi')
CASES=('dark/walk30','dark/rise')
CLEAN='4fc90f20f1dbc1fdbebdc79516ec7b857ea074fe01efe8b045587a80d2094b0f'
DEVICE='llvmpipe (LLVM 20.1.2, 256 bits)'
CONDITIONS='        if(!(s==0&&(e==walk30||e==rise)))continue;'
TRACE="""
    if(!in_group())return vec3(1.);
    uvec2 locT=gl_GlobalInvocationID.xy;
    if(locT.y==0u && locT.x<256u) return vec3(locT.x,255u-locT.x,locT.x^85u)/255.;
    uint atT=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
    float trustT=now_at(atT).a;
    vec3 otherT=pc.slot==0u?b:a;
    if(!(trustT>=0. && trustT<=1. && g_new>=0. && g_new<=1. && gap>=0. && gap<=1.
       && all(lessThanEqual(abs(f),vec3(1.))) && all(lessThanEqual(abs(otherT),vec3(1.)))))
        return vec3(1.);
    uvec3 flagsT=FLAGS;
    uvec3 payloadT=uvec3(ivec3(roundEven(VECTOR*(64.*255.)))+ivec3(16384))+(flagsT<<15u);
    return vec3((payloadT>>BITS)&uvec3(255u))/255.;
"""


def instrument(src,page):
    assert src.count('vec3 otherH=pc.slot==0u?b:a;')==1
    assert src.count('vec3 f=pc.slot==0u?a:b;')==1
    assert page in PAGES
    first=page.startswith('f_')
    flags='uvec3(g_new>0.,g_new==1.,gap==0.)'if first else 'uvec3(uint(v4_valid),uint(trustT==0.),pc.slot)'
    body=TRACE.replace('FLAGS',flags).replace('VECTOR','f'if first else 'otherT')
    body=body.replace('BITS','8u' if page.endswith('hi')else '0u')
    return replace(src,'    return base+clamp(y,-reach,reach);',body)


def harness():
    h=replace(oc.harness(),'argc==5,"net larch observation output"','argc==8,"net cedar fLo fHi oLo oHi output"')
    h=replace(h,'std::ofstream out(argv[4]','std::ofstream out(argv[7]')
    h=replace(h,'        selectScene(s,e);\n        const auto mask=cohort();',CONDITIONS+'\n        selectScene(s,e);\n        const auto mask=cohort();')
    h=replace(h,'        auto c=run(gpu,net,tap,argv[3]', '        for(int page=3;page<=6;++page){\n        auto c=run(gpu,net,tap,argv[page]')
    h=replace(h,'        auto d=run(gpu,net,tap,argv[3]', '        auto d=run(gpu,net,tap,argv[page]')
    return replace(h,'        std::cout<<"CASE "', '        }\n        std::cout<<"CASE "')


def inputs():
    files=['onsettrace_capture.py','occupancy_capture.py','gaptrace.py','freshgate.py','freshtrace.py',
           'crownshader.py','evidence/parity_crown.json','evidence/freshtrace.json','../isik/after.cpp',
           '../lab/make.py','../lab/test.cpp','../v3.sha256','../../../tests/fast217.comp']
    assert read('parity_crown')['results']['cedar']['clean']==CLEAN
    return {k:sha(D/k)for k in files}


def build(tmp,base,clean):
    assert sha(clean)==CLEAN
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    (tmp/'capture.cpp').write_text(harness())
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'capture.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'capture')
    invoke(tmp/'capture','--self-check')
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    for name in ('cedar',*PAGES):
        folder=tmp/name
        folder.mkdir()
        for binary in base.glob('*.spv'):shutil.copyfile(binary,folder/binary.name)
        src=folder/'trace.comp'
        src.write_text(clean.read_text()if name=='cedar' else instrument(clean.read_text(),name))
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke(*cmd,'-DLEMMY_SADE',*flags,'-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
    for net in NETS:
        spv=tmp/(net+'.spv')
        flags=[] if net=='base' else ['-DALTERNATE_EDIT']
        invoke(*cmd,*flags,'tests/fast217.comp','-o',spv)
        invoke('spirv-val','--target-env','vulkan1.3',spv)


def run(base,clean):
    WORK.mkdir(exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=WORK))
    print(tmp,flush=True)
    pins=inputs()
    build(tmp,base,clean)
    generated={str(f.relative_to(tmp)):sha(f)for f in sorted(tmp.rglob('*'))
               if f.is_file()and f.suffix in ('.cpp','.spv','.inc','.comp')}
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    print('compiled',flush=True)
    results={}
    for net in NETS:
        out=tmp/(net+'.bin')
        log=invoke(tmp/'capture',tmp/(net+'.spv'),tmp/'cedar',*[tmp/s for s in PAGES],out,env=env)
        (tmp/(net+'.txt')).write_text(log)
        assert [s[7:]for s in log.splitlines()if s.startswith('DEVICE ')]==[DEVICE]
        sizes={}
        for line in log.splitlines():
            if line.startswith('CASE '):
                _,surface,event,count=line.split()
                sizes[surface+'/'+event]=int(count)
        assert tuple(sizes)==CASES and out.stat().st_size==4*36*sum(sizes.values())
        results[net]=dict(sizes=sizes,raw_sha256=sha(out))
        print(net,sizes,flush=True)
    assert inputs()==pins
    meta=dict(inputs=pins,generated=generated,networks=results,frames=12*2*5*len(CASES)*len(NETS),
              binaries={f.name:sha(f)for f in sorted(base.glob('*.spv'))},device=DEVICE,
              compiler=invoke('glslangValidator','--version').splitlines()[0])
    (tmp/'record.json').write_text(json.dumps(meta,indent=1))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
