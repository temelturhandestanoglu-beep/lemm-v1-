"""Compile an independent observation program. Production objects remain unchanged."""
from pathlib import Path
import json,os,sys,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'batch'))
import build_batch as h
from build_batch import b

def transform(source):
    def edit(old,new):
        nonlocal source
        b.check(source.count(old)==1,old)
        source=source.replace(old,new)
    edit('struct Job {',(D/'taps.inc').read_text()+'\nstruct Job {')
    edit('    constexpr unsigned frames=8;', '''    constexpr unsigned frames=8;
    Taps taps(gpu);
    require(jobs.size()==2 || jobs.size()==6,"two controls or full factorial and output control");''')
    edit('        const auto& job=jobs[index];','''        const auto& job=jobs[index];
        require((job.scene=="bare")==(!index) && job.strength==jobs[0].strength && job.shaders==jobs[0].shaders,"mixed taps");
        taps.start(index,job.output);''')
    edit('        unsigned calls=0,dispatches=0;', '''        taps.begin();
        unsigned calls=0,dispatches=0;''')
    edit('            const auto result=rt.record_engine(gpu.cmd,e,controls);','''            require(bool(nm.history.image)==bool(t),"explicit history required");
            taps.tap(gpu.cmd,p,t,calls,0);
            if(t)taps.tap(gpu.cmd,e.history,t,calls,1);
            const auto result=rt.record_engine(gpu.cmd,e,controls);
            taps.tap(gpu.cmd,n,t,calls,2);''')
    edit('        finish(colour);','        finish(colour);\n        taps.save(index,t,calls);')
    return '#include <fstream>' + chr(10) + source

def build(lab):
    base=lab/'large/build'
    h.verify_inputs(base)
    batch=lab/'batch/trained_batch.cpp'
    b.check(b.sha(batch)=='4c32a8f38617e563741327279e5a333567b1511972aede1cecbb3e179eaf8dea','recheck batch')
    dest=lab/'stages42'
    b.check(not dest.resolve().is_relative_to(b.REPO),'external build')
    dest.mkdir()
    src=dest/'observe.cpp'
    src.write_text(transform(batch.read_text()))
    flags=[a.replace(str(b.CORE),str(base/'core')) for a in b.compile_args(base)[:-len(b.SOURCES)]]
    obj=dest/'observe.o'
    env=dict(os.environ,TMPDIR=str(dest))
    subprocess.run([*flags,'-c',src,'-o',obj],check=True,env=env)
    ins=[base/file for file in h.PINS if file.endswith('.o')]
    subprocess.run([flags[0],obj,*ins,'-pthread','-ldl','-l:libvulkan.so.1','-o',dest/'observe'],check=True,env=env)
    h.verify_inputs(base)
    info={p.name:b.sha(p) for p in (batch,Path(__file__),D/'taps.inc',src,obj,dest/'observe',*ins)}
    with (D/'build.json').open('x') as f:json.dump(info,f,sort_keys=True,indent=2);f.write('\n')
    print(info['observe'])

if __name__=='__main__':build(Path(sys.argv[1]).resolve())
