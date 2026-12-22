# Gerçek 2 Geçiş tahmini · Eski büyük Mochi ağı

22 Aralık 2026 · Lemmylevni 2.1.17 Ekstrapolasyon · [Ağırlıklar testten önce sabitlendi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f73c8049da459ac5bf1979382e046ff01d171fdf)

Bu dizin özgün `dlssnr.bin` ile yeniden eğitilen modelleri içerir. [Üst dizindeki ilk deney](../README.md) Small FP8 ağıyla yapılmıştı. İki deneyin girdileri ve hedefleri farklıdır. Aşağıdaki tablolarda eski parametreleri de **aynı büyük ağın P1 ve P2 çıktılarıyla** ölçtük. Böylece öğretmeni değiştirmenin etkisini, tekrar eğitimden gelen farkla karıştırmıyoruz.

**Witcher 3, World at War, satranç, uzay istasyonu ve karlı dağ** eğitimde, doğrulamada veya burada yayımlanan ölçümlerde kullanılmadı. Bu beş kaynaktan gelmiş bir sonuç açıklamıyoruz.

**Karar**  
Ortak sınava yeni tek katsayı, 57 parametreli RGB kazancı, doğrulamada seçilen 307 parametreli öğrenci ve düz iki kat kontrolü birlikte girmeli. Hareket ve maliyeti birlikte düşününce ilk inceleyeceğim yeni aday 57 parametreli model. Eski Small katsayısı ile eski 57'lik model de yararlı kontroller. Bazı büyük ağ denemelerinde daha iyi sonuç verdiler. Tek geçiş hızında Gerçek 2 kalitesi henüz doğrulanmadı.

## Claude ile ortak sınav

[apply.py](../apply.py) yalnız `src` ve `p1` dizilerini okur. İkisi de aynı kareden, ağın SDR renk uzayında, RGB sıralı, 0–1 aralığında float32 olmalı. H×W×3 ve T×H×W×3 desteklenir. Bu komutlar araştırma dizininden çalışır. Sabit tahminler için yalnız NumPy gerekir.

```bash
cd arastirma/ikinci-gecis-ogrenci
python apply.py pair.npz predictions.npz --silver
python apply.py pair.npz all.npz --silver --all-models
```

İlk komutun dört çıktısı aşağıda yer alıyor. İkincisi diğer iki genişliği, P1, Edit Strength ve Ekstrapolasyon kontrollerini de ekler. Çıktı dosyası üzerine yazılmaz. `--silver` verilmezse geriye dönük uyum için Small parametreleri yüklenir.

| Çıktı | Sabit işlem | Ek maliyetin kaynağı |
|---|---|---|
| `scalar` | P1 + 0,676693857 × (P1 − girdi) | Eğitimden tek sayı, piksel başına üç kanala ortak |
| `adaptive` | Her pikselde tek RGB katsayısı, 0,45–1,10 | 5 → 8 → 1, 57 parametre, 48 çarp-topla |
| `student` | Doğrulamada seçilen `m15x16`, 1 ve 4 piksel uzaktaki komşularla ek RGB düzeltmesi | 15 → 16 → 3, 307 parametre, 288 çarp-topla ve komşu okumaları |
| `double_delta` | P1 + (P1 − girdi) | Eğitimsiz kontrol |

Sınavı kendi puanlayıcısında yapacak kişi, aynı dizinden Python ile doğrudan `from suite import candidates` ve ardından `methods = candidates()` çağırabilir. Her yöntem tek bir kareyi `methods["student"](src, p1)` biçiminde alır. P2 yalnız hakeme verilir. Aynı kareler, öğretmen dosyası, geçmiş ısınması, hareket, kırpma ve çıkış aşaması kullanılmalı. Her kodun çıktısı sahneler arasında ayrı ayrı izlenmeli. Sınav karesine göre en iyi yöntemi seçmek sonucu şişirir.

Yedek puanlayıcı [suite.py](../suite.py) doğrudan büyük ağ için sabitlenmiş yöntemleri çağırır. Tek klasörde `witcher3.npz`, `waw.npz`, `chess.npz`, `station.npz` ve `snow.npz` bekler. Her biri aynı şekle sahip `src`, `p1` ve `p2` dizilerini içerir.

