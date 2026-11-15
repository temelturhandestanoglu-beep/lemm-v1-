#!/usr/bin/env python3
"""Run the real add-on transaction with explicit unavailable-native boundaries."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess
p=argparse.ArgumentParser();p.add_argument('--pwsh',required=True);p.add_argument('--stage',required=True);p.add_argument('--output',required=True);a=p.parse_args()
source=pathlib.Path(__file__).resolve().parents[1];out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=False)
inputs=out/'input-source';sources={}
for rel in ('int4-core.ps1','tests/addon.Tests.ps1','tests/alias_fscanf.cpp'):
 s=source/rel;d=inputs/rel;d.parent.mkdir(parents=True,exist_ok=True)
 if not s.is_file():continue
 shutil.copy2(s,d);sources[rel]=hashlib.sha256(d.read_bytes()).hexdigest()
stage=pathlib.Path(a.stage).resolve();package=out/'private-package';package.mkdir()
rows=[]
# Keep actual path cardinalities and native converter. Stand-in table/shader
# bytes are not represented as functional GPU assets and never leave this test.
for subtree in ('dlssnr-amd/int4','dlssnr-amd/aco/int4'):
 for s in sorted((stage/'normal'/subtree).rglob('*')):
  if not s.is_file():continue
  rel=s.relative_to(stage/'normal').as_posix();dest=package/'payload'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
  dest.write_bytes(('PRIVATE TABLE/SHADER FIXTURE '+rel+'\n').encode())
alias=package/'payload/dlssnr-amd/aco/shell-aliases.txt';alias.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(stage/'normal/dlssnr-amd/aco/shell-aliases.txt',alias)
tool=package/'tools/dlssnr-int4-weights.exe';tool.parent.mkdir();shutil.copy2(stage/'compat-model-tools/dlssnr-int4-weights.exe',tool)
for f in sorted(package.rglob('*')):
 if f.is_file():rows.append({'path':f.relative_to(package).as_posix(),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
assert len(rows)==559,len(rows)
(package/'manifest.json').write_text(json.dumps({'schema':1,'files':rows},indent=2)+'\n')
alias_check=out/'alias-fscanf';compile_command=['c++','-std=c++17','-O2',str(inputs/'tests/alias_fscanf.cpp'),'-o',str(alias_check)]
compiled=subprocess.run(compile_command,capture_output=True,text=True)
(out/'alias-compile.json').write_text(json.dumps({'command':compile_command,'exit_code':compiled.returncode,'stdout':compiled.stdout,'stderr':compiled.stderr},indent=2)+'\n')
if compiled.returncode:raise SystemExit(compiled.returncode)
command=[a.pwsh,'-NoProfile','-NonInteractive','-File',str(inputs/'tests/addon.Tests.ps1'),'-Source',str(inputs),'-Package',str(package),'-Output',str(out/'cases'),'-AliasCheck',str(alias_check)]
env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SKIP_FIRST_TIME_EXPERIENCE='1')
with (out/'run.log').open('w') as f:r=subprocess.run(command,env=env,stdout=f,stderr=subprocess.STDOUT)
unchanged=all((source/rel).is_file() and hashlib.sha256((source/rel).read_bytes()).hexdigest()==sha for rel,sha in sources.items())
(out/'execution.json').write_text(json.dumps({'command':command,'exit_code':r.returncode,'source_unchanged':unchanged,'input_sources_sha256':sources,'manifest_sha256':hashlib.sha256((package/'manifest.json').read_bytes()).hexdigest()},indent=2)+'\n')
print((out/'run.log').read_text());raise SystemExit(r.returncode or (0 if unchanged else 3))
