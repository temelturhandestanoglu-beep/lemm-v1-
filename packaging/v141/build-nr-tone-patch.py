"""Assemble a component-only patch using the unchanged 1.4.1 transaction manager."""
import argparse,hashlib,json,shutil
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--dll',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[2];out=a.out.resolve()
out.mkdir(parents=True,exist_ok=False)
shutil.copytree(a.base/'installer',out/'installer')
shutil.copy2(root/'packaging/h024/overlay/installer/h024/components.ps1',out/'installer/h024/components.ps1')
(out/'opennr').mkdir();shutil.copy2(a.dll,out/'opennr/OptiScaler.dll')
shutil.copytree(a.base/'opennr/Licenses',out/'Licenses')
shutil.copy2(root/'packaging/v141/nr-tone-patch.ps1',out/'YAMA.ps1')
# UTF-8 BOM is required by Windows PowerShell 5.1 for Turkish script literals.
script=out/'YAMA.ps1';script.write_text(script.read_text(),encoding='utf-8-sig')
catalog=json.loads((a.base/'installer/components.json').read_text(encoding='utf-8-sig'))
core=next(c for c in catalog['components'] if c['id']=='core');host=next(f for f in core['files'] if f['path']=='@host')
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
patch={'version':'1.4.1-nr-tone1','base_sha256':host['sha256'],'sha256':sha(a.dll),'bytes':a.dll.stat().st_size,'exports_sha256':host['exports_sha256']}
(out/'patch.json').write_text(json.dumps(patch,indent=2)+'\n')
for name,extra in [('YAMAYI-KUR.bat',''),('ONCEKI-ISLEME-DON.bat',' -GeriAl')]:
 (out/name).write_bytes(('@echo off\r\ncd /d "%~dp0"\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0YAMA.ps1"'+extra+' %*\r\nset "LMV_PATCH_EXIT=%ERRORLEVEL%"\r\npause\r\nexit /b %LMV_PATCH_EXIT%\r\n').encode('ascii'))
files=sorted(x for x in out.rglob('*') if x.is_file() and x!=out/'installer/critical-files.txt')
(out/'installer/critical-files.txt').write_text(''.join(sha(f)+'\t'+f.relative_to(out).as_posix()+'\n' for f in files))
print(json.dumps({'path':str(out),'patch':patch},indent=2))
