"""Independent local ablation. Split the exact-fit early return from the centre gate."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys,os,json,shutil,tempfile,hashlib,math
from summary import D,ROOT,read,write,sha
from gaptrace import invoke,replace
from occupancy_capture import CLEAN,NETS
HEAD='if (fits >= 1.0) return old_share;'
LAMP='float centre=v4_change<0.?1.:smoothstep(.5/255.,3./255.,v4_change);'
PAIR='''float pairedSignal=min(abs(dot(u,vec3(1./3.))),abs(dot(v,vec3(1./3.))));
        float centre=v4_change<0.?1.:smoothstep(.5/255.,3./255.,max(v4_change,pairedSignal));'''
NAMES=('V3','larch','nofit','openlamp','paired')

def variants(s):
    out=dict(larch=s,nofit=replace(s,HEAD,'if (fits >= 1.0) { v4_change=0.; return old_share; }'),
             openlamp=replace(s,LAMP,'float centre=1.;'),paired=replace(s,LAMP,PAIR))
    for p in out.values():
        for field in ('texelFetch(','barrier(','imageStore(','imageLoad(','post(','st_meta('):
            assert p.count(field)==s.count(field)
    return out

def pins():
    return {k:sha(D/k)for k in ('fitreturn.py','test_fitreturn.py','gaptrace.py','occupancy_capture.py',
        '../isik/after.cpp','../lab/test.cpp','../lab/make.py','../v3.sha256','evidence/grovelight.json','evidence/occupancy.json')}

def build(tmp,base,clean):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    assert sha(clean)==CLEAN
    invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    body=(D.parent/'isik/after.cpp').read_text()
    body=replace(body,'"V3","hybrid",methodName','"V3","larch",methodName')
    # Retain all original 3.00 cases. This diagnostic has no lower-level endpoint runs.
    body=replace(body,'unit<20;','unit<18;')
    body=replace(body,'frames==2400','frames==2160')
    body=replace(body,'18 scenes 2 locked','18 scenes 0 locked')
    (tmp/'runner.cpp').write_text(body)
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'runner.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'runner')
    invoke(tmp/'runner','--self-check')
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    for k,program in variants(clean.read_text()).items():
        folder=tmp/k
        folder.mkdir()
        for binary in base.glob('*.spv'):shutil.copyfile(binary,folder/binary.name)
        src=folder/'v.comp'
        src.write_text(program)
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke(*cmd,'-DLEMMY_SADE',*flags,'-I'+str(fast),src,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
    for net in NETS:
        spv=tmp/(net+'.spv')
        flags=[] if net=='base' else ['-DALTERNATE_EDIT']
        invoke(*cmd,*flags,'tests/fast217.comp','-o',spv)
        invoke('spirv-val','--target-env','vulkan1.3',spv)

def decode(lines):
    rows={n:{} for n in NAMES}
    for net,log in lines.items():
        assert log[-1]=='ADONE 2160 frames 18 scenes 0 locked'
        for line in log:
            kind,*vals=line.split()
            if kind=='AFIELDS':
                fields=vals[3:]
                continue
            if kind=='ADONE':continue
            surface,event,name,*cells=vals
            k='/'.join((net,surface,event))
            if kind=='AAGE':
                assert len(cells)==6 and k not in rows[name]
                rows[name][k]={'age'+str(i):float(v)for i,v in enumerate(cells,1)}
            else:
                assert kind=='AROW' and len(rows[name][k])==6
                rows[name][k].update(zip(fields,map(float,cells),strict=True))
    return rows

def verify(d):
    assert d['pins']==pins() and d['frames']==4320 and set(d['log'])==set(NETS)
    assert d['generated']['larch/v.comp']==CLEAN
    r=decode(d['log'])
    previous=read('grovelight')['rows']
    for n,group in r.items():
        assert len(group)==36 and set(group)==set(r['V3'])
        for key,z in group.items():
            assert all(math.isfinite(a) and a>=0. for a in z.values())
            assert abs(sum(z['age'+str(j)] for j in range(1,7))/6.-z['first6'])<1.e-10
            if n in ('V3','larch')and key in previous[n]:
                for k,a in previous[n][key].items():assert a==z[k],(n,key,k,a,z[k])
            assert z['pixels']==r['V3'][key]['pixels']
        assert len(set(group)&set(previous['larch']))==18
    return r

def run(base,clean):
    tmp=Path(tempfile.mkdtemp(prefix='match20-'))
    print(tmp,flush=True)
    p=pins()
    build(tmp,base,clean)
    print('compiled',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def evaluate(net):
        result=invoke(tmp/'runner',tmp/(net+'.spv'),base,*[tmp/n for n in NAMES[1:]],env=env)
        (tmp/(net+'.txt')).write_text(result)
        print(net,'finished',flush=True)
        return [s for s in result.splitlines() if s.startswith(('AAGE ','AROW ','AFIELDS ','ADONE '))]
    with ThreadPoolExecutor(max_workers=2) as pool:logs=dict(zip(NETS,pool.map(evaluate,NETS)))
    assert p==pins()
    generated={str(f.relative_to(tmp)):sha(f)for f in sorted(tmp.rglob('*'))
               if f.is_file() and f.suffix in ('.cpp','.spv','.inc','.comp')}
    return dict(pins=p,generated=generated,log=logs,frames=4320,
                binaries={f.name:sha(f)for f in sorted(base.glob('*.spv'))},
                compiler=invoke('glslangValidator','--version').splitlines()[0])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        d=run(*[Path(k).resolve()for k in sys.argv[1:]])
        verify(d)
        write('fitreturn',d)
    else:verify(read('fitreturn'))
