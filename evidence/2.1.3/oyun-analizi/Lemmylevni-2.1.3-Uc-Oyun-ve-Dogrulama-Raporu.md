# Lemmylevni 2.1.3 hazırlığı · Üç oyun ve ölçüm düzeltmesi

Aralık 2026 · RX 9070 XT · 2560 × 1440

> **Sürüm ayrımı** · İlk üç bölüm, ölçüm düzeltmesinden önceki test çekirdeğiyle alınan oyun kayıtlarını inceler. İzleyen deney sentetiktir. Son bölümler, düzeltilmiş test paketini ve otomatik kontrolleri belgeler. [Yayımlanan 2.1.3 sürümünün World at War kaydı](README.md) ayrıca incelendi.

**Black Flag, hareket düzeltmesinin RX 9070 XT üzerinde çalıştığını doğruladı. Görüntüye faydası henüz bilinmiyor.** World at War’da ikinci işaret hızlı dönüş sırasında hem iz hem renk bozulması görüldüğünü belgeliyor. Space Marine Remaster’da kare üretimi kapalı. İkinci renk ölçümünde oyun ve NR iki farklı zamana ait görüntüler kullanıyor. Bu farkın ne kadarını modelin oluşturduğu ölçülemiyor.

## Assassin’s Creed IV Black Flag

Önceki test çekirdeğinin oturumu yaklaşık 7 dakika 5 saniye sürdü. 32 bit DXGI ile yardımcı uygulama arasında 2560 × 1440 paylaşımlı doku kullanılmış. XeFG ilk anda 3× çalışmış, 2× ve 3× arasında geçişlerden sonra 2×’te kalmış ve sonunda 4× olmuş. Arayüz, hareket, model ve kare çarpanı ayarları oturum boyunca sabit değil. Kör test ve pasif SDR kapalıydı. Renk karşılaştırması çıkarılamaz.

| Gösterge | RX 9070 XT kaydı |
|---|---:|
| Son hareket sayacı | 11.340 kare |
| Değiştirilen hareket vektörü konumu, toplam | 8.092 |
| Kare başına ortalama | 0,714 |
| Hareket düzeltmesi GPU süresi, ortalama | 0,1930 ms |
| Hareket düzeltmesi GPU süresi, en yüksek | 0,4809 ms |
| Kaydedilen HUD gönderimi | En az 19.800 |

**Sayaçlar birikimli.** En son satırdaki süre F5 ve FidelityFX’in toplam ortalaması. HUD ve NR sürelerini içermez. İlk FidelityFX satırında sayaç 10.500 kare ve 8.083 değişiklikte. Sonraki 840 karede yalnızca 9 ek konum değişti. Bu aralığın iki yuvarlatılmış toplamdan hesaplanan GPU ortalaması yaklaşık 0,187 ms. Çarpan 4× olduğunda da düzeltilmiş kılavuzun XeFG’ye verildiği kaydedildi. 4× altında iki kayıt arasındaki 660 karede 9 konum değişti. Bu 660 kare, söz konusu 840 karenin içinde.

**Değişiklikler belirli anlarda toplanıyor.** F5 açıkken oturum başladıktan yaklaşık 3 dakika 55 saniye sonra başlayan 60 karelik aralıkta 5.709 konum değişti. Bu tek aralık toplamın %70,6’sını oluşturdu. Sayaç XeFG’ye giden hareket vektörlerindeki değişiklikleri ölçüyor. Kaç nesneye fayda sağladığı, görüntüdeki izin azalıp azalmadığı ve HUD maskesinin doğru ayrıntıları seçip seçmediği bilinmiyor.

**Süre koruması.** En yüksek ölçüm, iki ardışık 0,5 ms veya tek 1 ms durdurma eşiğinin altında. GPU süresi yüzünden kapatıldığına dair kayıt yok. Dinamik bütçenin bir yararı gösterilemedi. Eşikler değiştirilmedi.

