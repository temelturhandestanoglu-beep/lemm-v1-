"""Ablate only the final wall transition in the pinned 3.00 Plum shader."""
import json,os,shutil,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import orchardsurface as a
from summary import D,ROOT,sha,read
from gaptrace import invoke,replace

NAMES=('plum','plain','full','phase')
NETS=tuple(a.NETS)
END="""                precise float halfD=127.5*max(v4_abs(orgP-first),v4_abs(orgQ-o));
                precise float pairW=.5*min(1.,g_new/max(halfD,1.e-12));
                first=mix(first,orgP,pairW);
                o=mix(o,orgQ,pairW);"""
PHASE="""                precise vec3 ownA=orgP-first;
                precise vec3 ownB=(orgQ-o)-ownA;
                o=clamp(o+(pc.slot==0u ? ownA : ownB),0.,1.);
                if(pc.slot==0u) first=orgP;"""


def phase(p,q,r,s,slot):
    return (r if slot==0 else p),np.clip(q+((r-p)if slot==0 else (s-q)-(r-p)),0.,1.)


def laws(src):
    assert src.count(END)==1
    return dict(plum=src,plain=src.replace(END,''),full=src.replace(END,'                first=orgP; o=orgQ;'),
                phase=src.replace(END,PHASE))


def harness(src):
    begin=src.index('                if(id==6)for(')
    src=src[:begin]+src[src.index('                for(int age=0;',begin):]
    for before,after in (
        ('argc==10','argc==7'),('net V3 aspen olive cherry plum quince flag output','net plum plain full phase output'),
        ('"V3","aspen","olive","cherry","plum","quince","flag"','"plum","plain","full","phase"'),
        ('i=1;i<7;i++','i=0;i<4;i++'),('argv[9]','argv[6]'),('id<7','id<4'),
        ('if(id<6)assess','assess'),('frames==672','frames==384')):
        src=replace(src,before,after)
    return src


def sources():
    return {k:sha(D/k)for k in ('wallcapture.py','test_wallcapture.py','WALLCONTRAST-PLAN.md',
           'orchardsurface.py','evidence/surface_orchard.json','evidence/parity_orchard.json',
           'gaptrace.py','../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp')}


def prepare(old,tmp):
    capture=read('surface_orchard')['capture']
    assert capture==json.loads((old/'record.json').read_text())
    assert a.generated(old)==capture['generated'] and a.sources()==capture['sources']
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    core=ROOT/'third_party/mochizuki/windows/src/core'
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    tmp.mkdir(parents=True,exist_ok=False)
    for path in old.glob('*.inc'):shutil.copyfile(path,tmp/path.name)
    (tmp/'surface.cpp').write_text(harness((old/'surface.cpp').read_text()))
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O1','-pthread','-DSADE_LIGHT_AGES',
           '-I'+str(core),'-I'+str(tmp),'-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'surface.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'surface')
    assert 'ACHECK 22' in invoke(tmp/'surface','--self-check')
    for net in NETS:
        shutil.copyfile(old/(net+'.spv'),tmp/(net+'.spv'))
        assert sha(old/(net+'.bin'))==capture['files'][net]['trace']
        assert sha(old/(net+'.txt'))==capture['files'][net]['log']
    src=old/'plum'
    assert sha(src/'v.comp')==read('parity_orchard')['results']['plum']['clean']
    for name,law in laws((src/'v.comp').read_text()).items():
        folder=tmp/name
        folder.mkdir()
        for p in src.glob('*.spv'):shutil.copyfile(p,folder/p.name)
        shader=folder/'v.comp'
        shader.write_text(law)
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke('glslangValidator','-V','--target-env','vulkan1.3','-DLEMMY_SADE',*flags,
                   '-I'+str(fast),shader,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
            if name=='plum':assert sha(spv)==sha(src/spv.name)
        print('compiled',name,flush=True)
    assert capture['generated']==a.generated(old)


def record(old,tmp):
    pins=sources()
    prepare(old,tmp)
    info=dict(sources=pins,generated=a.generated(tmp),device=a.DEVICE,
              compiler=invoke('glslangValidator','--version').splitlines()[0],host=sha(tmp/'surface'))
    def single(net):
        env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_')and k!='SADE_HUE_TEST'}
        env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
        path=tmp/(net+'.bin')
        log=invoke(tmp/'surface',tmp/(net+'.spv'),*[tmp/n for n in NAMES],path,env=env)
        text=tmp/(net+'.txt')
        text.write_text(log)
        assert log.splitlines()[0]==a.DEVICE and log.splitlines()[-1]=='ADONE 384 frames 4 scenes 0 locked'
        assert len([s for s in log.splitlines()if s.startswith(a.TAGS)])==48
        data=np.fromfile(path,dtype=np.uint8)
        for case,block in a.blocks(old/(net+'.bin')):
            n=len(block[4].reshape(-1))
            np.testing.assert_array_equal(data[:n],block[4].reshape(-1))
            data=data[4*n:]
        assert not data.size
        print(net,sha(path),flush=True)
        return dict(trace=sha(path),log=sha(text))
    with ThreadPoolExecutor(max_workers=2)as pool:
        info['files']=dict(zip(NETS,pool.map(single,NETS),strict=True))
    assert info['generated']==a.generated(tmp) and info['host']==sha(tmp/'surface') and pins==sources()
    (tmp/'record.json').write_text(json.dumps(info,indent=1))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('old Orchard capture and new directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
