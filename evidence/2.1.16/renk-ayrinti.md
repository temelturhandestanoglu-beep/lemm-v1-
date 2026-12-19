# 2.1.16 · SDR renk korumasında ayrıntı testi

**19 Aralık 2026** · Yeni eşleme varsayılan olarak kapalı. İnce bir basamağı bile silen veya düz bir yüzeye çizgi ekleyen iki yerel yöntemi eledik. Kalan yöntemin koruduğu özellik, renk adımına giren resimdeki **tüm piksel çiftleri arasındaki işaretli R, G ve B farkları**. Bu özellik, çıkışın 8 veya 10 bit SDR kod değerlerinde tanımlı. Alfa NR yanıtından gelir.

### Ne zaman görülebilir?

Örneğin NR bütün sahnede kırmızıyı 3 ila 8 kod eksik üretiyorsa %100 güçte her kırmızı değere 3 eklenebilir. Tek bir pikselin bile kırmızısı zaten doğruysa yeşil ve mavi ayrıca değerlendirilir, kırmızıya dokunulmaz. Bir HUD yazısı veya siyah şerit üç kanalı da durdurabilir. **Karma bir oyun sahnesinde hiç düzeltme olmaması olası.** Bu yapay sahnelerden gerçek oyunlar için bir iyileşme yüzdesi çıkarılamaz.

Önceki yerel yaklaşım aynı 4K karma örnekte ortalama mutlak kanal hatasını 3,307'den 0,341'e indirdi. Ancak piksellerin %0,465'inde hata arttı. Tek noktada kötüleşme 7 koda ulaştı. [Önceki ölçümde](performans.md) bu kayıp görüldüğü için yaklaşım devreden çıkarıldı.

### Yöntem

[GoruntuKoruma.h](../../OptiScaler/dlssnr/amd/GoruntuKoruma.h) içinde Grid, kaynak oyun karesi ile renk adımına gelen sonucu tüm piksellerde karşılaştırır. Kaynakta karanlık dokular ve tek piksellik çizgiler de hesaba katılır. 32×32 parçalar yalnız hesaplama içindir. Komşu renkler karıştırılmaz. Cells bütün parçaların alt ve üst sınırlarını tek kare için birleştirir. MatchApply her kanala aynı kanaldaki bütün pikseller için ortak düzeltmeyi uygular.

Her kanalda kaynak F, giriş A, fark d = F − A olsun. Güç 0 ile 1 arasındadır.

```text
ortak = max(0, min(d)) + min(0, max(d))
adım = roundEven(ortak × güç)
çıktı = A + adım
```

Adım her piksel için 0 ile d arasındadır. Dolayısıyla kanal hatası artmaz, kaynak aşılmaz, kırpma gerekmez. İki pikselin farkı alınırken ortak adım birbirini götürür. Yuvarlama her pikselde tekrarlanmadan önce adım için bir kez yapılır. Aksi takdirde yarım kodluk bir düzeltme yan yana iki değeri eşitleyebilir. Bir kanalda güvenli ortak adım sıfırsa kayan noktalı giriş aynen korunur.

Önceki karelerin renk istatistiklerine verilen ağırlık sıfırdır. Bu seçim eski bir karenin renginin yeni bir kareye sızmasını engeller. Komşu karelerde düzeltmenin açılıp kapanması hâlinde görünür parlaklık değişimleri olabilir. Sabit bir kaydırma RGB farkını korusa da ekranın ışık tepkisi ve algılanan kontrast farklı olabilir.

### Kapsam ve geri çekilme

