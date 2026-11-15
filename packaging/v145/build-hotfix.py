"""Small pinned core update using the existing component transaction manager."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess
p=argparse.ArgumentParser()
for k in ('tone','dll','out'):p.add_argument('--'+k,type=Path,required=True)
a=p.parse_args();root=Path(__file__).resolve().parents[2]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if a.out.exists():raise RuntimeError('Use a new output directory')
shutil.copytree(a.tone,a.out)
for name in ['DOSYA-SHA256.json']:(a.out/name).unlink(missing_ok=True)
shutil.rmtree(a.out/'Kanitlar');(a.out/'Kanitlar').mkdir()
shutil.copy2(a.dll,a.out/'opennr/OptiScaler.dll')
old=json.loads((a.tone/'patch.json').read_text())
build=json.loads((a.dll.parent/'build-result.json').read_text())
assert build['sha256']==sha(a.dll) and build['compiled_translation_units']==274
assert not subprocess.check_output(['git','diff',build['source_revision'],'HEAD','--','OptiScaler','external','third_party','exports','tools/dx9-x86'],cwd=root)
patch={'version':'1.4.5','accepted_bases':[
 {'version':'1.4.1','sha256':old['base_sha256']},
 {'version':old['version'],'sha256':old['sha256']}],
 'sha256':sha(a.dll),'bytes':a.dll.stat().st_size,'exports_sha256':old['exports_sha256'],
 'source_revision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
 'binary_source_revision':build['source_revision'],
 'manual_tone_included':True,'nr_recycle_reentry_fix':True,'fps_overlay_fix_verified':False,
 'xefg_fix_verified':False,'gpu_tested':False}
write(a.out/'patch.json',patch)
script=(a.tone/'YAMA.ps1').read_text(encoding='utf-8-sig')
script=script.replace('1.4.1 kurulu oyunun asıl EXE dosyasını seçin','Lemmylevni kurulu oyunun asıl EXE dosyasını seçin')
script=script.replace('Bu manuel ton yaması zaten kurulu.','Bu NR kilit düzeltmesi zaten kurulu.')
script=script.replace("if($core.version -cne '1.4.1' -or $hostFile.sha256 -cne $patch.base_sha256)",
 "if(@($patch.accepted_bases|Where-Object {$_.version -ceq $core.version -and $_.sha256 -ceq $hostFile.sha256}).Count -ne 1)")
script=script.replace('lemmylevni-ton-','lemmylevni-nr-kilit-')
script=script.replace('expected_sha256=$patch.base_sha256','expected_sha256=$hostFile.sha256')
script=script.replace("expected_version='1.4.1'","expected_version=$core.version")
script=script.replace('Manuel ton yaması kuruldu. Menüde NR tonunu koru seçeneğini açıp istediğiniz NR tonunu seçin.',
 'NR kilit düzeltmesi kuruldu. Manuel ton yaması da dahildir. Oyunu yeniden başlatın.')
(a.out/'YAMA.ps1').write_text(script,encoding='utf-8-sig')
notes='''# Lemmylevni — NR kilit düzeltmesi

1.4.1 veya 1.4.1 manuel ton yaması kurulu oyun içindir. Yeni çekirdek 1.4.5
sürümünü gösterir ve manuel ton yamasını da içerir. Başka bileşen güncellenmez.

Oyunu kapatın. ZIP'i oyun klasörünün dışında yeni bir klasöre tamamen çıkarın.
YAMAYI-KUR.bat çalıştırıp kurulu oyunun asıl EXE dosyasını seçin. INI ayarlarınız
korunur. Paket eski DLL kimliğini doğrular, yedekler ve çekirdeği günceller.
Geri dönüş: ONCEKI-ISLEME-DON.bat. Bu en son işlemi geri alır; arada başka
güncelleme yaptıysanız önce o işlem geri alınır.

Düzeltilen: NR'nin özel D3D12 komut listesini yeniden kullanırken Reset/Release
hook'undan aynı mutex'e dönmesi. Bu hata kaynak gövdeleriyle yeniden üretildi;
CPU/sanitizer testi ve Windows hedef derlemesi yapıldı. Fiziksel oyun/GPU testi
yapılmadı. FPS overlay ve XeMFG'nin düzeldiği henüz doğrulanmadı.

Mochi, modeller, XeFG/XeLL ve MFG Unlocker bu yamayla değiştirilmez. FSR eski
oyun entegrasyonu etkinleştirilmez. Aynı düzeltme 1.4.5 tam pakette de yer alır.
Teknik açıklama: Gelistirme/NR-KILIT-145.md. Test kaydı: Kanitlar.
'''
(a.out/'OKU.md').write_text(notes,encoding='utf-8')
dev=a.out/'Gelistirme'
for f in list(dev.iterdir()):
 if f.name!='SOURCE-PATCH.diff' and f.is_file():f.unlink()
# The historical tone delta remains useful, but is clearly named as history.
(dev/'SOURCE-PATCH.diff').rename(dev/'01-Manuel-Ton-Tarihsel.patch')
(dev/'02-FSR-ve-Kilit-145.patch').write_bytes(subprocess.check_output(['git','diff','--binary','9705b5cfbc1436a79e9d1df24f0ab2f193dbbe4c','HEAD'],cwd=root))
shutil.copy2(root/'docs/NR-KILIT-145.md',dev/'NR-KILIT-145.md')
shutil.copy2(root/'tests/pre_sr_recycle_reentry_145.py',dev/'pre_sr_recycle_reentry_145.py')
for name in ['build-result.json','commands.json','link.log','resource.log']:
 shutil.copy2(a.dll.parent/name,a.out/'Kanitlar'/name)
# The wrapper update pins actual installed version/hash, not a guessed receipt.
assert '$patch.base_sha256' not in script and "expected_version='1.4.1'" not in script
manifest={f.relative_to(a.out).as_posix():sha(f) for f in sorted(a.out.rglob('*'))
          if f.is_file() and f!=a.out/'installer/critical-files.txt'}
(a.out/'installer/critical-files.txt').write_text(''.join(h+'\t'+n+'\n' for n,h in manifest.items()),encoding='utf-8')
print(json.dumps(patch,indent=2))
