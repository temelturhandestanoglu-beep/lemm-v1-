# Sade V4 araştırması · Hatanın kaynağı ve derinlik onarımı

**V3 kullanımda kalıyor.** Üç güçte de karar aynı. Şu ana kadar ölçülen adayların hiçbiri kendi V3 karşılığını bütün zorunlu ölçülerde geçmedi. Yazılım deneylerinde özel lavapipe, gerçek Small ve Silver ağırlıkları ve doğrulanmış Wave32 kullanıldı. Aşağıdaki kısa hareket dizileri denetimli sentetik girdilerdir. [Altı karşılaştırma](TABLO-41.md) ve [önceki ayrıntılar](SONUC-41.md) aynı güçteki V3'e göre okunmalıdır.

| Güç | Denenen yöntem | Small sabit duvarda RGB dalgalanması | Silver | Sonuç |
|---|---|---:|---:|---|
| 1,00 | Chime | %42,83 arttı | %68,13 arttı | Hareketli kenarlardaki kayıp da inceleniyor. [Doğal tek geçiş](one/control/README.md) ayrıca ölçülüyor. |
| 2,00 | Aralık | %30,40 arttı | %31,16 arttı | İlk temiz kare iki ağda da korundu. Sonraki dalgalanma nedeniyle elendi. |
| 3,00 | Spar | %20,75 azaldı | %8,29 azaldı | Açılan yüzeyde yönlü iz %59,08 ve %8,32 arttı. Dalgalanma da %8,82 ve %19,27 arttı. |

## 3,00 · Ağ öncesi, ağ yanıtı ve son birleştirme

[Deney](stages42/README.md) arka plan açılırken aynı anda dört noktayı kaydeder. Aynı ağa şeritsiz görüntü de verilir. Yalnız tanı koşularında bu ikizden alınan yerel değerle bir aşamaya müdahale edilir. İkizi kullanan hiçbir koşul ürün adayı olamaz.

[Small kayıtları](stages42/small-3-v3.json) iki bağımsız süreçte, altışar blokta doğrulandı. Açılan yüzeyde, 2, 4 ve 6. karelerde ağa giren görüntü ikizle tam eşleştiği hâlde yanıt farkı sırasıyla 0,8715, 0,5737 ve 0,8916 RGB kodu oldu. Bu yerel uyuşmazlık en geç ağ yanıtında mevcut. Geçmiş ve ağın çevreden aldığı bilgi farklı olabilir. Diğer yuvada 1, 3, 5 ve 7. karelerde ikinci geçişin girdisinde de önceden fark var.

Üçüncü karede açılan 2.152 merkezde, her aşamanın kendi şeritsiz ikizinden ortalama mutlak RGB farkı aşağıdadır. Kare numaraları sıfırdan başlar. Son sütun, aynı geçmiş adresine yönelen hareketli nesnede müdahalesiz sonuçtan sapan piksel sayısıdır.

| Small, değiştirilen aşama | Giriş | Geçmiş görüntüsü | Ağ yanıtı | Ekran | Etkilenen ön plan |
|---|---:|---:|---:|---:|---:|
| Yok | 1,3791 | 131,2885 | 2,3869 | 2,6315 | 0 |
| Geçmiş | 1,3791 | 0,0000 | 2,2594 | 2,4204 | 1963 |
| Giriş | 0,0000 | 131,2885 | 1,2675 | 2,6778 | 2141 |
| Geçmiş ve giriş | 0,0000 | 0,0000 | 1,0406 | 2,4881 | 2090 |
| Ağ yanıtı | 1,3791 | 131,2885 | 0,0000 | 0,8044 | 24 |

Geçmişe müdahale ekran hatasını azaltırken ön planda 1.963 pikseli değiştirdi. Girişi tek başına düzeltmek ağ yanıtını ikize yaklaştırdı ancak ekran hatasını artırdı. Ağ yanıtı yerel olarak tamamen eşlense bile ekranda 0,8044 kod fark kaldı. Aşamaların etkileri toplanamaz. [Yeni deney](treatment42/README.md) geçmişi ortak adreste değiştirmeden, hareketle okunduktan sonra alıcı pikselde onarmayı sınar. Ön ve son işlem için üç özgün modül bayt düzeyinde yeniden üretildi. Yeni sürümün yüksek olası doku okuma maliyeti ayrıca engeldir.

[Bir kare geciktirilmiş Small deneyi](three/offset/small-reopen.json) ilk açılmadaki yönlü izin Spar ile yedi bölgenin yedisinde de arttığını iki zamanlamada doğruladı. İlk açılmada ortalama ek iz normal zamanlamada 0,7003, gecikmeli koşulda 0,8125 koddu. Ek başlangıç karesi geçmişi de değiştirir. Bu sınama tek başına yuva etkisini ayıramaz.

