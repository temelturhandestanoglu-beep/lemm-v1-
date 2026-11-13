"""Pinned FG1 core-only update, preserving settings and all other components."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess
p=argparse.ArgumentParser()
for key in ('previous_patch','dll','baseline_build','out'):
    p.add_argument('--'+key.replace('_','-'),type=Path,required=True)
a=p.parse_args();root=Path(__file__).resolve().parents[2]
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
if a.out.exists():raise RuntimeError('Use a new output directory')
build=json.loads((a.dll.parent/'build-result.json').read_text())
previous=json.loads((a.previous_patch/'patch.json').read_text())
assert build['sha256']==sha(a.dll)
assert build['source_revision']=='02afcfe4e90fbe18c76661a70fbbee15b9338954'
assert not subprocess.check_output(['git','diff',build['source_revision'],'HEAD','--','OptiScaler','external','third_party','exports','tools/dx9-x86'],cwd=root)
shutil.copytree(a.previous_patch,a.out)
for name in ['DOSYA-SHA256.json']:(a.out/name).unlink(missing_ok=True)
shutil.rmtree(a.out/'Kanitlar');(a.out/'Kanitlar').mkdir()
shutil.copy2(a.dll,a.out/'opennr/OptiScaler.dll')
patch=dict(previous,version='1.4.5-fg1',sha256=sha(a.dll),bytes=a.dll.stat().st_size,
    accepted_bases=previous['accepted_bases']+[{'version':'1.4.5','sha256':previous['sha256']}],
    source_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
    binary_source_revision=build['source_revision'],xefg_upscaler_projection_fix=True,
    xefg_fix_verified=False,xefg_cpu_regression_verified=True,gpu_tested=False,
    legacy_fsr_implemented=False)
write(a.out/'patch.json',patch)
script=(a.out/'YAMA.ps1').read_text(encoding='utf-8-sig')
script=script.replace('Bu NR kilit düzeltmesi zaten kurulu.','Bu FG1 düzeltmesi zaten kurulu.')
script=script.replace('lemmylevni-nr-kilit-','lemmylevni-fg1-')
script=script.replace('NR kilit düzeltmesi kuruldu. Manuel ton yaması da dahildir. Oyunu yeniden başlatın.',
                      'FG1 ters derinlik düzeltmesi kuruldu. NR kilit ve manuel ton düzeltmeleri dahildir. Oyunu yeniden başlatın.')
(a.out/'YAMA.ps1').write_text(script,encoding='utf-8-sig')
(a.out/'OKU.md').write_text('''# Lemmylevni 1.4.5 — FG1 yaması

1.4.5, 1.4.1 veya 1.4.1 manuel ton çekirdeklerine uygulanır. Yalnız çekirdek
DLL güncellenir; bütün INI ayarları ve diğer bileşenler korunur.

1. Oyunu kapatın ve ZIP'i oyun klasörü dışında ayrı bir klasöre tamamen çıkarın.
2. YAMAYI-KUR.bat çalıştırın; oyunun asıl EXE dosyasını seçin.
3. Oyunu yeniden açıp kayıt içinde 20–30 saniye oynayın.
4. Geri dönüş gerekirse ONCEKI-ISLEME-DON.bat son işlemi geri alır.

BO2 için de asıl oyun EXE'sini seçin; OptiScalerDx9Host.exe seçilmez.
Kurucu x86 oyunların OptiScaler64 klasöründeki çekirdeği kendisi bulur.

FG düzeltmesi: Upscaler girişinde ters derinlik kullanan oyunlarda yakın/uzak
mesafelerinin farklı sözleşmeleri nedeniyle kare üretiminin reddedilmesi.
Phantom Blade logundaki yol bu hatayla uyumludur. Bu yama BO2'nin ayrı optik
akış/kaynak sürekliliği sorununu çözdüğünü iddia etmez.

Manuel ton ve önceki NR kilit düzeltmesi dahildir. Küçük yama tüm INI ayarlarını
koruduğu için FG kapalıysa otomatik açmaz. Mevcut XeFG seçiminizi kullanın.

Logda 1.4.5-lemmylevni ve kaynak kimliği 02afcfe4e90f görülmelidir.
Bileşen yöneticisinin sürüm adı 1.4.5-fg1'dir. XeFG tanı satırları iki saniye
aralıkla gerçek SDK sorgu sonucunu yazar. SDK kare sayısı fiziksel ekran ölçümü
değildir. CPU/regresyon ve kurulum kontrolleri yapıldı; gerçek oyun/GPU sonucu
kullanıcının sonraki kaydıyla doğrulanmalıdır.

Bu yama, yükselticisiz eski oyunlara FSR 4.1.2 eklemez. FSR renderer bağlantısı
henüz tamamlanmadı. FSR SDK dosyasının yüklenmesi FSR'nin çalışması değildir.

Teknik açıklama ve kaynak farkı: Gelistirme. Doğrulama kanıtları: Kanitlar.
''',encoding='utf-8')
dev=a.out/'Gelistirme'
(dev/'03-XeFG-145-FG1.patch').write_bytes(subprocess.check_output(['git','diff','--binary','fec18da',build['source_revision']],cwd=root))
for source in ['docs/XEFG-145-FG1.md','tests/xefg_upscaler_projection_145.py']:
    shutil.copy2(root/source,dev/Path(source).name)
for name in ['build-result.json','commands.json','link.log','resource.log']:
    shutil.copy2(a.dll.parent/name,a.out/'Kanitlar'/name)
baseline=a.out/'Kanitlar'/'Tam-Derleme-Tabani';baseline.mkdir()
for name in ['build-result.json','commands.json','incremental-input-check.json']:
    shutil.copy2(a.baseline_build/name,baseline/name)
write(a.out/'Kanitlar'/'DERLEME-KAPSAMI.json',{
    'linked_translation_units':274,'fresh_translation_units':3,'reused_translation_units':271,
    'baseline_source':'7cdd39bd0f5fd08bc96a15e961138b4273df756d',
    'binary_source':build['source_revision'],'headers_changed':False,
    'fresh_files':['OptiScaler/framegen/xefg/XeFG_Dx12.cpp','OptiScaler/hooks/FG_Hooks.cpp','OptiScaler/BuildInfo.cpp'],
    'note':'Raw build-result compiled_translation_units is the link input count, not freshly compiled count.',
    'windows_executed':False,'gpu_executed':False})
manifest={f.relative_to(a.out).as_posix():sha(f) for f in sorted(a.out.rglob('*'))
          if f.is_file() and f!=a.out/'installer/critical-files.txt'}
(a.out/'installer/critical-files.txt').write_text(''.join(h+'\t'+n+'\n' for n,h in manifest.items()),encoding='utf-8')
print(json.dumps(patch,ensure_ascii=False,indent=2))
