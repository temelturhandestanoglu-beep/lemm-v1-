# Lemmylevni 2.2.0 candidate.3 — bağımsız teslim incelemesi

**Karar: Ready — aday sürümün son arşivleme ve teslim işlemi yapılabilir.** Açık Critical **0**, Important **0**, Minor **0**. Bu karar kaynak, derleme, paket ve kurulum kanıtlarını kapsar; fiziksel oyun veya kararlı sürüm kabulü değildir.

İnceleme zamanı: 2026-11-22T01:56:22.701791+00:00

- Kaynak: `7b63c219e046db6ba07d78cfc6395f727526dff4`
- Git ağacı: `8eb9e893bdf0369efb15f8cfcdcd17d24ae9121e`
- Tam kaynak envanteri SHA-256: `6485f2b3b3727e6a653aba17a5a381358e03155d95e4fdf72e6254f783c7a383`
- Kaynak dosyası: **8.664**; temiz çalışma ağacı doğrulandı.
- Yükseltme tabanı: **2.2.0 candidate.2**, kaynak `147dd9101bccd6fd0db750daa4756446e915b0e2`.

## Yöntem ve kabul edilen deneme

İnceleme aşamalı yürütüldü: hazır kaynak/ZIP ve tamamlanmış PE işleri önce denetlendi; tam CPU ve paket bitince bunlar eklendi; gerçek kurulum matrisi ve son programatik denetim tamamlandıktan sonra kalan bağlar doğrulandı. Bir PE işinin başarılı makbuzu oluşmadan kısmi ikili kabul edilmedi. Sonuç yalnız `passed` alanlarının bulunmasına dayanmaz.

Canlı kaynaktaki bütün dosyalar Git blob kimlikleri ve dondurulmuş SHA-256 envanteriyle karşılaştırıldı. Gerçek kaynak ZIP'inin her kaynak girdisi içerik, bayt sayısı ve kip bakımından karşılaştırıldı; aynı dosyalar çevrimdışı geri kurulmuş depoyla eşleşti. Kaynak denetimindeki `git fsck --full --strict` bağımsız tekrarında hata yoktu. Son kabulde aynı ZIP'in tam SHA-256 değeri, depo kimlikleri ve geçmiş yeniden bağlandı.

Altı gerçek ikilinin COFF/PE başlıkları ve dışa aktarım tabloları bağımsız ayrıştırıldı. Kaynak sidecar'ları, tarif özetleri, araç kayıtları, iş makbuzları ve paketlenen ikililer karşılaştırıldı. Workflow'un çalıştırılabilir adımları YAML'dan okunup gerçek betikler ve günlüklerle karşılaştırıldı. Bu inceleme ikinci bir kurulum matrisi veya genel test turu çalıştırmadı; tamamlanmış gerçek işlemlerin kodunu, sonuçlarını ve ham günlüklerini denetledi.

Önceki `073472d7b46fad5d593c5cf96e0f8534060f1e49` denemesi **24 adımın 23'ünü geçti; 18. adım exit 2 ile reddedildi**. Workflow XeLL runner'ına desteklenmeyen `--repo` parametresini gönderiyordu; senaryolar çalışmadan argparse hatası oluştu. O denemede paket assembly başlamadı, teslim kabulü verilmedi. Kayıtlar `attempts/073472d-workflow-cli` ve `evidence/rejected-freeze-073472d` altında korunuyor. Güncel kaynakta yalnız çağrının `--source` olarak düzeltilmesi ve geliştirme kaydı değişti; final altı PE, tam CPU, kaynak arşivi ve paket işleri yeni revizyonla yeniden üretildi. Eski sonuçlar güncel başarı sayılmadı.

## Doğrulanan teslimler

