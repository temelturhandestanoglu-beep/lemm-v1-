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
