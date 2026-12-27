"""Lowtap WAVE32 operation check, independent of trained graphs and scenes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import struct
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
SCRATCH = Path('/workspace/scratch/mochi40')
LAB = SCRATCH/'large'
AREA = SCRATCH/'probe42'
BASE = LAB/'wave-2eb220aef4dd605d'
LLVM = Path('/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu')
sys.dont_write_bytecode = True
sys.path[:0] = [str(D.parent), str(ROOT)]
import wavecheck as w
import lowtap as lt

PINS = {
    'evidence/range40.txt':'772b3eafd6a98ef357662532c433755f97654fd9c44c298cf6c6b1e6dcded6f1',
    'evidence/wave40b.json':'8bc2690533e56afa4b74ac38e1c00f341a8cab7e1bc65d267444f4eed8c734c0',
    '../real/wave32.comp':'33b9eb9b8aa7b37c0428459435c60811c4f5abbb7060cb425de61d43b3d6493c',
    '../real/trained.cpp':'3cdfa7193eca8f9b3d53e8d2593db829965fd4103b32a634732e2cf54a8a07c4',
    'lowtap42/lowtap.py':'f3d83996f6f4b68f55beb5f4e9100fd42b65e9d0214f9a151c33d4e0d31d7ab2',
    'lowtap42/build.json':'52af83fe04ece40a205a7cfa3d48fe1b72c528279f10fdfb910cff282da7c843'
}
FULL = 0xffffffff
SPECIAL = [(FULL,0x84218421, FULL-1,0xaaaaaaaa), (FULL,0x80000001,0x55555555,FULL),
           (FULL,FULL,0,0), (0x7fffffff,0x80000000,0xfff7ffff,0x55555555)]


def read(f):
    return json.loads(f.read_text())


def archive():
    for path,pin in PINS.items():
        w.require(w.sha(ROOT/path)==pin, path)
    old = read(ROOT/'evidence/wave40b.json')
    w.require(old==read(BASE/'verified.json') and w.sha(BASE/'icd.json')==old['icd_sha256'], 'record')
    driver = LAB/w.DRIVER
    w.require(str(driver)==read(BASE/'icd.json')['ICD']['library_path'] and
              w.sha(driver)==old['driver_sha256'] and w.sha(LAB/'build/trained')==old['host_sha256'] and
              w.sha(LLVM/'libLLVM.so.20.1')==old['llvm_sha256'], 'driver')
    for trial in ('1','2'):
        p = BASE/f'probe{trial}.log'
        status = read(p.with_suffix('.json'))
        w.require(w.sha(p)==status['sha256'] and old['probe'+trial]==p.read_text().splitlines(), 'probe')
        w.validate(p.read_text(),status['status'])
        w.require(w.sha(BASE/f'range{trial}.log')==PINS['evidence/range40.txt'], 'range')
    w.require(old['probe1']==old['probe2'], 'old repeat')
    build = read(D.parent/'build.json')
    w.require(w.sha(D.parent/'lowtap.glsl')==build['rule'], 'rule')
    modules = SCRATCH/'lowtap42/build'
    for name,pin in build['experimental'].items():
        w.require(w.sha(modules/name)==pin, name)
        # Inspect the SPIR-V header-level declarations directly. No compilation or dispatch.
        caps, modes = set(), set()
        with (modules/name).open('rb') as f:
            w.require(struct.unpack('<5I',f.read(20))[0]==0x07230203, 'spirv')
            while True:
                op, count = struct.unpack('<HH',f.read(4))
                w.require(count>0, 'instruction')
                words = struct.unpack('<%dI'%(count-1),f.read(4*(count-1)))
                if op==17:
                    caps.add(words[0])
                if op==16:
                    modes.add(words[1:])
                if op==54:
                    break
        # GroupNonUniform, Ballot and Shuffle, LocalSize and RoundingModeRTE.
        w.require({61,64,65}<=caps and (17,64,1,1) in modes and (4462,16) in modes, 'lowtap SPIR-V')
    return {'record_pins':PINS, 'icd':old['icd_sha256'], 'device':old['driver_sha256'],
            'llvm':old['llvm_sha256'], 'original_probe':old['probe1'][-1], 'modules':build['experimental']}


def vectors():
    mirror = 0x11111111
    return SPECIAL+[(a*mirror,v*mirror,(15-a)*mirror,(15-v)*mirror)
                    for a in range(16) for v in range(16)]


def payload():
    return b''.join(struct.pack('<4I',*row)+b'\xa5'*4096 for row in vectors())


def validate(data):
    w.require(len(data)==4112*len(vectors()), 'size')
    active_count = 0
    seen = []
    for i,params in enumerate(vectors()):
        offset = i*4112
        w.require(struct.unpack_from('<4I',data,offset)==params, 'mask modified')
        for k in range(64):
            v = struct.unpack_from('<16I',data,offset+16+64*k)
            wave,lane = divmod(k,32)
            active,votes = params[2*wave:2*wave+2]
            expected = (32,2,wave,lane,active,votes,131-lane,lane^1)
            if active & (1<<lane):
                active_count += 1
                first = lt.readers(lane,active,votes)[0]
                mate = lt.readers(lane,active,votes,peer=True)[0]
                expected += (active,active&votes,first,first+100,mate,3*mate+6,mate+10,2*mate+50)
                if i<len(SPECIAL) and lane==(active&-active).bit_length()-1:
                    seen.append(['%08x'%v[4],'%08x'%v[5],'%08x'%v[8],'%08x'%v[9]])
            else:
                expected += (0xa5a5a5a5,)*8
            w.require(v==expected, f'group {i}, lane {k}: {v} vs {expected}')
    return dict(groups=len(vectors()),waves=2*len(vectors()),lanes=64*len(vectors()),
                active=active_count,known_nonempty=seen,output_sha256=hashlib.sha256(data).hexdigest())


def live():
    evidence = archive()
    w.require(os.sched_getaffinity(0)=={3} and os.nice(0)>=13, 'use taskset -c 3 nice -n 13')
    w.require(AREA.resolve()==AREA, 'unsafe scratch path')
    AREA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=AREA) as work:
        folder = Path(work)
        (folder/'cache').mkdir()
        env = {k:v for k,v in os.environ.items() if not k.startswith(('VK_','LP_','MESA_','SADE_','NR_','MOCHI_','GALLIVM_'))}
        env.update(VK_DRIVER_FILES=str(BASE/'icd.json'),VK_ICD_FILENAMES=str(BASE/'icd.json'),
                   VK_LAYER_PATH=os.environ['VK_LAYER_PATH'],VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',
                   VK_LAYER_ENABLES='VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT',
                   LP_NUM_THREADS='1',LP_NATIVE_VECTOR_WIDTH='1024',GALLIVM_PERF='no_aos_sampling',
                   LD_LIBRARY_PATH=str(LLVM)+':'+os.environ['LD_LIBRARY_PATH'],TMPDIR=work,
                   MESA_SHADER_CACHE_DIR=str(folder/'cache'),MALLOC_ARENA_MAX='1')
        def run(*cmd):
            p = subprocess.run(cmd,cwd=work,env=env,capture_output=True,text=True,timeout=120)
            w.require(p.returncode==0 and not p.stderr.strip(), p.stdout+p.stderr)
            w.require(not re.search('Validation (Error|Warning)|SYNC-HAZARD|VUID-',p.stdout,re.I),p.stdout)
            w.require(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss < 190000, 'RSS')
            return p.stdout
        deps = run('ldd',str(LAB/w.DRIVER))
        w.require(str(LLVM/'libLLVM.so.20.1') in deps and 'not found' not in deps, 'LLVM resolution')
        run('gcc','-std=c11','-Wall','-Werror','-O0',str(D/'mask.c'),'-lvulkan','-o','mask')
        run('glslangValidator','-V','--target-env','vulkan1.3',str(D/'mask.comp'),'-o','mask.spv')
        run('spirv-val','--target-env','vulkan1.3','mask.spv')
        (folder/'vectors.bin').write_bytes(payload())
        records=[]
        for i in range(2):
            text=run('./mask')
            info=validate((folder/'answer.bin').read_bytes())
            (folder/'answer.bin').unlink()
            ops = int(re.search(r'operations=0x([0-9a-f]+)', text)[1],16)
            lt.require_wave(32,ops,True)
            records.append(dict(features=text.splitlines(),**info))
        w.require(records[0]==records[1], 'different repeat')
        rss=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        print('Peak child RSS KiB',rss)
        return dict(**evidence, **records[0], runs=len(records), mask_spv=w.sha(folder/'mask.spv'),
                    source={k:w.sha(D/k) for k in ('probe.py','mask.c','mask.comp')},
                    input_sha256=hashlib.sha256(payload()).hexdigest())


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--run',action='store_true')
    args=cli.parse_args()
    rec = D/'result.json'
    if args.run:
        result=live()
        w.save(rec,result)
        print(*result['features'],result['lanes'],result['active'],sep='\n')
    else:
        old=archive()
        obj=read(rec)
        w.require(all(obj[k]==v for k,v in old.items()) and
                  all(w.sha(D/k)==h for k,h in obj['source'].items()) and
                  obj['input_sha256']==hashlib.sha256(payload()).hexdigest(), 'record')
        print('Archive and source identities verified, no device opened.')
