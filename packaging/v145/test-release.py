"""Real installer upgrade/rollback with real DLLs and nonexecuted PE fixtures."""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess
from pathlib import Path
p=argparse.ArgumentParser()
for k in ('base','tone','package','pwsh','out'):p.add_argument('--'+k,type=Path,required=True)
p.add_argument('--patch',action='store_true')
p.add_argument('--previous-patch',type=Path)
p.add_argument('--expected-version',default='1.4.5')
p.add_argument('--case',choices=['x64-base-upgrade','x86-tone-upgrade','x86-current-upgrade','winmm-fresh','x64-patch-to-full'])
a=p.parse_args();root=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('pefixtures',root/'packaging/v11/tests/fixtures.py')
fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
a.out.mkdir(parents=True,exist_ok=False)
(a.out/'temporary').mkdir()
env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off',
         TMPDIR=str(a.out/'temporary'),DOTNET_GCHeapHardLimit='0x20000000')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
records=[]
def require(b,s):
 if not b:raise AssertionError(s)
def run(label,package,target,action='install',extra=(),script=None):
 cmd=[str(a.pwsh),'-NoProfile','-NonInteractive','-File',str(script or package/'installer/h024/install.ps1'),'-Target',str(target)]
 if script is None:cmd+=['-Action',action]
 cmd+=list(extra)
 r=subprocess.run(cmd,env=env,capture_output=True,text=True)
 (a.out/(label+'.log')).write_text(r.stdout+r.stderr)
 require(r.returncode==0,'PowerShell exit code: '+str(r.returncode)+'\n'+r.stdout+r.stderr)
def values(p):
 section='';result={}
 for line in p.read_text(encoding='utf-8-sig').splitlines():
  line=line.strip()
  if line.startswith('[') and line.endswith(']'):section=line.lower()
  elif '=' in line and not line.startswith((';','#')):
   k,v=line.split('=',1);result[(section,k.strip().lower())]=v.strip()
 return result
def test(name,bits,entry,tone=False,fresh=False):
 game=a.out/('oyun-'+name);game.mkdir();exe=game/'Game.exe'
 imports=['d3d9.dll'] if bits==32 else (['winmm.dll','vulkan-1.dll'] if entry=='winmm' else ['d3d12.dll'])
 exe.write_bytes(fx.pe_bytes(imports,0x14c if bits==32 else 0x8664));exeHash=sha(exe)
 runtime=game/'OptiScaler64' if bits==32 else game
 host=runtime/('OptiScaler.dll' if bits==32 else 'winmm.dll' if entry=='winmm' else 'dxgi.dll')
 try:
  if not fresh:
   run(name+'-base',a.base,exe,extra=['-Mode','mfg','-Entry',entry])
   if tone:run(name+'-tone',a.tone,exe,script=a.tone/'YAMA.ps1')
   if name=='x64-patch-to-full':run(name+'-small-patch',a.previous_patch,exe,script=a.previous_patch/'YAMA.ps1')
   oldHost=sha(host);ini=runtime/'OptiScaler.ini';text=ini.read_text(encoding='utf-8-sig')
   text+='\n[User145Test]\nKeep=korunacak\n'
   ini.write_text(text,encoding='utf-8-sig');before=values(ini)
   beforeRegistry=json.loads((runtime/'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
  if a.patch:
   run(name+'-145',a.package,exe,script=a.package/'YAMA.ps1')
   historyBefore=sorted(x.name for x in (game/'lemmylevni-h024-history').glob('transaction-*'))
   run(name+'-idempotent',a.package,exe,script=a.package/'YAMA.ps1')
   require(historyBefore==sorted(x.name for x in (game/'lemmylevni-h024-history').glob('transaction-*')),'duplicate patch created transaction')
  else:
   run(name+'-145',a.package,exe,extra=['-Mode','mfg' if fresh else 'auto','-Entry',entry])
  require(sha(host)==sha(a.package/'opennr/OptiScaler.dll'),'1.4.5 DLL not installed')
  registry=json.loads((runtime/'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
  require(next(c for c in registry['components'] if c['id']=='core')['version']==a.expected_version,'core receipt wrong')
  require(sha(exe)==exeHash,'game EXE changed')
  ini=runtime/'OptiScaler.ini'
  if not fresh:
   after=values(ini)
   for k,v in before.items():require(after.get(k)==v,'user setting changed: '+str(k))
   unchanged={c['id']:(c['version'],c['files']) for c in beforeRegistry['components'] if c['id']!='core'}
   for c in registry['components']:
    if c['id'] in unchanged:require((c['version'],c['files'])==unchanged[c['id']],'unchanged component identity changed: '+c['id'])
   ini.write_bytes(ini.read_bytes()+b'\n[AfterUpgrade]\nKeep=later\n')
   if a.patch:run(name+'-rollback',a.package,exe,extra=['-GeriAl'],script=a.package/'YAMA.ps1')
   else:run(name+'-rollback',a.package,exe,action='rollback')
   require(sha(host)==oldHost,'rollback core mismatch')
   require(values(ini).get(('[afterupgrade]','keep'))=='later','rollback lost newer user value')
   restored=json.loads((runtime/'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
   require(restored['components']==beforeRegistry['components'],'rollback component receipts mismatch')
  else:
   run(name+'-reinstall',a.package,exe,extra=['-Mode','auto','-Entry',entry])
   require(sha(host)==sha(a.package/'opennr/OptiScaler.dll'),'reinstall mismatch')
  return {'case':name,'passed':True,'architecture':bits,'tone_baseline':tone,'fresh':fresh}
 finally:shutil.rmtree(game)
cases=[('x64-base-upgrade',64,'auto',False,False),('x86-tone-upgrade',32,'auto',True,False),('winmm-fresh',64,'winmm',False,True)]
if a.previous_patch and not a.patch:cases.append(('x64-patch-to-full',64,'auto',False,False))
if a.case=='x86-current-upgrade':cases.append(('x86-current-upgrade',32,'auto',False,False))
if a.patch:cases=[c for c in cases if not c[-1]]
if a.case:cases=[c for c in cases if c[0]==a.case]
if not cases:raise ValueError('No test cases selected')
for args in cases:
 try:record=test(*args)
 except Exception as e:record={'case':args[0],'passed':False,'error':str(e)}
 records.append(record);print(json.dumps(record,ensure_ascii=False),flush=True)
 (a.out/'results.json').write_text(json.dumps({'passed':all(r['passed'] for r in records),'cases':records,
   'windows_executed':False,'gpu_executed':False,'game_executed':False,
   'test_dotnet_heap_limit_bytes':536870912,
   'small_patch':a.patch,
   'scope':'Real PowerShell installer, DLL/PE checks, registry, upgrade and rollback; Linux; fixture game EXEs are not executed.'},ensure_ascii=False,indent=2)+'\n')
 if not record['passed']:break
raise SystemExit(0 if len(records)==len(cases) and all(r['passed'] for r in records) else 1)