**Kare uyarıları.** Başlangıç ve ayar geçişlerinin yakınında beş kısa kümede 50 kare sayacı uyarısı var. Bu uyarılardan kaç karenin kaybolduğu hesaplanamaz. Yardımcı uygulamanın son periyodik satırı 20.400 sunum gösteriyor. Günlüğün sonunda hedef pencere kaybolmuş. Kapanmanın nedeni bu kayıtlardan kesin belirlenemez.

**Model.** Mochizuki önce SmallFp8, ardından optimize edilmiş SilverAardwold modellerini yükledi. Oturumun başlangıcından yaklaşık 5 dakika 1 saniye ve 6 dakika 31 saniye sonra Frame Reuse mod 1, iki karelik döngü ve 784 MiB aşama belleği bildirildi. Bu sayı yalnızca ilgili aşamanın belleğini gösterir. Kaydedilen INI iki geçiş istiyor. Son ağ oluşturma satırında bir geçiş yazdığı için her karenin kaç geçişle işlendiği bilinmiyor.

## World at War

32 bit DX9, 64 bit yardımcı işlem, FidelityFX, XeFG 3×. Oyuncu oturumu kendisi sonlandırdı. İlk test sürümünün çekirdek kimliği `d6f23af`.

| İşaret | Bölüm ve süre | Kayıt | Yorum |
|---|---|---|---|
| İlk | C, 159,28 sn | Hızlı veya ters dönüş algılanmadı. Hareket düzeltmesi seçiliydi. | C boyunca 7.679 gerçek kareden hiçbirine düzeltilmiş hareket iletilmedi. İlk işaretin sebebi belirtilmedi. |
| İkinci | B, 39,29 sn | Hızlı dönüş algılandı. Ters dönüş algılanmadı. HUD açık, hareket düzeltmesi kapalıydı. | Oyuncu iz ve renk bozulması gördüğünü, HUD’da sorun gözlemlemediğini bildirdi. İşaretin hemen ardından HUD sayacı 2.160’a ulaştı. |

- İlk bölümün 160 saniyelik ölçümünde 7.679 gerçek ve 23.037 sunulan kare kaydedildi. Ortalama 47,99 ve 143,98 FPS. Gerçek karelerde %1 düşük 45,95 FPS, %0,1 düşük 39,96 FPS, en uzun kare 43,05 ms. Bunlar eski paketin tek bölümüne ait.
- Dedektör 360 hızlı dönüşte toplam 44,58 saniye ve 166 ters dönüşte toplam 30,02 saniye saydı. Aralıklar çakışabilir. Bunlar görüntü hareketi tahminleridir.
- İlk bölümde üç ayar değişikliği var. İlk işaretten yaklaşık 43 saniye önce SmallFp8’den SilverAardwold’a geçiş tamamlandı. Bu sırada yeni model hazırlanırken önceki model çalışmaya devam etti. İşaret anında kaç NR geçişinin gerçekten uygulandığı bilinmiyor.
- B bölümü son özeti yazılmadan bitti. A ve D oynanmadı. Bu oturumda geçerli bir A karşılaştırması, HUD maliyeti veya renk örneği yok. HUD’un o anda göze düzgün görünmesi, başka sahnelerde sabit dünya ayrıntılarını etkilemediğini göstermez.

## Warhammer 40.000 Space Marine Remaster

`SpaceMarine.exe`, Mochizuki SilverAardwold, 1440p, bir NR geçişi. İlk pakette pasif SDR açık, kör test ve kare üretimi kapalı. Bu kayıttan XeFG, HUD veya hareket düzeltmesinin başarısı ölçülemez. F5’in hazır olduğuna dair bir satır var. Bu, ara kare üretildiğini göstermez.

İki ölçümde de giriş parlaklığına göre aynı 36.864 konum üç aşamada örneklendi. Siyah ve ton değerleri 0–255 aralığındadır. `C` değeri OKLab renk yoğunluğudur. Çıkış ölçümü koruma katmanından sonra, son ekran sunumundan önce alınır.

