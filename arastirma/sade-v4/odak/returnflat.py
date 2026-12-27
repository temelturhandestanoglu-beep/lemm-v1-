"""The four additional dark and tinted cohorts of the unchanged Denge fixture."""
from pathlib import Path
import os,sys,tempfile,math
from concurrent.futures import ThreadPoolExecutor
import fitreturn as f
from summary import read,write,D,E,ROOT,sha
from gaptrace import replace,invoke

def pins():
    return {**f.pins(),**{k:sha(D/k)for k in ('returnflat.py','../denge/fixture.py',
                         '../denge/reversal.inc','evidence/grove-base.txt','evidence/grove-alt.txt')}}

def run(base,clean):
    p=pins()
    tmp=Path(tempfile.mkdtemp(prefix='flat20-'))
    print(tmp,flush=True)
    f.build(tmp,base,clean)
    invoke(sys.executable,'-B',D.parent/'denge/fixture.py',tmp)
    src=(tmp/'after.cpp').read_text()
    src=replace(src,'"V3","weave",methodName','"V3","larch",methodName')
    src=replace(src,'unit=0;unit<24;','unit=18;unit<22;')
    src=replace(src,'frames==2880','frames==480')
    src=replace(src,'22 scenes 2 locked','4 scenes 0 locked')
    (tmp/'extra.cpp').write_text(src)
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'extra.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'extra')
    invoke(tmp/'extra','--self-check')
    print('compiled',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def evaluate(net):
        result=invoke(tmp/'extra',tmp/(net+'.spv'),base,*[tmp/n for n in f.NAMES[1:]],env=env)
        (tmp/(net+'.txt')).write_text(result)
        print(net,'finished',flush=True)
        return [s for s in result.splitlines()if s.startswith(('AFIELDS ','RROW ','AROW ','AAGE ','ADONE '))]
    with ThreadPoolExecutor(max_workers=2)as pool:logs=dict(zip(f.NETS,pool.map(evaluate,f.NETS)))
    generated={str(file.relative_to(tmp)):sha(file)for file in sorted(tmp.rglob('*'))
               if file.is_file()and file.suffix in ('.cpp','.spv','.inc','.comp')}
    assert pins()==p
    return dict(pins=p,generated=generated,log=logs,frames=960,binaries={k.name:sha(k)for k in sorted(base.glob('*.spv'))})

def verify(doc):
    assert doc['frames']==960 and doc['pins']==pins()
    assert set(doc['log'])==set(f.NETS)
    prev=read('fitreturn')
    assert doc['binaries']==prev['binaries']
    for k,v in prev['generated'].items():assert doc['generated'][k]==v
    out={n:{} for n in f.NAMES}
    for net,lines in doc['log'].items():
        def extract(rows):
            return sorted(s for s in rows if s.startswith(('AROW ','AAGE ','RROW '))and s.split()[1]in ('flat','tint')and s.split()[3]in ('V3','larch'))
        base=extract((E/('grove-'+net+'.txt')).read_text().splitlines())
        assert len(base)==24 and extract(lines)==base
        assert lines[-1]=='ADONE 480 frames 4 scenes 0 locked'
        for line in lines[:-1]:
            kind,*vals=line.split()
            if kind=='AFIELDS':
                fields=vals[3:]
                continue
            surface,event,n,*cells=vals
            key='/'.join((net,surface,event))
            row=out[n].setdefault(key,{})
            if kind=='RROW':row['reverse']=list(map(float,cells))
            elif kind=='AAGE':
                assert len(cells)==6
                row.update({'age'+str(i):float(v)for i,v in enumerate(cells,1)})
            else:
                assert kind=='AROW'
                row.update(zip(fields,map(float,cells),strict=True))
    for n,group in out.items():
        assert len(group)==8
        for key,z in group.items():
            assert z['reverse'] and all(math.isfinite(v)for v in z['reverse'])
            assert abs(sum(z['age'+str(j)]for j in range(1,7))/6.-z['first6'])<1.e-10
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        d=run(*[Path(k).resolve()for k in sys.argv[1:]])
        verify(d)
        write('returnflat',d)
    else:verify(read('returnflat'))
