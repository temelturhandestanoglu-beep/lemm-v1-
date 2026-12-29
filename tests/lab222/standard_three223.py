"""Three independent Silver/Sade V3 CPU hosts. Building never starts Vulkan.

The CPU fixture replaces only the deterministic input scene after the pinned
llvmpipe host adaptation. Neither test taps nor shader overrides are used.
"""
import argparse
import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

RELEASE='ad0e36ff6a0ab158e46c557c46843413590fe635'
BASE='63312fbb6eed0e4ce8f803119dc171c88f5ac9be'
SCENE_SOURCE='8bfa168d8acf5b718d45518c34f2af0e6d537dc6'
SCENE_TOOL='6d47340510a6fac3d107cf474199635ff94b0080fcaafe5c85253b1acac7816c'
PRIOR='e0aa05413f9da57d9d8dd0b14a1d62d4565efc5c'
TOOLS={
    'build.py':'bab8e62fe5260d91b8cf0c9cfc71fa657c83f102a4a33fe203b859139d8fc301',
    'cpu_host.py':'2bd00998c550d8f65590ca42278717aa8f5430ec871ac60ba8ed754ebbe7b91a',
    '../real/trained.cpp':'3cdfa7193eca8f9b3d53e8d2593db829965fd4103b32a634732e2cf54a8a07c4',
    '../real/wave32.comp':'33b9eb9b8aa7b37c0428459435c60811c4f5abbb7060cb425de61d43b3d6493c',
}
PACKAGES={
    '220':'1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c',
    '222':'5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759',
}
MODEL='2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd'
TREE=Path('third_party/mochizuki/windows/src/core')
RUNTIME='tools/build-mochizuki-runtime.cmd'
HELPER='tests/reno_gpu216_vk.cpp'
ARMS=('220','222','candidate')
POWERS=(1,2,3)
SIDE=320
FRAMES=4
SETTINGS={'model':'Silver','arch':'rdna2','width':SIDE,'height':SIDE,'fast_sade':3,'passes_mode':1,
          'passes':2,'fast_method':0,'fast_interleaved_passes':2,'fast_interleaved_preset':2,
          'look':'Original','dual':False,'frames':FRAMES,'steps':153,'depth':False}


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def save(path,record):
    with path.open('x',encoding='utf8') as f:
        json.dump(record,f,indent=2,sort_keys=True,allow_nan=False)
        f.write('\n')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def git(*args):
    return subprocess.check_output(['git',*map(str,args)])


def scene():
    raw=git('show',SCENE_SOURCE+':tests/lab222/wave223.py')
    check(hashlib.sha256(raw).hexdigest()==SCENE_TOOL,'unexpected scene tool')
    for statement in ast.parse(raw).body:
        if isinstance(statement,ast.Assign) and statement.targets[0].id=='SCENE':
            return ast.literal_eval(statement.value)
    raise ValueError('missing SCENE')


def tree_hash(folder):
    digest=hashlib.sha256()
    count=0
    for path in sorted(folder.rglob('*')):
        check(not path.is_symlink(),'unexpected symlink')
        if path.is_file():
            digest.update((path.relative_to(folder).as_posix()+' '+sha(path)+'\n').encode())
            count+=1
    check(count>0,'empty directory')
    return {'files':count,'sha256':digest.hexdigest()}


def product_sources(src,revision):
    check(re.fullmatch('[0-9a-f]{40}',revision) and
          git('rev-parse','--verify',revision+'^{commit}').decode().strip()==revision,'full product SHA required')
    src.mkdir()
    data=git('archive',revision,'--',TREE,RUNTIME,HELPER)
    subprocess.run(['tar','-xC',src],check=True,input=data)
    return {'commit':revision,'core_tree':git('rev-parse',revision+':'+str(TREE)).decode().strip(),
            'source_tree':tree_hash(src),'runtime':sha(src/RUNTIME),'helper':sha(src/HELPER)}