| Ölçü | İlk örnek · giriş / NR / çıkış | Üç dakika sonra · giriş / NR / çıkış |
|---|---|---|
| En koyu %0,1 eşiği | 8 / 8 / 8 | 3 / 4 / 5 |
| En koyu %1 eşiği | 8 / 8 / 8 | 7 / 6 / 7 |
| Ortalama parlaklık | 15,70 / 15,59 / 15,59 | 26,53 / 27,80 / 27,61 |
| Gölgeler, yeniden hesaplanan | 15,07 / 15,17 / 15,17 | 18,52 / 22,90 / 22,62 |
| Orta tonlar | 60,24 / 45,31 / 45,31 | 44,34 / 38,95 / 38,99 |
| Parlak bölge | Örnek yok | 212,02 / 28,08 / 28,36 |
| Renk yoğunluğu C | 0,04344 / 0,04384 / 0,04384 | 0,03071 / 0,02509 / 0,02509 |
| Girişe göre ortalama OKLab farkı | 0 / 0,00247 / 0,00247 | 0 / 0,05423 / 0,05114 |
| Renk açısı sapması | 0° / 0,62° / 0,62° | 0° / 6,46° / 6,46° |

**İlk örnek.** Frame Reuse tek yönlü, tek kareli modda çalışmış. Gecikme alanı sıfır. Menü açıkken alınan çok karanlık örnekte 36.352 gölge, 512 orta ton pikseli vardı. Siyah eşikleri yerinde kalmış. Orta tonlardaki yaklaşık 15 düzeylik düşüş az sayıda noktada görüldü. Tüm oyuna genellenemez.

**İkinci örnek.** Çift yönlü, bölünmüş Frame Reuse etkin ve `late=2`. NR yanıtı iki kare geriden geliyor. 25.598 gölge, 11.239 orta ton ve yalnız 27 parlak piksel var. Giriş ile çıkış arasında renk yoğunluğu %18,3 düşük. Oyun kamerası veya sahne hareket ettiğinde aynı ekran koordinatına farklı nesneler gelebilir. Parlak bölgede görülen büyük fark da bu nedenle parlak ayrıntı kaybı olarak yorumlanamaz.

**Koruma.** İkinci örnekte zamansal koruma, gölge, hale, ince ayrıntı ve dithering açık. Ton ve renk sadakati iki örnekte de sıfır. NR ile çıkış arasında gölge ortalaması yaklaşık 0,29 düşmüş, renk yoğunluğu kaydın basamak hassasiyetinde aynı kalmış. Farklı kareleri karşılaştıran bu örnekle korumanın başarı yüzdesi hesaplanamaz. İki örnek arasında optimizasyon ve Frame Reuse modu da değişti.

**Gölge tahmini.** Eski çekirdeğin NR ve çıkış satırları gölge sayılarını 576 ve 549 yazmış. Aynı konumları ölçen girişte bunlar 36.352 ve 25.598. Gölge ortalaması eski sayıyla çarpılıp girişin gölge sayısına bölünerek yeniden hesaplandı. Üç bandın sayıları toplamı 36.864 oldu. Ağırlıklı ortalamalar ayrı kaydedilen genel parlaklıkla 0,00001 SDR düzeyinden küçük farkla uyuştu. Bu tahminler normal test puanlarına eklenmedi.

**Sınır.** Space Marine için OptiScaler günlüğü ve INI ayarları kullanıldı. Ayrı NR günlüğü mevcut değildi. Oyuncu bu oyunda yalnız renk veya siyah bozulması gördüğünü, iz görmediğini doğruladı. NR geçmişine müdahale yapılmadı.

## Renk korumasında doğru kareyi eşleştirme deneyi

