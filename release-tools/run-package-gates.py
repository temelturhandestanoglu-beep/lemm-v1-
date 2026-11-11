from pathlib import Path
import concurrent.futures, hashlib, json, os, shutil, subprocess, tempfile, time
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'source'; PACKAGE=Path('/dev/shm/lemmylevni141/package')
PWSH=Path('/workspace/scratch/0aa2c49f72cb/work136/toolchain/pwsh-7.4.6/pwsh')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 rev=subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()
 assert subprocess.check_output(['git','status','--porcelain=v1','-uno'],cwd=SOURCE)==b''
 package_sha=sha(PACKAGE/'installer/critical-files.txt')
 assert json.loads((PACKAGE/'BUILD-INFO.json').read_text())['source_revision']==rev
 assert shutil.disk_usage('/dev/shm').free>2.5*1024**3
 tests=SOURCE/'packaging/v11/tests'
 base=['--package',str(PACKAGE),'--source',str(SOURCE),'--pwsh',str(PWSH)]
 configs=[('filesystem',[str(tests/'filesystem.py'),*base,'--cases','x64','x64-dx9','x64-vulkan-version','x86-dx9','x86-dx11','x86-gl']),('components',[str(tests/'components.py'),*base,'--faults','--cases','update-rollback-x64','update-rollback-x86','mochi-update-keeps-picker-receipt-coherent','preserve-provider-pins','interrupted-rollback-recovery','interrupted-update-write-1'])]
 def run(config):
  name,cmd=config;target=ROOT/'evidence'/('package-'+name);assert not target.exists();target.mkdir()
  with tempfile.TemporaryDirectory(prefix='lemmylevni141-'+name+'-',dir='/dev/shm') as temp:
   temp=Path(temp);out=temp/'evidence'
   env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',ASAN_OPTIONS='detect_leaks=0',TMPDIR=str(temp),PWSH=str(PWSH))
   env['PATH']=str(PWSH.parent)+os.pathsep+env['PATH'];env['PYTHONPATH']='/workspace/scratch/0aa2c49f72cb/work137/python-tools'
   command=['python3',*cmd,'--output',str(out)];start=time.monotonic()
   with (target/'driver.log').open('wb') as log:p=subprocess.run(command,cwd=SOURCE,env=env,stdout=log,stderr=subprocess.STDOUT)
   for file in out.rglob('*'):
    rel=file.relative_to(out)
    if not file.is_file() or file.suffix not in {'.json','.log','.txt','.xml','.md','.ps1'}:continue
    if any(part.startswith(('oyun [','geçici [','private-work')) for part in rel.parts):continue
    if any(part in {'rollback','stage','original','before'} for part in rel.parts):continue
    dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,dest)
   result=json.loads((target/'results.json').read_text()) if (target/'results.json').exists() else {}
   row={'group':name,'exit_code':p.returncode,'passed':p.returncode==0 and result.get('passed') is True,'cases':len(result.get('cases',[])),'elapsed_seconds':round(time.monotonic()-start,3),'command':command,'log_sha256':sha(target/'driver.log')}
   print(json.dumps(row),flush=True);return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,configs))
 stable=sha(PACKAGE/'installer/critical-files.txt')==package_sha and subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()==rev and subprocess.check_output(['git','status','--porcelain=v1','-uno'],cwd=SOURCE)==b''
 result={'passed':stable and all(r['passed'] for r in rows),'source_revision':rev,'package_critical_manifest_sha256':package_sha,'source_and_package_unchanged':stable,'groups':rows,'windows_executed':False,'gpu_hardware_executed':False}
 (ROOT/'evidence/package-gates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 assert result['passed'],'Inspect final package gate failures'
if __name__=='__main__':main()
