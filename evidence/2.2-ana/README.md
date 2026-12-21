# Lemmylevni 2.2 ana paketi

> Arşiv kaydı. Bu kurulum yayından kaldırıldı. [Güncel 2.1.17 paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon)

21 Aralık 2026 · [Arşiv kaynağı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.2-ana) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.2-ana) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50706334795) · [Kurulum ve yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50711743636)

## Hareketin ardından kalan iz

Hızlı 2 Geçiş artık önceki karedeki düzeltmenin aynı yüzeye ait olup olmadığını denetliyor. Eşleşme zayıfsa yeni görünen arka plana eski rengin taşınmasını sınırlıyor. Yeni ölçülen renk ve kenar düzeltmesi eksik geçişi tamamlar. Geçersiz hareket vektörleri sabit yüzey kanıtı sayılmaz. Düzeltme tüm oyunlarda aynı kodu kullanır. Gerçek geçişler, mevcut iki model, XeFG zamanlaması ve profil ayarları değişmedi.

- [Görüntü geçmişi ve hareket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0aecc09b881b8f6affc7eed37ff85fecc9399431/third_party/mochizuki/windows/src/core/nr_renodx.cpp)
- [Hızlı geçiş hesaplaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0aecc09b881b8f6affc7eed37ff85fecc9399431/third_party/mochizuki/windows/shaders/renodx-fast/il.comp)
- [Vulkan hareket testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0aecc09b881b8f6affc7eed37ff85fecc9399431/tests/fast_reveal.inl)

## Önceki sürümle karşılaştırma

[2799c28 test derlemesindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50700219836) iki Hızlı geçiş gölgelendiricisi bu pakette bayt bayt aynı. 2.2 ana paketinin Windows derlemesinden çıkarılan bu iki dosyayla karşılaştırma tekrarlandı. 32 görüntü çıktısının tamamı önceki ölçümle aynı SHA-256 değerini verdi. Referans sürüm 2.2.2 (cd78fe0). Yazılımsal Vulkan ile 160 × 88 piksel, 24 karelik sentetik klipler kullanıldı. Arka planın yeniden göründüğü ilk dört karede, yumuşatma ve keskinleştirme filtreleriyle oluşan mutlak renk farkları ölçüldü. Nişangâh ve ızgara, kamera kaydırma, örgü, ani yön değişimi, iplik ve çit sahnelerinden her satıra toplam 917.424 kanal örneği girdi.

| Renk | Güç | Önce (0–255) | Sonra (0–255) | Ortalama iz hatasında azalma |
|---|---:|---:|---:|---:|
| SDR | 2,00 | 1,104 | 0,032 | %97,13 |
| SDR | 3,00 | 1,677 | 0,012 | %99,26 |
| FP16 | 2,00 | 1,388 | 0,030 | %97,81 |
| FP16 | 3,00 | 1,934 | 0,016 | %99,18 |

**%95 eşiği her koşulda geçilmedi.** Perdenin birden kalktığı ayrı stres testinde iki güç birlikte SDR’de %79,98, FP16’da %84,69 azalma ölçüldü. Yedi sahnenin birleşik sonucu sırasıyla %95,57 ve %96,74 oldu. Kenara bitişik iki pikselde ayrı bir renk hatası ölçümü %92,70 ve %93,43 azalma gösterdi. İnce ipliğin kendi renk hatası bir FP16 yumuşatma testinde 2,46’dan 2,65’e çıktı. Bağımsız filtrelerle sonuçlar değişti. Ek altı sahnede çapraz 3 × 3 ve asimetrik 5 × 5 filtrelerin sonuçları %65,25 ile %82,70 arasında kaldı.

Bu filtreler üretimdeki sinir ağının yerine kullanıldı. Sonuçlar algılanan iz miktarını veya gerçek oyundaki yüzdeyi göstermez. RX 9070 XT üzerinde oyun, FPS ve giriş gecikmesi ölçülmedi.

## Eski Ekstrapolasyon ile Hızlı 2 Geçiş arasındaki fark

