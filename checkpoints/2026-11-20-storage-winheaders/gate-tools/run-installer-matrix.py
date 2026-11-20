#!/usr/bin/env python3
"""Run all 34 actual-package installer cases in bounded independent groups."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
REPO=ROOT/'lemmylevni-storage-winheaders'
TEST=REPO/'packaging/v20/test_install.py'

def sha(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
 p=argparse.ArgumentParser()
 for name in ('package','base','pwsh','out'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=False)
 spec=importlib.util.spec_from_file_location('release20_actual_matrix',TEST);matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
 all_cases=matrix.CASES+['fresh-32-dxgi','upgrade-32-dxgi','tampered-proxy','missing-proxy','fresh-32-opengl','upgrade-32-opengl']
 all_cases+=[prefix+role for role in ('d3d9-proxy','opengl-proxy','anr-provider','anr-adapter','anr-hdr-program') for prefix in ('tampered-','missing-')]
 all_cases+=['mixed-'+role for role in ('core','host','runtime','proxy','d3d9-proxy','opengl-proxy')]
 assert len(all_cases)==len(set(all_cases))==34
 routes=[('native64',['fresh-64','upgrade-64']),('d3d9',['fresh-32','upgrade-32']),('dxgi',['fresh-32-dxgi','upgrade-32-dxgi']),('opengl',['fresh-32-opengl','upgrade-32-opengl'])]
 negatives=[c for c in all_cases if not c.startswith(('fresh-','upgrade-'))]
 groups=[(name,cases+negatives[i::4]) for i,(name,cases) in enumerate(routes)]
 before={name:sha(a.package/name) for name in ('installer/release-manifest.json','installer/critical-files.txt')}
 def run(name,cases):
  command=['python3','-B',str(TEST),'--package',str(a.package.resolve()),'--base',str(a.base.resolve()),'--pwsh',str(a.pwsh.resolve()),'--out',str(a.out/name),'--cases',*cases]
  with (a.out/(name+'.log')).open('wb') as stream:
   completed=subprocess.run(command,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),stdout=stream,stderr=subprocess.STDOUT)
  path=a.out/name/'results.json'
  record=json.loads(path.read_text()) if path.is_file() else {}
  print(name+': '+str(completed.returncode)+' ('+str(len(record.get('cases',[])))+' cases)',flush=True)
  return dict(name=name,exit_code=completed.returncode,expected_cases=cases,report=record,log=name+'.log')
 rows=[]
 with ThreadPoolExecutor(max_workers=4) as pool:
  for future in as_completed([pool.submit(run,*group) for group in groups]):rows.append(future.result())
 observed=[case for row in rows for case in row['report'].get('cases',[])]
 revisions={row['report'].get('source_revision') for row in rows}
 commands=[dict(group=row['name'],**command) for row in rows for command in row['report'].get('commands',[])]
 unchanged=before=={name:sha(a.package/name) for name in before}
 inventory_checked=len(rows)==4 and all(row['report'].get('input_immutable') is True for row in rows)
 passed=(inventory_checked and len(observed)==34 and {c['name'] for c in observed}==set(all_cases) and len(revisions)==1 and None not in revisions and unchanged and all(row['exit_code']==0 and row['report'].get('passed') is True for row in rows))
 result=dict(schema=1,version='2.0.0',passed=passed,source_revision=next(iter(revisions)) if len(revisions)==1 else None,
  expected_cases=all_cases,cases=sorted(observed,key=lambda r:r['name']),commands=commands,
  groups=[{k:v for k,v in row.items() if k!='report'} for row in sorted(rows,key=lambda r:r['name'])],
  input_identity=before,package_seal_unchanged=unchanged,each_group_validates_full_input_inventory=inventory_checked,
  powershell_executed=any(row['report'].get('powershell_executed') for row in rows),windows_executed=os.name=='nt',game_executed=False,gpu_executed=False,
  test_sha256=sha(TEST),runner_sha256=sha(Path(__file__)),scope='Actual sealed 2.0 package assets and PowerShell transactions in four independent groups; synthetic nonexecuted game PEs.')
 (a.out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(dict(passed=passed,cases=len(observed),commands=len(commands))),flush=True)
 return 0 if passed else 1
if __name__=='__main__':sys.exit(main())