## Derinlik yolunu açmak tek başına yeterli mi?

[Kaynak denetimi](depth42/README.md) mevcut derinlik kısıtının arka planla ilgili bütün işlemleri kapatmadığını gösteriyor. Kısıtı kaldırmak birden çok işlemde değişiklik yapıyor. [Small 3,00 iki tekrar](depth42/small-survey.json) aynı V3 görüntü yöntemi ve doğru yapay derinlikle bu ayarın etkisini ölçtü. V3 dosyaları değiştirilmedi. Derinliksiz deneyler ayrı tutulur.

| 58.104 açılma örneği | Özgün ayar | Tam derinlik | Değişim |
|---|---:|---:|---:|
| Ortalama mutlak RGB hatası | 1,2883 | 1,2780 | %0,80 azaldı |
| Yönlü iz | 0,3488 | 0,3370 | %3,38 azaldı |
| Ters iz | 1,0703 | 1,1650 | %8,85 arttı |
| Ardışık farkların RMS değeri | 1,0362 | 1,0967 | %5,84 arttı |
| Hale sayısı | 616 | 828 | %34,42 arttı |

Şeritsiz ikizlerin çıktıları eşleşti. Buna karşılık hareketli deneyde açılan alanda 551 yeni renk olayı ve 478 yeni hale oluştu. 478 sayısı yeni konumlardaki olayları ölçer. Toplam hale sayısındaki net artış 212. Kısıtı topluca kaldırma yaklaşımı elendi.

## Kaynak karşılaştırması ve sınırlar

[Mochi 0.1.1 ve 0.1.2 karşılaştırması](upstream42/README.md) incelenen dört etikette aynı Interleaved kaynağını buldu. Gauss derinlik ağırlığı, B-spline dolgu ve genişleyen komşuluk için ayrı deneyler derlendi. [AMDNR incelemesi](amd42/README.md) erişilebilen tarihsel kod ile sürüm notlarını ayırır. Güncel kapalı uygulamanın aynen doğrulandığı söylenemez. Bağımsız güvenilirlik deneylerinde ayrıntı kaybı görüldü.

Eşlenmiş NVIDIA referansı, gerçek oyun görüntüleri, 30 kaynak FPS üzerine 2× üretilen kareler, fiziksel RX 9070 XT üzerinde FPS, gecikme ve mikro takılma bu ölçümlerle doğrulanamadı. Standart modellerin kayıtları OPTIMIZED modelleri kapsamaz. Yeni bir sürüm yayımlanmadı.

## İkinci ağda doğrulama ve iki kare geciken etki

[Silver aşama kaydı](stages42/silver-3-v3.json) iki bağımsız tekrarda eşleşti. İki ağın toplamı, altı deney kolunda 192 görüntü ve sıfırlamalar dahil 216 gerçek ağ değerlendirmesidir. Silver'da 2, 4 ve 6. karelerde açılan bölgede ağ girdisi ikizle eşleşti. Ağ yanıtı farkı 1,5505, 2,7497 ve 1,0741 kod oldu.

| Silver, üçüncü karede değiştirilen aşama | Giriş | Geçmiş görüntüsü | Ağ yanıtı | Ekran | Etkilenen ön plan |
|---|---:|---:|---:|---:|---:|
| Yok | 1,5587 | 127,3695 | 4,2980 | 5,4991 | 0 |
| Geçmiş | 1,5587 | 0 | 3,2367 | 3,9213 | 2.152 |
| Giriş | 0 | 127,3695 | 3,3534 | 6,0352 | 2.025 |
| Geçmiş ve giriş | 0 | 0 | 2,5947 | 4,9178 | 2.152 |
| Ağ yanıtı | 1,5587 | 127,3695 | 0 | 1,0067 | 33 |

**Ortak geçmişe yazmak güvenli görünmüyor.** İki ağda da hareket eden nesnenin kullandığı geçmiş bozulabiliyor. İkinci geçişin girişini tek başına değiştirmek iki ağda da yerel ekran hatasını artırdı. Hem geçmiş hem giriş yerel olarak eşitlendiğinde bile ağ yanıtı tümüyle eşleşmedi.

[Ayrı denetim](stageaudit42/audit42.json) ve [uzak bölge ölçümü](stageaudit42/far.json) yalnız üçüncü karedeki ham yanıtın küçük bir parçasını değiştiren koşulun yan etkilerini inceliyor. Sağdaki 128 sütun, her karede 40.960 piksel. Şeridin hiç ulaşmadığı bu bölgede hem üçüncü hem dördüncü karede son görüntü birebir aynı.

| Ağ | 5. karede değişen ağ yanıtı | 5. karede değişen ekran pikseli | Bir kodu aşanlar | 6. karede değişen ağ yanıtı | 6. karede değişen ekran pikseli |
|---|---:|---:|---:|---:|---:|
| Small | 40.946 | 21.995 | 3 | 0 | 21.841 |
| Silver | 40.949 | 23.239 | 18 | 0 | 23.066 |

