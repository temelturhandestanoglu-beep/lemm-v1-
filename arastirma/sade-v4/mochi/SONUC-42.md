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
