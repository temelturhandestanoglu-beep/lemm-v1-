"""Measure the missing-history weight in the original paired lighting fixture."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from statistics import mean

from summary import D, ROOT, E, sha, write, read

NAMES = ('helium','flags','no_light','no_delta','double_f')
INPUTS = (D/'gaptrace.py', D.parent/'isik/after.cpp', D.parent/'lab/test.cpp', D.parent/'lab/make.py',
          D/'nullshader.py', D/'bandshader.py', D/'nullplan.py', E/'sensitivity.json', E/'nulllight.json',
          ROOT/'tests/fast217.comp', ROOT/'tests/fast217.cpp', ROOT/'tests/sade217.cpp')
BODY = r'''
    const char* probes[]={"helium","flags","no_light","no_delta","double_f"};
    for(int s=0;s<3;++s)for(int e=rise;e<=flash5;++e){
        selectScene(s,e);
        const auto mask=cohort();
        require(mask.size()==77044,"coverage");
        Played ref,bare;
        for(int i=0;i<5;i++){
            auto scene=run(gpu,net,tap,argv[i+2],3,true,false);
            auto wall=run(gpu,net,tap,argv[i+2],3,false,false);
            verifyPair(scene,wall);
            if(!i){ref=scene;bare=wall;}
            else{equalInputs(ref,scene);equalInputs(bare,wall);}
            for(int age=0;age<6;age++){
                long err=0,ds=0,dc=0,peak=0;
                long flag[6]={};
                for(auto [j,start]:mask)for(int k=0;k<3;k++){
                    const int t=start+age;
                    int a=scene.rgb[t][j+k],b=wall.rgb[t][j+k];
                    if(i==1){
                        require((a==0||a==255)&&(b==0||b==255),"nonbinary capture");
                        flag[k]+=a==255;
                        flag[k+3]+=b==255;
                    }else{
                        err+=std::abs(a-b);
                        ds+=std::abs(a-int(ref.rgb[t][j+k]));
                        dc+=std::abs(b-int(bare.rgb[t][j+k]));
                        peak=std::max(peak,long(std::abs(a-b)));
                    }
                }
                std::cout<<"TRACE "<<surfaceNames[s]<<" "<<eventNames[e]<<" "<<probes[i]<<" "<<age+1;
                if(i==1)for(auto n:flag)std::cout<<" "<<n;
                else std::cout<<" "<<err<<" "<<ds<<" "<<dc<<" "<<peak;
                std::cout<<std::endl;
            }
        }
    }
    return 0;
'''

def replace(src, text, replacement):
    assert src.count(text)==1, text
    return src.replace(text,replacement)


def shaders(tmp):
    source=(tmp/'helium_clean.comp').read_text()
    start=source.index('    vec3 s=base-x, t=b-a;',source.index('vec3 v4_picture('))
    end=source.index('    if(in_group() && v4_valid && gap<1.)',start)
    assert source[start:end].count('d=tone;')==1
    extra = ('    if(gap>0.){\n'
             '        vec3 p2=clamp(x+f,0.,1.);\n'
             '        vec3 target=clamp(p2+f,0.,1.);\n'
             '        vec3 s=target-x, t=(target-p2)-(p2-x);\n'
             +source[source.index('    float day=',start):end].replace('d=tone;','wanted=(target-base)+tone;')
             +'    }\n')
    mix='    d=mix(d,wanted,gap);'
    delta='    if(in_group() && v4_valid && gap<1.)'
    return dict(helium=source,
                flags=replace(source,'    float gap=v4_gap;',
                              '    return vec3(v4_gap==1., v4_gap==0., v4_valid);\n    float gap=v4_gap;'),
                no_light=replace(source,mix,''),
                no_delta=replace(source,delta,'    if(false)'),
                double_f=replace(source,mix,extra+mix))


def invoke(*args, env=None):
    run=subprocess.run(args,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if run.returncode or re.search(r'Validation Error|SYNC-HAZARD|VUID-|\bERROR\b',run.stdout):
        print(run.stdout[-3000:],file=sys.stderr)
        raise RuntimeError(str(args))
    return run.stdout


def compile_and_run(tmp,base):
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    for script in (D.parent/'lab/make.py',D/'nullshader.py'):
        invoke(sys.executable,'-B',script,tmp)
    src=(D.parent/'lab/test.cpp').read_text().split('\nint main(')[0]
    (tmp/'lab.inc').write_text(replace(src,'void paintLab(','void paintBase('))
    raw=(D.parent/'isik/after.cpp').read_text()
    raw=raw[:raw.index('    int frames=0;')]+BODY+raw[raw.index('}catch(const std::exception& e)'):]
    (tmp/'trace.cpp').write_text(raw)
    invoke(os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-I'+str(core),'-I'+str(tmp),
           '-Itests','-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
           tmp/'trace.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'trace')
    invoke(tmp/'trace','--self-check')
    programs=shaders(tmp)
    assert tuple(programs)==NAMES
    cmd=['glslangValidator','-V','--target-env','vulkan1.3']
    paths=[]
    for name,program in programs.items():
        folder=tmp/name
        folder.mkdir()
        paths.append(folder)
        for binary in base.glob('*.spv'):
            shutil.copyfile(binary,folder/binary.name)
        path=folder/'trace.comp'
        path.write_text(program)
        for suffix,flags in [('',[]),('_ga',['-DNR_STYLE_GRADE_CLOSED'])]:
            spv=folder/('renodx_il_sade'+suffix+'.spv')
            invoke(*cmd,'-DLEMMY_SADE',*flags,'-I'+str(fast),path,'-o',spv)
            invoke('spirv-val','--target-env','vulkan1.3',spv)
    output={}
    env={k:v for k,v in os.environ.items()if not k.startswith('NR_IL_') and k!='SADE_HUE_TEST'}
    env['NR_RDX_DIRECT_READBACK']='1'
    for net,flags in [('base',[]),('alt',['-DALTERNATE_EDIT'])]:
        invoke(*cmd,*flags,'tests/fast217.comp','-o',tmp/'net.spv')
        invoke('spirv-val','--target-env','vulkan1.3',tmp/'net.spv')
        result=invoke(tmp/'trace',tmp/'net.spv',*paths,env=env)
        for line in result.splitlines():
            if not line.startswith('TRACE '):continue
            _,surface,event,name,age,*values=line.split()
            row=output.setdefault('/'.join((net,surface,event)),{}).setdefault(name,[])
            assert len(row)+1==int(age)
            row.append(list(map(int,values)))
        print(net,len(output),flush=True)
    hashes={n:sha(tmp/n/'trace.comp') for n in programs}
    return dict(inputs=inputs(),programs=hashes,frames=2160,pixels=77044,cases=output)


def inputs():
    return {str(p.relative_to(ROOT)):sha(p) for p in INPUTS}


def verify(doc):
    assert doc['inputs']==inputs() and doc['frames']==2160 and doc['pixels']==77044
    n=doc['pixels']
    cases=doc['cases']
    locked=read('nulllight')['methods']['helium']['rows']
    assert len(cases)==18 and set(cases)==set(locked)
    diffs=[]
    for key,row in cases.items():
        assert set(row)==set(NAMES)
        for name,ages in row.items():
            assert len(ages)==6
            for j,line in enumerate(ages):
                assert all(type(i)==int and i>=0 for i in line)
                if name=='flags':
                    assert len(line)==6 and max(line)<=n
                    for gap,zero,valid in (line[:3],line[3:]):
                        assert gap+zero<=n and valid<=zero
                else:
                    error,ds,dc,peak=line
                    assert peak<=255 and error<=peak*n*3 and max(ds,dc)<=255*n*3
                    if name=='helium':
                        assert ds==dc==0
                        diffs.append(abs(error/(3*n)-locked[key]['age'+str(j+1)]))
                    else:
                        assert abs(error-row['helium'][j][0])<=ds+dc
    return max(diffs)


def report(doc):
    print('Maximum local vs CI age difference:',verify(doc))
    for name in NAMES:
        rows=[v[name] for v in doc['cases'].values()]
        if name=='flags':
            for i in range(3):print('flags age',i+1,*[sum(r[i][j] for r in rows) for j in range(6)])
        else:
            print(name,*[round(mean(r[i][0]/(3*doc['pixels']) for r in rows),6) for i in range(6)])
    print(doc['cases']['alt/mid/flash5'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('--rerun',type=Path)
    args=p.parse_args()
    if args.rerun:
        base=args.rerun.resolve()
        assert (base/'renodx_il_sade.spv').is_file()
        invoke('sha256sum','-c','arastirma/sade-v4/v3.sha256')
        with tempfile.TemporaryDirectory()as tmp:
            doc=compile_and_run(Path(tmp),base)
        report(doc)
        write('gaptrace',doc)
    else:
        report(read('gaptrace'))
