# Lemmylevni 2.2.0 candidate.2 — bağımsız teslim incelemesi

**Karar: Ready — aday sürümün son arşivleme ve teslim işlemi yapılabilir.** Açık Critical 0, Important 0, Minor 0. Bu karar fiziksel oyun kabulü veya kararlı sürüm onayı değildir.

İnceleme zamanı: 2026-11-22T00:43:25.641024+00:00

- Kaynak: `147dd9101bccd6fd0db750daa4756446e915b0e2`
- Git ağacı: `4dc9af38012d2b80c1ab144510f014e6ad6fcfd8`
- Tam kaynak envanteri SHA-256: `1017044f0807163abaa0a2084fa62611167937f153e53f5338c3d3f987482637`
- Kaynak dosyası: **8.653**; temiz çalışma ağacı doğrulandı.

## Kapsam ve yöntem

Bu inceleme sürüm işlerini yürüten betikten bağımsız yapıldı. Son kaynak incelemesinin kimliği ve rapor özeti ayrıca doğrulandı. Gerçek kaynak ZIP'i, geri kurulmuş depo, üretilmiş PE dosyaları, CPU betikleri/günlükleri, mühürlü paket ve üç PowerShell matrisinin işlem kayıtları doğrudan okundu. Sonuç yalnız `passed` alanlarının bulunmasına dayanmaz.

`evidence/independent-release/check_available.py` kaynak arşivinin her izlenen dosyasını Git blob kimliği, SHA-256, bayt sayısı ve kip bakımından karşılaştırır. Aynı dosyaların canlı ve çevrimdışı geri kurulmuş çalışma ağacındaki baytları da karşılaştırıldı. Bağımsız COFF başlık/dışa aktarım ayrıştırıcısı altı gerçek ikiliyi okudu. `check_release.py` son CPU ve işlem kayıtlarını, bütün paket dosyalarını ve son programatik denetimin kimliklerini doğruladı. Bu inceleme ikinci bir kurulum matrisi çalıştırmadı; yürütülmüş gerçek işlemlerin kodu, sonuçları ve ham günlükleri denetlendi.

Önceki `6768cd16` denemesi tam CPU kabulünü geçmemiştir. O denemenin kanıtı geliştirme geçmişi olarak korunur. Kabul edilen bütün son işler yalnız yukarıdaki `147dd910` revizyonuna aittir. Birleşik kaynak incelemesi bu iki revizyon arasında üretim ağacının değişmediğini, sekiz test sürücüsünün düzeltildiğini ayrıca kaydeder.

## Doğrulanan teslimler

| Alan | Doğrulama |
| --- | --- |
| Kaynak ZIP'i | 475.879.226 bayt; 8.659 benzersiz girdi. Bütün kaynak girdileri Git blob'larıyla ve envanterle eşleşti. CRC okumaları başarılı. |
| Çevrimdışı depo | Aynı commit/ağaç, 123 commit'lik aynı geçmiş, remote yok, temiz durum; `git fsck --full --strict` yeniden çalıştırıldı ve temiz bitti. |
| Windows ikilileri | Altı rol aynı kaynak kimliğiyle yeniden üretilmiş; gerçek PE mimarileri, türleri, dışa aktarımlar, dosya boyutları/özetleri, tarif ve kayıtlı araç özetleri eşleşti. |
| CPU iş akışı | Dondurulmuş workflow'un 21/21 çalıştırılabilir adımı başarılı. Her betik metni ve günlük SHA-256 değeri karşılaştırıldı. Kaynak değişmemiş. CPU kayıt süresi 388,153 saniye. |
| Mühürlü paket | 2.188 gerçek dosya; 2.186 manifest kaydı ve iki mühür/envanter dosyası. Bütün boyut/özetler eşleşti; fazladan dosya/symlink yok. |
| Kritik envanter | 2.187 dosyanın gerçek SHA-256 değerini kapsıyor. |
| Kurulum yolları | 1.180 benzersiz runtime hedefi; kaynak ve hedef bildirimi eşleşiyor. |
| Daniel eki | Kullanıcının özgün 46.927.379 baytlık NeuralHub arşivi birebir. Otomatik runtime kurulum listesinde yer almıyor; özel host veya FG modeli kurulmuş gibi gösterilmiyor. |

Kaynak ZIP SHA-256: `d3fc6726b31fce93ed1150b7b7a96de04cc5c7cce15d11de91027e04b015258e`

Paket manifest SHA-256: `a202cce25579b5609528f7d734e3b1539c20568fc565fb7de2c3cecf1a324134`

Kritik envanter SHA-256: `6607a0cbbecafe149733205eca41b78acf56ab9c8ece91c7f52032d507b00dd3`

PE rolleri çekirdek x64 DLL, Mochizuki x64 DLL, yardımcı x64 EXE ve D3D9/DXGI/OpenGL x86 DLL'leridir. Mochizuki'nin mevcut yedi dışa aktarımı korunur; sekizinci dışa aktarım `MochizukiNrReleaseIdle` olarak ordinal 8'dedir. Çekirdeğin son SHA-256 değeri `6866ef6c854df8cf77c2e2b76e45250b233f18513d0d19e8664e4b44526da064`.