def assets(archive,key,dst,tool):
    check(sha(archive)==PACKAGES[key],'package digest mismatch')
    prefixes=('dlssnr-amd/shaders/','dlssnr-amd/shaders-rdna2/','dlssnr-amd/shaders-rdna2-int8/')
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            name=member.filename
            if name.startswith(prefixes) or name=='dlssnr-amd/dlssnr.bin':
                z.extract(member,dst)
    amd=dst/'dlssnr-amd'
    reno=amd/'shaders/renodx'
    check(sha(amd/'dlssnr.bin')==MODEL,'standard Silver weight')
    pair={}
    for name,digest in zip(tool.PAIR,tool.PAIRS['v3'][1:],strict=True):
        pair[name]=sha(reno/name)
        check(pair[name]==digest,'Sade V3 program')
        subprocess.run(['spirv-val','--target-env','vulkan1.3',reno/name],check=True)
    return {'package':key,'zip_sha256':PACKAGES[key],'silver':MODEL,'sade_v3':pair,
            'inventory':tree_hash(dst),'reno':tree_hash(reno)}


def build(args):
    arm=args.arm
    revision={'220':RELEASE,'222':BASE,'candidate':args.candidate}[arm]
    if arm=='candidate':
        check(revision and revision not in (RELEASE,BASE),'distinct --candidate FULL_SHA required')
    folder=args.lab/arm
    folder.mkdir(parents=True)
    checkout=folder/'source'
    source=product_sources(checkout,revision)
    mochi=args.prior.resolve()/'arastirma/sade-v4/mochi'
    for name,digest in TOOLS.items():
        check(sha(mochi/name)==digest,'CPU host input '+name)
    sys.path.insert(0,str(mochi))
    import build as tool
    import cpu_host
    core=checkout/TREE
    tool.REPO,tool.CORE,tool.RUNTIME=checkout,core,checkout/RUNTIME
    tool.SOURCES=(tool.SOURCES[0],*(core/x.name for x in tool.SOURCES[1:]))
    tool.SHADERS=(*(core/x.name for x in tool.SHADERS[:2]),tool.SHADERS[-1])
    package='220' if arm=='220' else '222'
    model=assets(args.archive,package,folder/'data',tool)
    dst=folder/'build'
    dst.mkdir()
    cpu_host.stage(dst)
    trained=dst/'trained.cpp'
    generated=trained.read_text()
    head=generated.index('            const bool stripe=')
    tail=generated.index('            std::memcpy(motion.',head)
    scene_code=scene()
    trained.write_text(generated[:head]+scene_code+generated[tail:])
    # The stock shim still prints "scene=stripe". The exact scene is identified by its hash.
    for setting in ('s.fast_sade=3;', 's.fast_method=0;', 's.passes_mode=true;',
                    's.passes=s.fast_interleaved_passes=s.fast_interleaved_preset=2;',
                    'config.arch=nr::Arch::rdna2;','s.fast_strength=std::stof(strength);'):
        check(generated.count(setting)==1,'changed host setting '+setting)
    check('s.look_' not in generated and 'bool look_mode = false;' in (core/'nr_renodx.hpp').read_text(),
          'look defaults changed')
    for file in core.rglob('*'):
        if file.is_file() and file.name!='nrvk.hpp':
            check(sha(file)==sha(dst/'core'/file.relative_to(core)),'core changed '+file.name)
    for shader in tool.SHADERS:
        command=['glslangValidator','--target-env','vulkan1.3','--vn','mz_'+shader.stem,
                 '-o',dst/(shader.stem+'.h'),shader]
        if shader.stem=='wave32':
            command+=['--target-env','spirv1.5']
        subprocess.run(command,check=True)
    flags=[arg.replace(str(core),str(dst/'core')) for arg in tool.compile_args(dst)[:-4]]
    flags.append('-I'+str(checkout))
    objects=[]
    for unit in (trained,*(dst/'core'/p.name for p in tool.SOURCES[1:])):
        obj=dst/(unit.stem+'.o')
        print('compiling',arm,unit.name,flush=True)
        subprocess.run([*flags,'-c',unit,'-o',obj],check=True)
        objects.append(obj)
    subprocess.run([flags[0],*objects,'-pthread','-ldl','-l:libvulkan.so.1','-o',dst/'trained'],check=True)
    record={'arm':arm,'source':source,'model':model,'settings':SETTINGS,'host_pin':PRIOR,
            'host_inputs':TOOLS,'cpu_host_sha256':hashlib.sha256(generated.encode()).hexdigest(),
            'scene_tool':SCENE_TOOL,'scene_sha256':hashlib.sha256(scene_code.encode()).hexdigest(),
            'trained_cpp':sha(trained),'trained':sha(dst/'trained'),'nrvk_original':sha(core/'nrvk.hpp'),
            'nrvk_cpu':sha(dst/'core/nrvk.hpp'),'embedded':tool.inspect_host(dst),
            'defines':tool.defines(tool.RUNTIME.read_text()),'script':sha(Path(__file__)),
            'tools':{name:subprocess.check_output([name,'--version'],text=True).splitlines()[0]
                     for name in (flags[0],'glslangValidator','spirv-val','spirv-dis')}}
    save(folder/'build.json',record)
    print('built',arm,revision,record['trained'],flush=True)


