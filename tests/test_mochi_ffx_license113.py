#!/usr/bin/env python3
"""Check the actual preprocessor dependency of the embedded private-carrier guard."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

EXPECTED_GUARD_SHA256 = '9a67ad133475bc524e83683d6bb7281769c00cc12753a69fcd2c96376047f845'

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
 (out/'windows.h').write_text('using HMODULE=void*; extern "C" void* GetProcAddress(HMODULE,const char*);\n')
 pe=repo/'third_party/mochizuki/windows/src/pe';backend=repo/'OptiScaler/dlssnr/backend'
 rows=[]
 for name in ['nr_asi_main.cpp','nr_asi_hudcap.cpp']:
  source=pe/name;text=source.read_text()
  directive=re.search(r'^#include "(?:MochizukiNativeFfxScope|nr_embedded_ffx_scope)\.h"$',text,re.M)
  if not directive:raise RuntimeError('private carrier include not found in '+name)
  unit=out/(name+'.cpp');unit.write_text(directive.group()+'\nbool guard(void* m){return nr::embedded::IsPrivateNrCarrier(m);}\n')
  deps=subprocess.run(['c++','-std=c++20','-M','-I'+str(out),'-I'+str(pe),'-I'+str(backend),str(unit)],text=True,capture_output=True)
  (out/(name+'.deps')).write_text(deps.stdout+deps.stderr)
  build=subprocess.run(['c++','-std=c++20','-c','-I'+str(out),'-I'+str(pe),'-I'+str(backend),str(unit),'-o',str(out/(name+'.o'))],text=True,capture_output=True)
  dependency=[x for x in deps.stdout.replace('\\\n',' ').split() if x.endswith(('MochizukiNativeFfxScope.h','nr_embedded_ffx_scope.h'))]
  dependency=Path(dependency[0]) if len(dependency)==1 else None
  under_mit=dependency is not None and dependency.is_relative_to(pe)
  mit_notice=under_mit and 'SPDX-License-Identifier: MIT' in dependency.read_text()
  guard_hash=None
  if dependency is not None:
   helper=dependency.read_text();start=helper.index('inline bool IsPrivateNrCarrier(');end=helper.index('{',start)+1;depth=1
   while depth:depth+=(helper[end]=='{')-(helper[end]=='}');end+=1
   guard_hash=hashlib.sha256(helper[start:end].encode()).hexdigest()
  same_behavior=guard_hash==EXPECTED_GUARD_SHA256
  passed=deps.returncode==0 and build.returncode==0 and under_mit and mit_notice and same_behavior
  row={'translation_unit':name,'preprocess_exit_code':deps.returncode,'compile_exit_code':build.returncode,'dependency':str(dependency),'under_mit_tree':under_mit,'mit_notice':mit_notice,'guard_body_sha256':guard_hash,'base_guard_body_identical':same_behavior,'passed':passed}
  rows.append(row);print(json.dumps(row))
 passed=all(row['passed'] for row in rows)
 (out/'results.json').write_text(json.dumps({'passed':passed,'cases':rows,'windows_executed':False,'gpu_executed':False,'scope':__doc__},indent=2)+'\n')
 return int(not passed)
if __name__=='__main__':raise SystemExit(main())
