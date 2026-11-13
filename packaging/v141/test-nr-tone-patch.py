"""Exercise actual 1.4.1 installation, patch launcher, hashes, settings and rollback.
Game EXEs are PE fixtures, not executed games. PowerShell runs on Linux.
"""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--patch',type=Path,required=True);p.add_argument('--pwsh',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--case',choices=['x64','x86','winmm']);a=p.parse_args()
root=Path(__file__).resolve().parents[2];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
def module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
fx=module('fixtures',root/'packaging/v11/tests/fixtures.py');fs=module('filesystem',root/'packaging/v11/tests/filesystem.py')
env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off');records=[]
def run(label,script,args):
 r=subprocess.run([str(a.pwsh),'-NoProfile','-NonInteractive','-File',str(script),*map(str,args)],env=env,capture_output=True,text=True)
 (out/(label+'.log')).write_text(r.stdout+r.stderr);return r
def require(ok,message):
 if not ok:raise AssertionError(message)
def test(name,bits,imports,entry):
 game=out/('oyun-'+name);game.mkdir();target=game/'Game.exe';target.write_bytes(fx.pe_bytes(imports,0x14c if bits==32 else 0x8664))
 try:
  r=run(name+'-install',a.base/'installer/h024/install.ps1',['-Target',target,'-Action','install','-Mode','mfg','-Entry',entry]);require(r.returncode==0,r.stdout+r.stderr)
  runtime=game/'OptiScaler64' if bits==32 else game
  ini=runtime/'OptiScaler.ini';ini.write_bytes(ini.read_bytes()+b'\n; manual-tone-patch-user-setting\n')
  oldIni=ini.read_bytes();before=fs.inventory(game)
  patch=json.loads((a.patch/'patch.json').read_text());host=runtime/('OptiScaler.dll' if bits==32 else ('winmm.dll' if entry=='winmm' else 'dxgi.dll'))
  original=fs.sha(host)
  r=run(name+'-patch',a.patch/'YAMA.ps1',['-Target',target]);require(r.returncode==0,r.stdout+r.stderr)
  require(fs.sha(host)==patch['sha256'],'Patch binary was not installed')
  require(ini.read_bytes()==oldIni,'Custom settings changed')
  registry=json.loads((runtime/'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
  require(next(c for c in registry['components'] if c['id']=='core')['version']==patch['version'],'Version receipt not updated')
  after=fs.inventory(game)
  r=run(name+'-repeat',a.patch/'YAMA.ps1',['-Target',target]);require(r.returncode==0 and fs.inventory(game)==after,'Reapply was not idempotent')
  ini.write_bytes(oldIni+b'; later setting retained\n')
  r=run(name+'-rollback',a.patch/'YAMA.ps1',['-Target',target,'-GeriAl']);require(r.returncode==0,r.stdout+r.stderr)
  require(fs.sha(host)==original,'Rollback did not restore DLL')
  require(ini.read_bytes()==oldIni+b'; later setting retained\n','Rollback lost later settings')
  ini.write_bytes(oldIni);require(fs.inventory(game)==before,'Rollback did not restore all prior live files')
  if name=='x64':
   driver=out/'race.ps1';driver.write_text('function global:H024-Checkpoint($Name) { if($Name -eq $env:LMV_RACE_POINT) { [IO.File]::AppendAllText($env:LMV_RACE_HOST,"race"); $env:LMV_RACE_POINT="done" } }\n& $env:LMV_PATCH_SCRIPT -Target $env:LMV_RACE_TARGET\nexit $LASTEXITCODE\n')
   originalBytes=host.read_bytes();host.write_bytes(originalBytes+b'race');expected=fs.inventory(game);host.write_bytes(originalBytes)
   for point in ['patch-pin-checked','update-before-stage']:
    env.update(LMV_RACE_POINT=point,LMV_RACE_HOST=str(host),LMV_PATCH_SCRIPT=str(a.patch/'YAMA.ps1'),LMV_RACE_TARGET=str(target))
    r=run(name+'-race-'+point,driver,[])
    require(r.returncode!=0,'Race driver did not propagate rejection: '+point)
    require(fs.inventory(game)==expected,'Race rejection changed live files: '+point)
    host.write_bytes(originalBytes)
   for key in ['LMV_RACE_POINT','LMV_RACE_HOST','LMV_PATCH_SCRIPT','LMV_RACE_TARGET']:env.pop(key,None)
  # A user-modified executable is not silently replaced by our wrapper.
  host.write_bytes(host.read_bytes()+b'changed');changed=fs.inventory(game)
  r=run(name+'-reject-modified',a.patch/'YAMA.ps1',['-Target',target]);require(r.returncode!=0 and fs.inventory(game)==changed,'Modified core was overwritten')
  return {'case':name,'passed':True,'new_dll_sha256':patch['sha256']}
 finally:shutil.rmtree(game)
for case in [('x64',64,['d3d12.dll'],'auto'),('x86',32,['d3d9.dll'],'auto'),('winmm',64,['vulkan-1.dll','winmm.dll'],'winmm')]:
 if a.case and case[0]!=a.case:continue
 try:record=test(*case)
 except Exception as e:record={'case':case[0],'passed':False,'error':str(e)}
 records.append(record);print(json.dumps(record),flush=True)
 (out/'results.json').write_text(json.dumps({'passed':all(x['passed'] for x in records),'cases':records,'windows_executed':False,'game_executed':False,'gpu_executed':False,'scope':'Actual PowerShell transactions and real DLL bytes; fixture EXEs; no API/hash substitution'},indent=2)+'\n')
 if not record['passed']:break
raise SystemExit(0 if all(x['passed'] for x in records) else 1)
