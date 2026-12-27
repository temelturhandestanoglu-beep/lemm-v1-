"""Two feature identifiers with a diagnostic physical-frame push vs shared/stock identifiers."""
from pathlib import Path
import json,os,sys,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'seed42'))
import build_seed as seed
from build_seed import BASE,LAB,h,b
OUT=LAB/'sync42'
STOCK=LAB/'batch/trained_batch.cpp'
PIN='4c32a8f38617e563741327279e5a333567b1511972aede1cecbb3e179eaf8dea'

def source():
    b.check(b.sha(STOCK)==PIN,'stock host hash')
    code=STOCK.read_text()
    def edit(a,z,n=1):
        nonlocal code
        b.check(code.count(a)==n,'bad marker '+a)
        code=code.replace(a,z)
    edit('namespace {','#include "route.hpp"\nnamespace {')
    edit('const auto& job=jobs[index];','''const auto& job=jobs[index];
        const unsigned mode=(index/2)%3;
        const bool shared=mode==2;
        require(jobs.size()==18 && job.strength==std::to_string(3-index/6)
                && job.scene==((index%2)?"stripe":"bare"),"route block");''')
    edit('e.feature=pass+1;','e.feature=shared?1:pass+1;')
    edit('const auto result=rt.record_engine(gpu.cmd,e,controls);','''start_route(mode,t,pass,e.feature);
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            end_route();''')
    edit('rt.live_features()==2','rt.live_features()==(shared?1u:2u)',2)
    edit('rt.release_feature(2);','if(!shared) rt.release_feature(2);')
    return code

def manifest():
    return {p.name:b.sha(p) for p in (D/'route.hpp',Path(__file__),STOCK,OUT/'sync.cpp',OUT/'sync.o',
             OUT/'physical',*(BASE/n for n in h.PINS if n.endswith('.o')))}

def verify():
    h.verify_inputs(BASE)
    m=manifest()
    b.check(json.loads((D/'build.json').read_text())==m==json.loads((OUT/'build.json').read_text()),'sync build')
    b.check((OUT/'sync.cpp').read_text()==source(),'host')
    return m

def build():
    h.verify_inputs(BASE)
    OUT.mkdir()
    src=OUT/'sync.cpp'
    src.write_text(source())
    flags=[a.replace(str(b.CORE),str(BASE/'core')) for a in b.compile_args(BASE)[:-len(b.SOURCES)]]
    env=dict(os.environ,TMPDIR=str(OUT))
    subprocess.run([*flags,'-I'+str(D),'-c',src,'-o',OUT/'sync.o'],check=True,env=env)
    objects=[BASE/n for n in h.PINS if n.endswith('.o')]
    subprocess.run([flags[0],OUT/'sync.o',*objects,'-pthread','-ldl','-Wl,--wrap=vkCmdPushConstants',
                    '-l:libvulkan.so.1','-o',OUT/'physical'],check=True,env=env)
    h.verify_inputs(BASE)
    result=manifest()
    with (OUT/'build.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(result['physical'])

if __name__=='__main__':build()
