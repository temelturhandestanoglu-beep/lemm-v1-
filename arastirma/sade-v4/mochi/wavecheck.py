"""Prove physical subgroup behaviour for a private software ICD before running a graph."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import re

D=Path(__file__).resolve().parent
PLAN='a6137128610d755a4e1cf4bc10827eaf0eaf1ce1'
PROBE='measured subgroup=32 subgroups=1 shuffle-mask=ffffffff'
DRIVER='out/src/gallium/targets/lavapipe/libvulkan_lvp.so'
MODEL_ENV=dict(LP_NATIVE_VECTOR_WIDTH='1024',GALLIVM_PERF='no_aos_sampling',NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='2')

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def save(path,obj):
    content=json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n'
    if path.exists():require(path.read_text()==content,str(path))
    else:
        with path.open('x')as f:f.write(content)

def environment(lab,so,dir):
    require(so.is_file() and so.resolve().is_relative_to(lab),'private driver')
    icd=dir/'icd.json'
    save(icd,{'file_format_version':'1.0.0','ICD':{'library_path':str(so.resolve()),'api_version':'1.4.318'}})
    env={k:v for k,v in os.environ.items() if not k.startswith(('MOCHI_','SADE_','NR_','GALLIVM_','LP_','MESA_','VK_'))}
    env.update(MODEL_ENV,VK_DRIVER_FILES=str(icd),VK_ICD_FILENAMES=str(icd),MESA_SHADER_CACHE_DIR=str(dir/'cache'))
    # Preserve explicit loader validation when supplied by the Vulkan SDK.
    for k in ('VK_LAYER_PATH','VK_INSTANCE_LAYERS','VK_LAYER_ENABLES'):
        if k in os.environ:env[k]=os.environ[k]
    return env

def validate(text,rc):
    require(rc==0 and text.splitlines().count(PROBE)==1,'32 lane shuffle measurement failed')
    require(text.count('measured subgroup=')==1,'ambiguous probe')
    require('subgroup=32..32 compute32=1 explicitLayout=1/1/1 FP16=1 storage8/16=1/1 BDA=1' in text,'features')
    require('llvmpipe (LLVM 20.1.2, 1024 bits)' in text,'unexpected device')
    require(not re.search('Validation Error|VUID-|UNSUPPORTED|[Ff][Aa][Ii][Ll]:',text),'Vulkan error')

def driver(lab):
    so=lab/DRIVER
    require(so.is_file() and so.resolve().is_relative_to(lab),'missing private driver')
    results=subprocess.check_output(['ldd',str(so)],text=True)
    require('not found' not in results,'driver dependencies')
    line=next(z for z in results.splitlines() if 'libLLVM.so.20.1 =>' in z)
    lib=Path(line.split('=>')[1].strip().split(' (')[0]).resolve()
    require(sha(lib)=='4b93481bd1c9d42c0951275dd275d4a9d30db78c309ae2cc0405669bc6dbbf8a','LLVM 20.1.2')
    return {'driver_sha256':sha(so),'llvm_sha256':sha(lib),'host_sha256':sha(lab/'build/trained')}

def probe(lab):
    info=driver(lab)
    record=lab/('wave-'+info['driver_sha256'][:16])
    record.mkdir(exist_ok=True)
    env=environment(lab,lab/DRIVER,record)
    for i in (1,2):
        log=record/f'probe{i}.log'
        if not log.exists():
            with log.open('xb') as f:
                result=subprocess.run([lab/'build/trained','--probe'],env=env,stdout=f,stderr=subprocess.STDOUT)
            save(record/f'probe{i}.json',dict(status=result.returncode,sha256=sha(log)))
        old=json.loads((record/f'probe{i}.json').read_text())
        require(sha(log)==old['sha256'],'modified probe')
        raw=log.read_text()
        print(raw,flush=True)
        validate(raw,old['status'])
        info['probe'+str(i)]=raw.splitlines()
    require(info['probe1']==info['probe2'],'probe mismatch')
    info.update(env=MODEL_ENV,icd_sha256=sha(record/'icd.json'),reference=PLAN,
                source=json.loads((lab/'source-pins.json').read_text()))
    save(record/'verified.json',info)
    return record

if __name__=='__main__':print(probe(Path(sys.argv[1]).resolve()))
