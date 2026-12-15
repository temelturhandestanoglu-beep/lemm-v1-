"""Test three matched banks in CI. Ship only two synthetic compiler inputs."""
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess

from compare import ids, keys
from experiment import TARGETS, lab
from kit_build import ROOTS, digest, require
from packages import kits
import pair_build as paired
from phase4 import compile_db
from shaders import chunks, compile_shader

OUT = Path('out5')
DATA = OUT/'Veri'
BANK = DATA/'b0'
PROGRAMS = [f'shaders/{stage}6_ext{i}.bin' for stage in ('vs','ps') for i in range(96)]
FILES = ['lab.exe','manager.exe','b0/128.sodb','b1/128.sodb',
         *(f'b0/{p}' for p in [*ROOTS,*PROGRAMS])]


def variants(revision):
    for i in range(96):
        raw = sha256(f'ASD-trio-v1-{revision}-{i}'.encode('ascii')).digest()
        # Constant work, unique binary fractions and distinct literal operands.
        k = (128*(1+int.from_bytes(raw[:2],'little')%8000)+1+i)/(1<<23)
        yield i,paired.code(i,k)


def build_inputs(revision):
    dxc,_ = kits()
    (BANK/'shaders').mkdir(parents=True)
    for root in ROOTS:
        shutil.copyfile(root,BANK/root)
    old = {chunks(base/p)[b'DXIL'] for base in (Path('.'),paired.BANK) for p in paired.PROGRAMS}
    require(len(old)==256,'K5 previous inputs')
    bodies = set()
    for i,program in variants(revision):
        for stage,source in program.items():
            src = compile_shader(dxc,6,stage,f'trio{i}',source)
            item = BANK/f'shaders/{stage}6_ext{i}.bin'
            shutil.copyfile(src,item)
            parts = chunks(item)
            require(parts.get(b'DXIL') and parts[b'DXIL'] not in old|bodies,'K5 stale or repeated DXIL')
            require(parts[b'RTS0']==chunks(BANK/ROOTS[i%4])[b'RTS0'],'K5 signature')
            bodies.add(parts[b'DXIL'])
    require(len(bodies)==192,'K5 program count')
    print('K5 INPUT distinct_dxil=192 roots=4 previous_programs=256 overlap=0')


def disjoint(label,sets):
    require(len(sets)==3 and all(len(s)==128 for s in sets) and
            len(set.union(*sets))==384,'K5 key alias '+label)
    print(f'K5 BANKS {label} keys=128+128+128 overlap=0')


def prepare():
    for arm,mode in enumerate(('pair-in','pair-out','trio-reference')):
        name = 'trio-'+str(arm)
        dst = Path(name+'.sodb').resolve()
        require(not dst.exists(),'K5 stale SODB')
        print('K5 GENERATE',mode,dst.name)
        subprocess.run([str(lab),mode,str(dst)],cwd=BANK,check=True,timeout=120)
        compile_db(name,128)
        paired.verify(name,arm,BANK,'K5')
    disjoint('SODB',[ids(f'trio-{i}') for i in range(3)])
    for target in TARGETS:
        disjoint(target,[keys(f'trio-{i}',target) for i in range(3)])
    # Bank 2 was validated only on this runner. No database for it in the ZIP.
    for arm in (0,1):
        src = Path(f'trio-{arm}.sodb')
        dst = DATA/f'b{arm}'/'128.sodb'
        dst.parent.mkdir(exist_ok=True)
        shutil.copyfile(src,dst)
        require(digest(src)==digest(dst),'K5 SODB copy')


if __name__=='__main__':
    revision = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}',revision) and os.environ.get('GITHUB_ACTIONS')=='true'
            and os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','K5 research job only')
    print('K5 START')
    build_inputs(revision)
    prepare()
    paired.package(revision,trio=True,out=OUT,files=FILES)