```bash
python suite.py private_five --threshold 2 > private_scores.json
```

Burada 2 örnek eşiktir. Puanlayıcı, en az bir kanalın mutlak hatası eşikten **büyük** olan pikselleri sayar. Ayrıca kaynak bazında ve bütün pikselleri birlikte kullanarak PSNR ile MAE hesaplar, girdi üçlülerinin özetlerini yazar. Bu oran insan algısı testi değildir. Ortak puanlama farklı bir eşik, parlaklık ölçütü veya maske kullanıyorsa tüm adayları aynı dış puanlayıcıya verin. Beş sınav dosyasını veya tahmin görüntülerini herkese açık depoya yüklemek gerekmez.

## Öğretmen ve eğitimin denetimi

- Özgün `CC_SILVER_AARDWOLD` FP8 ağı, 147.756.560 bayt, 599 kayıt. SHA-256 özeti `2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd`. [Native plan](../../../third_party/mochizuki/windows/src/core/nr_native_plan_data_cc_silver_aardwold.hpp) ile [denetim](../test_silver_plan.py) 152 katman kaydını, 71 bloğu, atlama bağlantılarını ve 62 işaretli pencere kaydırmasını kontrol eder. Geçmiş karışım katsayısı 0,73974609375.
- P1 girdiyi, P2 aynı karede P1'i işler. İki geçişin geçmişleri ayrı, kare içi gürültü tohumu aynıdır. Öğrenci P2 sonucuna ve geçmişine erişemez. Tahmini sonraki P1'e geri beslemez. CPU hesabı orijinal ağırlıkları kullanır. FP32 toplama, FP8 ve yarım hassasiyet yuvarlaması donanımın yaklaşık karşılığıdır. Oyundaki hızlandırılmış modelin veya INT4 katmanlarının birebir sonucu doğrulanmadı.
- Eğitimde kahve, tuğla, kameraman, çim, çakıl, motosiklet, histoloji ve sayfa görüntülerinin dörder çeşidi ile sekiz yapay geometri karesi kullanıldı. 40 kareden 30.720 adet 4×4 yama, toplam 491.520 piksel örneği alındı. Doğrulama iki kedi ve iki madeni para görüntüsünden oluştu. Çeşitler bağımsız kaynak sayılmaz.
- [Eğitim betiği](../train_large.py) beklenen görüntüleri yeniden üretir, dosya adını, piksel eşitliğini ve öğretmen kimliğini kontrol eder. [Kayıt](protocol.json) P1 ve P2 dahil her üçlünün ve çıktıların özetlerini içerir. Eğitim iki defa çalıştırıldı. Kayıt dahil 10 çıktı bayt düzeyinde eşleşti. Eski Small öğretmeninin kahve örneğindeki P1 ve P2 sonuçları yeniden üretildi ve ikisi de önceki kayıtla aynı çıktı.
- Öğrenci modelleri aynı kurallarla sıfırdan eğitildi. Tek katsayı, ikinci farkın ilk farka oranlarının ağırlıklı medyanıdır. 57 parametreli model bu yeni katsayıdan başlar. Diğer üç ağ için [doğrulama puanları](fit.json) sırasıyla 123 parametrede 1,3802, 307 parametrede 1,3575 ve 611 parametrede 1,4128 oldu. En iyinin %1 yakınında en az işlem yapan ağ seçildi. Testten sonra bu seçim değişmedi.

## İlk sekiz sabit görüntü

Dört kaynak kullanıldı. Retina ve yazı örnekleri ile depodaki Banishers ve Upsidedown görüntülerinden ikişer 320×320 örnek üretildi. Aşağıdaki PSNR, tüm RGB hatalarının karelerinin ortalamasından hesaplanır. Ham sonuçlardaki `avg.psnr_db` görüntü başına dB değerlerinin ortalamasıdır. Özellikle zor örnekler olduğunda bu iki değer farklı çıkar. MAE, RGB kanallarının 0–255 ölçeğindeki ortalama mutlak hatasıdır. RGB sapması, her görüntü ve kanal için işaretli ortalama hatanın mutlak değerlerinin ortalamasıdır.

