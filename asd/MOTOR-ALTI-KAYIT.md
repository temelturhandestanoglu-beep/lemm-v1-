# Altı UE kaydıyla ilk kullanım, bellek ve DX12 ölçümü

16 Aralık 2026 · [Ham sonuçlar](kanit/49888819563-alti-kayit.txt) · [Son motor ve AMD denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49890002836) · [Ölçüm derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49887200362)

**Karar.** İlk üç karede yoğunlaşan işlerde, uyumlu oyun verisi varsa kurulum hazırlığına öncelik veriyoruz. Oyun sırasında bütün boşlukları sürekli doldurmak gereğinden çok iş üretti. Erken hazırlamanın faydasını ölçmek için gerçek temel kareyle aynı aralıkta biten DX12 çağrılarını kayda alan deneysel kodu ekledik. Ürün, kurucu, gecikme, VSync, kare çarpanı ve kuyruk ayarları değişmedi.

## İlk liste başka bir oyunda ne kadar işe yaradı?

[Önceki denemede](MOTOR-IKI-KAYIT.md) iki ActionRoguelike kaydına bakarak seçilen karma sırayla ilk kullanıma 26/27 durum yetişmişti. Yeni değerlendirmede önce bu yöntemi aynen koruduk. Farklı oyunların hazırlık listelerini birbirine taşımadık. Her oyunun kendi eski kaydından üretilen sıranın sonraki bir kaydındaki isteklerle örtüşmesine baktık.

