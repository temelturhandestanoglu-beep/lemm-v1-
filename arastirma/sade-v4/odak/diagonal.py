"""Local independent Vulkan test. Store raw integer measurements and never merge with CI."""
from pathlib import Path
import os,sys,json,subprocess,tempfile,shutil,hashlib,re
from gate import D,ROOT,sha,call
NAMES=['V3','shield','track','settle','joint','radial','collar','rebuild']
MEASURES='first second third uncovered fluctuation v3_stable stopped'.split()
FIELDS='count sum over2 peak frame x y'.split()
def parse(text):
    assert not re.search('Validation Error|SYNC-HAZARD|VUID-| ERROR',text)
    data={str(k):{} for k in range(4)}
    assert text.splitlines().count('DDONE 768')==1
    for line in text.splitlines():
        if not line.startswith('DROW '):continue
        _,k,i,*vals=line.split()
        assert len(vals)==50 and int(i)==len(data[k])
        name=NAMES[int(i)]
        row=data[k][name]={}
        for j,key in enumerate(MEASURES):
            r=row[key]=dict(zip(FIELDS,map(int,vals[j*7:j*7+7]),strict=True))
            assert r['count']>0 and 0<=r['over2']<=r['count']
            assert 0<=r['sum']<=r['peak']*r['count'] and 0<=r['peak']<=510
            assert 0<r['frame']<12 and 5<=r['x']<379 and 5<=r['y']<211
            assert r['count']==data[k]['V3'][key]['count']
        row['new']=int(vals[-1])
        assert row['v3_stable']['over2']<=row['new']<=row['v3_stable']['count']
        if i=='0':assert row['v3_stable']['sum']==row['new']==0
    for row in data.values():assert list(row)==NAMES
    return data

def run(tmp,base):
    call('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    call(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    for gen in ('grad','opening'):
        call(sys.executable,'-B',D/(gen+'shader.py'),tmp)
    src=(D.parent/'lab/test.cpp').read_text()
    stub=src[:src.index('int main(')]
    assert stub.count('void paintLab(')==1
    (tmp/'lab.inc').write_text(stub.replace('void paintLab(','void paintUnused('))
    core=ROOT/'third_party/mochizuki/windows/src/core'
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    headers=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    call('g++','-std=c++20','-O2','-pthread','-I'+headers,'-I'+str(core),'-I'+str(tmp),'-Itests',
         D/'diagonal.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'diag')
    def compile_shader(p,out,*flags):
        call('glslangValidator','-V','--target-env','vulkan1.3',*flags,'-I'+str(fast),p,'-o',out)
        call('spirv-val','--target-env','vulkan1.3',out)
    result=dict(scope='local software Vulkan, paired rendered RGB8',frames=1536,
                sources={f:sha(D/f)for f in ['diagonal.py','diagonal.cpp','gate.py','../lab/test.cpp','../lab/make.py']},
                shaders={},programs={},samples={})
    paths=[base]
    for name in NAMES:
        src=tmp/(name.lower()+'_clean.comp')
        group={'track':'grad','settle':'recovery'}.get(name,'opening')
        expected=json.loads((D/'evidence'/('cost-'+group+'.json')).read_text())[name.lower()]['source']
        assert expected==sha(src)
        result['shaders'][name]=expected
        if name!='V3':
            path=tmp/name
            path.mkdir()
            paths.append(path)
            for p in base.glob('*.spv'):shutil.copy(p,path/p.name)
            for tag,flags in [('',()),('_ga',('-DNR_STYLE_GRADE_CLOSED',))]:
                compile_shader(src,path/('renodx_il_sade'+tag+'.spv'),'-DLEMMY_SADE',*flags)
        result['programs'][name]=[sha(paths[-1]/('renodx_il_sade'+s+'.spv')) for s in ('','_ga')]
    env={k:v for k,v in os.environ.items() if not k.startswith('NR_IL_')}
    env['NR_RDX_DIRECT_READBACK']='1'
    for net,flags in [('base',()),('alt',('-DALTERNATE_EDIT',))]:
        compile_shader('tests/fast217.comp',tmp/'net.spv',*flags)
        result['programs'][net]=sha(tmp/'net.spv')
        proc=subprocess.run([tmp/'diag',tmp/'net.spv',*paths],cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if proc.returncode:raise RuntimeError(proc.stdout[-1200:])
        result['samples'][net]=parse(proc.stdout)
        print(net,'complete',flush=True)
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:res=run(Path(tmp),Path(sys.argv[1]).resolve())
    (D/'evidence/diagonal.json').write_text(json.dumps(res,indent=1)+'\n')