**Bu deney sentetiktir.** Gerçek oyunun görüntüsü veya Mochizuki modelinin ürettiği kare kullanılmadı. Üründeki görüntü korumasının işlemci referansında, iki farklı sahneye kontrollü olarak 4 SDR düzeyi parlaklık artışı ve %20 gri karışımı uygulandı. İlk sahnede koyu yüzeyler ve dar dik çizgiler, ikincide değişken ışık, eğik çizgiler ve bir ışık kaynağı var. Aynı ayarlar ikinci sahnede değiştirilmeden sınandı.

Deney önce doğru kaynak kareyle, ardından iki karelik kamera hareketini temsil eden kaydırılmış bir kaynakla yapıldı. Yatay kayma 1440p’de 32, 4K’da 48 pikseldi. Bu hareket miktarı oyundan ölçülmedi. 8×8 bloklarla yapılan deneyde ton ve renk ayarlarının her biri 0,50 düzeyindeydi. Zamansal filtre, dithering, hale ve HUD bu deneyde yoktu. Puan, doğru kaynak kareye göre ortalama mutlak parlaklık hatasıdır. Düşük değer daha iyi.

| Deneme | Sahne 1, 1440p | Sahne 2, 1440p | Sahne 1, 4K | Sahne 2, 4K |
|---|---:|---:|---:|---:|
| Ham | 4,00 | 4,00 | 4,00 | 4,00 |
| Aynı kare · gölge | 3,21 | 3,33 | 3,19 | 3,32 |
| Aynı kare · ton | 2,11 | 2,17 | 2,11 | 2,17 |
| Aynı kare · renk | 3,87 | 3,82 | 3,86 | 3,82 |
| Aynı kare · ton + renk | 1,98 | 1,99 | 1,98 | 1,99 |
| Aynı kare · ton + renk + gölge | 1,61 | 1,67 | 1,60 | 1,66 |
| Kaymış kare · gölge | 3,52 | 3,47 | 3,52 | 3,46 |
| Kaymış kare · ton | 10,28 | 6,08 | 10,41 | 6,16 |
| Kaymış kare · renk | 4,07 | 3,90 | 4,08 | 3,90 |
| Kaymış kare · ton + renk | 9,91 | 5,90 | 10,03 | 5,97 |
| Kaymış kare · ton + renk + gölge | 10,16 | 5,91 | 10,30 | 6,00 |

Ton, renk ve gölge birlikteyken ilk sahnede 1440p hata 4,00’dan 1,61’e indi. Yanlış kare kaynak alındığında 10,16’ya çıktı. İkinci sahnede aynı üç değer 4,00, 1,67 ve 5,91 oldu. Tek başına gölge koruması daha sınırlı çalışıyor. Kod koyu ve düz bölgelerde bu düzeltmeyi en fazla 2 SDR düzeyiyle sınırlar.

**Karar.** Space Marine için ton ve renk gücünü yükseltmeden önce gecikmeli Frame Reuse çıkışıyla aynı zamana ait oyun görüntüsünü karşılaştırmak gerekiyor. Deney gerçek kartta doku ayrıntısını veya görsel kazanımı ölçmedi. Bu pakette Frame Reuse zamanlaması ve görüntü korumasının gücü değiştirilmedi.

## Düzeltilmiş test paketindeki değişiklikler

- Otomatik 3× seçiminde etkin ara kare sayısı kullanılıyor. Elle seçilmiş sayıyla uyuşmayan kareler ve dinamik çarpanlar hâlâ kapsam dışı.
- Testte ilk beş etkin saniyeden sonra renk örneklerini tek saat yönetiyor. Test dışı pasif ölçümün zamanlaması aynı kaldı.
- Gölge, orta ton ve parlak piksel sayıları yalnız girişte hesaplanıp üç aşamada ortak kullanılıyor. Toplamları tutmayan örnekler eleniyor.
- Scroll Lock kaydında HUD ve hareket kılavuzlarının o kareye iletilip iletilmediği var. Her 15 etkin saniyede bir ara toplam yazılıyor. Erken kapanan bölümlerin son ara toplamı gösteriliyor ve tam bölüm kıyasına katılmıyor.
- Bu değişiklikler ölçümü ve hareket seçeneğinin devreye girmesini düzeltiyor. Yeni çekirdeğin görsel etkisi, iz azalması yüzdesi ve gerçek GPU maliyeti bilinmiyor. Gecikme, VSync, kuyruk, kare çarpanı, model dosyaları ve kilitli kod değişmedi.

