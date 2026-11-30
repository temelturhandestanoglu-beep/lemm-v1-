# D — teslim hazırlığı ve kapı testleri

Bu commit teslim tarifini ve 1.1.4 sürüm alanlarını dondurur. Aşağıdaki kayıtlar hazırlık kabulüdür; tam CPU koşusu, native derleme, son mühürlü paket ve 18/72 kurulum matrisi burada yapılmış sayılmaz. Bunlar temiz son commit üzerinde dış çıktı dizinlerinde çalıştırılır.

## Gerçek RED → GREEN kayıtları

- Sürüm: 1.1.4 bekleyen test tabandaki 1.1.3 alanlarıyla RED; yalnız üç sürüm makrosu değişince 7/7 GREEN. V110 tarihsel testindeki yaşayan sürüm beklentileri güncellendi; eski tarihsel sürüm fixture'ları değiştirilmedi.
- Kurucu: kabul edilmiş üç yeni ayarı bekleyen aynı test, yalnız C4 ekleyen eski taslakla 18 FAIL/14 PASS; H113'ün mevcut absent-only dizisine üç yeni anahtar eklendiğinde 32/32 GREEN. Helper ve iki çağrı noktası korundu. 21 eksik-anahtar koruma oracle'ı geçti. Eski test karşılaştırıcısının harf duyarlılığı 112/113 girişlerinde 8/12 başarısızlık üretiyordu; yalnız fixture kimlik eşlemesi casefold yapıldı ve aynı baytlar 12/12 geçti; ham byte koruma kuralı gevşetilmedi.
- Teslim kapısı: iki tabanın 18/72 matrisi zorunlu; 6 sınır testi GREEN. Yinelenmiş işlem, tekrar kullanılan log, yanlış paket commit'i/mührü, yanlış işlem ve yanlış profil önceden kabul edildiği için altı somut RED kaydı alındı; güncel kapı hepsini reddeder. Her işlem kendi case/name, action/profile ve paket kimliğine bağlıdır.
- Koşucular: eski B maddelerine göre kalan plan, eksik güncel karar bağları ve eski derleme sayıları yeni beklentilerde RED; 32 boundary testi GREEN. 7 gerçek son test komutu, 158 vaka, 126 C1 taban karşılaştırması ve C4'ün tam 524288 baytlık referansı zorunludur. Bunlar şu anda test planı/kapı kapsamıdır; gerçek son koşu D'nin sonraki aşamasındadır.

## Bağımsız inceleme

Birleşik C1–C4 üretim diff'inde kritik/önemli kusur bulunmadı. C4'ün yedi dosyası, üç shader başlığı dahil kabul commit'iyle byte aynı; C2 çekirdek dosyaları kabul commit'iyle aynı. Yeni HostProgress/GuideProgress wrapper yok; Present içindeki sayılar taban/güncel 6/6 ve 100/100. GL/Vulkan zorunlu geri-kopya beklemesi korunur.

Paketleme incelemesi 1.1.3'ün 4108 manifest kaydı/4110 tam dosyasını, korunan tarihçe/vendor dosyalarını, 10 owned rol/11 paket yolunu ve ZIP üyelerinin tekrar okunmasını doğruladı. Derleme envanteri 285 normal çekirdek TU + 1 PCH = 286 çekirdek çağrısı; bütün tarifler 349 çağrı. Non-PCH kaynak kapısı 285'tir. Bu sayılar son gerçek derleyici günlükleriyle ayrıca karşılaştırılır.

Windows, fiziksel GPU ve oyun testi yapılmadı. GitHub yama dalı kaynak commit'inin normal git push ile yayımlandığı anlamına gelmez; normal kaynak ZIP'i son dondurulmuş kaynağın dosyalarını ve SHA envanterini taşır.