Beşinci karede bu bölgenin ağ girdisi ve açık geçmişi tamamen aynı. Yerel girişlerin eşit olması tüm görüntünün eşit olduğu anlamına gelmiyor. Çevreden veya daha geniş görüntüden gelen ağ etkisi ayrıca incelenmeli. Altıncı karede o bölgenin güncel ağ yanıtı da eşit. Bu karede ekrana yazılan fark için taşınan katkılar ve son birleştirme incelenmeli. Bu sayılar farkın görünürlük derecesini veya doğrudan ghosting miktarını ölçmüyor.

## 1,00 · Small ile doğrudan tek geçişe uzaklık

[İki gerçek tekrar](one/control/small.json) aynı Small ağının tek geçişli görüntüsünü tanı hedefi olarak kullanıyor. NVIDIA eşlemesi yok. Düşük RGB RMS farkı bu hedefe yakınlığı gösteriyor.

| Bölge | V3 | Chime |
|---|---:|---:|
| Tüm görüntü | 0,6275 | 0,5446 |
| İlk temiz kare | 0 | 0,6179 |
| Birinci yuva, sonraki kareler | 0,4693 | 0,4712 |
| İkinci yuva, sonraki kareler | 0,7888 | 0,5755 |
| Yeni açılan arka plan | 0,8269 | 0,5882 |
| İç kenarlar | 0,4459 | 0,4797 |
| Hareketli konturun adımı | 2,7891 | 1,8914 |
| Sabit duvarın adımı | 0,6454 | 0,6521 |

Chime'ın tek geçişe ortalama uzaklığı %13,2 azaldı. İlk temiz kare, iç kenarlar ve sabit duvardaki hareket bunu desteklemiyor. [Tek Akış](stream42/README.md) ikinci yuvada da asıl görüntüyü ağa vermeyi ve önceki fiziksel ölçümü taşımayı sınıyor. İki SPIR-V doğrulandı. Derleme sonuçları görüntü kalitesinin kanıtı değildir.

## 2,00 · Small ile 30 karelik sahne sınavı

[Aralık ve V3 karşılaştırması](evidence/real/small-2-S0-v3-aralik.json) iki yöntemi üçer on karelik diziyle iki kez çalıştırdı. Her yöntemin iki tekrarı kendi içinde eşleşti. [S0 görüntü ve hareket kaynakları](SCENES.md) doğrulanabilen arşiv girdilerinden üretildi. Bunlar oyun içi GPU ölçümü veya 30 kaynak FPS üzerine üretilen kareler değildir. Hareketle eşlenmiş adım, mevcut efektin çıktı eksi giriş farkıyla aynı etkinin önceki kareden taşınmış değeri arasındadır. Girişin hareketle taşınmış karşılığından mutlak kanal farkları toplamı en fazla 30 kodsa o nokta sakin kabul edilir.

| Dizi | RGB adımı RMS | Renk adımı RMS | Sakin bölgelerde RGB adımı | V3 renk adımı sıfırken yeni olay |
|---|---:|---:|---:|---:|
| Witcher 3 | +%17,29 | +%31,48 | +%70,83 | 15.698 |
| Satranç | +%39,98 | +%28,89 | +%51,55 | 55.766 |
| Kar | +%39,18 | +%18,55 | +%37,79 | 12.322 |
| Tüm geçerli merkezler | +%21,00 | +%30,13 | +%57,90 | 83.786 / 671.172 |

5.116.356 geçerli piksel adımı ölçüldü. En yüksek kare RGB adımı Witcher 3 dizisinde 4. karede 4,4333 kod. V3'e göre en büyük yerel renk hata enerjisi artışı satranç dizisinde 4. karede (77,147) konumunda. Renk adımı R−G ve B−G değişimi üzerinden ölçülür. Yeni olayda en az bir bileşen bir kodu aşar.