[Yeni okuyucu](engine/third_ue.py) aynı revizyondaki iki SHK dosyasında her shader referansını arıyor. Boyut, SHA-256, UE başlığı, kayıt kimliği ve kullanım alanlarını kontrol ediyor. Kayıtlar [Ateliers-Key](https://github.com/SamLGameDev/Ateliers-Key), [Sun’s Arrival](https://github.com/UltiRed8/Sun-s-Arrival-2) ve [UEPractice](https://github.com/pxmaschine/prj011-ue-practice) projelerinden. Ateliers-Key için sıralama depodaki kayıt sırası. Dört ayrı oyun veya aynı rotanın dört kontrollü koşusu olarak yorumlanamaz.

| Kayıt | Grafik | Hesaplama | 0. kare | 1–300. kare | 1–300 içinde grafik |
|---|---:|---:|---:|---:|---:|
| Ateliers-Key A | 208 | 232 | 144 | 185 | 71 |
| Ateliers-Key B | 209 | 239 | 146 | 84 | 26 |
| Ateliers-Key C | 254 | 323 | 221 | 127 | 31 |
| Ateliers-Key D | 262 | 339 | 226 | 99 | 24 |
| Sun’s Arrival | 317 | 92 | 7 | 65 | 33 |
| UEPractice | 67 | 3 | 42 | 12 | 12 |

2.545 satırda 1.317 grafik ve 1.228 hesaplama durumu var. On iki SHK girdisinde eksik referans görülmedi. Kimlik eşleşmesi, eksiksiz DX12 grafik tarifi ya da sürücüden hazır sonuç aldığımız anlamına gelmez. Oyunlar arası sekiz kontrolün dördünde Sun’s Arrival ile sekizer ortak hesaplama durumu görüldü. Yabancı grafik eşleşmesi sıfır. Sadece ortak kimliğe dayanarak başka bir oyun profilini kullanmıyoruz.

[Önceki algoritmanın sınaması](engine/third_trial.py) altı ileri yönü, bir ters yönü, dört kendi kaydıyla eşleştirmeyi ve sekiz oyunlar arası kontrolü içerdi. C++ ve Python 19 × 2 × 96 = 3.648 senaryoda aynı başlatma, zamanında kullanım ve geç kalma maskelerini verdi. İlk 60 kareden seçilen aday sayısı her dört kaynakta da 32’yi aştığı için iki sıralama aynı ilk 32 kaydı seçti. Daha önceki küçük liste bu kayıtlarda ayrıca puanlanmadı.

B → D örneğinde tek çalışan, 30 temel FPS, iş başına 8 ms ve %30 sabit işlemci yükü varsaydık. İlk iki 100 ms örneği tamamlanmadan yeni işe izin verilmiyor. Zamanında biten durumlar için bitiş anı ilk istekten önce olmalı. 0. kare ayrı sayıldı. Hazırlığa ayrılabilen süre var olduğu varsayılan bir aralık. Oyuna bekleme eklenmedi.

| Sayaç başlamadan kullanılabilen zaman | Zamanında / 99 | Grafik / 24 |
|---|---:|---:|
| 0 ms | 0 | 0 |
| 250 ms | 12 | 3 |
| 500 ms | 23 | 4 |
| 1.000 ms | 31 | 8 |

32 adayın biri sıfırıncı kareye, diğer 31’i üçüncü kareye düştü. 30 temel FPS’te üçüncü kare yaklaşık 100 ms’ye denk geliyor. Önceden kullanılabilir aralık yoksa ilk izin 200 ms’de geliyor ve bu listenin tamamı geç kalıyor. 500 ms varken %30, %60, %75 ve %90 yükte 23, 12, 4 ve 0 istek yetişti. %23,2 bu koşuldaki 23/99 karşılama oranı. İlk deneydeki %96,3 başka bir oyuna taşınamaz. Bu oranlar takılma azalmasını ölçmüyor.

## Hazırlık miktarı ve işlemci maliyeti

Aşağıdaki yöntemleri kayıtları gördükten sonra seçtik. Altı ileri yönde aynı 96’şar koşulu yeniden kullandık. Sayılar tekrarlı 576 senaryonun toplamı. İş sayısı işlem hacmini gösteriyor. Bu karşılaştırmada işlemci çevrimi ve gerçek işlemci kullanımı ölçülmedi.

| Yöntem | Başlatılan | 1–300’e yetişen | Grafik | Hesaplama | 0. kare | Geç | 300’e kadar kullanılmayan |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sabit ilk 32 | 4.932 | 3.956 | 717 | 3.239 | 64 | 48 | 864 |
| İlk 32, aynı karede grafik önce | 4.626 | 3.658 | 1.730 | 1.928 | 56 | 48 | 864 |
| Boşalan yuvaları doldur | 16.355 | 7.545 | 1.240 | 6.305 | 64 | 21 | 8.725 |
| Yalnız benzer başlangıçta devam et | 10.408 | 7.005 | 1.240 | 5.765 | 64 | 21 | 3.318 |

[Aynı karede grafiği öne alma](engine/same_frame.py) tam olarak aynı adayları, zaman sınırlarını ve yük izinlerini korudu. Gerçekleşen iş sayısı değişebiliyor, çünkü sırası gelen bir iş oyun tarafından çoktan istenmişse atlanıyor. B → D örneğinde grafikte 4 yerine 8, hesaplamada 19 yerine 15 istek yetişti. Toplam yine 23. Toplam 576 karşılaştırmada 279 kez daha fazla grafik durumu hazır oldu, 297 kez sayı aynı kaldı. Tüm türler birlikte 96 kez geriledi, 480 kez aynı kaldı. Ek 1.013 grafik durumuna karşılık 1.311 hesaplama durumu kaybedildi. Tüm istekleri eşit ağırlıkla sayınca toplam %7,53 geriledi. Grafik önceliği için engellenen bekleme süresini ayrıca ölçmek gerekli.

[Yuvaları doldurma](engine/rolling_trial.py) ilk 32 ile yetinmeyip tüketilen yerleri sıradaki adaylara açıyor. Aynı anda en fazla 32 iş tutuluyor. Önceden sahiplenildiği bildirilen, istenmiş veya eski kayıttaki zamana kadar yetişemeyecek işler atlanıyor. Bir kez başlamış çağrı durdurulmuyor. Sabit yöntemde başlatma sınırı 60. kareydi. Burada eski kayıttaki ilk kullanıma göre 300. kareye kadar devam edilebiliyor. Sabit yöntemle farkı tek başına yuva sayısına bağlayamayız.

[Benzerlik kontrolü](engine/test_opening.py) 0. kare gelene kadar sadece ilk 32 adaya bakıyor. Ardından eski ve güncel açılıştaki ortak PSO kimlikleri, birleşimin en az %75’iyse sırayı genişletiyor. İki küme de boşsa devam etmiyor. A → B ve C → D eşik üstünde, diğer dört çift altında. Bu eşik bu kayıtlar görüldükten sonra seçildi. Bir sürüm uyumluluğu veya oyun sahipliği kanıtı sağlamıyor.

Sürekli doldurmaya göre %36,36 daha az iş başladı. 300. kareye kadar kullanılmayanların sayısı %61,97 düştü. Grafik karşılama sayısı aynı kaldı, tüm türlerde %7,16 kayıp oldu. Sabit yönteme göre ise toplam %77,07 daha fazla istek yetişti ve %111,03 daha fazla iş başladı. C → D örneğinde 500 ms ve %30 yükte 24/99 yerine 57/99 istek yetişti. Bunun için 24 yerine 70 iş başladı. B → D aynı koşulda 23/99’da kaldı. [Bağımsız zaman hesabı](engine/test_rolling_trial.py) iki yöntemde de 576/576 uyuştu. Bu kontrol simülasyonun hesabını doğrular. Yeni bir oyunla bağımsız başarı sınaması hâlâ gerekli.

## İlk grafik durumlarını koruyan düzeltme

İlk 32 adayın seçimi ile sonucu puanlama aralığı iki farklı karar. ActionRoguelike’ın eski kaydında 624, 630, 662 ve 662. karelerde kullanılan dört grafik durumu yeni kayıtta sırasıyla 287, 4, 287 ve 287. karelere geldi. Yenilenen sırada 300. kare sınırını **eski kaydı tararken** uygulayınca dördü de kayboldu. 0. kare benzerliği %89,3 olmasına rağmen yeni yöntem grafik için 0/4, toplamda 22/27 verdi.

[Düzeltme](engine/rolling_trial.py) karma yöntemin ilk 32 adayını ve bunlar için 60. kareye kadarki başlatma aralığını koruyor. Yalnız ek adaylar önceki kaydın 1–300 aralığından alınıyor. Ek işler, korunan sıra tüketildikten sonra ve açılış benzerliği uygunsa devreye girebiliyor. 32 eşzamanlı yuva, tek çalışan ve yük sınırları değişmedi. Bu kararlar, açılış grubunun eksiksiz ve zamanında görülebildiği varsayımına dayanıyor.

| Korunan listenin ardından ek aday sınırı | Başlatılan | 1–300’e yetişen | Bunlardan grafik | Kullanılmayan | İyileşen koşul / 576 |
|---|---:|---:|---:|---:|---:|
| 0 | 4.932 | 3.956 | 717 | 864 | 0 |
| 8 | 4.940 | 3.964 | 717 | 864 | 8 |
| 32 | 7.700 | 5.630 | 1.125 | 1.944 | 118 |
| Kalan tüm uygun adaylar | 10.780 | 6.812 | 1.205 | 3.834 | 118 |

Tablo yalnız Ateliers-Key’in altı ileri eşleşmesini kapsıyor. 32 ek aday, sabit yönteme göre %42,32 daha çok isteği zamanında karşıladı. Başlatılan işler %56,12 arttı. 118 koşulda isabet arttı, 458 koşulda değişmedi. C → D örneğinde 24/99’dan 43/99’a, grafiklerde 4/24’ten 7/24’e çıktı. B → D’de sonuç yine 23/99. Kalan tüm adayları denemeye göre 32 sınırı %28,57 daha az iş başlattı ve %17,35 daha az isteğe yetişti.

ActionRoguelike’ın ileri yönündeki örnek dört ek aday sınırında da 26/27’ye ve 4/4 grafiğe döndü. İleri ve ters yön, altı Ateliers-Key eşleşmesi, dört sınır ve 96 ayar birlikte [3.072 karşılaştırma](engine/protected_trial.py) oluşturdu. [Son denetimde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49890002836) ilk listenin karşıladığı istek sayısı hiçbir koşulda düşmedi. Aynı örnekler sorun tespiti ve düzeltme için kullanıldığından bu bir geriye dönük test. Başlatılan ek işlerin oyunla işlemci için yarıştığı durumda oluşabilecek süre kaybı modellenmedi. Bu nedenle 32 ek adayı ürün varsayılanı yapmadık.

## Geçiş sırasında tekrar kullanılan tamponlar

[Eski karşılaştırmada](MOTOR-IKI-KAYIT.md) üç gönderim önce istenen boyutun, aynı boyutta bir tamponun hâlâ boşta olduğunu göstereceğini varsaymıştık. Bellek baskısı bu tamponu arada havuzdan çıkarabiliyor. [Yeni seçim](engine/transition_pool.h) gerçekten tutulan boyutları ve canlı baytları kontrol ediyor. Hizalama maliyeti nedeniyle eski tamponun varlığı kanıtlanamıyorsa o seçeneği atlıyor. İki kuyruk tamamlanmadan yeniden kullanım yok. Fazlalık sınırı hizalanmış ihtiyacın %25’i. Basınç sonrasında büyük tamponu bir sonraki dönüşte uzatmıyor.

İlk 4.096’şar dizide temel yöntemin gerisine düşen 6 bölge ve 4 dağınık yük örneği düzeldi. Ardından ayrı tohum aralığıyla (1.048.576–1.081.343, uçlar dahil) aynı iki üreteci çalıştırdık. Her dizide 28 gönderim var.

| Yeni yapay yük | Dizi | Temel havuz | Önceki yöntem | Yeni yöntem | Temele göre | Önceki yönteme göre |
|---|---:|---:|---:|---:|---:|---:|
| Değişken bölgeler | 32.768 | 722.667 | 586.704 | 553.962 | −%23,34 | −%5,58 |
| Dağınık boyutlar | 32.768 | 873.808 | 829.774 | 816.415 | −%6,57 | −%1,61 |

Sütunlar yeni oluşturulan tamponları sayıyor. Önceki yöntem temel havuzdan 76 dizide geri kalmıştı. Yeni yöntem 5 + 10 = 15 dizide birer fazla tampon oluşturdu. On beş tohum ham sonuçlarda yer alıyor. Yeni yöntem, bir öncekiyle doğrudan kıyaslandığında 30.660 dizide daha az, 4.566 dizide daha fazla tampon oluşturdu. Sürekli artan boyutlarda ve üç tampon boyutunun sırayla tekrarlandığı yükte fark yok.

Geçici havuzun tepe değeri bütün yöntemlerde en fazla 32 MiB. Önceki yönteme göre gönderim başına ortalama canlı alan bölgelerde %0,133 ve dağınık yükte %0,026 yükseldi. Temele göre 78 ve 196 dizide oluşturulan tamponların toplam baytı daha yüksek. 32 MiB sınırı tüm oyunun VRAM’ini, okuma tamponlarını veya sürücünün iç tahsislerini kapsamıyor.

[Windows WARP doğrulaması](engine/transition_warp.cpp) iki standart örnekle önceki yöntemde gerileyen iki örneği üçer kez, her yöntemle bir kez çalıştırdı. Dört örneğin her birinde çıktı boyutu ve içerik özeti yöntemler arasında eşleşti. Bölge 442’de temel, önceki ve yeni yöntem sırasıyla 19/20/18, dağınık 347’de 24/25/24 tampon oluşturdu. Bu kod yalnız laboratuvarın aynı tür geçici DX12 tamponlarında denendi. Oyun dokularının ömrüne müdahale etmedik.

## Gerçek shader arşivleri ve kurulum

[Dört arşivin](MOTOR-ARSIV.md) önceki incelemesinde SM6 için 3.303 vertex ve pixel programının kaynak bilgileri okunmuştu. [SM5 tarayıcısı](engine/sm5_resources.py) şimdi iki arşivdeki 908 vertex ve 1.430 pixel kaydında 21.271 kaynak bildirimi okudu. 2.338 kaydın 2.005 ayrı program özeti var. Sekiz programda UAV sınıfında yalnız `u4` kullanılıyor. Tek bildirimden `u0` varsayan aday sekizini de kaçırıyor. Shader adından veya kaynak sayısından kök imzası üretmedik. UE arşivlerinden doğrulanmış tam grafik PSO’su hâlâ sıfır.

[Epic’in ASDTool belgelerine](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) göre UE 5.8 ile gelen kaynak derlemesindeki araç Windows DX12 SM6 içindir. `-AllCompute` shader arşivlerinden hesaplama durumlarını toplar. Grafik durumları için uygun PSO kayıtları da gerekir. [Deneysel çağrı kodu](engine/epic_source.py) sürüm ve uygulama kimliklerini bağımsız bir profille karşılaştırıyor. Girdileri SHA-256 ile denetliyor, geçici dizine alıyor ve varsayılan olarak `-OneThread` ile çıkarım istiyor. Yalnız desteklenen açık v2 arşiv tabloları ve sınırlı v28/v29 kayıt biçimleri incelendi. Sonraki UE biçimlerine uyumluluk kanıtlanmadı.

Plunder Party hedefi UE 5.6.1 CL 44394996, Genome Tracker hedefi UE 5.7.4 CL 51494982. Hedef ve pişirme bilgisi birbiriyle örtüşüyor. Bu iki arşivin SM6 tablolarında sırasıyla 695 ve 815 hesaplama kimliği var. Başka projelerin altı kayıt eşleşmesi reddedildi. Çağrı sınırını yapay araçla test ettik. Gerçek ASDTool çalıştırılmadı. Bu oyunlar için SODB veya AMD’ye özel PSDB üretilmedi.

Ayrı [Windows kurulum deneyinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49888819563) AMD’nin çevrimdışı derleyicisiyle, önceki 20 kaynak durumu doğrulandıktan sonra 36 durumdan yalnız 16’sı gönderildi. Birleştirilen 72 değer eksiksiz derlemeyle aynıydı. DirectCraft++ kaynak profilinde iki doğrulanmış duruma yalnız beş durum eklendi, tekrar derleme sıfır. WARP’ta 32.768 piksel eşleşti. Ekran kartı ve sürücü özellikleri benzetildi. 32.0.32031.5009 kimliğiyle yapılan geçiş testi sürücüye kurulum veya fiziksel kartta önbellek isabeti göstermiyor.

[Ortak hazırlık testinde](engine/ownership_warp.cpp) motor önceden üstlendiği işleri bildirdiğinde toplam oluşturma çağrısı 55’ten 36’ya indi. Yardımcının bilerek geç bırakıldığı kontrolde bir ek çağrı gerekti. Motorun hangi işi üstlendiğini güvenilir biçimde bildirmediği oyunlarda bu tasarruf varsayılamaz.

## Oyunda neyi ölçebileceğiz?

[Ayrı ölçüm derlemesinde](probe/wire_spans.py) üç DX12 PSO oluşturma yolunu ve mevcut iki kaynak oluşturma yolunu temel kare sunumlarıyla eşleştirdik. 30 temel FPS’te 50 ms’yi aşan aralık yavaş sayılıyor. Üretilen kareler bu hesaba girmiyor. Ölçüm için gereken izleme yolları etkin değilse ilgili rapor oluşmuyor.

- En az 250 µs süren başarılı çağrılar bittikleri aralıkta sayılıyor. Başarısızlar ayrı. Grafik, hesaplama, akış ve kaynak sayıları ile temel kareyi sunan ve diğer iş parçacıkları ayrılıyor.
- 10 saniye veya 512 karede bir pencere kapanıyor. [Çözümleyici](measure/span_review.py) yavaş ve normal kareler içinde yalnız PSO, yalnız tahsis, ikisi birlikte ve ikisi de gözlenmeyenleri ayırıyor. Eksik veya geç yayımlanan kayıt içeren pencereleri oranlara katmıyor.
- Zorlanmış taşma testinde 64 kayıtlık alana 160.000 olay yazıldı. Okunabilen 64 kayıt ve kayıp sayılan 159.936 olayın toplamı tam. Asıl ölçüm alanı 1.024 olay. Bu stres deneyi tipik kayıp oranını göstermiyor.
- Aynı süreçteki diğer cihazlar ve modun çağrıları da sayılabilir. Bir PSO çağrısı mutlaka yeni bir shader derlendiğini göstermez. Aynı aralıktaki bir işlem de karenin neden uzadığını tek başına kanıtlamaz. Ölçüm maliyeti ve gerçek oyun davranışı fiziksel kartta sınanmadı.

[Windows testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49887200362/job/153738228410) DX12 yazılım aygıtında grafik, hesaplama ve akış yollarının üçü de iki kez bağlandı ve ayrıldı. Ayrıldıktan sonra yeni sayaç artışı olmadı. OptiScaler ve Mochizuki birlikte derlendi. Dört ortak işlevin dışa aktarımı doğrulandı. Bu sınama ticari bir oyuna bağlanmadı.

## Tekrar ve kapsam

[Araştırma dalındaki Linux işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49888819563/job/153743929175) o aşamadaki 165 birim testini ve adres/tanımsız davranış denetimli C++ sınamalarını çalıştırdı. Sabit sıra, eşit kare ve bellek deneyi satırları zaman damgası çıkarılınca yerel çıktılarla birebir örtüştü. [Windows motor işinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49888819563/job/153743928876) WARP, [ayrı kurulum işinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49888819563/job/153743928155) AMD çevrimdışı derleyicisi kullanıldı. [Ölçüm kodundaki Linux işinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49887200362/job/153738227745) 17 çözümleyici testi ve 32/32 geriye dönük kontrol geçti. [Son düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49890002836) ile motor testleri 168’e çıktı. Yeni 3.072 karşılaştırma da yerel sonuçla birebir eşleşti. Yerel ASan/UBSan denemelerinde sızıntı denetimi ortam kısıtı nedeniyle kapatıldı. GitHub Ubuntu işinde bu istisna uygulanmadı.

Aşağıdaki komutlar araştırma dalının kökünden çalışır. `--pinned-public` altı yeni kaydı ve 12 SHK girdisini sabit revizyonlarından belleğe alır. Birleşik karşılaştırma ayrıca iki eski ActionRoguelike kaydını ve dört SHK girdisini okur. Oyun dosyaları depoya eklenmedi.

```bash
python3 -I -B -m unittest discover -s asd/engine -p 'test_*.py'
python3 -I -B -m unittest discover -s asd/measure -p 'test_*.py'
g++ -std=c++20 -pthread -O2 -Wall -Wextra -Werror asd/engine/test_seed_window.cpp -o /tmp/seed-window
python3 -I -B asd/engine/third_ue.py --pinned-public
python3 -I -B asd/engine/test_rolling_trial.py --ci /tmp/seed-window
python3 -I -B asd/engine/rolling_trial.py --pinned-public
python3 -I -B asd/engine/protected_trial.py --pinned-public --pinned-public
g++ -std=c++20 -pthread -O2 -Wall -Wextra -Werror asd/engine/test_transition_pool.cpp -o /tmp/transitions
/tmp/transitions
g++ -std=c++20 -pthread -O2 -Wall -Wextra -Werror asd/probe/test_spans.cpp -o /tmp/spans
/tmp/spans > /tmp/span.log
python3 -I -B asd/measure/span_review.py /tmp/span.log
```

Arşiv denetiminde [önceki girdi düzeni](MOTOR-ARSIV.md) korunuyor. `sm5_resources.py` aynı kaynak dizinini tek parametre olarak alıyor. `epic_source.py --audit` ek olarak [üç sabitlenmiş karşı örneği](engine/cache_audit.py) kullanıyor. Windows’ta DX12 ölçümü yalnız [ayrı iş akışının](../.github/workflows/asd-probe.yml) geçici kaynak kopyasında kuruldu.

**Sonraki kabul ölçütü.** Aynı oyun sürümü ve aynı rota için hazırlıksız ve hazırlıklı ilk geçişlerde önce gerçek temel kare sayısını, 50 ms üzerindeki karelerin payını, 99. yüzdelik kare süresini ve hazırlık işlerinin işlemci maliyetini birlikte karşılaştırmak gerekiyor. Bu ölçüm olmadan bir takılma azaltma yüzdesi veya ürün paketi önermiyoruz.
