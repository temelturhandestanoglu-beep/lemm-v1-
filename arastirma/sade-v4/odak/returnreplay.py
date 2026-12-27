"""Local reproducibility control: a second independent V3/Larch pass over all 22 cohorts."""
from concurrent.futures import ThreadPoolExecutor
import os,sys,tempfile
from pathlib import Path
from gaptrace import replace,invoke
from summary import D,ROOT,sha,read,write
import fitreturn as f

def run(folder,base):
    tmp=Path(tempfile.mkdtemp(prefix='recheck20-'))
    print(tmp,flush=True)
    invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    invoke(sys.executable,'-B',D.parent/'denge/fixture.py',tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    src=(tmp/'after.cpp').read_text()
    src=replace(src,'"V3","weave",methodName','"V3","larch",methodName')
    src=replace(src,'unit<24;','unit<22;')
    src=replace(src,'id<5;id++','id<2;id++')
    src=replace(src,'frames==2880','frames==1056')
    src=replace(src,'22 scenes 2 locked','22 scenes 0 locked')
    (tmp/'repeat.cpp').write_text(src)
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'repeat.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'repeat')
    invoke(tmp/'repeat','--self-check')
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def evaluate(net):
        result=invoke(tmp/'repeat',folder/(net+'.spv'),base,*[folder/n for n in f.NAMES[1:]],env=env)
        (tmp/(net+'.txt')).write_text(result)
        print(net,'finished',flush=True)
        return [s for s in result.splitlines()if s.startswith(('AROW ','AAGE ','ADONE '))]
    with ThreadPoolExecutor(max_workers=2)as pool:logs=dict(zip(f.NETS,pool.map(evaluate,f.NETS)))
    return dict(source=sha(D/'returnreplay.py'),generated=sha(tmp/'repeat.cpp'),binary=sha(tmp/'repeat'),
            binaries={k.name:sha(k)for k in sorted(base.glob('*.spv'))},
            spv={str(k.relative_to(folder)):sha(k)for k in sorted(folder.rglob('*.spv'))},
            log=logs,frames=2112)

def verify(doc):
    a,b=read('fitreturn'),read('returnflat')
    assert a['binaries']==b['binaries']==doc['binaries']
    assert doc['source']==sha(D/'returnreplay.py')and doc['frames']==2112
    for k,v in doc['spv'].items():assert a['generated'][k]==b['generated'][k]==v
    for net in f.NETS:
        original=sorted(row for d in (a,b)for row in d['log'][net]if row.startswith(('AROW ','AAGE '))and row.split()[3]in ('V3','larch'))
        assert len(original)==88 and original==sorted(doc['log'][net][:-1])
        assert doc['log'][net][-1]=='ADONE 1056 frames 22 scenes 0 locked'

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:write('returnreplay',run(*[Path(k).resolve()for k in sys.argv[1:]]))
    verify(read('returnreplay'))