[Etki, gölge ve kenar denetimi](sceneaudit42/small-2-S0-aralik.json) ayrı bir örneklemde 5.075.280 merkez kullandı. [V3'ün iki kaydını karşılaştırma](sceneaudit42/small-2-S0-v3.json) sıfır fark verdi. Aralık'ın etki büyüklüğü toplamda V3'ten %0,37 yüksek olduğu hâlde, V3'ün etki gösterdiği 4.845.948 merkezden 104.980'inde yarıdan az kaldı. 88.139 merkezde çıktı girdiyle eşleşti. V3'te parlaklığı en az bir kod olan 6.759 merkez bir kodun altına indi. 326.908 baskın kenar merkezinde 3.309 yeni yerel uç değer ve iki yeni ters yönlü kenar sayıldı. Bu ölçüler görsel kusur adedi olarak yorumlanamaz. Aralık'ı ilerletmek için yeterli kanıt yok.

## Sıradaki ayrıştırmalar

- [Derinlik ayrıştırması](depthsplit42/README.md) aynı Spar hesaplamasında hareket genişletmesini, karşılaştırmayı ve dolgu ağırlığını ayrı ayrı kapatıyor. Tam piramit korunuyor. İlk çalışma henüz tek başına sonuç sayılmıyor.
- [Az okumalı deney](lowtap42/README.md) iki alıcıdaki hareketin aynı geçmiş konumuna işaret etmesini arıyor. Kaynakta en çok sekiz ek doku okuması var. Ani ışık değişimindeki karşı örneği ve gerçek ağ denetimini geçmeden kabul edilemez.
- İki ağda ve üç güçte aynı işlem kaydından bağımsız biçimde doğrulanan ölçümler ayrı saklanır. Özellikle tek tekrardan veya farklı adaylardan ortak başarı sonucu çıkarılmaz.

## Ön sonuçlar · Tek aday tekrarı, kabul için kullanılamaz

Bu bölümdeki çıktılar birinci süreçte doğrulanan araştırma bulgularıdır. İkinci sürecin ve diğer modelin sonucu ayrıca gereklidir. Yüzdeler yalnız belirtildiği denetim koşulu içindir.

### 1,00 · Tek Akış

[İlk Small kaydı](stream42/small-first.json) iki kez eşleşen doğal tek geçişe karşı 0,3951 RGB RMS farkı verdi. Aynı uzaklık V3'te 0,6275 ve Chime'da 0,5446 koddu. V3'e göre %37,03 daha küçük bu fark, tek geçişe yakınlık ölçüsüdür. Genel kalite veya NVIDIA benzerliği yüzdesi değildir. İlk iki fiziksel görüntü tek geçişle eşleşti. Üçüncüde 55.557 piksel değişti, en büyük kanal farkı dört kod.

Bu koşulun şeritli ve şeritsiz kayıtlarında ilk iki çağrı da dâhil ağa verilen görüntü RGB8'e dönünce her pikselde girişle aynıydı. Her normal karedeki açık geçmişin RGB bileşenleri son ağ yanıtına eşitti. [Sayaç deneyi](seed42/README.md) üçüncü karede başlayan farkı inceliyor.

### 2,00 · Artımın yönü ve büyüklüğü

[Dönme](arc42/README.md) hesabı sentetik doğrusal değişim sırasında hatanın dalgalanmasını azalttı. Açılan yüzeyde ise ortalama hata Aralık'ın 0,298 kodundan 1,623 koda çıktı. Yanlış yüzeyden gelen artımın uzunluğunu korumak hatayı da koruyabiliyor. Bu sonuçlar sentetik ön elemeden geliyor.

### 3,00 · Dolgu yöntemleri

İlk [kısıtlı](depth42/small-fill-first.json) ve [tam derinlik](depth42/small-fillfull-first.json) süreçlerinde her yöntem Small ile hem şerit hem şeritsiz ikiz üzerinde çalıştı. Kısıtlı yolda Gauss ve genişleme ile Spar görüntüleri bayt düzeyinde aynı. [Kaynakta](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2623) tam derinlik koşulu kapalıyken derinlikli dolgu ağırlıkları kullanılmaz. Genişleme farkının sıfır olmasından o dalın hiç çalışmadığı sonucu çıkmaz. B-spline şeritli koşulda 377.851 piksel-kareyi değiştirdi, şeritsiz ikizinde sıfır fark verdi.

| Small 3,00 | Ortalama mutlak hata | Yönlü iz | Ters iz | Dalgalanma | Yeni renk | Yeni hale |
|---|---:|---:|---:|---:|---:|---:|
| V3, özgün derinlik | 1,2883 | 0,3488 | 1,0703 | 1,0362 | 0 | 0 |
| Spar, tam derinlik | 1,1234 | 0,4689 | 1,1019 | 1,1361 | 859 | 2.153 |
| Gauss, tam derinlik | 1,1019 | 0,5386 | 1,1061 | 1,1778 | 705 | 2.606 |
| B-spline, tam derinlik | 1,0562 | 0,5588 | 0,8630 | 1,1538 | 555 | 1.611 |
| Genişleme, tam derinlik | 1,0963 | 0,5486 | 1,0346 | 1,1269 | 548 | 2.532 |

Yeni renk ve hale sayımları her zaman aynı V3 karşılığına göredir. Dolgu yönteminin tek başına farkı için tam derinlikli Spar satırıyla karşılaştırılmalıdır. Tam derinlikte üç yöntem de hareketli görüntüyü değiştirdi. Üçünde de şeritsiz ikiz aynı kaldı. B-spline, tam derinlikli Spar'a göre ters izi %21,68 azalttı, yönlü izi %19,18 artırdı. Üç yöntem de yönlü iz ve dalgalanmada V3'ün gerisinde.

### Üç güç · Hareketle örnekleme sonrası alıcıda onarım

[Small ilk denemesi](treatment42/small-first.json) aynı özel ağ ön ve son işlemini her gücün kendi yöntemiyle birleştirdi. Ölçü, şeridin hiçbir karede örtemediği duvarda ardışık RGB farkının RMS değeridir. Her satırda kendi V3 karşılığı ve özgün V4 aynı model ve güçtedir. Son sütun, V3'te renk sabitken iki karşıt renk bileşeninden en az birinde bir kodu aşan olayları sayıyor.

| Güç | Yöntem | V3 | Özgün V4 | V4 ve alıcı onarımı | V3'e göre | Yeni renk olayı |
|---|---|---:|---:|---:|---:|---:|
| 1,00 | Chime | 0,4240 | 0,6057 | 0,5284 | +%24,61 | 8.627 |
| 2,00 | Aralık | 0,6621 | 0,8634 | 0,7324 | +%10,61 | 10.630 |
| 3,00 | Spar | 0,7964 | 0,6312 | 0,5837 | −%26,71 | 4.019 |

Spar 3,00 ile alıcı onarımı açılan yüzeyde mutlak hatayı 1,0986'dan 1,0476'ya düşürdü. Yönlü iz ise 0,5559'dan 0,7072'ye yükseldi. Derinliksiz V3 karşılığı 0,3495. Aynı adayın şeritsiz ikizi özgün Spar ile eşleşti. Hareketli nesnenin kendisinde özgün Spar'a göre 46.867 piksel-kare değişti. Bu sayım bir farkın varlığını gösterir, hata oranını belirlemez. Sabit yüzeydeki değişim tek başına kabul için yeterli değil.

## 1,00 · Tek geçişle aynı çıktı hareket sorununu çözüyor mu?

[Small ilk koşusu](seed42/small-first.json) iki farklı karşılaştırma gerektiriyor. Gerçek tek geçiş, aynı modelin ayrı başlatıcıda iki kez alınmış çıktısıdır. Hareket sınavı ise aynı sahnenin şeritli ve şeritsiz kayıtlarından her yöntemin kendi açılma hatasını ölçer. Doğal tek geçişin kendisi de iz bırakabilir.

| Small 1,00 | Tek geçişten RGB RMSE | Eşleşen kare | Sabit duvar RMS | Açılma MAE | Yönlü iz | Açılma dalgalanması |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,62746 | 1/8 | 0,42404 | 0,55291 | 0,17370 | 0,62263 |
| Tek Akış, iki ağ durumu | 0,39508 | 2/8 | 0,59121 | 0,58267 | 0,28257 | 0,96025 |
| Tek Akış, ortak ağ durumu | 0 | 8/8 | 0,59647 | 0,62123 | 0,28676 | 0,97298 |

[Kalite ölçümü](seed42/small-first-quality.json) ortak durum kolunda 819.200 pikselin tamamında tek geçişle aynı RGB8 değerlerini, SSIM ve çok ölçekli SSIM için 1,00 değerini verdi. [Bağımsız hareket ölçümünde](seed42/small-first-motion.json) aynı aday V3'e göre sabit duvarda %40,66, yönlü izde %65,09 ve açılan yüzeyin dalgalanmasında %56,27 geride kaldı. **Geçiş yok.** Ağın doğal tek değerlendirmesi NVIDIA referansı veya kusursuz arka plan değildir.

Sıfır tabanlı 2. karede iki kolun giriş ve geçmiş RGB16F değerleri aynıyken ağ yanıtında 102.388 piksel ayrıştı. [Gözlenen sayaçlar](seed42/README.md) ilk iki sıfırlamadan sonra iki ağ durumunda 1, 1, 2, 2, 3, 3, 4 ve ortak durumda 1, 2, 3, 4, 5, 6, 7 oldu. Ortak durum başka iç alanları da değiştirebilir. Salt sayaç etkisi henüz ayrılmadı. Her iki kolda ilk karede iki, her normal karede bir değerlendirme var. Tek çağrılı başlangıcın maliyeti bu deneyden çıkarılamaz.

## Silver · Açılma ve hareket sınavları

* **2,00** [Aralık, iki tekrar](evidence/real/silver-2-v3-aralik-stripe.json). V3'e göre açılma MAE %7,75, yönlü iz %4,48, ters iz %133,03 ve açılma dalgalanması %50,25 arttı. Ters izin ham değerleri 0,02153 ve 0,05018. En büyük mutlak gerileme 3. karede (55, 52) konumunda 27 koddu. 995 yeni renk olayı ve 2.941 yeni hale görüldü.
* **3,00** [Spar, iki zamanlama](three/offset/silver-reopen.json). İlk açılışta yedi bölgenin yedisinde yönlü iz iki zamanlamada da arttı. V3'e göre ortalama ek iz ilk düzende 1,2594, bir kare geciktirince 1,3150 kod. İkinci düzende izleyen ardışık fark altı bölgenin altısında arttı.
* **3,00** [Derinlik kısıtı, iki tekrar](depth42/silver-survey.json). Tek değişiklik tam derinlik kullanımını açmak. MAE 2,5921'den 2,5806'ya, dalgalanma 1,7440'tan 1,7339'a indi. Yönlü iz 2,6874'ten 2,8667'ye yükseldi. 574 yeni renk olayı ve 2.516 yeni hale var. Small'daki yönlü iz kazanımı Silver'a taşınmadı.

[Silver alıcı onarımı ilk koşusu](treatment42/silver-first.json) için aşağıdaki değerler yalnız sabit duvar ölçümüdür.

| Güç | V3 | Özgün V4 | Alıcı onarımı | V3'e göre | Yeni renk olayı |
|---|---:|---:|---:|---:|---:|
| 1,00 | 0,3736 | 0,6281 | 0,5681 | +%52,07 | 13.948 |
| 2,00 | 0,5838 | 0,7657 | 0,7622 | +%30,56 | 17.415 |
| 3,00 | 0,6813 | 0,6248 | 0,6389 | −%6,23 | 10.766 |

Silver 3,00'da alıcı onarımı açılmada yönlü izi özgün Spar'a göre 2,9069'dan 2,8366'ya düşürdü. V3 değeri 2,6836. Yeni hale sayısı Spar'da 1.747, onarımla 3.003. Sabit duvarda özgün Spar daha kararlı.

## Small 3,00 · Derinlik kısıtı açıkken dolgu tekrarı

[İki bağımsız koşuda](depth42/small-fill.json) [Spar'dan ayrılan pikseller](depth42/small-fill-paired.json) ölçüldü. Gaussian ve genişleyen komşuluğun sonucu şeritli ve şeritsiz görüntülerde Spar ile aynı. B-spline şeritli görüntüde 377.851 piksel-kareyi değiştirdi. Şeritsiz görüntü aynı kaldı. Spar'a göre yönlü iz %8,74 azaldı, ters iz %9,14 arttı. B-spline'ın yönlü izi 0,5088 ve V3'ünki 0,3488. Tam derinlik ve derinliksiz sınamalar ayrı değerlendirilir.

## 3,00 · Derinlik ve dolgu karşılaştırması

[Small iki tekrar](depth42/small-fillfull.json) ile [üç dolgunun tek tek denetimi](depth42/small-fillfull-paired.json) tamamlandı. [Değişim tablosu](depth42/small-cross.json) özgün ve tam derinlik koşullarında aynı V3 görüntülerini, aynı R32F kılavuzu ve her yöntem için aynı shader kimliklerini denetler. Her satır tek bir yöntemdir. İşaretler aynı V3'e göredir. Son sütun yüzeyin ilk göründüğü yedi bölgeden kaçında yönlü izin arttığını gösterir.

| Tam derinlikli yöntem | Sabit duvar | Açılma MAE | Yönlü iz | Ters iz | Dalgalanma | İlk açılma |
|---|---:|---:|---:|---:|---:|---:|
| Spar | −%22,89 | −%12,80 | +%34,42 | +%2,96 | +%9,64 | 6/7 |
| Gaussian | −%22,19 | −%14,47 | +%54,42 | +%3,35 | +%13,67 | 6/7 |
| B-spline | −%19,00 | −%18,02 | +%60,20 | −%19,37 | +%11,34 | 6/7 |
| Genişleyen komşuluk | −%28,63 | −%14,90 | +%57,28 | −%3,33 | +%8,75 | 7/7 |

Gaussian'ın ilk açılışta en büyük ek izi 5. karede ortalama 2,2726 koddu. Üç dolgu da tam derinlikli Spar'ın yönlü izini artırdı. Çizgilerin kaybolduğu yeni komşu çiftleri de ölçüldü. Ortalama RGB hatasındaki düşüş ile bu kayıplar birlikte değerlendirilmelidir. [Ayrıştırma başlatıcısında](depthsplit42/README.md) ilk kare denetimi başarısız oldu. İlgili denemeye puan verilmedi.

[İki yuva denetimi](contract42/README.md) V3'te son ikinci geçiş girdisinin sonraki ilk geçişin geçmişini büyük ölçüde açıkladığını gösterdi. Yeni açılan 6.456 merkezde Small 17, Silver 200 merkez ayrıştı. En büyük fark 0,124512 RGB koduydu. Birbirine bu kadar benzeyen iki tampon da önplan içeriyor olabilir. İkinci yuvada aynı eşitlik varsayılamaz. Bu denetim V4'ün kendi geçmişini kanıtlamaz.

[Small alıcı onarımı](treatment42/small-pilot.json) iki kez aynı sonuçları verdi. [3,00 tam karşılaştırmada](treatment42/small-3-score.json) yönlü iz V3'te 0,3495, Spar'da 0,5559, onarımla 0,7072. Bu yöntemin göreli sabit duvar kazancı kabul için yeterli değil.

## 1,00 · Silver doğal kontrolü

[Silver tek geçişi](one/control/silver.json) iki ayrı süreçte aynı sekiz kareyi verdi. Her süreçte sekiz çağrı ve yedi geçmiş tüketimi kaydedildi. Bu doğal hedefe göre RMSE V3'te 0,63408, Chime'da 0,71259, [iki ağ durumlu Tek Akış'ın ilk koşusunda](stream42/silver-first.json) 0,49674. Sonuncusu ilk iki karede birebir eşleşti. 2. karede 62.541 piksel ayrıştı. Aynı ölçümde giriş her karede RGB8 olarak kaynağa, geçmiş her normal karede bir önceki ağ yanıtına RGB16F olarak eşit. [Sayaç müdahalesi](sync42/README.md) üç gücün her biri için ağ kimliğini ve sayacı ayrı sınamak üzere derlendi.

## Tekrar denetimi · Small 1,00 ve 2,00

**1,00**. [İkinci Tek Akış deneyi](seed42/small-repeated.json) ve [iki bağımsız tek geçiş kontrolü](seed42/small-paired.json) önceki birebir eşleşmeyi doğruladı. [Renk ve yapı](seed42/small-paired-quality.json) ile [hareket sınavı](seed42/small-paired-motion.json) için yukarıdaki ilk koşu tablosundaki sonuçlar ikinci koşuda da aynı. İki kimlikli kol ayrıca [farklı bir kayıt başlatıcısıyla](stream42/small-compared.json) doğrulandı. Tek geçiş hedefi ile sabit duvar kararlılığı çatışıyor. Ortak durum 33.385 yeni duvar renk olayı, açılmada 2.139 yeni renk olayı ve 344 yeni hale oluşturdu.

| Small 1,00 | Sabit duvar RMS | Açılma MAE | Yönlü iz | Ters iz | Dalgalanma | Toplam hale |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,4240 | 0,5529 | 0,1737 | 0,5219 | 0,6226 | 3 |
| [Chime](evidence/real/small-1-v3-chime-stripe.json) | 0,6057 | 0,5941 | 0,3007 | 0,4862 | 0,9268 | 255 |
| [Chime ve alıcı onarımı](treatment42/small-1-score.json) | 0,5284 | 0,5707 | 0,3429 | 0,4536 | 0,9152 | 169 |

İki kez doğrulanan alıcı onarımı Chime'a göre toplam hale sayısını düşürdü, ancak yönlü izi artırdı. V3'te yalnız üç hale olduğu için yüzdeler yerine sayılar verilmiştir. Üç yöntem de kendi şeritsiz ikizine göre ölçüldü.

**2,00**. [Small derinlik kısıtı deneyi](depth42/small-mid.json) iki kez doğrulandı. V3'ün görüntü hesabıyla yalnız derinlik politikasını değiştiren tanı koşuludur. Sabit duvardaki dalgalanma 0,66213'ten 0,63252'ye, yönlü iz 0,35107'den 0,30739'a, renk bileşenlerinin RMS hatası 1,66118'den 1,58077'ye düştü. Açılan yüzeyde ters iz %16,86, ardışık fark %3,01 ve MAE %0,76 arttı. Toplam hale 408'den 378'e indi fakat daha önce bulunmayan 224 konumda hale görüldü. 412 yeni renk olayı, 220 yeni kayıp kenar çifti ve 16 yeni yön değişimi sayıldı. En büyük ek mutlak RGB hatası ilk açılışta 1. karede (38, 154) konumunda 4 koddu. Kısıtı genel olarak kaldırmak elendi. Hareket, karşılaştırma ve onarım kararlarını ayrı incelemek gerekiyor.

## Silver · İki tekrar ve dolgu ön sonucu

[İki süreçte aynı sonuç](treatment42/silver-pilot.json) alınan üç güçteki alıcı onarımında, her süreçte altı blok ve 54 değerlendirme, her blokta yedi geçmiş tüketimi doğrulandı. Bütün hareketli görüntülerin eşleştirilmesi için 1,00'ın özgün şeritsiz kontrolleri ayrıca gerekiyor.

**2,00**. [Açılma sınavında](treatment42/silver-2-score.json) Aralık'a alıcıda geçmiş düzeltmesi eklemek ortalama hatayı 2,5144'ten 2,4934'e indirdi. Yönlü iz 2,7484'ten 2,8784'e çıktı. V3'e göre ortalama hata %6,85, yönlü iz %9,42, ters iz %43,78 ve dalgalanma %43,65 daha yüksek. Yeni hale sayısı 3.531, yeni renk olayı 1.019. En büyük ek mutlak hata 3. karede (55, 81) konumunda 26 kod. Etki RMS değeri 5,1834, V3'te 4,9438. Güçlü etki, hatalı yön ve zamanlamayı telafi etmiyor.

**3,00**. [Açılma sınavı](treatment42/silver-3-score.json) ilk koşudaki 2,8366 yönlü iz ve 3.003 yeni haleyi doğruladı. [Derinlik kısıtı açıkken dolgu ilk koşusunda](depth42/silver-fill-first.json) Spar'a göre Gaussian ve genişleyen komşulukta fark bulunmadı. B-spline ile hareketli 428.953 piksel-kare değişti. Yönlü iz 2,9107'den 2,8835'e indi. V3 karşılığı 2,6874. Yeni renk olayları Spar'da 484, B-spline'da 757. Bu ayrı bir deneydir, tekrarı bekleniyor.

**Maliyet**. [Daha az örnekli onarımın](lowtap42/README.md) gerekli alt grup işlemleri [özel sürücüde ölçüldü](lowtap42/probe42/result.json). 260 adet 64 çağrılı iş grubunda 520 adet 32 şeritli alt grup, toplam 16.640 şerit ve 8.397 etkin şerit iki bağımsız süreçte doğrulandı. Bu kontrol yeni onarımın görüntü veya performans sınavını karşılamaz. Sürücü özel kopya, fiziksel RX 9070 XT ölçümü yok.

## Üç güç · Kalıcı etki mi azaldı, değişkenlik mi?

[Small](treatment42/small-paired-event.json) ve [Silver](treatment42/silver-paired-event.json) için her güçte iki işlemde de aynı ağ ve sahne çıktıları doğrulandı. [Yeni ölçüm](contrast42/README.md) hiç örtülmeyen 80.080 pikselin her birinde görüntü ile giriş arasındaki farkı, sekiz karelik ortalama ve o ortalama etrafındaki değişim olarak ayırıyor. Ardışık kare farkı özgün sınavda ayrıca korunuyor.

**3,00'da sabit etki de zayıfladı.** Spar'ın sabit bileşeni V3'e göre Small'da %28,60, Silver'da %24,04 küçük. Alıcı onarımı ile toplam düşüş sırasıyla %31,62 ve %26,72. Aynı bölgede onarımlı 3,00'ın sabit bileşeni onarımlı 2,00'ın bile altına indi. Bu dar sahnede daha az titreşimi tek başına kazanım saymıyoruz. Renk ve parlaklık etkisi iki modelde aynı oranda değişmediği için genel bir güç çarpanı uygulamadık.

[Silver iki durumlu Tek Akış](stream42/silver-stream.json) için ayrı kayıt başlatıcısı da ikinci kez aynı çıktıyı ve aynı ağ girişlerini üretti. Bu, sayaç müdahalesi veya tek ortak durum deneyiyle karıştırılmamalıdır.

## Sabit 1,00 · Gerçek tek geçiş kendi başına yeterli mi?

[Small](seed42/small-direct-wall.json) ve [Silver](seed42/silver-direct-wall.json) için bağımsız başlatıcıdaki gerçek doğal tek geçişler iki kez aynı RGBA8 çıkışını verdi. Her sekiz karelik koşuda sekiz komut zinciri ve yedi geçmiş tüketimi var. Aynı şeritli sahnede, her iki modelin de kendi V3 1,00 gösterimi daha az dalgalandı.

| Doğrudan ağ | V3 sabit duvar adımı | Tek geçiş | Fark | Renk adımı değişimi | Yeni renk olayı |
|---|---:|---:|---:|---:|---:|
| Small | 0,42404 | 0,59647 | +%40,66 | +%42,57 | 33.385 |
| Silver | 0,37357 | 0,59466 | +%59,18 | +%63,60 | 21.523 |

[Silver ortak kimlik ilk koşusu](seed42/silver-first.json) da [819.200 pikselde tam eşleşme](seed42/silver-first-quality.json) verdi. Ayrı kimliklerle karşılaştırıldığında 2. karede her iki giriş de aynı, fakat ağ yanıtının 102.391 pikseli farklı. Ortak kimlik deneyinin Silver tekrarı ayrı kanıttır. Yukarıdaki duvar değerleri iki kez çalıştırılan **doğrudan** ağa aittir. Hedefe tam eşleşme ile V3 dalgalanma koşulunun birlikte sağlanamadığı bu sahnede, gerçek ölçümü koruyan ayrıca bir gösterim hesabı gerekecek. Aynı ağın doğrudan çıkışını NVIDIA olarak adlandırmıyoruz.
