"""Observe real pre pushes in paired Tek Akış trials. Core objects remain unchanged."""
from pathlib import Path
import json,subprocess,sys,os
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'stages42'))
import build_trace as bt
from build_trace import b,h
LAB=Path('/workspace/scratch/mochi40')
OUT=LAB/'seed42'
BASE=LAB/'large/build'
OBS=LAB/'stages42/observe.cpp'
SRC='ffc456e8577c89e46801be37bf20d60e58c8ce2312e53e9f19096427b5502b0a'
def source():
    b.check(b.sha(OBS)==SRC,'base launcher')
    code=OBS.read_text()
    def edit(a,z,n=1):
        nonlocal code
        b.check(code.count(a)==n,'missing '+a)
        code=code.replace(a,z)
    edit('namespace {','#include "seed_log.hpp"\nnamespace {')
    edit('jobs.size()==2 || jobs.size()==6','jobs.size()==4')
    edit('two controls or full factorial and output control','two pairs required')
    edit('(job.scene=="bare")==(!index)','(job.scene=="bare")==((index&1)==0) && job.strength=="1"')
    edit('taps.start(index,job.output);','''const bool single=index>=2;
        taps.start(index%2,job.output);
        require(taps.mask==0,"no intervention");''')
    edit('e.feature=pass+1;','''e.feature=single ? 1u : pass+1;
            std::printf("CHAIN frame=%u pass=%u feature=%u\\n",t,pass,unsigned(e.feature));''')
    edit('const auto result=rt.record_engine(gpu.cmd,e,controls);','''seed_begin();
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            seed_end();''')
    edit('rt.live_features()==2','rt.live_features()==(single?1u:2u)',2)
    edit('rt.release_feature(2);','if(!single)rt.release_feature(2);')
    return code

def verify():
    h.verify_inputs(BASE)
    result=manifest()
    b.check(json.loads((D/'build.json').read_text())==result and
            json.loads((OUT/'build.json').read_text())==result,'seed build')
    b.check((OUT/'seed.cpp').read_text()==source(),'changed launcher')
    return result

def manifest():
    items=[D/'seed_log.hpp',Path(__file__),OBS,OUT/'seed.cpp',OUT/'seed.o',OUT/'seed',
           *(BASE/key for key in h.PINS if key.endswith('.o'))]
    return {p.name:b.sha(p) for p in items}

def build():
    h.verify_inputs(BASE)
    OUT.mkdir()
    src=OUT/'seed.cpp'
    src.write_text(source())
    flags=[a.replace(str(b.CORE),str(BASE/'core')) for a in b.compile_args(BASE)[:-len(b.SOURCES)]]
    obj=OUT/'seed.o'
    env=dict(os.environ,TMPDIR=str(OUT))
    subprocess.run([*flags,'-I'+str(D),'-c',src,'-o',obj],check=True,env=env)
    ins=[BASE/file for file in h.PINS if file.endswith('.o')]
    subprocess.run([flags[0],obj,*ins,'-pthread','-ldl','-Wl,--wrap=vkCmdPushConstants',
                    '-l:libvulkan.so.1','-o',OUT/'seed'],check=True,env=env)
    h.verify_inputs(BASE)
    record=manifest()
    with (OUT/'build.json').open('x') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(record['seed'])

if __name__=='__main__':build()