| Alan | Doğrulama |
| --- | --- |
| Kaynak ZIP'i | **475,980,122 bayt**, **8.670** benzersiz girdi; bütün kaynak içerikleri, kipler, manifest, restore betiği ve bundle kimliği eşleşti; CRC okumaları başarılı. |
| Çevrimdışı depo | Aynı commit/ağaç, **131 commit**, remote yok, temiz durum ve başarılı fsck. |
| Windows ikilileri | Altı rol aynı dondurulmuş kaynağa bağlı; çekirdek **279**, runtime **6** çeviri birimi. Gerçek PE mimarileri/türleri, dışa aktarımlar, özetler ve tarifler doğrulandı. |
| CPU iş akışı | **24/24** çalıştırılabilir adım. Her betik ve günlük özeti eşleşti; kaynak değişmedi. CPU rapor süresi **372.325 saniye**. |
| Mühürlü paket | **2194** gerçek dosya; **2192** manifest kaydı ve iki mühür/envanter dosyası. Bütün içerik/boyut özetleri eşleşti; fazladan dosya veya symlink yok. |
| Kritik envanter | **2193** dosyanın gerçek SHA-256 değeri doğrulandı. |
| Kurulum hedefleri | **1180** benzersiz runtime hedefi; kaynak, hedef ve bildirilen özetler eşleşti. |
| Daniel eki | Özgün **46.927.379 baytlık** NeuralHub ZIP'i birebir. Otomatik runtime listesinde değil; özel host veya FG modeli kurulmuş/çalıştırılmış sayılmıyor. |

Kaynak ZIP SHA-256: `c6942ff41d3325c487ddabac08a224024382d23e141553d8072f4044565412d2`

Paket manifest SHA-256: `0babff9951c2aa2cf91d6fb27956d8463ade13667764f1cc266fb0eb9e38cee8`

Kritik envanter SHA-256: `99abaf985ffe6897f60b4bb83b3823824e9e8b49a0ca6d40d3ab5ac4de110530`

Çekirdek SHA-256: `8c134cc97ac07542776a8996d30298e0f47dab9acd5cae4b8db310bc988eac30`

PE rolleri çekirdek x64 DLL, Mochizuki x64 DLL, yardımcı x64 EXE ve D3D9/DXGI/OpenGL x86 DLL'leridir. Candidate.2 ile dışa aktarım sözleşmeleri korunur. Mochizuki'nin yedi eski dışa aktarımı aynı ordinal değerlerindedir; önceki ek `MochizukiNrReleaseIdle` ordinal 8 olarak korunur. Runtime'ın altı üretilen shader helper'ı kaynak/çıktı özetleriyle kontrol edildi. Özgün GLSL dosyaları eksik `stage_stats` ve `seq_scrub` için korunmuş başlık ve çözümlenmiş SPIR-V özetleri doğrulandı; bu ikisinin özgün shader kaynağı geri kazanılmış gibi gösterilmedi.

## Gerçek candidate.2 → candidate.3 kurulum matrisi

| Başlangıç | Uygulanabilir senaryo | Aynı bayt nedeniyle uygulanamaz | Başarılı işlem | Beklenen ret | Gerçek PowerShell çağrısı |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2.2.0 candidate.2 | **30/30** | **4** | **60** | **22** | **82** |

34 senaryo tanımının tamamı denetlendi. Yardımcı EXE, DXGI, D3D9 ve OpenGL proxy baytları önceki paketle aynı olduğundan dört karışık-ikili senaryosu uygulanamazdır. Bunlar çalıştırılmış ret vakası sayılmadı. Gerçekten farklı eski çekirdek/runtime ile bozuk ve eksik dosyalar yazmadan önce beklenen nedenle reddedildi; 22 ret günlüğünde ilgili dosya yolu ve doğrulama hatası bulundu.