| Yöntem | MAE ↓ | Toplu PSNR ↑ | Maks. RGB hatası > 2 ↓ | RGB sapması ↓ |
|---|---:|---:|---:|---:|
| Gerçek 1 | 3,519 | 34,06 dB | %73,07 | 2,067 |
| Edit Strength 2 | 2,102 | 37,22 dB | %62,55 | 1,323 |
| Ekstrapolasyon 2 | 1,840 | 39,51 dB | %55,93 | 1,044 |
| Düz iki kat | 1,723 | 39,30 dB | %53,99 | 1,032 |
| Tek katsayı | 1,548 | 40,59 dB | %47,38 | 0,960 |
| Ortak RGB kazancı, 57 | 1,544 | 40,53 dB | %47,46 | 0,912 |
| Piksel modeli, 123 | 1,529 | 40,37 dB | %47,26 | 0,911 |
| Seçilen komşulu model, 307 | 1,618 | 39,99 dB | %49,78 | 0,957 |
| Geniş komşulu model, 611 | 1,770 | 39,12 dB | %52,68 | 1,027 |
| Small'dan eski tek katsayı | 1,479 | 40,71 dB | %49,69 | 0,894 |
| Small'dan eski 57 | 1,561 | 40,50 dB | %49,75 | 0,959 |
| Small'dan eski 123 | 1,652 | 39,70 dB | %49,86 | 0,958 |
| Small'dan eski 307 | 1,693 | 39,89 dB | %50,95 | 1,133 |
| Small'dan eski 611 | 1,711 | 39,59 dB | %50,19 | 0,993 |

**Yeniden eğitimin etkisi mimariye bağlı.** 123 parametreli ağ aynı büyük referans üzerindeki MAE'yi yaklaşık %7,4, 307 parametreli ağ %4,4 azalttı. Yeni tek katsayı eşik üstü piksel sayısını azalttı fakat ortalama hatası eski katsayının üstünde kaldı. 611 parametreli ağın hatası da arttı. Aynı kaynakta bile sonuç değişebiliyor. Banishers'ın ilk kesitinde düz iki kat 1,56 ve yeni katsayı 2,37 hata verirken ikinci kesitte sırasıyla 2,41 ve 2,04 verdi.

**Renk ve geniş alanlar.** 307 parametreli modelde toplam karesel hatanın %29,2'si kare başına ortalama RGB farkına, %75,6'sı 16×16 blokların ortalama RGB farkına karşılık geliyor. İlk oran ikincinin içindedir. Blok ortalaması tonun yanında yumuşak gölgeleri ve bölgesel renk farklarını da içerir. Bu ölçüm doku hatasını bütünüyle açıklamaz. Düşük çözünürlüklü ikinci geçiş denenmedi.

**Oyun ekran görüntülerini ayırınca** sekiz örneğin dördü kalıyor. Düz iki katın MAE'si 2,187, yeni 57 parametreli ağın 2,201 ve eski tek katsayının 2,103. Yeni 57'lik ağın toplu PSNR'si düz iki kata göre 37,53'ten 38,32 dB'ye yükselirken RGB sapması 1,122'den 1,224'e çıkıyor. Bu dört örnek iki kaynakla sınırlı. Renklerin her sahnede korunduğunu söylemek için yeterli kanıt yok.

## Hareket ve geçmiş

Bir nesnenin olduğu ve olmadığı iki tekrar karşılaştırıldı. Açılan yüzeydeki girdi her iki tekrarda da aynı. Ölçü, öğrencinin iki tekrar arasında ürettiği farktan gerçek ikinci geçişin o tekrarlarda ürettiği fark çıkarıldıktan sonra mutlak değer alıyor. Sonucun sıfıra yaklaşması, geçmişe verilen tepkinin P2'ye yaklaştığını gösterir. Bu sayı gözle algılanan iz yüzdesi veya iz süresi değildir.