## Ölçüm düzeltmesini içeren tarihsel test paketi

Bu dosya değerleri yalnızca `7aaf213` test paketine aittir.

| Alan | Değer |
|---|---|
| Dosya | `Lemmylevni-2.1.3-Tam-Test.zip` |
| Boyut | 494.478.830 bayt · 471,57 MiB |
| ZIP SHA-256 | `a6fc14b1400c786825aa77db24d6d8d73bd3401b6d224ac0192439b27f8049f8` |
| OptiScaler.dll SHA-256 | `3f1892da74c56686c1b0036bbbe821d6dd8a767d93feb5836ea4f0713293d77b` |
| Hedef | `7aaf2134c27247aeb922d566c9d258af58826048` |
| İçerik | Tek ZIP, 2.566 dosya, tek standart çekirdek |
| Doğrulama | GitHub’dan geri indirildi. Bayt karşılaştırması ve SHA-256 doğrulaması geçti. |

- Tek kurulum için `KUR.bat`, `GERI-AL.bat` ve `KALDIR.bat`, ayrıca `Test-Sonucunu-Topla.bat` ve `TEST-NASIL-YAPILIR.txt` bulunuyor. Otomatik deney, hareket ve HUD seçenekleri temiz kurulumda kapalı.
- Standart OptiScaler, F5 Smooth, FidelityFX, XeFG, pasif SDR, iki Mochizuki modeli, Mochizuki çalışma motoru, Frame Reuse bileşenleri, 32 bit D3D9, DXGI ve OpenGL köprüleri, 64 bit yardımcı uygulama, yedekleme ve doğrulama dosyaları dahil. Daniel ve NVIDIA ikilileri ile analiz aracı pakette yok.
- Önceki 2.1.3 taslağına dokunulmadı. [İlk ara derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49154975894), dal gölge sayacı düzeltmesine ilerlediği için eski kodla taslak oluşturmadı. Düzeltilmiş sürüm de taslak olarak kaldı.

## Kaynak değişiklikleri

İki düzeltme o dönemde `work/lemmylevni-2.1` dalına eklendi. Ham günlükler bu raporun dışında tutuldu.

- [cadca1a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cadca1a0d35c1de030e8f994e7e1b1c946b320b4) otomatik ara kare sayısı, SDR saati, kısmi kayıt, işaretler, analiz ve kurulum denetimleri.
- [7aaf213](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7aaf2134c27247aeb922d566c9d258af58826048) ortak gölge ve ton sayıları, bozuk satır denetimi ve eski pasif kayıtlar için açıkça işaretlenmiş tahmin desteği.

Önceki teslim olan `8808096` sonrasında değişen dosyalar

- `.github/workflows/game213-draft.yml`
- `.github/workflows/hud213.yml`
- `OptiScaler/dlssnr/amd/GameTrial.h`
- `OptiScaler/dlssnr/amd/MotionWindow.h`
- `OptiScaler/dlssnr/amd/PassiveSdr.h`
- `OptiScaler/dlssnr/amd/PresentExperimental.h`
- `OptiScaler/dlssnr/amd/SdrSchedule.h`
- `OptiScaler/with_dx12/Game213Presenter.h`
- `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`
- `arastirma/oyun-testi/README.md`
- `arastirma/oyun-testi/review.py`
- `arastirma/oyun-testi/test_review.py`
- `arastirma/renk/pasif/check.py`
- `arastirma/renk/pasif/review.py`
- `arastirma/renk/pasif/test_bands.py`
- `tests/motion/game213.cpp`
- `tests/motion/gamewarp.cpp`
- `tools/game213/TEST-NASIL-YAPILIR.txt`
- `tools/game213/build.py`
- `tools/game213/verify.ps1`

