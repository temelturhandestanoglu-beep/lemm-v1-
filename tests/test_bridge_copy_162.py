#!/usr/bin/env python3
"""Execute original bridge copy methods; controlled D3D boundaries, no GPU claim."""
from pathlib import Path
import argparse,subprocess,os
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
s=(a.repo/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
def block(marker):
 start=s.index(marker);end=s.index('{',start)+1;d=1
 while d:d+=(s[end]=='{')-(s[end]=='}');end+=1
 return s[start:end]
methods='\n'.join(block(m) for m in ['bool Dx11wDx12SC::_CopyDx11BackBufferToShared(', 'bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer(', 'bool Dx11wDx12SC::_WaitForCopyQueueIdle()'])
if 'bool Dx11wDx12SC::_WaitForCopyAllocator(' in s:methods+='\n'+block('bool Dx11wDx12SC::_WaitForCopyAllocator(')
unit=Path(__file__).with_name('bridge_copy_162.cpp.in').read_text().replace('// METHODS',methods)
cpp=a.out/'copy.cpp';cpp.write_text(unit);exe=a.out/'copy'
subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(Path(__file__).resolve().parents[1]/'OptiScaler'),str(cpp),'-o',str(exe)],check=True)
raise SystemExit(subprocess.run([str(exe)],env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'}).returncode)
