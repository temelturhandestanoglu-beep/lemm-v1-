"""Merge verified 1.4.1 payload, manual-tone installer fixes and 1.4.5 core.

No component other than core is silently upgraded. Model weights stay external.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess

p=argparse.ArgumentParser()
for k in ('base','tone','dll','build_result','fsr_checkpoint','out'):p.add_argument('--'+k.replace('_','-'),type=Path,required=True)
a=p.parse_args();root=Path(__file__).resolve().parents[2]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if a.out.exists():raise RuntimeError('Use a new package output directory')
build=read(a.build_result)
assert build['sha256']==sha(a.dll) and build['compiled_translation_units']==274
shutil.copytree(a.base,a.out)
for f in (a.tone/'installer').rglob('*'):
 if f.is_file() and f.relative_to(a.tone/'installer').as_posix() not in {'components.json','critical-files.txt','runtime-files.txt'}:
  shutil.copy2(f,a.out/'installer'/f.relative_to(a.tone/'installer'))
shutil.copy2(a.dll,a.out/'opennr/OptiScaler.dll')
revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
catalog=read(a.out/'installer/components.json');catalog['source_revision']=revision
core=next(c for c in catalog['components'] if c['id']=='core');core['version']='1.4.5'
host=next(f for f in core['files'] if f['path']=='@host');oldhash=host['sha256']
host.update(sha256=sha(a.dll),bytes=a.dll.stat().st_size)
write(a.out/'installer/components.json',catalog)
for path in ['BUILD-INFO.json','installer/h024/payload.json']:
 d=read(a.out/path)
 for key in ['effective_source_identity','verification_revisions']:
  if key in d:d['baseline_141_'+key]=d.pop(key)
 d.update(product='Lemmylevni 1.4.5',product_version='1.4.5',source_revision=revision,
          binary_source_revision=build['source_revision'],host_sha256=sha(a.dll),optiscaler_build=build,
          windows_gpu_verified=False,fps_gain_verified=False)
 d['effective_source_identity']={'delivery_source_revision':revision,
  'binary_source_revision':build['source_revision'],
  'production_inputs_unchanged_since_binary_build':True,
  'comparison':'git diff binary_source_revision HEAD -- OptiScaler external third_party exports tools/dx9-x86'}
 assert not subprocess.check_output(['git','diff',build['source_revision'],'HEAD','--','OptiScaler','external','third_party','exports','tools/dx9-x86'],cwd=root)
 d['verification_revisions']={'binary_build':build['source_revision'],'assembled_source':revision,
  'note':'Local import history; inherited component source identities are recorded separately.'}
 d['release_145']={
  'base_package_sha256':'70f5cc86c489dbd66265f93e98377bbe23e3bf6d0278a767614a56f78969df5f',
  'manual_tone_merged':True,
  'nr_recycle_reentry_fix':True,'fps_overlay_fix_verified':False,'xefg_fix_verified':False,
  'manual_tone_zip_sha256':'24444a9739f65798ec5506ea5cc0bfabc2024eaf7bf08e2e9227683238abc877',
  'fsr_sdk_recording_and_runtime_context_source':True,
  'fsr_renderer_adapter_connected':False,'fsr_game_upscale_enabled':False,'new_fsr_fg':False,
  'phantom_blade_crash_fixed':False,
  'unchanged_components':[c['id'] for c in catalog['components'] if c['id']!='core'],
  'source_revision':revision,'binary_source_revision':build['source_revision']}
 d['release_validation']={'version':'1.4.5','gpu_executed':False,'windows_executed':False,
   'details':'1.4.5-OKU.md; gerçek PowerShell işlemleri Linux üzerinde PE örnekleriyle doğrulanır.'}
 write(a.out/path,d)
r=a.out/'installer/runtime-files.txt'
r.write_text(r.read_text(encoding='utf-8-sig').replace(oldhash,sha(a.dll)).replace('Lemmylevni 1.4.1','Lemmylevni 1.4.5'),encoding='utf-8')
cat=a.out/'installer/tr-TR.json';d=read(cat)
write(cat,{k:v.replace('Lemmylevni 1.4.1','Lemmylevni 1.4.5') if isinstance(v,str) else v for k,v in d.items()})
diag=a.out/'installer/h024/diagnostics.ps1'
diag.write_text(diag.read_text(encoding='utf-8-sig').replace("version='1.4.1'","version='1.4.5'"),encoding='utf-8-sig')
usage=a.out/'KULLANIM.md';s=usage.read_text(encoding='utf-8-sig')
usage.write_text(s.replace('1.4.1 değişiklikleri ve doğrulama sınırı: 1.4.1-OKU.md.','1.4.5 değişiklikleri ve doğrulama sınırı: 1.4.5-OKU.md.').replace('# Lemmylevni 1.4.1 kullanım kılavuzu','# Lemmylevni 1.4.5 kullanım kılavuzu'),encoding='utf-8')
notes='''# Lemmylevni 1.4.5

Tam kurulum/yükseltme paketidir. **1.4.1 manuel NR ton yaması birleşik olarak
dahildir; ayrıca YAMAYI-KUR çalıştırmanız gerekmez.** Mochizuki tek NR motorudur.

## Kurulum

Oyunu kapatın. ZIP'i oyun klasörünün dışında yeni bir klasöre tamamen çıkarın.
KUR.bat dosyasını çalıştırın; mevcut oyun EXE'sini seçip **1 — Kur veya yükselt**
işlemini kullanın. Önceki kurulumu kaldırmanız gerekmez. Mevcut ayarlar taşınır;
kurulum profili Türkçe arayüzü, ASI yüklemeyi, OptiScaler/plugins yolunu ve
XeFGFlipQueue=off değerini yeniden uygular. x86 profili ayrıca upscaler olmadan
Present yolunu açar. Değişiklikler yedek ve geri alma kaydına alınır. Model dosyaları
bu ZIP'te bulunmaz; mevcut modelleriniz kullanılır veya kurulum bunları ister.

## Dahil olan değişiklikler

- NR'nin özel komut listelerini yeniden kullanırken Reset/Release bildirimiyle
  aynı kilide dönmesine yol açan hata düzeltildi. CPU regresyon testi başarılı;
  FPS overlay ve XeMFG sorunlarının çözüldüğü henüz oyun içinde doğrulanmadı.
- Manuel NR tonu seçme/kilitleme; otomatik referans değişiminden ayrı manuel
  referans ve varsayılan 2 duraklık manuel sınır. Kaynak güvenilirliği, alfa ve
  gamut korumaları sürer. Kaynak/model/çözünürlük değişiminde yeniden seçim gerekebilir.
- Mevcut NR seçimlerini kendiliğinden açmaz. Menüde NR tonunu koru seçeneğini açıp
  istediğiniz NR görünümünde NR tonunu seç ve kilitle düğmesini kullanın.
- FSR 4.1.2 için gerçek SDK komut kayıt kodu, D3D12 kaynak bağlama, sürüm sorgusu,
  gerçek context oluşturma ve fence kontrollü kapatma altyapısı kaynakta vardır.

**Eski oyunlarda çalışan FSR yükseltme henüz etkinleştirilmedi.** Gerçek düşük iç
render, render sırasında jitter, nesne hareketleri, depth/projection ve HUD
bilgisini sağlayan renderer adaptörü ile GPU gönderim/sunum bağlantısı açık iştir.
Bu sürüm yeni FSR FG sağlamaz. FSR kaynak ve devam kaydı Gelistirme klasöründedir.

Mochi runtime, modeller, MFG Unlocker 1.7.0.1145, XeFG 1.3.1.78, XeLL 1.3.2.10,
XeFGFlipQueue=off ve x86 köprü bileşenleri 1.4.1 paketindeki kimlikleriyle korunur.
Phantom Blade crash incelemesi kullanıcı isteğiyle ertelendi; çözüldüğü iddia edilmez.

## Doğrulama sınırı

274 derleme birimli Windows hedef derlemesi yapıldı.
FSR ve NR kilit kodu CPU/sanitizer testlerinden geçti. Kurulum/yükseltme/
geri alma sonuçları TEST-SONUCLARI.json'dadır. Bu işlemler gerçek PowerShell ve
gerçek DLL dosyalarıyla Linux üzerinde çalıştırılır; oyun EXE'leri PE örnekleridir.
Fiziksel Windows/RX 9070 XT/oyun testi ve FPS/görüntü kalitesi onayı verilmez.

Geri dönüş için KUR.bat içindeki **4 — Önceki sürüme dön** kullanılır. Daha sonra
başka bileşen güncellerseniz geri alma en son işleme uygulanır.
'''
(a.out/'OKU-BENI.md').write_text(notes,encoding='utf-8')
(a.out/'1.4.5-OKU.md').write_text(notes,encoding='utf-8')
dev=a.out/'Gelistirme';dev.mkdir(exist_ok=True)
shutil.copy2(a.fsr_checkpoint,dev/'FSR-Runtime-Kaynak-ve-Test-Kaydi.zip')
shutil.copy2(root/'docs/FSR-RUNTIME-03.md',dev/'FSR-DEVAM.md')
shutil.copy2(root/'docs/NR-KILIT-145.md',dev/'NR-KILIT-145.md')
shutil.copy2(a.tone/'OKU.md',dev/'Manuel-NR-Ton-Yamasi-Tarihsel-Not.md')
shutil.copy2(a.tone/'Gelistirme/SOURCE-PATCH.diff',dev/'Manuel-NR-Ton-Kaynak.diff')
(dev/'1.4.5-Kaynak-Delta.patch').write_bytes(subprocess.check_output(['git','diff','--binary','9705b5cfbc1436a79e9d1df24f0ab2f193dbbe4c','HEAD'],cwd=root))
def refresh():
 lines=[]
 for f in sorted(a.out.rglob('*')):
  if f.is_file() and f!=a.out/'installer/critical-files.txt':lines.append(sha(f)+'\t'+f.relative_to(a.out).as_posix()+'\n')
 (a.out/'installer/critical-files.txt').write_text(''.join(lines),encoding='utf-8')
refresh()
print(json.dumps({'package':str(a.out),'core_sha256':sha(a.dll),'source_revision':revision,'binary_source_revision':build['source_revision']},indent=2))
