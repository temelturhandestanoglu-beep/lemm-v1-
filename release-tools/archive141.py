from pathlib import Path
import concurrent.futures, hashlib, json, subprocess, zipfile
ROOT=Path(__file__).resolve().parent;SOURCE=ROOT/'source';STAGE=Path('/dev/shm/lemmylevni141/package');OUT=ROOT/'deliverables'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def clean():
 assert subprocess.check_output(['git','status','--porcelain=v1','-uno'],cwd=SOURCE)==b''
 return subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip()
def archive_package(rev):
 path=OUT/'Lemmylevni-1.4.1-Tam-Paket.zip';assert not path.exists()
 names=[]
 with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
  for file in sorted(STAGE.rglob('*')):
   assert not file.is_symlink()
   if file.is_file():
    rel=file.relative_to(STAGE).as_posix();assert '__pycache__' not in file.parts
    z.write(file,'Lemmylevni-1.4.1/'+rel);names.append(rel)
 return verify(path,rev,len(names))
def archive_source(rev):
 path=OUT/'Lemmylevni-1.4.1-Tam-Kaynak.zip';assert not path.exists()
 raw=subprocess.check_output(['git','ls-files','-z'],cwd=SOURCE).decode().split('\0');tracked=sorted(n for n in raw if n)
 skipped=[n for n in tracked if '__pycache__' in Path(n).parts or Path(n).suffix in {'.pyc','.pyo'}]
 files=[];root='Lemmylevni-1.4.1-Kaynak/'
 with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
  for name in tracked:
   if name in skipped or name in {'SOURCE_REVISION.txt','SOURCE-SHA256.json'}:continue
   file=SOURCE/name;assert file.is_file() and not file.is_symlink(),name
   z.write(file,root+name);files.append({'path':name,'tracked':True,'bytes':file.stat().st_size,'sha256':sha(file)})
  def extra(name,data):
   assert name not in [r['path'] for r in files]
   z.writestr(root+name,data);files.append({'path':name,'tracked':False,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
  extra('SOURCE_REVISION.txt',(rev+'\n').encode('ascii'))
  extra('RELEASE-1.4.1.md',(ROOT/'release/1.4.1-OKU.md').read_bytes())
  extra('RELEASE-BUILD-INFO.json',(STAGE/'BUILD-INFO.json').read_bytes())
  extra('RELEASE-COMMITS.txt',subprocess.check_output(['git','log','--format=fuller','a4f7e892629412e81c5c023ecc24cabcb9440e62..HEAD'],cwd=SOURCE))
  extra('RELEASE-PATCH-1.4.1.patch',subprocess.check_output(['git','diff','--binary','a4f7e892629412e81c5c023ecc24cabcb9440e62','HEAD'],cwd=SOURCE))
  for n in ['assemble141.py','verify-package141.py','verify-package-transport141.ps1','run-package-gates.py','test-cross-version141.py','archive141.py','finalize-delivery141.py']:
   f=ROOT/n;assert f.is_file();extra('release-tools/'+n,f.read_bytes())
  files.sort(key=lambda r:r['path'])
  tracked_rows=[f for f in files if f['tracked']]
  canonical=json.dumps(tracked_rows,sort_keys=True,separators=(',',':')).encode()
  manifest={'schema':1,'revision':rev,'binary_source_revision':json.loads((STAGE/'BUILD-INFO.json').read_text())['binary_source_revision'],'tracked_count':len(tracked_rows),'tracked_manifest_sha256':hashlib.sha256(canonical).hexdigest(),'tracked_manifest_hash_encoding':'SHA256 of sorted-key compact JSON array of tracked file records, ordered by path','excluded_reproducible_python_caches':skipped,'files':files}
  data=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
  z.writestr(root+'SOURCE-SHA256.json',data)
  (OUT/'Lemmylevni-1.4.1-Kaynak-Manifestosu.json').write_bytes(data)
 return verify(path,rev,len(files)+1)
def verify(path,rev,count):
 with zipfile.ZipFile(path) as z:
  assert len(z.infolist())==count
  assert len(z.namelist())==len({n.casefold() for n in z.namelist()})
  assert z.testzip() is None
  if 'Kaynak' in path.name:
   root='Lemmylevni-1.4.1-Kaynak/';manifest=json.loads(z.read(root+'SOURCE-SHA256.json'))
   assert z.read(root+'SOURCE_REVISION.txt').decode().strip()==rev
   for row in manifest['files']:
    data=z.read(root+row['path']);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],row['path']
 row={'file':str(path),'bytes':path.stat().st_size,'sha256':sha(path),'entries':count,'crc_verified':True,'source_revision':rev}
 print(json.dumps(row),flush=True);return row
if __name__=='__main__':
 rev=clean();OUT.mkdir(exist_ok=True)
 assert json.loads((STAGE/'BUILD-INFO.json').read_text())['source_revision']==rev
 assert json.loads((ROOT/'evidence/package-integrity.json').read_text())['passed'] is True
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  rows=list(pool.map(lambda fn:fn(rev),[archive_package,archive_source]))
 assert clean()==rev
 (ROOT/'evidence/archive-verification.json').write_text(json.dumps({'passed':True,'artifacts':rows},indent=2)+'\n')
