from pathlib import Path
import hashlib,json,shutil,subprocess,zipfile
S=Path('/workspace/scratch/1bcdef202601')
R=Path('/tmp/lemmylevni-fsr-1bcdef/source/Lemmylevni-1.4.1-Kaynak')
B=Path('/dev/shm/lemmylevni-145-hotfix-build')
D=Path('/dev/shm/lemmylevni-145')
P=D/'Lemmylevni-1.4.5-Final'
OUT=D/'deliverables';OUT.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def git(*a):return subprocess.check_output(['git',*a],cwd=R)
build=read(B/'build-result.json');rev=git('rev-parse','HEAD').decode().strip()
assert not git('diff',build['source_revision'],'HEAD','--','OptiScaler','external','third_party','exports','tools/dx9-x86')
assert build['compiled_translation_units']==274 and not build['controlled_incremental_rebuild']
assert sha((P/'opennr/OptiScaler.dll').read_bytes())==build['sha256']
install=read(D/'final-tests/results.json');patch=read(D/'patch-tests/results.json')
assert install['passed'] and len(install['cases'])==4
assert patch['passed'] and len(patch['cases'])==2
fsr=read(S/'deliverables/Lemmylevni-FSR-Runtime-03/DOGRULAMA.json')
report={'release':'1.4.5','core_build':build,'source_revision':rev,
 'build_resume':read(S/'hotfix145-resume.json'),
 'manual_tone_merged':True,'nr_recycle_reentry_regression':{'passed':True,'asan_ubsan':True,'leak_detection':False,
 'scope':'Actual Reserve/Recycled bodies; synchronous driver and COM doubles; checked same-thread mutex'},
 'fsr_cpu_tests':fsr['tests'],'installer':install,'small_patch':patch,
 'windows_executed':False,'gpu_executed':False,'game_executed':False,
 'fps_overlay_fixed_verified':False,'xefg_fixed_verified':False,'fsr_renderer_connected':False,
 'earlier_incomplete_installer_tests':'Earlier full upgrade runs were interrupted. One repeated run returned signal -9; they are not counted as passing. Final runs after releasing old build caches are recorded separately.'}
(P/'TEST-SONUCLARI.json').write_bytes(enc(report))
for relative in ['BUILD-INFO.json','installer/h024/payload.json']:
 d=read(P/relative);d['source_revision']=rev;d['release_145']['source_revision']=rev
 d['effective_source_identity']['delivery_source_revision']=rev;d['verification_revisions']['assembled_source']=rev
 (P/relative).write_bytes(enc(d))
catalog=read(P/'installer/components.json');catalog['source_revision']=rev
(P/'installer/components.json').write_bytes(enc(catalog))
(P/'Gelistirme/1.4.5-Kaynak-Delta.patch').write_bytes(git('diff','--binary','9705b5cfbc1436a79e9d1df24f0ab2f193dbbe4c','HEAD'))
ev=P/'Gelistirme/Kanitlar145';ev.mkdir(exist_ok=True)
for folder,label in [(D/'final-tests','Kurulum'),(D/'patch-tests','Yama'),(D/'tests','Ilk-Eksik-Deneme'),(D/'tests2','Ikinci-Eksik-Deneme')]:
 for f in folder.glob('*'):
  if f.is_file() and f.suffix in {'.json','.log'}:
   dst=ev/label/f.name;dst.parent.mkdir(exist_ok=True);shutil.copy2(f,dst)
for f in ['recycle145-red.log','recycle145-green.log','hotfix145-build.log','hotfix145-initial-compile.log','hotfix145-resume.json']:
 shutil.copy2(S/f,ev/f)
for f in ['build-result.json','commands.json','link.log','resource.log']:
 shutil.copy2(B/f,ev/f)
shutil.copy2(S/'finalize145.py',ev/'finalize145.py')
# Verify catalog entries and preserve exact identities of untouched components.
base=read(D/'Lemmylevni-1.4.1/installer/components.json')
catalog=read(P/'installer/components.json')
assert [c for c in catalog['components'] if c['id']!='core']==[c for c in base['components'] if c['id']!='core']
for c in catalog['components']:
 for f in c['files']:
  p=P/f['source'];assert p.stat().st_size==f['bytes'] and sha(p.read_bytes())==f['sha256'],f
