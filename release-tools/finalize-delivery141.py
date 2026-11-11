from pathlib import Path
from datetime import datetime, timezone
import hashlib,json,subprocess,zipfile
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'deliverables';E=ROOT/'evidence'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def main():
 archive=read(E/'archive-verification.json');integrity=read(E/'package-integrity.json');gates=read(E/'package-gates.json');cross=read(E/'cross-version/results.json');collector=read(E/'collector-summary.json');assembly=read(ROOT/'assembly-receipt.json')
 for name,result in [('archives',archive),('integrity',integrity),('package-gates',gates),('cross-version',cross)]:assert result['passed'] is True,name
 rev=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'source',text=True).strip();assert subprocess.check_output(['git','status','--porcelain=v1','-uno'],cwd=ROOT/'source')==b''
 assert integrity['source_revision']==gates['source_revision']==assembly['source_revision']==rev
 manifest=assembly['critical_manifest']['sha256'];assert integrity['critical_manifest_sha256']==gates['package_critical_manifest_sha256']==manifest
 assert collector['groups']==82 and collector['passed_groups']==81 and collector['passed_with_skips_groups']==1 and collector['executed_checks_passed'] and not collector['all_requested_checks_executed']
 rows={Path(r['file']).name:r for r in archive['artifacts']}
 package=rows['Lemmylevni-1.4.1-Tam-Paket.zip'];source=rows['Lemmylevni-1.4.1-Tam-Kaynak.zip']
 assert package['source_revision']==source['source_revision']==rev
 for row in rows.values():assert sha(Path(row['file']))==row['sha256']
 case_rows='\n'.join('| '+r['case']+' | Geçti |' for group in ['package-filesystem','package-components'] for r in read(E/group/'results.json')['cases'])
 binary_rows='\n'.join('| `'+name+'` | '+('Yeniden derlendi' if v['rebuilt'] else 'Doğrulanmış 1.4.0 dosyası korundu')+' | '+str(v['bytes'])+' | `'+v['source_revision'][:12]+'` |' for name,v in assembly['binaries'].items())
 report=f'''# Lemmylevni 1.4.1 — teslim ve test raporu

Tarih: {datetime.now(timezone.utc).date().isoformat()}. Teslim türü: geliştirme paketi.

## Teslim sonucu

Tam kurulum ZIP'i ve tam kaynak ZIP'i oluşturuldu; her iki arşivin tüm üyelerinin CRC doğrulaması geçti. Kaynak arşivinin dosyaları ayrıca kendi SHA-256 manifestine karşı yeniden okundu. Teslim paketi {integrity['total_package_files']} dosya içerir. Kritik manifest, kendisi dışındaki {integrity['critical_files']} dosyanın tamamını kapsar. {integrity['runtime_rows']} çalışma zamanı eşlemesi doğrulandı.

Son kaynak revizyonu: `{rev}`.

| Dosya | Boyut (bayt) | SHA-256 |
|---|---:|---|
| Tam kurulum ZIP'i | {package['bytes']} | `{package['sha256']}` |
| Tam kaynak ZIP'i | {source['bytes']} | `{source['sha256']}` |

Diğer teslim dosyalarının SHA-256 değerleri `SHA256SUMS.txt` içindedir. Test kayıtları `Lemmylevni-1.4.1-Test-Kanitlari.zip` içindedir.

## Bu sürümde yapılan düzeltmeler

1. DX9 x86, DXGI x86 ve DX11 x64 yolları yalnız mevcut karede taze yakalanmış derinlik verisi gönderir. Önceki karenin kabul edilmiş derinliği, yeni karede yakalama yokken yeniden sunulmaz. Mevcut 30/120 kare rota histerezisi korunur.
2. Fast tek geçişte kişi korumasının referansı kayıtlı tercih yerine gerçekten yürütülen değerlendirme sayısından seçilir. Tek geçişte geçerli sonuç kullanılır; çok geçişli yolun davranışı korunur.
3. OpenGL/Vulkan alt sunucularındaki MFG isteği, SDK setter'ı geç kullanılabilir olduğunda aynı kullanıcı seçimiyle yeniden iletilir. İstek, SDK'ya iletilmeden uygulanmış sayılmaz.
4. Yeni kurulum ve güncelleme girişinde DLL'nin EXE diye sunulması ve eksik PE yürütülebilirlik bayrağı reddedilir. x86 API/proxy eşleşmesi kontrol edilir. Eski kurulumun geri alınması ve kurtarılması, mevcut hedef hash'i ve yedek envanteri doğrulamalarını korur.
5. Kurucunun x86 köprü kimlikleri gerçekten derlenen yeni D3D9/DXGI dosyalarına sabitlendi. Yardımcı x64 EXE mevcut üretim doğrulama sözleşmesine uygun biçimde yeniden derlendi ve gerçek derleme kaydı pakete işlendi.

Mochizuki tek NR motorudur. Mochizuki çalışma zamanı dahil 1.100 bileşen dosyası, MFG Unlocker, XeFG ve XeLL dosyaları değiştirilmedi. MFG Unlocker 1.7.0.1145, XeFG 1.3.1.78, XeLL 1.3.2.10 ve `XeFGFlipQueue=off` korunur. Varsayılan INI dosyaları 1.4.0 ile aynıdır. FSR entegrasyonu bu teslimin kapsamı değildir.

## Kaynak ve derleme kimliği

Önceki oturumun kaybolan `6e51fc98693d824717fbe5b7bc1ab143f09f03b2` revizyonlu 1.4.1 dosyaları kurtarılamadı. Bu sürüm, doğrulanmış `715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd` 1.4.0 kaynak paketinden yeniden oluşturuldu; kayıp revizyonla eşdeğer olduğu iddia edilmez.

Taban kaynak ZIP SHA-256: `2a1ef9860740ce9a0d7c745c67fa2b4129b926d1ed322e1447139c734889ca63`.

Taban kurulum ZIP SHA-256: `f4d7a2c4659bdafa533a8444133f5280977ba56241aa159d88c6ecba04d3de7a`.

Ana DLL ve üç x86 proxy, `230b194c57d6ea694f5a308abf800e0c461c040c` revizyonundan derlendi. Ana DLL derlemesi 266 çeviri birimini başarıyla tamamladı. Ardından yalnız kurulum betiği, paket kimlikleri ve ilgili testler değişti. Bu revizyon ile teslim HEAD'i arasında DLL derleme girdilerinin aynı kaldığı karşılaştırıldı. Yardımcı host son kaynak revizyonundan ayrıca derlendi. Değişmeyen Mochizuki runtime ve NR replay ikilileri doğrulanmış 1.4.0 paketinden korundu.

| Bileşen | İşlem | Boyut (bayt) | Kaynak revizyonu |
|---|---|---:|---|
{binary_rows}

Yardımcı host ve OpenGL proxy yeniden derlemeleri önceki dosyalarla aynı baytları üretti. OptiScaler, DXGI proxy ve D3D9 proxy baytları değişti. Dört DLL'nin mimarisi, dışa aktarım adları/ordinal değerleri ve forwarder sözleşmeleri önceki sürümle karşılaştırıldı. Ana DLL 1.355, DXGI 21, D3D9 12, OpenGL 369 dışa aktarım kaydını korur.

## Genel regresyon testleri

Genel toplayıcı **82 grup** çalıştırdı: **81 grup tamamen geçti**, bir grubun çalıştırılan kontrolleri geçti ve **tek alt durum atlandı**. Atlanan durum, RenoDX aktif görünüm kontrolünün yazılım Vulkan aygıtındaki 128 bayt push-constant sınırını aşmasıdır. Bu nedenle ham raporda `executed_checks_passed=true`, `all_requested_checks_executed=false`, `release_ready=false` ve toplayıcı çıkış kodu 1 bulunur. Bu kayıtlar tam başarıya dönüştürülmedi.

Toplayıcı `230b194` revizyonunda çalışırken kaynak ve shader girdileri değişmedi. Sonraki kurulum düzeltmeleri ayrı gerçek dosya testleriyle doğrulandı; genel grupların teslim HEAD'inde yeniden çalıştırıldığı iddia edilmez. Çalıştırılan 20 RenoDX ve 21 runtime shader dosyasının hash'leri kurulum hedefleriyle eşleştirildi. Test görünümündeki altı ek runtime adaptörü dışındaki fark şu şekilde kaydedildi: kurulumda bulunan bu altı dosya 1.4.0 ile aynıdır, ancak aynı shader görünümünde yürütülmüş sayılmadı.

Derinlik düzeltmesinin üretim gövdelerinden alınan testinde 861 kontrol geçti. Fast kişi referansı için 21 durum ve geç kullanılabilir MFG setter'ı için gerçek çağrı/argüman kontrolleri çalıştırıldı. Adres ve tanımsız davranış kontrolleri kullanılan gruplarda açıktı; ortamın ptrace sınırlaması nedeniyle sızıntı denetimi kapalıydı. SDK/COM sınırlarını taklit eden testler fiziksel sürücü çalıştırması değildir.

## Kurulum, güncelleme ve geri alma

Hedef rolü ve eski kurulum kurtarması için **10 test geçti, atlama yok**. Gerçek eski kurulumdan undo, uninstall, rollback ve yazma sırasında kesilmiş işlemin recover yolu sınandı. Değiştirilmiş hedef hash'i ve bozulmuş yedek dosyası hâlâ reddedildi. İlk giriş noktası denetimlerinde 45/45 kontrol geçti; Türkçe katalog taraması 287 anahtarı ve üretim arayüzü AST denetimini kapsadı.

Son mühürlü paket üzerindeki kontroller:

| Durum | Sonuç |
|---|---|
{case_rows}

Ayrıca **iki gerçek sürümler arası geçiş** tamamlandı: x64/DXGI ve x86/D3D9. Her durumda doğrulanmış final 1.4.0 ZIP'iyle kurulum yapıldı, iki INI dosyasına kullanıcı tercihleri eklendi, tam 1.4.1 paketiyle güncellendi ve `GERI-AL.bat`ın çağırdığı `rollback` işlemi çalıştırıldı. Güncelleme sonrasında tercihlerin baytları korundu; geri almadan sonra işlem geçmişi dışındaki tam oyun klasörü ve önceki kurulum kaydı birebir geri geldi.

Bu kontroller Linux üzerinde PowerShell ve gerçek paket dosyaları kullanır. Game.exe dosyaları PE ayrıştırma fikstürüdür; oyun veya Windows DLL'i çalıştırılmadı.

## İncelemede yakalanan ve kapanan konular

Bağımsız kaynak incelemesi, EXE rol kontrolünün eski geçerli kurulumların geri alınmasını engellediğini yakaladı. Denetim install/update ile sınırlandı; kırmızı/yeşil test kayıtları saklandı. Son kaynak incelemesinde bu bulgu kapatıldı.

İlk paket adayı dosya hash'lerini doğrulamasına rağmen x86 kurulum testinden geçmedi: kurucu hâlâ eski proxy hash'lerini bekliyordu ve korunan yardımcı hostun metadata'sı mevcut üretim sözleşmesiyle uyuşmuyordu. Sabit kimlikler güncellendi, yardımcı host gerçekten yeniden derlendi, paket yeniden oluşturuldu. Son doğrulama, kaynak ve paket betiklerinin gerçek `Assert-H024Transport` işlevini üç x86 rota için ayrıca çalıştırdı. İlk aday yayımlanmadı; başarısızlık kayıtları test arşivinde tarihsel kanıt olarak korundu.

## Doğrulanmayan kapsam

Fiziksel Windows, RX 9070 XT, gerçek oyun, 310.8 model görüntüsü/FPS karşılaştırması, 4K60 TV kare aralığı ve giriş gecikmesi ölçülmedi. E-Day çökmesinin bu sürümle giderildiği doğrulanmadı. Genel oyun uyumluluğu veya FPS kazancı sonucu çıkarılamaz.

İsteğe bağlı `NR_GRAPH_ARGS=--lazy-images` tanılama yolunda Fast görüntü yeniden bağlama konusu açıktır; varsayılan yol bu seçeneği kullanmaz. Kapalı model DLL'i ve ağırlıkları pakete dahil değildir; NR için geçerli yerel model kaynağı gerekir.

## Kurulum

Tam ZIP'i yeni bir klasöre çıkar. Oyun kapalıyken `KUR.bat`ı aç ve oyunun asıl EXE dosyasını seç. Mevcut ayarları koruma ve NR/XeMFG seçeneklerini kurucudan belirle. Önceki kuruluma dönmek için `GERI-AL.bat`, tanılama için `TANI.bat` kullan. Ek bilgiler paket içindeki `1.4.1-OKU.md` ve `KULLANIM.md` dosyalarındadır.
'''
 report=report.replace('Test görünümündeki altı ek runtime adaptörü dışındaki fark şu şekilde kaydedildi: kurulumda bulunan bu altı dosya 1.4.0 ile aynıdır, ancak aynı shader görünümünde yürütülmüş sayılmadı.','Kurulumda bulunan altı ek runtime adaptörü de 1.4.0 ile aynıdır; bu altı dosya aynı test görünümünde yürütülmüş sayılmadı.')
 report_path=OUT/'Lemmylevni-1.4.1-Test-Raporu.md';report_path.write_text(report,encoding='utf-8')
 evidence=OUT/'Lemmylevni-1.4.1-Test-Kanitlari.zip';assert not evidence.exists()
 included=[]
 with zipfile.ZipFile(evidence,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for folder in ['evidence','collector']:
   for f in sorted((ROOT/folder).rglob('*')):
    rel=f.relative_to(ROOT)
    if not f.is_file() or f.suffix.lower() not in {'.json','.log','.txt','.md','.xml','.csv','.png','.ps1','.sh'}:continue
    if 'tmp' in rel.parts or '__pycache__' in rel.parts:continue
    if any(part.startswith(('oyun [','geçici [','private-work')) for part in rel.parts):continue
    z.write(f,'Lemmylevni-1.4.1-Test-Kanitlari/'+rel.as_posix());included.append(rel.as_posix())
  z.write(report_path,'Lemmylevni-1.4.1-Test-Kanitlari/'+report_path.name)
 with zipfile.ZipFile(evidence) as z:assert z.testzip() is None
 artifacts=[]
 for f in sorted(OUT.iterdir()):
  if f.is_file() and f.name!='SHA256SUMS.txt':artifacts.append({'file':str(f),'bytes':f.stat().st_size,'sha256':sha(f)})
 (OUT/'SHA256SUMS.txt').write_text(''.join(r['sha256']+'  '+Path(r['file']).name+'\n' for r in artifacts),encoding='ascii')
 artifacts.append({'file':str(OUT/'SHA256SUMS.txt'),'bytes':(OUT/'SHA256SUMS.txt').stat().st_size,'sha256':sha(OUT/'SHA256SUMS.txt')})
 receipt={'ready_for_delivery':True,'source_revision':rev,'package_critical_manifest_sha256':manifest,'artifacts':artifacts,'evidence_files':len(included),'source_collector_has_one_skip':True,'physical_windows_gpu_game_tests_executed':False}
 (ROOT/'delivery-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
 (ROOT/'upload-request.json').write_text(json.dumps({'uploads':[{'local_path':r['file'],'purpose':'create_library_file','library_artifact_type':'other'} for r in artifacts]},indent=2)+'\n')
 print(json.dumps(receipt,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