## Otomatik doğrulamalar

| Kontrol | Bulgular |
|---|---|
| [Ürün derlemesi ve paket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231378) | 26/26 test geçti. 142 sabit dosya doğrulandı. `fg-korunan.txt` ve `smooth_lock.py` değişmedi. XeFG kaynaklarındaki izinli bloklar çıkarıldığında özgün baytlar korunuyor. |
| [XeFG WARP](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231398) | Malzeme sahnesinde 1440p ve 4K, FidelityFX ve F5. Kapalıyken 4 × 9 sunumda RGBA eşleşti. Açıp kapama deneyinde her grupta yalnız 3 numaralı ara kare değişti. |
| [WARP kaynak ömrü ve test saati](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231395) | 66.007 sentetik adım, 8 bölüm, 48 renk isteği, 80 ara kayıt. Ayrı WARP koşusunda 127 okuma, 64 HUD ölçümü, 32 hareket uygulaması, bırakılınca sıfır dış referansa dönen 22 kaynak. |
| [SDR sayaçları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231401) | 321 × 183 ve 1440p, RGBA ve ayrıca 1440p BGRA. Eski ve yeni ölçüm takvimleri, bekleyen okumanın korunması, bozuk veri reddi ve işlemci referansı geçti. Ölçümlü görüntüler ölçümsüz kontrolle bayt düzeyinde eşleşti. |
| Süre sınırı ve geçişler | 5 milyon durum, 2.880 ayar birleşimi, 108.000 adet 2× kare ve 10.000 geçiş için denetimler geçti. |
| [Kurulum ve geri alma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231338) | Windows PowerShell 5.1, 32/64 bit temiz kurulum, 2.1.2 ve önceki 2.1.3 üstüne kurulum, otomatik çarpanın korunması, dosyaları birebir geri alma, kaldırma, birden çok oturum, eksik dosyalar, kullanıcı adı maskeleme, ölçümü kapatma. |
| Analiz | Sentetik log ve ZIP aynı raporu verdi. Kısmi bölümler ve eksik SDR örnekleri ayrıldı. Sayım bozuklukları varsayılan karşılaştırmanın dışında kaldı. |
| [Biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49155231344) | Başarısız. Önceki teslimin [denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49144055141) ile aynı dosyalarda aynı sayıda biçim ihlali var. İlgisiz dosyalar topluca değiştirilmedi. |

WARP ölçümünde 120 sıcak örnekte CPU süresi ortalama 9,06 µs ve en yüksek 13,3 µs. Bu sayı denetim, zamanlama ve sayaç işlemlerinin sınanan kısmına ait. Başlangıç, GPU bekleme süresi, disk yazma, tüm oyun iş yükü ve gerçek kart maliyeti bu sürenin dışında.

## Bilinmeyenler ve sınırlar

- XeFG 1.3.1 WARP üzerinde en fazla bir ara kareye izin verdi. Gerçek XeFG karşılaştırması 2×. Otomatik 3× için sentetik çarpan ve gerçek D3D12 kaynakları kullanıldı. Yeni çekirdekle RX 9070 XT’de 3× otomatik seçim, FPS ve görüntü kalitesi bilinmiyor. Black Flag kaydı önceki çekirdeğin elle seçili 2× ve 4× çalışma kanıtıdır.
- İz göstergesinin gerçek oyunda en az %15 düştüğü kanıtlanmadı. İnce nesne, hareketli kenar ve sabit dünya ayrıntılarının gerçek oyunda her sahnede korunduğu da bilinmiyor.
- Sınanan HUD kaynakları serbest bırakıldı. Uzun gerçek oturumda bütün sistemin bellek davranışı bilinmiyor. Oyun menülerinin tümü ayrı durum bildirmediği için hareketli yükleme ekranlarının süre hesabına girmesi mümkün.
- İşaret anında görüntü kaydetmenin gerçek maliyeti ölçülmediği için görüntü kaydı eklenmedi.