for line in (P/'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
 if not line or line.startswith('#'):continue
 target,digest,source=line.split('\t');assert sha((P/source).read_bytes())==digest,source
critical={f.relative_to(P).as_posix():sha(f.read_bytes()) for f in sorted(P.rglob('*')) if f.is_file() and f!=P/'installer/critical-files.txt'}
(P/'installer/critical-files.txt').write_text(''.join(h+'\t'+n+'\n' for n,h in critical.items()))

def archive(name,top,items,manifest_name=None):
 path=OUT/name;manifest={}
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for rel,payload in sorted(items.items()):
   data=payload.read_bytes() if isinstance(payload,Path) else payload
   z.writestr(top+'/'+rel,data);manifest[rel]={'sha256':sha(data),'bytes':len(data)}
  if manifest_name:z.writestr(top+'/'+manifest_name,enc(manifest))
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  for rel,m in manifest.items():assert sha(z.read(top+'/'+rel))==m['sha256']
 print(json.dumps({'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path.read_bytes()),'entries':len(manifest),'crc_and_sha256':True}),flush=True)
 return {'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path.read_bytes()),'entries':len(manifest),'crc_and_sha256':True}

package=archive('Lemmylevni-1.4.5-Tam-Paket.zip','Lemmylevni-1.4.5',{p.relative_to(P).as_posix():p for p in P.rglob('*') if p.is_file()})
items={}
for p in R.rglob('*'):
 rel=p.relative_to(R)
 if not p.is_file() or '.git' in rel.parts or '__pycache__' in rel.parts:continue
 if rel.parts[0]=='evidence' and p.suffix not in {'.md','.log','.json'}:continue
 items[rel.as_posix()]=p
for name in ['SOURCE_REVISION.txt','SOURCE-SHA256.json','RELEASE-BUILD-INFO.json','RELEASE-COMMITS.txt','KAYNAK-OKU.md']:
 if name in items:items['provenance/1.4.1/'+name]=items.pop(name)
items['SOURCE_REVISION.txt']=(build['source_revision']+'\n').encode()
items['RELEASE-BUILD-INFO.json']=enc(report)
items['RELEASE-COMMITS.txt']=git('log','--format=%H %s')
items['KAYNAK-OKU.md']=('''# Lemmylevni 1.4.5 kaynak arşivi

Bu arşiv 1.4.1 doğrulanmış kaynak tabanı, manuel NR ton yaması, FSR runtime/SDK
çalışması ve NR komut listesi kilit düzeltmesini içerir. Ana DLL sürümü 1.4.5.
SOURCE_REVISION.txt derleme kimliğidir; RELEASE-BUILD-INFO.json teslim kaynak
kimliğini ayrıca kaydeder. Aradaki değişiklikler paketleme/test belgelendirmesidir.
Yerel Git geçmişi bu oturumda oluşturuldu; upstream geçmişi olarak sunulmaz.
Eski manifest ve derleme notları provenance/1.4.1 altında tarihsel olarak saklanır.

Windows çapraz derleme: packaging/h025/rebuild/build-optiscaler-cross.py;
--repo bu kaynak dizini, --tools-root Clang20/MSVC SDK/PowerShell araç dizini,
--out yeni çıktı dizini, --no-pch --clean. Araç zinciri ZIP'e dahil değildir.
Gerçek 274 birimli derlemenin komutları ve sonuçları evidence/release145 altındadır.
Fiziksel Windows/GPU/PBZ testi yapılmadı. Eski oyunlarda FSR renderer bağlantısı
henüz yok; FPS overlay ve XeMFG sorunlarının çözüldüğü doğrulanmadı.

Yeniden giriş regresyonu: python3 tests/pre_sr_recycle_reentry_145.py
FSR: python3 tools/test-fsr141.py; python3 tools/test-fsr-sdk141.py;
python3 tools/test-fsr-sdk141.py --context. --sanitize kullanılabilir.
İki eski testin baz commit karşılaştırmaları upstream Git geçmişi isteyebilir;
bu arşiv var olmayan geçmişi taklit etmez.

Devralınan Mochi DLL ve diğer bileşenler değiştirilmedi. RenoDX SPIR-V ve özgün
GLSL'si bulunmayan teşhis modülleri devralınmış baytlardır; tüm shader'ların
kaynaktan yeniden üretilebildiği iddia edilmez. Model ağırlıkları dahil değildir.
''').encode()
for f in ev.rglob('*'):
 if f.is_file():items['evidence/release145/'+f.relative_to(ev).as_posix()]=f
tracked=set(git('ls-files','-z').decode().split('\0'))
records=[]
for rel,payload in sorted(items.items()):
 data=payload.read_bytes() if isinstance(payload,Path) else payload
 records.append({'path':rel,'bytes':len(data),'sha256':sha(data),'tracked':rel in tracked})
tracked_records=[r for r in records if r['tracked']]
items['SOURCE-SHA256.json']=enc({'schema':1,'revision':build['source_revision'],'delivery_source_revision':rev,
 'binary_source_revision':build['source_revision'],'tracked_count':len(tracked_records),
 'tracked_manifest_sha256':sha(json.dumps(tracked_records,sort_keys=True,separators=(',',':')).encode()),'files':records})
source=archive('Lemmylevni-1.4.5-Tam-Kaynak.zip','Lemmylevni-1.4.5-Kaynak',items)
(OUT/'Lemmylevni-1.4.5-SHA256SUMS.txt').write_text(''.join(x['sha256']+'  '+Path(x['path']).name+'\n' for x in [package,source]))
(S/'deliverables/145-ARSIV-DOGRULAMA.json').write_bytes(enc({'package':package,'source':source}))