PROBE='measured subgroup=32 subgroups=1 shuffle-mask=ffffffff'
FEATURES='subgroup=32..32 compute32=1 explicitLayout=1/1/1 FP16=1 storage8/16=1/1 BDA=1'
MODEL_ENV={'LP_NATIVE_VECTOR_WIDTH':'1024','GALLIVM_PERF':'no_aos_sampling','NR_RDX_DIRECT_READBACK':'1'}


def environment(args):
    verified=read(args.verified)
    probes=verified['probe1']
    check(probes==verified['probe2'] and probes.count(PROBE)==1 and FEATURES in probes,'unverified subgroup')
    check(sha(args.verified.parent/'icd.json')==verified['icd_sha256'],'wavecheck ICD')
    driver=Path(read(args.icd)['ICD']['library_path']).resolve()
    check(sha(driver)==verified['driver_sha256'],'different private driver')
    libs=subprocess.check_output(['ldd',driver],text=True)
    llvm=[line for line in libs.splitlines() if 'libLLVM.so.20.1 =>' in line]
    check('not found' not in libs and len(llvm)==1 and
          sha(Path(llvm[0].split('=>')[1].strip().split(' (')[0]))==verified['llvm_sha256'],'LLVM mismatch')
    check(os.environ.get('VK_INSTANCE_LAYERS')=='VK_LAYER_KHRONOS_validation' and
          os.environ.get('VK_LAYER_ENABLES')=='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT',
          'Vulkan validation and synchronization validation required')
    check(not any(k.startswith(('SADE_','MOCHI_','WAVE_','NR_IL_')) for k in os.environ),'external fixture override')
    env={k:v for k,v in os.environ.items() if not k.startswith(('LP_','GALLIVM_','NR_','MESA_'))}
    for key,value in MODEL_ENV.items():
        check(verified['env'][key]==value,'unexpected wavecheck setting '+key)
    env.update(MODEL_ENV,LP_NUM_THREADS=verified['env']['LP_NUM_THREADS'],
               VK_DRIVER_FILES=str(args.icd.resolve()),VK_ICD_FILENAMES=str(args.icd.resolve()),
               MESA_SHADER_CACHE_DIR=str(args.lab/'cache'))
    return env,{'driver':verified['driver_sha256'],'llvm':verified['llvm_sha256'],'icd':sha(args.icd),
                'wavecheck':sha(args.verified),'env':{k:env[k] for k in (*MODEL_ENV,'LP_NUM_THREADS',
                                                       'VK_INSTANCE_LAYERS','VK_LAYER_ENABLES')}}


