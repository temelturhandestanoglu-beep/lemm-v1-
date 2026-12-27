"""Run or re-check a pinned Small/Silver job. Never accept skip, partial output or VUID."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import re
import subprocess
import assets
import build
import wavecheck as w

EVIDENCE = Path(__file__).resolve().parent / 'evidence'
FRAME = re.compile(r'frame=(\d+) calls=(\d+) dispatches=(\d+) cumulative_history=(\d+) changed=(\d+) R=(\d+)\.\.(\d+)')
MODELS = {'small': ('CC_SMALL_FP8',76), 'silver':('CC_SILVER_AARDWOLD',152)}
require = w.require

def load(p):
    return json.loads(p.read_text())

SWITCH=('1','1','1','2','3','1','3','2','1','1')
POWERS=('1','1.25','1.5','1.75','2','2.25','2.5','2.75','3')


def strength_check(strength,scene):
    require(strength in POWERS or (strength=='switch' and scene in ('S0','S1')),'unsupported strength')
    if scene in ('stripe','bare'):
        require(strength in ('1','2','3'),'stripe supports only integer strengths')


def validate_log(log, status, model, scene, frames, strength='3'):
    strength_check(strength,scene)
    w.validate(log,status)
    require(not re.search(r'validation (?:error|warning)|SYNC-HAZARD|fallback|bypassed|device lost',log,re.I),'invalid graph')
    label, layers = MODELS[model]
    fixed = scene in ('S0','S1')
    require(frames==30 if fixed else (4<=frames<=28 and scene in ('stripe','bare')), 'input dimensions')
    width,height,interval = (640,384,10) if fixed else (320,320,28)
    prefix = 'scene='+scene
    if fixed:
        h = load(EVIDENCE/'scene_host40.json')['inputs'][scene]['sha256']
        prefix += ' sha256='+h+' frames=30 input=640x384'
    lines = log.splitlines()
    power_line='Sade slot=3 mode=transition' if strength=='switch' else f'Sade slot=3 strength={strength}'
    require([x for x in lines if x.startswith('Sade slot=')]==[power_line],'wrong strength')
    transitions=[f'mode=transition frame={t} power={SWITCH[t%10]}' for t in range(frames)] if strength=='switch' else []
    require([x for x in lines if x.startswith('mode=transition')]==transitions,'transition sequence')
    for item in ['CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings',
                 f'[nr] network {label} (caller)', f'model={model.title()} steps={layers+1} extent={width}x{height}',
                 power_line, prefix,'TRAINED_SMOKE_PASS']:
        require(lines.count(item)==1,'missing or duplicate '+item)
    require(lines[-1]=='TRAINED_SMOKE_PASS','unclean exit')
    require(f'{layers} of {layers} layers have a kernel' in lines,'incomplete layers')
    require(sum(x.startswith('[nr] network ') for x in lines)==1,'network count')
    if fixed:
        expect=[f'input_index={t} sequence={t//10} local={t%10} reset={int(t%10==0)}' for t in range(30)]
        require([x for x in lines if x.startswith('input_index=')]==expect,'reset sequence')
    desc = [x for x in lines if x.startswith('frame=')]
    require(len(desc)==frames,'frame count')
    info=[]
    last=0
    for t,line in enumerate(desc):
        match=FRAME.fullmatch(line)
        require(match is not None,'truncated frame')
        n,c,d,h,ch,lo,hi=map(int,match.groups())
        require(n==t and c==(2 if t%interval==0 else 1) and d==c*(layers+1),'wrong graph dispatch')
        require(0<=h-last<=c and 0<ch<=width*height and 0<=lo<hi<=255,'history or range')
        info.append([n,c,d,h,ch,lo,hi])
        last=h
    for i in range(0,frames,interval):
        start=info[i-1][3] if i else 0
        require(info[min(i+interval,frames)-1][3]>start,'no sequence history')
    return width,height,info

def check_pixels(path,wid,hei,rows):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size==wid*hei*4*len(rows),'RGBA size')
    result=[]
    with path.open('rb') as f:
        for row in rows:
            frame=f.read(wid*hei*4)
            require(frame[3::4]==b'\xff'*(wid*hei),'invalid alpha')
            reds=frame[::4]
            require((min(reds),max(reds))==tuple(row[-2:]),'frame does not match log')
            result.append(hashlib.sha256(frame).hexdigest())
    return result

EXTRA=load(Path(__file__).with_name('pairs41.json'))


def overlay(lab,root,method,strength):
    original=root/'dlssnr-amd/shaders/renodx'
    expected=build.directory_files(original)
    require(len(expected)==43,'unexpected number of original shader files')
    if method in EXTRA:
        info=EXTRA[method]
        require(info['strength']==strength,'method not available for requested strength')
        source=lab/info['path']
        require(source.resolve().is_relative_to(lab) and set(info['bindings'])==set(build.PAIR),'bad pair')
        for key,digest in info['bindings'].items():
            require(w.sha(source/key)==digest and digest!=expected[key],'wrong research pair')
        expected.update(info['bindings'])
        shaders=lab/'power41'/'overlays'/method
        if not shaders.exists():
            shaders.mkdir(parents=True)
            for name in expected:
                folder=source if name in build.PAIR else original
                shutil.copy2(folder/name,shaders/name)
    else:
        shaders=lab/'build/renodx'/method
        expected.update(dict(zip(build.PAIR,build.PAIRS[method][1:])))
    require(build.directory_files(shaders)==expected,'unexpected overlay')
    return shaders


def workroot(lab,model,strength,method):
    root=lab/'assets'/model
    assets.check_tree(root,model,runtime=True)
    if strength=='3' and method not in EXTRA:
        return root
    dest=lab/'power41'/strength/model
    if method in EXTRA:dest=dest.parent/(model+'-'+method)
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(root,dest,ignore=shutil.ignore_patterns('pipeline-rdna2.cache'))
    return dest


def preflight(lab,model,method,scene,strength='3'):
    strength_check(strength,scene)
    large=lab/'large'
    known=load(EVIDENCE/'wave40b.json')
    wd=large/('wave-'+known['driver_sha256'][:16])
    require(load(wd/'verified.json')==known,'wave evidence differs')
    require(all(known[k]==v for k,v in w.driver(large).items()),'wrong ICD, LLVM or CPU host')
    require(w.sha(wd/'icd.json')==known['icd_sha256'],'wrong ICD manifest')
    for r in (1,2):
        require(w.sha(wd/f'range{r}.log')==w.sha(EVIDENCE/'range40.txt'),'memory acceptance')
    env=w.environment(large,large/w.DRIVER,wd)
    require(env.get('VK_INSTANCE_LAYERS')=='VK_LAYER_KHRONOS_validation' and
            env.get('VK_LAYER_ENABLES')=='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT','validation missing')
    host=large/'build/trained'
    root=workroot(lab,model,strength,method)
    assets.check_tree(root,model,runtime=True)
    shaders=overlay(lab,root,method,strength)
    weights=root/'dlssnr-amd'/build.MODEL[model][0]
    if scene in ('S0','S1'):
        sc=load(EVIDENCE/'scene_host41.json')
        host=lab/'scenehost41/trained'
        require(w.sha(host)==sc['host']['trained'] and
                w.sha(host.parent/(scene+'.raw'))==sc['inputs'][scene]['sha256'],'wrong scene/host')
    if scene=='bare':
        env['MOCHI_BARE']='1'
    if strength!='switch':env['SADE_STRENGTH']=strength
    files={str(p):w.sha(p) for p in [host,*(shaders/name for name in build.PAIR),weights]}
    return wd,env,[str(host),str(root),str(shaders),model],files

def run(lab,model,method,scene,trial,frames,verify,strength='3'):
    strength_check(strength,scene)
    require(re.fullmatch('[a-z0-9_]+',trial) and not lab.is_relative_to(build.REPO),'private experiment path')
    require((scene in ('S0','S1') and frames==30) or (scene in ('stripe','bare') and 4<=frames<=28),'bad frame count')
    wd,env,cmd,files=preflight(lab,model,method,scene,strength)
    prefix='' if strength=='3' else 'p'+strength+'-'
    out=wd/f'{prefix}{model}-{method}-{trial}'
    raw=out/'colour.rgba'
    log=out/'run.log'
    status=out/'status'
    signature=''.join(f'{h}  {p}\n' for p,h in files.items())
    launch={'model':model,'method':method,'scene':scene,'frames':frames,'strength':strength if strength=='switch' else int(strength) if strength.isdigit() else float(strength),'env':w.MODEL_ENV,
            'driver':w.sha(lab/'large'/w.DRIVER),'files':{Path(p).name:h for p,h in files.items()}}
    if not verify:
        out.mkdir()
        w.save(out/'launch.json',launch)
        (out/'files.sha256').write_text(signature)
        env['SADE_RGBA']=str(raw)
        cmd.append(str(lab/'scenehost41'/(scene+'.raw')) if scene in ('S0','S1') else str(frames))
        if strength=='switch':cmd.append('--transition')
        with log.open('xb') as sink:
            s=subprocess.run(['stdbuf','-oL','-eL',*cmd],env=env,stdout=sink,stderr=subprocess.STDOUT)
        status.write_text(str(s.returncode)+'\n')
    if (out/'launch.json').exists():
        require(load(out/'launch.json')==launch,'wrong launch')
    else:
        require(verify and strength=='3' and trial=='c' and method=='v3' and scene=='stripe' and frames==8,'unrecorded launch')
    require((out/'files.sha256').read_text()==signature,'wrong files')
    require(all(w.sha(Path(p))==v for p,v in files.items()),'input changed')
    wid,hei,rows=validate_log(log.read_text(),int(status.read_text()),model,scene,frames,strength)
    hashes=check_pixels(raw,wid,hei,rows)
    rec={**launch,'size':[wid,hei],'columns':'frame calls dispatches cumulative_history changed minR maxR'.split(),
         'measurements':rows,'log_sha256':w.sha(log),'rgba_sha256':w.sha(raw),'frame_sha256':hashes}
    w.save(out/'record.json',rec)
    print(out,rec['rgba_sha256'],flush=True)
    return rec

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=MODELS)
    p.add_argument('method',choices=(*build.PAIRS,*EXTRA))
    p.add_argument('scene',choices=['stripe','bare','S0','S1'])
    p.add_argument('trial')
    p.add_argument('frames',type=int)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--strength',choices=(*POWERS,'switch'),default='3')
    a=p.parse_args()
    run(a.lab.resolve(),a.model,a.method,a.scene,a.trial,a.frames,a.verify,a.strength)
