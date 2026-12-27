"""Instrument only a scratch shader. No acceptance flags, image or time comparisons."""
from pathlib import Path
import os,sys,json,subprocess,tempfile,shutil,hashlib,re
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
def call(*args,**kw):return subprocess.run([str(t)for t in args],cwd=ROOT,check=True,**kw)
def run(tmp,base):
    call('sha256sum','-c','arastirma/sade-v4/v3.sha256')
    call(sys.executable,'-B',D.parent/'lab/make.py',tmp)
    call(sys.executable,'-B',D/'recoveryshader.py',tmp)
    text=(D.parent/'lab/test.cpp').read_text()
    (tmp/'lab.inc').write_text(text[:text.index('int main(')])
    src=tmp/'settle_clean.comp'
    check=json.loads((D/'evidence/cost-recovery.json').read_text())['settle']['source']
    assert sha(src)==check
    code=src.read_text()
    def patch(a,b):
        nonlocal code
        assert code.count(a)==1,a
        code=code.replace(a,b)
    patch('    if(in_group() && v4_energy>=0. && gap<1.){',
          '    bool allowed=in_group() && v4_energy>=0. && gap<1.; float amount=0.;\n    if(allowed){')
    patch('        d+=(1.-clamp(g_new,0.,1.))*extra;',
          '        amount=v4_abs(extra)*(1.-clamp(g_new,0.,1.))*(1.-gap);')
    patch('    return base+clamp(y,-reach,reach);',
          '    return vec3(in_group()?1.:0.,allowed?1.:0.,amount>.5/255.?1.:0.);')
    patch('float v4_energy=-1.;','float v4_energy=-1.; vec3 observations=vec3(0.);')
    patch('    float fits = 0.0;',"""    observations=vec3(now_at(g_place[0]).a>=.999?1.:0.,
                      usable_around(3u,p)>.998?1.:0.,usable?1.:0.);
    float fits = 0.0;""")
    patch('    return vec3(in_group()?1.:0.,allowed?1.:0.,amount>.5/255.?1.:0.);',
          """#ifdef SPLIT
    return observations;
#elif defined(OPENING)
    return vec3(g_new>0.?1.:0.,g_new>=1.?1.:0.,v4_gap>0.?1.:0.);
#else
    return vec3(in_group()?1.:0.,allowed?1.:0.,amount>.5/255.?1.:0.);
#endif""")
    probe=tmp/'probe.comp'
    probe.write_text(code)
    path=tmp/'gates';path.mkdir()
    for p in base.glob('*.spv'):shutil.copy(p,path/p.name)
    fast=ROOT/'third_party/mochizuki/windows/shaders/renodx-fast'
    core=ROOT/'third_party/mochizuki/windows/src/core'
    headers=os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include')
    call('g++','-std=c++20','-O2','-pthread','-I'+headers,'-I'+str(core),'-I'+str(tmp),'-Itests',
         D/'gate.cpp',core/'nr_renodx.cpp','-l:libvulkan.so.1','-o',tmp/'gate')
    def compile_shader(p,out,*flags):
        call('glslangValidator','-V','--target-env','vulkan1.3',*flags,'-I'+str(fast),p,'-o',out)
        call('spirv-val','--target-env','vulkan1.3',out)
    env={k:v for k,v in os.environ.items() if not k.startswith('NR_IL_')}
    env['NR_RDX_DIRECT_READBACK']='1'
    result=dict(scope='Local software Vulkan, diagnostic masks only',
       source=check,probe=sha(probe),inputs={p:sha(D/p)for p in ['gate.py','gate.cpp','../lab/test.cpp','../lab/make.py']},
       columns=['count','grouped','usable_and_partial_or_full_trust','extra_over_half_code_before_final_limit'],samples={})
    for mode,key,defines,columns in [
            (0,'samples',(),result['columns']),
            (1,'split',('-DSPLIT',),['count','centre','region','both']),
            (2,'opening',('-DOPENING',),['count','new_positive','new_full','gap_positive'])]:
      result[key]={}
      result[key+'_columns']=columns
      for tag,flags in [('',()),('_ga',('-DNR_STYLE_GRADE_CLOSED',))]:
        compile_shader(probe,path/('renodx_il_sade'+tag+'.spv'),'-DLEMMY_SADE',*defines,*flags)
      for net,flags in [('base',()),('alt',('-DALTERNATE_EDIT',))]:
        compile_shader('tests/fast217.comp',tmp/'net.spv',*flags)
        proc=call(tmp/'gate',tmp/'net.spv',base,path,mode,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert not re.search('Validation Error|SYNC-HAZARD|VUID-| ERROR',proc.stdout)
        rows=result[key][net]={}
        for line in proc.stdout.splitlines():
            if line.startswith('OBS '):
                print(key,net,line,flush=True)
                _,hz,age,*vals=line.split()
                assert hz+'/'+age not in rows
                rows[hz+'/'+age]=list(map(int,vals))
        assert set(rows)=={str(hz)+'/'+str(j)for hz in [30,45,60,90] for j in range(4)}
    for net,items in result['samples'].items():
        for k,(n,grouped,both,_) in items.items():
            assert n==grouped==result['opening'][net][k][0]==result['split'][net][k][0]
            assert both==result['split'][net][k][3]
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:res=run(Path(tmp),Path(sys.argv[1]).resolve())
    (D/'evidence/gate.json').write_text(json.dumps(res,indent=1)+'\n')