def log_check(log,power):
    check(not re.search(r'Validation Error|Validation Warning|VUID-|SYNC-HAZARD|UNSUPPORTED|FAIL:',log,re.I),
          'validation failure')
    lines=log.splitlines()
    for row in [PROBE,FEATURES,'model=Silver steps=153 extent=320x320',f'Sade slot=3 strength={power}',
                'CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings','TRAINED_SMOKE_PASS']:
        check(lines.count(row)==1,'missing or duplicated '+row)
    frames=[s for s in lines if s.startswith('frame=')]
    check(len(frames)==FRAMES,'incomplete frame log')
    for t,line in enumerate(frames):
        n=1+(t==0)
        prefix=f'frame={t} calls={n} dispatches={153*n} cumulative_history={t} '
        check(line.startswith(prefix),'graph or history mismatch '+line)
    return frames


def rgba(file):
    import numpy as np
    check(file.stat().st_size==FRAMES*SIDE*SIDE*4,'RGBA size')
    data=np.fromfile(file,dtype='uint8').reshape(FRAMES,SIDE,SIDE,4)
    check((data[...,3]==255).all(),'alpha changed')
    return data


def verify_output(file,frames):
    import numpy as np
    y,x=np.indices((SIDE,SIDE))
    result=[]
    for t,pix in enumerate(rgba(file)):
        edge=np.where(y<160,160,144+8*t)
        rgb=np.repeat(np.where(x<edge,40,150)[...,None],3,axis=2).astype('uint8')
        rgb[160:192,80:82]=(245,210,100)
        changed=int(np.any(pix[...,:3]!=rgb,axis=-1).sum())
        red=pix[...,0]
        check(changed and red.max()>red.min() and frames[t].endswith(
            f' changed={changed} R={red.min()}..{red.max()}'),'scene/output mismatch')
        result.append({'frame':t,'input_rgb':hashlib.sha256(rgb.tobytes()).hexdigest(),
                       'output_rgba':hashlib.sha256(pix.tobytes()).hexdigest(),'changed':changed})
    return result


def identity(folder,arm):
    buildfile=folder/'build.json'
    data=read(buildfile)
    check(data['arm']==arm and data['settings']==SETTINGS and data['script']==sha(Path(__file__)),
          'changed host tool or settings')
    if arm in ('220','222'):
        check(data['source']['commit']==(RELEASE if arm=='220' else BASE),'wrong product source')
    key='220' if arm=='220' else '222'
    check(data['model']['zip_sha256']==PACKAGES[key] and data['model']['silver']==MODEL,'model origin')
    check(sha(folder/'build/trained')==data['trained'],'changed CPU executable')
    return data


def run(args):
    env,driver=environment(args)
    folder=args.lab/args.arm
    info=identity(folder,args.arm)
    check(tree_hash(folder/'data')==info['model']['inventory'],'changed runtime inputs')
    out=folder/'result'
    out.mkdir(exist_ok=True)
    for power in args.power:
        for label in args.attempt:
            key=f'{power}-{label}'
            work=out/key
            work.mkdir()
            log=work/'run.txt'
            image=work/'frame.rgba'
            child=dict(env,SADE_STRENGTH=str(power),SADE_RGBA=str(image))
            command=[folder/'build/trained',folder/'data',folder/'data/dlssnr-amd/shaders/renodx','silver','4']
            print('running',args.arm,key,flush=True)
            with log.open('xb') as f:
                proc=subprocess.run(command,cwd=work,env=child,stdout=f,stderr=subprocess.STDOUT,timeout=args.timeout)
            check(proc.returncode==0,('run failed',args.arm,key,proc.returncode,log))
            lines=log_check(log.read_text(),power)
            frames=verify_output(image,lines)
            save(work/'record.json',{'arm':args.arm,'strength':power,'attempt':label,'driver':driver,
                 'build':sha(folder/'build.json'),'source':info['source']['commit'],'log':sha(log),
                 'rgba':sha(image),'frames':frames,'settings':SETTINGS})
            print('complete',args.arm,key,sha(image),flush=True)