Disk deneyinde 14'er karelik iki tekrar, ayrıntılı arka plan ve sabit nişangâhta 12'şer karelik üç tekrar kullanıldı. Disk kaybolduktan sonraki sekiz karede eski konumun tamamı izlendi. Diğer ikisinde yalnız yeni açılan alanlar ölçüldü. Yavaş hareket için 1.639, dönüş için 35.630 piksel-kare örneği var. Hareket yapay, hareket alanı biliniyor.

| Yöntem | Kaybolan disk ↓ | Yavaş hareket ↓ | Ters dönüş ↓ |
|---|---:|---:|---:|
| Gerçek 1 | 0,383 | 8,524 | 2,778 |
| Düz iki kat | 0,383 | 9,206 | 2,619 |
| Ekstrapolasyon 2 | 0,357 | 6,839 | 2,587 |
| Yeni tek katsayı | 0,364 | 6,823 | 2,532 |
| Yeni 57 | 0,361 | 6,322 | 2,498 |
| Yeni 123 | 0,358 | 6,908 | 2,521 |
| Yeni 307 | 0,353 | 6,736 | 2,542 |
| Yeni 611 | 0,354 | 6,986 | 2,541 |
| Small'dan eski 57 | 0,372 | 5,946 | 2,495 |

Yavaş harekette yeni 57'lik modelin eşleştirilmiş hatası düz iki katın %31,3 altında. Dönüşte kazanç %4,6. Eski 57'lik model iki harekette de biraz daha düşük hata verdi. Disk testinde yeni 307 geçmiş farkına en yakın sonucu verse de açılan yüzeyde doğrudan P2'ye olan toplam hatası 0,654, düz iki katınki 0,412. Hareketin yalnız tek bir ölçütüne göre seçim yapmak yanıltıcı olur. Ortak Hızlı bu koşuda ölçülmedi.

**Neden birebir eşleşme zor?** Bir ek deneyde aynı P1, aynı hareket ve aynı tohum korunarak yalnız P2'nin geçmişi değiştirildi. Hedef görüntüler arasındaki ortalama fark kare genelinde 0,904, maskede 0,444 ve tek kanaldaki en yüksek fark 5,479 kod çıktı. İki durum eşit ağırlıktaysa ikisine aynı cevabı veren bir tahmincinin bu maskede ortalama hatası en az 0,222 koddur. Bu yapay müdahale tek kareden çıkarılamayan bilgi olduğunu gösteriyor. Gerçek oyundaki ortalama hata için bir alt sınır sağlamıyor.

## Ek dört kaynak ve çözünürlük

Portre, Ay, at ve renk paletini aynı kadrajlarla 320×320 ve 640×640 işledik. İki boyut aynı dört kaynağa ait. İlk sekiz örnek bu tabloda yer almıyor.

| Yöntem | 320 MAE ↓ | 320 PSNR ↑ | 640 MAE ↓ | 640 PSNR ↑ |
|---|---:|---:|---:|---:|
| Gerçek 1 | 3,919 | 31,07 dB | 5,778 | 28,41 dB |
| Düz iki kat | 2,208 | 36,52 dB | 2,737 | 33,61 dB |
| Yeni tek katsayı | 1,748 | 38,44 dB | 2,330 | 34,22 dB |
| Yeni 57 | 1,772 | 38,57 dB | 2,230 | 34,30 dB |
| Yeni 123 | 1,986 | 37,90 dB | 2,661 | 33,69 dB |
| Yeni 307 | 2,007 | 38,11 dB | 2,590 | 34,01 dB |
| Yeni 611 | 2,092 | 37,61 dB | 2,679 | 33,69 dB |
| Small'dan eski 57 | 1,958 | 37,03 dB | 2,499 | 33,47 dB |
| Small'dan eski tek katsayı | 1,774 | 38,47 dB | 2,226 | 34,47 dB |