Sekiz yaşam döngüsü senaryosunun beklenen işlem adları, dönüş kodları ve ham günlükleri eksiksiz karşılaştırıldı. Temiz x64/x86 D3D9/DXGI/OpenGL kurulumları, yükseltme, tekrar kurulum, eksik runtime onarımı, ilk kurulumun geri alınması, yükseltmenin geri alınması, tekrar sonrası asıl yükseltmenin geri alınması ve kaldırma kapsandı. Kullanıcı INI'leri, model varlıkları, sonradan eklenen dosyalar ve özel Daniel yollarının korunma kayıtları mevcut.

Aynı `2.2.0` ürün sürüm metni yükseltmeyi atlatmıyor. Kurucu güncel paket baytlarını hazırlar; gerçek kurulmuş çekirdek ile bileşen/varlık kaynak kimliğini test kodu her geçişte denetler. Metadata eşdeğerliği yalnız sürüm metnine bakmaz; normalleştirilmiş bütün değerleri karşılaştırır. Geri almada önceki çekirdek `6866ef6c854df8cf77c2e2b76e45250b233f18513d0d19e8664e4b44526da064` geri geldi; yeniden yükseltme güncel çekirdeği yerleştirdi. Paketlenen transaction ve Modern-Copy davranışlarının candidate.2 ile byte eşliği ayrıca doğrulandı.

Bu turda yeni yürütülen matris yalnız candidate.2 → candidate.3'tür. Önceki sürümün üç farklı taban sonucu tarihsel kayıttır. Matrisin dış iş süresi **888.497 saniye**. PowerShell gerçek dosya işlemlerini Linux'ta çalıştırılmayan sentetik oyun EXE'leri üzerinde yaptı; bir Windows oyunu yürütülmedi.

## Son arşivleme, yardımcılar ve iddia sınırları

`verify-six-builds.py`, `audit-final23.py`, `release-commands.json`, dondurma/iş yürütme yardımcıları ve son `finalize-delivery.py` tarifleri incelendi; son gerçek bayt özetleri eşlik eden JSON'dadır. Son programatik denetim SHA-256: `5db9ccd7cc47e166b681d57b9d0a9f9f810548c6c662cf1d062cef85a4aeb301`.

Finalizer tarif SHA-256: `b0902245be85f3d736c179fc002566bbb5e3847859e1c8bc4b820b8ceb6c1eaf`. Tarif, kabul edilmiş mühürlü paket envanterine göre ZIP üretir; her girdiyi arşivden yeniden okuyup içerik/boyut/CRC doğrular ve kaynak dosyaların değişmediğini kontrol eder. Kanıt arşivi ham günlükleri, dondurulmuş envanteri, tarifleri ve bu bağımsız incelemeyi kapsar. Geliştirme RED kayıtları ve reddedilmiş 073 denemesi son CPU/paket sonuçlarından açıkça ayrılır.

Tam-Paket ve Test-Kanıtları ZIP'leri bu kabulün ardından üretilecektir. Bu rapor henüz üretilmemiş o arşivlerin fiziksel dosya özetini iddia etmez: `final_archive_bytes_reviewed=false`. Tam kaynak ZIP'i ise doğrudan incelendi. Son arşiv makbuzu ve SHA256SUMS sonraki aşamayı ayrıca kaydeder.

Mühürlü paketin `installer_tested=false` alanı test sonrasında değiştirilmedi; son kurulum kabulü ayrı gerçek matris kayıtlarıyla verilir. Üretim gövdeli kontrollü regresyonlar ASan/UBSan kayıtlarıyla değerlendirilir; LeakSanitizer kapalıdır, TSan veya fiziksel sürücü testi yapılmış gibi sunulmaz.

Windows oyunu, fiziksel GPU, özel Daniel/ANR host-model yürütümü, girişten ekrana gecikme, FPS/1% low, VRAM veya görüntü hatası bu teslim denetiminde ölçülmedi. Üretici lease ve kapanış korumaları bütün sunum zincirinin beklemesiz çalıştığını kanıtlamaz. Bütün eski/yeni oyunlarda kusursuz çalışma ve kararlı sürüm kabulü bu sonuçlardan çıkarılamaz.