def compare(args):
    import numpy as np
    records={}
    rows=[]
    drivers=[]
    builds={}
    images={}
    for arm in ARMS:
        folder=args.lab/arm
        builds[arm]=identity(folder,arm)
        for strength in POWERS:
            for label in ('a','b'):
                work=folder/'result'/f'{strength}-{label}'
                item=read(work/'record.json')
                image=work/'frame.rgba'
                log=work/'run.txt'
                check(item['arm']==arm and item['strength']==strength and item['attempt']==label and
                      item['source']==builds[arm]['source']['commit'] and item['settings']==SETTINGS and
                      item['build']==sha(folder/'build.json') and item['log']==sha(log) and
                      item['rgba']==sha(image),'unpaired measurement')
                check(verify_output(image,log_check(log.read_text(),strength))==item['frames'],'frame mismatch')
                drivers.append(item['driver'])
                records[f'{arm}-{strength}-{label}']=item
                images[arm,strength,label]=rgba(image)
    check(all(d==drivers[0] for d in drivers),'changed driver or validation settings')
    check(len({b['source']['commit'] for b in builds.values()})==3 and
          len({b['scene_sha256'] for b in builds.values()})==1,'wrong arms or inputs')
    def pair(tag,arm,other,strength,left,right):
        for t in range(FRAMES):
            delta=np.abs(left[t,...,:3].astype('int16')-right[t,...,:3].astype('int16'))
            y,x=np.indices((SIDE,SIDE))
            edge=np.where(y<160,160,144+8*t)
            rows.append(dict(pair=tag,left=arm,right=other,strength=strength,frame=t,
                             pixels_changed=int(np.any(delta>0,axis=-1).sum()),
                             max_abs_rgb=int(delta.max()),sum_abs_rgb=int(delta.sum()),
                             edge_max_abs_rgb=int(delta[(x>=edge-8)&(x<edge+8)].max())))
    for power in POWERS:
        for arm in ARMS:
            pair('repeat',arm,arm,power,images[arm,power,'a'],images[arm,power,'b'])
        for a,b in (('220','222'),('220','candidate'),('222','candidate')):
            pair('product',a,b,power,images[a,power,'a'],images[b,power,'a'])
        if args.wave and power in (2,3):
            other=rgba(args.wave/f'{power}-0-off-plain.rgba')
            pair('wave223','222','plain',power,images['222',power,'a'],other)
    report=args.lab/'comparison'
    report.mkdir()
    save(report/'builds.json',builds)
    save(report/'runs.json',records)
    with (report/'differences.csv').open('x',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    differences=[r for r in rows if r['pixels_changed']]
    print('runs',len(records),'frame comparisons',len(rows),'nonidentical',len(differences),flush=True)
    check(not differences,'pixel differences, see differences.csv')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab',type=Path,required=True)
    sub=parser.add_subparsers(dest='command',required=True)
    prepare=sub.add_parser('build')
    prepare.add_argument('--arm',choices=ARMS,required=True)
    prepare.add_argument('--candidate')
    prepare.add_argument('--archive',type=Path,required=True)
    prepare.add_argument('--prior',type=Path,required=True)
    execute=sub.add_parser('run')
    execute.add_argument('--arm',choices=ARMS,required=True)
    execute.add_argument('--power',nargs='+',choices=POWERS,type=int,default=POWERS)
    execute.add_argument('--attempt',nargs='+',choices=('a','b'),default=('a','b'))
    execute.add_argument('--verified',type=Path,required=True)
    execute.add_argument('--icd',type=Path,required=True)
    execute.add_argument('--timeout',type=int,default=1800)
    analyze=sub.add_parser('compare')
    analyze.add_argument('--wave',type=Path,help='optional wave223.py result directory')
    args=parser.parse_args()
    args.lab=args.lab.resolve()
    check(not args.lab.is_relative_to(Path.cwd().resolve()),'lab must be outside repository')
    {'build':build,'run':run,'compare':compare}[args.command](args)


if __name__=='__main__':
    main()