## Üç kurulum matrisi

| Başlangıç | Uygulanabilir senaryo | Aynı bayt nedeniyle uygulanamaz | Başarılı işlem | Beklenen ret | Gerçek PowerShell çağrısı |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.6.4 | 30/30 | 4 | 60 | 22 | 82 |
| 2.1.0 recovery.1 | 30/30 | 4 | 60 | 22 | 82 |
| 2.2.0 candidate.1 | 30/30 | 4 | 60 | 22 | 82 |

Her matriste 34 senaryo tanımı vardır. Baytları değişmeyen yardımcı, DXGI, D3D9 ve OpenGL proxy dosyalarıyla yapılan dört karışık-ikili senaryosu açıkça uygulanamaz olarak ayrılır. Bunlar çalıştırılmış ret vakası olarak sayılmadı. Üç matris toplam **246 gerçek PowerShell çağrısı** içerir; 180 başarılı işlem ve 66 beklenen ret. Başlangıç paketlerinin mühürleri, geri almada kaydedilen eski çekirdek SHA-256 değerleri ve 246 ham işlem günlüğünün özetleri yeniden karşılaştırıldı.

Temiz kurulum, yükseltme, tekrar kurulum, eksik runtime onarımı, ilk kurulumun geri alınması, yükseltmenin geri alınması, tekrar kurulumdan sonra asıl yükseltmenin geri alınabilmesi ve kaldırma denetlenmiştir. Bozuk, eksik ve gerçekten farklı eski ikili girişleri yazmadan önce reddedilmiştir. Sekiz yaşam döngüsü senaryosunun her birinde kullanıcı INI'leri, model varlıkları, sonradan eklenen kullanıcı dosyaları ve özel Daniel yolları korunma kayıtları mevcut.

### Aynı 2.2.0 sürüm numarasıyla yükseltme

Teslim edilen `KUR.bat`, `install.ps1` üzerinden `Invoke-H024 -Action install` yoluna girer. Bu yolda yalnız sürüm metni eşit diye erken çıkış bulunmadı. Runtime girdileri hazırlanır ve çekirdek `Copy-Item -Force` kullanan `Modern-Copy` ile yeni paket baytlarından yerleştirilir. Bileşen kaydı yeni katalogdan kurulur; gerçek hazırlanmış dosyalar SHA-256/boyut/PE sözleşmesiyle doğrulanır. Yeni kaynak revizyonu hem bileşen kaydına hem varlık makbuzuna yazılır.

Eşdeğer metadata koruması bütün normalize değerleri karşılaştırır; yalnız `2.2.0` metnine bakmaz. Önce/sonra ve geri alma planları dosya SHA-256 farklarına dayanır. Aynı dosyalarla tekrar kurulum, önceki gerçek yükseltmenin geri alma kaydını örtmez.

Tam `install22` matrisi bu yolu dört hedefte davranışsal olarak geçti. Her kurulum/yükseltme sonrasında gerçek çekirdek baytları ile bileşen/varlık kaynak kimliği kontrol edildi. Geri almalarda eski candidate.1 çekirdeği `5b0bfcb4494ad7f38b909fab3ff1ae5638dd7c7573bf788ec126a41bd01b1879` geri geldi; yeniden yükseltmeler son çekirdeği yerleştirdi.

## Son arşivleme ve iddia sınırları

`finalize-delivery.py` incelendi. Mühürlü paketin her girdisini daha önce kabul edilmiş SHA-256/bayt envanterine karşı doğrulayarak ZIP'e alır; arşivden bütün içerikleri okuyup karşılaştırır ve kaynak dosyaların değişmediğini tekrar denetler. Kaynak ZIP'i zaten doğrulanmıştır. Tam-Paket/Test-Kanitlari ZIP'lerinin son üretimi bu incelemeden sonra yapılacağından bu rapor henüz üretilmemiş o ZIP'ler için fiziksel dosya özeti iddia etmez. Son arşiv makbuzu ve SHA256SUMS bu aşamayı ayrıca kaydeder.

Ön incelemede bulunan `.patch`/`.inc` kanıtlarının atlanması ve kaynak dondurma tarifinin eksikliği giderilmiştir. Son kanıt arşivleme tarifi bu dosyaları, dondurulmuş tam envanteri ve bağımsız incelemeyi içerir. Geliştirme RED sonuçları ve reddedilen önceki deneme son kabul kanıtlarından açıkça ayrılmıştır.

Paketin `installer_tested=false` alanı mühürlemeden sonra değiştirilmedi. Son kurulum kabulü ayrı gerçek matris kayıtlarıyla verilir. ASan/UBSan kullanılan CPU sınamaları, LeakSanitizer ve TSan yapılmış gibi sunulmaz. Windows oyun yürütümü, fiziksel GPU, özel Daniel host/model yürütümü, girişten ekrana gecikme, FPS/1% low, VRAM veya görüntü hatası ölçümü bu incelemenin kapsamında değildir. Bütün eski/yeni oyunlarda kusursuz çalışma ve kararlı sürüm kabulü çıkarılamaz.