- [Profil kuralları](profil.md) eski 2.1.15 ayarlarını korur. Eski adayın daha önce yazdığı sayısal ayar elle seçilenle ayırt edilemez. HDR ve yükselticili yol yeni korumanın dışında. 10 bit için tam aralıklı G22 Rec.709 SDR bildirimi gerekir.
- [Frame Reuse](../../OptiScaler/dlssnr/amd/FrameReferences216.h) ile gecikmeli görüntüde, çalışma motorunun bildirdiği kaynak kimliği ile son iki gerçek oyun karesinin kimlikleri karşılaştırılır. Kaynak bulunamazsa düzeltme atlanır. Eski çalışma motoru, ilk hazırlık, sahne sıfırlaması, eski kimlik ve bellek yetersizliği buna dahildir. Gecikmiş karede aynı anda kayıt ve pasif renk ölçümü yapılmaz.
- HUD, önceki zamansal koruma, dither ve hale seçenekleri ayrı işlemlerdir. Birlikte seçilmişse eşleme onların çıktısını temel alır, kendi değişimini geçmişlerine geri yazmaz. Buradaki kanıt yalnız renk adımının ek etkisine aittir. NR'nin veya önceki işlemlerin silmiş olabileceği bir dokuyu geri getirmez.
- İlk Windows denemesinde önceki siyah korumasıyla ortak çalışan program iki çözünürlükte erişim ihlali verdi. Eski Scene ve yeni MatchApply ayrıldı. Derleme veya bellek hatası durumunda iki yol birbirinden bağımsız biçimde devre dışı kalabilir. [İlk deneme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519003495)

### Ölçülen kalite

Tabloda hata, RGB kanal kodları üzerinden alınan ortalama mutlak farktır. Yapay NR çiftleri kullanıldı.

| CPU deneyi | Sonuç |
|---|---|
| 96 ince ayrıntı denemesi | 308.384 işaretli geçişten 0 değişti. Düz bölgelerde 0 yeni kenar |
| Yerel OKLab adayı | 36.338 geçiş değişti, düz alanlarda 32 yeni kenar oluştu |
| Yerel 3×3 adayı | Düz alanlarda 2.960 yeni kenar oluştu |
| 12 dokulu koyu yüzey, ±6 kod | Hata 6 → 0. Kontrast oranı her denemede 1,0000 |
| 80 yön değişimi ve 12 karelik toparlanma | En büyük artık hata 0 kod |
| Kaynakla aynı NR | 12 çözünürlükte 15.219.142 piksel korundu |
| 3840×2160, aynı yönde değişken kayma, 8 bit | 5,44444 → 0,44444. Bu örnekte hata %91,84 azaldı |
| 3840×2160, karma sahne, 8 bit | 3,30708 → 3,30708. Ortak adım sıfır |
| 3840×2160, sabit kaymalı geçiş, 10 bit | 31,3333 → 0 |
| 643×367, hareketli karma sahne, 10 bit | 13,9766 → 13,9766. Dört karede de düzeltme yok |

[Eleme deneyi](../../arastirma/renk/seviye-esleme/quality216.py) iki adayın sorunlarını yeniden üretir. [Ayrıntı testi](../../arastirma/renk/seviye-esleme/strict216.py) eşleşmiş ten rengi, kaymış komşu malzeme, karanlık doku, dönüşler ve kod farklarını sınar. [Sınırlar](../../arastirma/renk/seviye-esleme/cost216.py) 1.024 parça boyutu ile 2.621.950 adım ve güç birleşimini kapsar. [Kare seçimi](../../tests/lemmylevni2/references216.py) 100.000 yönlendirme ve ayrıca hata senaryolarını, [motor testi](../../tests/lemmylevni2/origin216.py) gerçek zamanlayıcının dört modunu taklit edilmiş Vulkan aygıtında sınar.

### Kaynak tüketimi

[cf584ada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cf584ada50b6410f7d09ce3d93bc46bed9b7bb6f) ile karşılaştırmada yalnız ton eşleme açık. Sayılar koddan hesaplanan mantıksal yüklerdir.

| 3840×2160 | Önceki | Güncel |
|---|---:|---:|
| Oyun ve yanıt dokularının toplam okuması | 42.700.800 | 24.883.200 |
| Son geçişte R32 okuması | 33.177.600 | 388.800 |
| R32 dokusunun mantıksal boyutu, bayt | 4.177.920 | 198.720 |
| Grid içinde grup başına eşzamanlama noktası | 2 | 9 |

Okuma sayısındaki %41,73 düşüş, FPS veya süre kazancı olarak yorumlanamaz. Aynı işlem 1440p'de %41,46 daha az görüntü okuması ister. Başka korumalarla birlikte çalışırken ikinci bir FP16 yüzeyin 4K ham boyutu 63,28 MiB. Çift yönlü gecikmeli kareler için iki adet 32 bit kaynak yüzeyin toplam ham boyutu da 63,28 MiB. Bu ikinci grupta aygıtın bildirdiği tahsisler toplam 64 MiB'ı geçiyorsa eşleme atlanır. İki maliyet birlikte oluşabilir. Kaynaklar girdiyle sırayla değiştirilir. Bunun için yeni bir tam kare kopyası veya ilave GPU beklemesi kaydedilmez.