640 boyutunda yeni 57 parametreli ağ eski 57'ye göre MAE'yi %10,8, düz iki kata göre %18,5 azaltıyor. Eski tek katsayı, yeni 57 ile neredeyse aynı MAE'yi verdi. Aynı dört görüntüde 2 kodu aşan piksel oranı eski katsayıda %39,82, yeni 57'de %36,77. Portre tek başına sonucu ciddi biçimde etkiliyor. 640 boyutunda yeni 57'nin portredeki hatası 6,286 iken Ay'da 0,613. Bu deneyden oyunların geneline bir başarı yüzdesi çıkarılamaz.

## Hesap maliyeti ve sınırlar

Her yöntem gerçek NR'yi bir defa çalıştırıp kaynak ve P1 üzerinde ek bir hesap yapıyor. Üç [Vulkan shader'ı](vulkan.json) SwiftShader üzerinde 1×1, 135×77, 320×320, 2560×1440 ve 3840×2160 çözünürlüklerinde çalıştırıldı. 15 karşılaştırmada alfa kanalı korundu, NumPy'ye göre en yüksek RGB farkı 0,000107 kodun altında kaldı. 4K doğrulaması sentetik girişlerle yalnız öğrenci hesabını kapsıyor.

CPU'da 320×320 boyutta, ısınma sonrası her aşama için 16 ölçümün ortanca süresi aşağıda. Öğrenci sürelerine ilk geçiş dahil değildir.

| Aşama | CPU süresi |
|---|---:|
| İlk büyük ağ çağrısı | 1.391,71 ms |
| Gerçek ikinci çağrı | 1.377,99 ms |
| Tek katsayı | 0,43 ms |
| Seçilen 307 parametreli ağ | 14,71 ms |
| Ortak RGB kazancı, 57 parametre | 25,55 ms |

NumPy'de 57 parametreli model daha az çarp-toplama rağmen 307'den yavaştı. Özellik çıkarma ve dizi işlemleri de süreye giriyor. Bu sıralama shader maliyetini göstermez. RX 9070 XT, hızlandırılmış büyük model, gerçek oyun akışı, HDR, FG, giriş gecikmesi, VRAM ve FPS ölçülmedi. Test ortamında 33 otomatik kontrol geçti.

## Tekrar çalıştırma

[Ortam sürümleri ve Vulkan gereksinimleri](../REPRODUCE.md) önceki deneyle aynı. `NR_BIG`, kurulumdaki `dlssnr-amd/dlssnr.bin` dosyasının tam yoludur. Aşağıdaki komutlar depo kökünden başlar. `train_large.py` ağırlıkları ayrı klasöre yazar. Değerlendirme ve shader testleri bu daldaki sabit `large/` kopyasını okur. Eğitim tekrarından sonra özetlerin eşleştiğini kontrol edin.

```bash
cd arastirma/ikinci-gecis-ogrenci
export OPENBLAS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q
mkdir -p local/silver/fit
python dataset.py "$NR_BIG" local/silver --split train --silver
python dataset.py "$NR_BIG" local/silver --split valid --silver
python train_large.py local/silver local/silver/fit
cmp local/silver/fit/protocol.json large/protocol.json
python dataset.py "$NR_BIG" local/silver --split test --silver
python dataset.py "$NR_BIG" local/silver --split motion --silver
python score.py local/silver local/silver/results.json --silver
python motion_stress.py "$NR_BIG" ../.. local/silver/stress.json --silver
python extra.py "$NR_BIG" local/silver local/silver/extra.json --silver
python summarize_large.py local/silver > local/silver/summary.json
python bench.py "$NR_BIG" local/silver local/silver/cpu.json --silver
python vulkan_test.py local/silver/vulkan.json --silver
```

[Tüm özetler](summary.json) · [Sabit görüntüler ve disk](results.json) · [Hareket ve HUD](stress.json) · [Ek kaynaklar ve geçmiş](extra.json) · [CPU süreleri](cpu.json) · [Vulkan karşılaştırması](vulkan.json)

Bu araştırma ürünün çalışmasını değiştirmiyor. Eğitim görüntüleri, oyun kareleri, özel üçlüler ve özgün NR ağırlıkları kayda eklenmedi.