[2.1.16’da Ekstrapolasyon](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/1a44bfe290282808d79ccdfa20b86d04b3a36e81/third_party/mochizuki/windows/src/core/nr_renodx.cpp#L1949-L1960) aynı karede hesaplanan düzeltmeyi güçlendiriyordu. [2.1.17’de birleşen Hızlı yöntem](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11040b225f85fcdbd77bfaad5394466226b853b8) normal karelerde iki aşamayı sırayla güncelliyor. Diğer aşamanın düzeltmesini hareket vektörleriyle yeni konuma taşıyor. Bir nesne sabit bir duvarın önünden çekilince duvarın hareketi sıfır olabilir. Önceki karede aynı konumda başka bir yüzey bulunduğu için eski renk yeni yüzeye sızabilir. Hızlı modda 3,00, iki aşamanın sonucunu güçlendiriyor. Üçüncü bir model çalıştırmıyor.

Bunu ayırmak için iki klipte geometrinin, hareket vektörlerinin ve varsa derinliğin tamamı aynı tutuldu. Yalnız geçmişteki nesnenin rengi değişti. Arka plan açılınca iki klibin giriş görüntüleri de birebir aynı oldu. Aşağıdaki değerler ilk dört karede o bölgede kalan ortalama mutlak RGB farkıdır (0–255). Testte tam sahne derinliği yoktu. Dokuz sentetik sahne, iki farklı filtre, 128 × 72 SDR ve her ölçüm için 73.968 kanal örneği kullanıldı. Aynı geçmişli kontrol çiftleri eşleşti.

| Yöntem | 2,00 veya 2 geçiş | 3,00 veya 3 geçiş |
|---|---:|---:|
| 2.1.16 Ekstrapolasyon | 0 | 0 |
| Gerçek geçişler | 0 | 0 |
| 2.1.17 Hızlı | 0,8813 | 1,2453 |
| 2.2 ana paket Hızlı | 0,1016 | 0,1555 |
| 2.1.17 Hızlı’ya göre azalma | %88,47 | %87,51 |

2.2’de 3,00 güçte ilk karede 0,514 olan fark ikinci karede 0,104’e, üçüncü ve dördüncü kare ortalamasında 0,002’ye düştü. Ayrı bir deneyde yalnız 2.2’nin çift düzeltmesini kapatınca sekiz çıktının tamamı 2.1.17 ile bayt bayt eşleşti. Tam sahne derinliği sağlandığında iki sürümde de sonuçlar 0,0308 ve 0,0541 oldu. Derinliksiz yolun düzeltmesini bu durumda zorlamak hatayı 0,0560 ve 0,0917’ye yükseltti.

Görüntü benzerliği ayrı bir ölçümdür. Birinci klibin tamamında Gerçek 2’ye göre ortalama mutlak RGB farkı, 2,00 güçte Ekstrapolasyon ile 5,836 ve 2.2 Hızlı ile 0,253 oldu. Bu deneyde kare üretimi kapalıydı. Yazılımsal Vulkan üzerinde gerçek geçiş kodu, sinir ağının yerine ise kendi geçmişi olmayan iki filtre çalıştırıldı. Sıfır, bu deneyde geçmişteki renk değişiminin artık ölçülemediği anlamına gelir. Gerçek model ve oyunlarda iz görülmeyeceğini kanıtlamaz.

## Paket denetimleri

- Lemmylevni iş akışında 10 iş başarılı oldu. İsteğe bağlı ayrı kaynak derlemesi atlandı. [Ayrı biçim denetimindeki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50706334938) 62 dosyada 19.821 bildirim [önceki çalışmayla](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50700219803) aynı kaldı.
- Ana paketin iki gölgelendiricisi ve kaynak kodu, 1708 × 960 çözünürlükte SDR ve FP16 ile yeniden denendi. Vulkan görüntüleri yeniden kullanıldığında ve her karede geçici olarak alındığında 544 karede toplam 891.985.920 piksel karşılaştırıldı. Fark veya Vulkan doğrulama hatası saptanmadı.
- Windows PowerShell 5.1 ile ilk kurulum, 2.1.17’den güncelleme, kesintide geri alma, onarım ve kaldırma dahil 259 kontrol geçti. Eski 2.2, 2.2.1 ve 2.2.2 paketlerinden x86 ve x64 güncellemelerinde de INI dosyasının tamamı korundu. İki Hızlı geçiş dosyası, modeller ve kurulu bileşenler yeni paketle karşılaştırıldı.
- Bozulmuş 62 paket reddedildi. ZIP içindeki 1.609 yol ve 1.608 dosyanın SHA-256 kayıtları bağımsız olarak denetlendi. Windows derlemesi ve yerel birleştirmenin içerik özetleri aynı. Yayımlanan dosya ayrıca GitHub’dan tekrar indirilerek doğrulandı.
- Model kaynağı yayımdaki 2.1.17 paketidir. Eski 2.2, 2.2.1 ve 2.2.2 kurulumlarına yeni derleme için ihtiyaç yoktur.

| Kimlik | Değer |
|---|---|
| Sürüm etiketi | `lemmylevni-2.2-ana` |
| Kaynak | `0aecc09b881b8f6affc7eed37ff85fecc9399431` |
| Dosya | Lemmylevni-2.2-Tam-Kurulum.zip · 438.451.712 bayt |
| ZIP SHA-256 | `6c376d489119cc4fcf090694b3506a4421a85e29d3de5c5deef1488b2bd8bba9` |
| SHA256SUMS.txt SHA-256 | `7a44641bdeb7297bb5a31b108882c4db3db88724bb1726b5af1fdd6701403e3a` |
| renodx_il.spv SHA-256 | `8e01f8ac97ce7961defe1ae1dfe79f4598f1ebbe86ab171a0df33681b2682d51` |
| renodx_il_ga.spv SHA-256 | `799db5e3075b3612bb4766c5aa5d071a4ac4d923d1adf530b66cc5b4cdab43a1` |
