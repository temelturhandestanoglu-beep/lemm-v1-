"""On a fixed V3-stable mask compare pre-boost q with the actual 3.00 output."""
from pathlib import Path
import json,sys,os,subprocess,tempfile,re,shutil
from diagonal import D,ROOT,call,sha,NAMES
from summary import read
import diacheck

def replace(text,a,b):
    assert text.count(a)==1,a
    return text.replace(a,b)

def observe(tmp,v3):
    diacheck.check()
    frozen=read('diagonal')
    source=(D/'diagonal.cpp').read_text()
    source=replace(source,'int main(',(D/'attribution.cpp').read_text()+'\nint main(')
    source=replace(source,'        auto ref=playClip(argv[2],true),empty=playClip(argv[2],false);',
          '''        auto ref=playClip(argv[2],true),pairOnly=playClip(argv[3],true);
        equalInputs(ref,pairOnly);''')
    i=source.index('        std::cout<<"DROW')
    j=source.index('    return 0;',i)
    source=source[:i]+'''        for(int i=4;i<argc;++i){
            auto a=playClip(argv[i],true);
            equalInputs(ref,a);
            countAt(ref,pairOnly,a,kind,i-4);
        }
    }
    std::cout<<"END "<<(argc-2)*4*Length<<std::endl;
'''+source[j:]
    (tmp/'observer.cpp').write_text(source)
    call('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    for p in [D.parent/'lab/make.py',D/'gradshader.py',D/'openingshader.py']:
        call(sys.executable,'-B',p,tmp)
    inc=(D.parent/'lab/test.cpp').read_text().split('int main(')[0]
    (tmp/'lab.inc').write_text(replace(inc,'void paintLab(','void paintUnused('))
    core=ROOT/'third_party/mochizuki/windows/src/core'
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    headers=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    call('g++','-std=c++20','-O2','-pthread','-I'+headers,'-I'+str(core),'-I'+str(tmp),'-Itests',
         tmp/'observer.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'obs')
    def compile_shader(p,out,*flags):
        call('glslangValidator','-V','--target-env','vulkan1.3',*flags,'-I'+str(fast),p,'-o',out)
        call('spirv-val','--target-env','vulkan1.3',out)
    # Intercept only the value entering the final estimator, for measurement only.
    marker=tmp/'marker_clean.comp'
    marker.write_text(replace((tmp/'settle_clean.comp').read_text(),
        '    return base+clamp(y,-reach,reach);','    return base;'))
    files=['attribution.py','attribution.cpp','evidence/diagonal.json','diacheck.py']
    result=dict(scope='diagnostic pre-boost comparison in RGB8 only',frames=864,marker=sha(marker),
                inputs={p:sha(D/p)for p in files},fields='both_small output_only input_only both_large equal grow shrink output_magnitude'.split(),samples={})
    paths=[v3]
    assert [sha(v3/('renodx_il_sade'+s+'.spv'))for s in ('','_ga')]==frozen['programs']['V3']
    for name in ['marker',*NAMES[1:]]:
        src=tmp/(name+'_clean.comp')
        path=tmp/name
        path.mkdir()
        paths.append(path)
        for p in v3.glob('*.spv'):shutil.copy(p,path/p.name)
        for tag,flags in [('',()),('_ga',('-DNR_STYLE_GRADE_CLOSED',))]:
            compile_shader(src,path/('renodx_il_sade'+tag+'.spv'),'-DLEMMY_SADE',*flags)
        if name!='marker':
            assert sha(src)==frozen['shaders'][name]
            assert [sha(path/('renodx_il_sade'+s+'.spv'))for s in ('','_ga')]==frozen['programs'][name]
    env={k:v for k,v in os.environ.items() if not k.startswith('NR_IL_')}
    env['NR_RDX_DIRECT_READBACK']='1'
    for net,flags in [('base',()),('alt',('-DALTERNATE_EDIT',))]:
        compile_shader('tests/fast217.comp',tmp/'net.spv',*flags)
        assert sha(tmp/'net.spv')==frozen['programs'][net]
        proc=subprocess.run([tmp/'obs',tmp/'net.spv',*paths],cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if proc.returncode:raise RuntimeError(proc.stdout[-1000:])
        assert not re.search('Validation Error|SYNC-HAZARD|VUID-| ERROR',proc.stdout)
        assert proc.stdout.splitlines().count('END 432')==1
        cases=result['samples'][net]={str(k):{m:[]for m in NAMES[1:]} for k in range(4)}
        for line in proc.stdout.splitlines():
            if not line.startswith('STEP '):continue
            _,k,i,t,*vals=line.split()
            rows=cases[k][NAMES[int(i)+1]]
            assert int(t)==len(rows)+1 and len(vals)==8
            vals=list(map(int,vals))
            assert min(vals)>=0 and sum(vals[:4])==sum(vals[4:7])
            rows.append(vals)
        for k,table in cases.items():
            for name,rows in table.items():
                old=frozen['samples'][net][k][name]
                assert len(rows)==11
                assert sum(sum(v[:4])for v in rows)==old['v3_stable']['count']
                assert sum(v[1]+v[3]for v in rows)==old['new']
                assert sum(v[7]for v in rows)==old['v3_stable']['sum']
                for r,s in zip(rows,table['settle'],strict=True):
                    assert sum(r[:4])==sum(s[:4]) and r[2]+r[3]==s[2]+s[3]
        print(net,'OK',flush=True)
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:result=observe(Path(tmp),Path(sys.argv[1]).resolve())
    (D/'evidence/attribution.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
