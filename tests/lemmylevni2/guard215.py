#!/usr/bin/env python3
"""2.1.15 · the image guard's P1 candidates on WARP: P1-C (view reuse, product) and P1-A (temporal 5x5 shortcut,
test variant only). See tests/guard215_warp.cpp.

Writes three headers: 2.1.14's guard from its fixed commit (Guard214), the working tree's (Guard215) and the working
tree's with the P1-A change applied here (Guard215A; the product header does not carry it), then builds and runs
guard215_warp.exe. Windows, cl and the WARP adapter.

  python -X utf8 -I -B tests/lemmylevni2/guard215.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard214 import namespaced  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
BASE = '5c1e4b990385f1450f6375293057fc6d44e22ce3'   # lemmylevni-2.1.14

OLD_LOOP = '''   bool still=true;
   [unroll]for(int j=-2;j<=2;++j)[unroll]for(int i=-2;i<=2;++i){
    int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
    still=still&&!Changed(q);
   }
'''
# The new text starts a new raw literal: MSVC limits one literal to 16,380 bytes and this one is near it.
NEW_LOOP = ''')"
    R"(   // 2.1.15 P1-A (test variant): the 16x16 blocks the 5x5 window touches. Their changed shares are this frame's
   // (Blocks or Changes ran before Apply with the same Changed); all zero means no pixel of the window changed.
   int2 lo=clamp(int2(id.xy)-2,0,int2(w-1,h-1)),hi=clamp(int2(id.xy)+2,0,int2(w-1,h-1));
   int2 b0=lo/int(blockSize),b1=hi/int(blockSize);
   float moved=blockFrame.Load(int3(b0,0)).w;
   [branch]if(b1.x!=b0.x)moved+=blockFrame.Load(int3(b1.x,b0.y,0)).w;
   [branch]if(b1.y!=b0.y){moved+=blockFrame.Load(int3(b0.x,b1.y,0)).w;[branch]if(b1.x!=b0.x)moved+=blockFrame.Load(int3(b1,0)).w;}
   bool still=true;
   [branch]if(moved!=0){
   [unroll]for(int j=-2;j<=2;++j)[unroll]for(int i=-2;i<=2;++i){
    int2 q=clamp(int2(id.xy)+int2(i,j),0,int2(w-1,h-1));
    still=still&&!Changed(q);
   }
   }
'''


def variant(text):
    assert text.count(OLD_LOOP) == 1, 'the temporal 5x5 loop moved; update the P1-A test variant'
    return text.replace(OLD_LOOP, NEW_LOOP)


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        prior = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/GoruntuKoruma.h'],
                                        cwd=ROOT).decode('utf-8-sig')
        current = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
        (tmp / 'guard_214.h').write_text(namespaced(prior, 'Guard214'), encoding='utf-8')
        (tmp / 'guard_215.h').write_text(namespaced(current, 'Guard215'), encoding='utf-8')
        (tmp / 'guard_215a.h').write_text(namespaced(variant(current), 'Guard215A'), encoding='utf-8')
        exe = tmp / 'guard215_warp.exe'
        subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(tmp),
                        '/I' + str(AMD), '/I' + str(ROOT / 'tests'), str(ROOT / 'tests/guard215_warp.cpp'),
                        '/Fe:' + str(exe), '/Fo:' + str(tmp) + os.sep], cwd=tmp, check=True)
        agility = os.environ.get('WARP214_AGILITY_DIR')
        if agility:
            shutil.copytree(agility, tmp / 'D3D12')
        r = subprocess.run([str(exe), '--timing'], cwd=tmp, capture_output=True, text=True, timeout=3600)
        sys.stdout.write(r.stdout)
        if r.returncode:
            sys.stdout.write(r.stderr)
            raise SystemExit(f'FAIL guard215: exit {r.returncode}')
        print('PASS guard215: P1-C view reuse and the P1-A test variant equal their references on every frame')


if __name__ == '__main__':
    main()
