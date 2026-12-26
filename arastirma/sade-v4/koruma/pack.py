from pathlib import Path
import hashlib,json,sys,zipfile,subprocess
h=Path(__file__).resolve().parent; study=h.parent
data=Path(sys.argv[1]);out=Path(sys.argv[2])
files={}
def add(p,arc):
    assert not arc.startswith('/') and '..' not in arc.split('/')
    assert p.is_file() and arc not in files
    files[arc]=p
for glob in ('*.py','*.md','*.json','*.sh','*.cpp','quiet/*.json','quiet/*.py','quiet/*.md','static/*/*.json','evidence/*.json','evidence/*.txt'):
    for p in sorted(h.glob(glob)):add(p,'koruma/'+p.relative_to(h).as_posix())
for name,digest in json.loads((h/'pins.json').read_text()).items():
    p=data/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    add(p,'koruma/data/'+name)
for name in ('ON-KAYIT.md','v3.sha256','lab/make.py','lab/test.cpp'):
    add(study/name,name)
files=dict(sorted(files.items()))
manifest=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+name+'\n' for name,p in files.items())
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,p in files.items():z.write(p,name)
    z.writestr('SHA256SUMS',manifest)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for row in z.read('SHA256SUMS').decode().splitlines():
        digest,name=row.split('  ')
        assert hashlib.sha256(z.read(name)).hexdigest()==digest
    print(len(z.namelist()),'verified entries',out.stat().st_size,'bytes')