### Windows doğrulaması

[8 bit eşleme](../../arastirma/renk/seviye-esleme/warp216.py) ve [10 bit eşleme](../../arastirma/renk/seviye-esleme/warp10_216.py) Windows üzerinde D3D12 WARP ile çalışır. FP16 çıktıların hedef kodlara yuvarlanması ve alfa kontrol edilir. [Gecikmeli kaynak](../../tests/references216_win.cpp) doğrudan bağlanan referans ile komut kaydından sonra doğrulanan referansı karşılaştırır. [Kılavuzlar](../../tests/lemmylevni2/guides214_warp.py) dönen kaynaklarla hareket ve derinliği de denetler.

Fiziksel RX 9070 XT, gerçek Space Marine görüntüleri ve ekrandaki hareketli görüntü bu kapsamın dışında. Gecikme, kuyruk, VSync, FPS sınırı ve XeFG çarpanı ayarları değiştirilmedi. Paket veya yayın oluşturulmadı.

## Son doğrulama kaydı

[8ed637a7 ürün kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8ed637a7ea669df55b013033da96a0df006a8d06) için [50519602119 numaralı iş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119) başarılı. Derleme ve testleri kapsayan 5 iş geçti. Diğer 3 iş atlandı. Yüklenmiş derleme dosyası sayısı sıfır. Yerelde ayrıca 54 test komutu başarılı oldu.

| İş | Sonuç |
|---|---|
| [8 bit renk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119/job/155883113332) | Dokuz gömülü program yeniden derlenenle aynı. 4K testinde ilk karede (+11, −7, +2) uygulandı. İkinci karede son pikselin kırmızısı zaten doğru olduğu için (0, +7, −2) uygulandı. İki karma karede iki güçte de adım sıfır. Beklenen çıkış kodlarıyla fark yok. |
| [10 bit renk ve geçmiş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119/job/155883113299) | 15 yapay senaryoda 47 kareden 29'unda en az bir kanal değişti. Yatay ve dikey 70.261.806 kanal farkının tamamı korundu. Aynı yüksek 8 biti paylaşan renklerde de hata 1,75 → 0 kod. 96 karelik doğrudan ve gecikmeli kaynak testi geçti. Eski korumaların çıktıları ve ara tamponları 689 karede referansla eşleşti. |
| [Hareket ve DX9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119/job/155883113157) | 245 + 440 karede hareket ve derinlik kılavuzları eşleşti. 2.062 gönderimde doğrulama uyarısı yok. RGBA8 → BGRA8 → RGB10A2 → RGBA8 geçişinde referansların döndüğü 40 karelik dizi iki kez geçti. Üçlü kare kaydı 643×367 ve 4K'da sınandı. |
| [Linux testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119/job/155883113413) | Vulkan yazılım aygıtında karşılaştırılan 15.747.480 pikselde iki RenoDX aktarım yolu arasında fark yok. R11G11B10 ↔ RGBA16F dönüşümünde aygıt desteği eksik olduğu için o biçimin piksel eşitliği açık kaldı. 2.160 eski profil geçişi geçti. |
| [Windows derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602119/job/155883113423) | x64 çekirdek, 32 bit köprü, Mochizuki motoru, Frame Reuse programları ve çalışma motoru arayüz kontrolü geçti. |

[Bağımsız clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50519602068) başarısız. Önceki denetimdeki 62 dosyayla aynı liste çıktı. Yeni düzenlemelerle eklenen biçim uyarısı bulunmadı. Bu 62 dosyada toplu yeniden biçimlendirme yapılmadı.

Son DX9 denemesinde Microsoft Basic Render Driver ile 120 çiftin eşleşmiş fark medyanı 1440p'de 0,653 ms, 4K'da 0,561 ms. Ölçüme sürücü, bellek aktarımı ve bekleme dahil. [Önceki çalışmayla](gpu-frame-warp.md) sonuçların değişmesi nedeniyle bu değerler oyun için öngörü oluşturmaz. Doğrudan DX9 okuma ve bağımsız Frame Warp varsayılan kapalı, XeMFG ile aynı sunum yolunda Frame Warp açılmadı.
