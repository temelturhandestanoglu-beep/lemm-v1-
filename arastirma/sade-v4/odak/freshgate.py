"""Two controlled interventions on Cedar, measured only at 3.00 on the matched driver."""
from pathlib import Path
import math,shutil,tempfile,sys,os
from concurrent.futures import ThreadPoolExecutor
from summary import D,ROOT,E,sha,read,write
from gaptrace import invoke,replace
from fitmatched import DEVICE
from fitreturn import NETS
METHODS=('V3','elm','cedar','unused','empty')
FIELDS=('AROW ','AAGE ','RROW ')

def variants(src):
    out={}
    for name in METHODS[3:]:
        tmp=src
        if name=='empty':
            tmp=replace(tmp,'float v4_gap=0.;','bool emptyF=false; float v4_gap=0.;')
            tmp=replace(tmp,'v4_valid=usable;','v4_valid=usable; emptyF=(now_at(g_place[0]).a==0.);')
        gate='emptyF' if name=='empty' else '!v4_valid'
        tmp=replace(tmp,'precise float addedC=0.;','float exposedF=('+gate+')?g_new:0.; precise float addedC=0.;')
        assert tmp.count('if(gap>0. || g_new>0.)')==2
        tmp=tmp.replace('if(gap>0. || g_new>0.)','if(gap>0. || exposedF>0.)')
        tmp=replace(tmp,'addedC=(clamp(g_new,0.,1.)','addedC=(clamp(exposedF,0.,1.)')
        for key in ('texelFetch(','barrier(','imageStore(','imageLoad(','post(','st_meta('):
            assert src.count(key)==tmp.count(key)
        out[name]=tmp
    return out

def pins():
    return {k:sha(D/k) for k in ('freshgate.py','test_freshgate.py','crownshader.py','evidence/cost-crown.json',
        'evidence/crown-base.txt','evidence/crown-alt.txt','../denge/fixture.py','../denge/reversal.inc',
        '../isik/after.cpp','../lab/test.cpp','../lab/make.py','../v3.sha256','gaptrace.py','fitmatched.py')}

def build(tmp,base,inputs):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    invoke(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    invoke(sys.executable,'-B',D.parent/'denge/fixture.py',tmp)
    src=(tmp/'after.cpp').read_text()
    src=replace(src,'"V3","weave",methodName','"V3","elm",methodName')
    src=replace(src,'unit<24;','unit<22;')
    src=replace(src,'frames==2880','frames==2640')
    src=replace(src,'22 scenes 2 locked','22 scenes 0 locked')
    (tmp/'fresh.cpp').write_text(src)
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-DSADE_LIGHT_AGES','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'fresh.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'fresh')
    invoke(tmp/'fresh','--self-check')
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    controls={k:(inputs/(k+'_clean.comp')).read_text() for k in METHODS[1:3]}
    for k in controls:assert sha(inputs/(k+'_clean.comp'))==read('cost-crown')[k]['source']
    for k,program in {**controls,**variants(controls['cedar'])}.items():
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

def run(base,inputs):
    tmp=Path(tempfile.mkdtemp(prefix='exposure21-'))
    print(tmp,flush=True)
    p=pins()
    build(tmp,base,inputs)
    print('built',flush=True)
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    def execute(net):
        logs=invoke(tmp/'fresh',tmp/(net+'.spv'),base,*[tmp/n for n in METHODS[1:]],env=env)
        (tmp/(net+'.txt')).write_text(logs)
        print(net,'done',flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(execute,NETS))
    assert p==pins()
    return collect(tmp,base)

def collect(tmp,base):
    log={}
    for k in NETS:
        lines=(tmp/(k+'.txt')).read_text().splitlines()
        assert lines[0]==DEVICE and not any('ERROR'in l for l in lines)
        log[k]=[s for s in lines if s.startswith((*FIELDS,'ADONE ','AFIELDS '))]
    return dict(pins=pins(),log=log,device=DEVICE,frames=5280,
        binaries={f.name:sha(f)for f in sorted(base.glob('*.spv'))},
        generated={str(f.relative_to(tmp)):sha(f)for f in sorted(tmp.rglob('*'))if f.is_file()and f.suffix in ('.comp','.spv','.cpp','.inc')},
        raw={k:sha(tmp/(k+'.txt'))for k in NETS})

def verify(doc):
    assert doc['pins']==pins() and doc['device']==DEVICE and doc['frames']==5280
    prior=read('fitreturn')
    assert doc['binaries']==prior['binaries'] and set(doc['log'])==set(NETS)
    for n in METHODS[1:3]:assert doc['generated'][n+'/v.comp']==read('cost-crown')[n]['source']
    result={n:{}for n in METHODS}
    for k,lines in doc['log'].items():
        assert doc['generated'][k+'.spv']==prior['generated'][k+'.spv']
        assert lines[-1]=='ADONE 2640 frames 22 scenes 0 locked'
        controls=lambda data:sorted(l for l in data if l.startswith(FIELDS)and l.split()[3]in METHODS[:3])
        latest=controls(lines)
        assert len(latest)==198 and latest==controls((E/('crown-'+k+'.txt')).read_text().splitlines())
        assert len(lines)==332
        for line in lines[:-1]:
            tag,s,e,n,*values=line.split()
            if tag=='AFIELDS':
                fields=values
                continue
            cell=result[n].setdefault('/'.join((k,s,e)),{})
            nums=list(map(float,values))
            assert all(math.isfinite(v)for v in nums)
            assert tag not in cell
            cell[tag]=dict(zip(fields,nums,strict=True))if tag=='AROW'else nums
    for n,rows in result.items():
        assert len(rows)==44 and rows.keys()==result['V3'].keys()
        for k,r in rows.items():
            assert set(r)=={'AROW','RROW','AAGE'} and len(r['AAGE'])==6
            assert r['AROW']['pixels']==result['V3'][k]['AROW']['pixels']
            assert abs(sum(r['AAGE'])/6.-r['AROW']['first6'])<1.e-10
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        data=(collect if sys.argv[1]=='--collect' else run)(*[Path(v).resolve()for v in sys.argv[2:]])
        write('freshgate',data)
    verify(read('freshgate'))
