# Lemmylevni 2.2 · Renk ve hareket testi

> 2.2 kurulumu yayından kaldırıldı. Bu sayfa geçmiş ölçümleri içerir. [Güncel 2.1.17 ana paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon)

[Ek test betikleri ve çıkarma komutu](YONTEM.md)

21 Aralık 2026 · [Kaynak 8955f90](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/8955f90e183734a31ba20ac9fcfd71c2594dd495) · [Windows ve Linux denetimleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859334837) · [Kask çevresindeki ton farkı](SONUC.md)

**Sonuç.** Hızlı 2 Geçiş’te 2.1.17’nin renk ve güç hesabı korunuyor. Sabit sahnelerde ve düzenli kamera kaydırmada test edilen bütün kanal değerleri 2.1.17 ile aynı. Hareketli nesnelerin arkasında yeni açılan alanlarda, ilk 24 sentetik sahnenin toplam geçmiş etkisi 2,00 ve 3,00 güçte 2.1.17’ye göre yaklaşık %98, eski 2.2’ye göre 2,00 güçte %95,50 ve 3,00 güçte %94,92 azaldı. Bu oran yalnızca belirtilen alanlar ve girdiler için geçerli. Her piksel ve her senaryo için aynı sonuç elde edilmedi.

[Kask ve duvar kenarı](KENAR.md) · [Hareketli renk kartları, duruşta parlama ve kırpma](KART.md)

## Sorunun kaynağı

Hızlı 2 Geçiş iki aşamayı dönüşümlü yeniliyor. Önceki aşamanın sonucunu hareket vektörleriyle bugünkü konuma taşıyor. Bir nesne sabit duvarın önünden çekilince duvarın vektörü sıfır kalabiliyor. Önceki karede aynı piksel nesneyi gösterdiği için eski renk düzeltmesi duvara taşınabiliyor. Nesnenin yanında önceden filtrelenmiş komşu pikseller de bu izi geri getirebiliyor.

Önceki 2.2 ve 2.2.1, eksik düzeltmeyi 16×16 alanlar içinde renk ve dokuya göre tahmin ediyordu. Yan yana alanlarda farklı tahminler yapılabiliyordu. 2.2.1’de dokulu yüzeyde bu sınırlar boyunca düzenli bir ton sıçraması ölçüldü. Böylece hareket izi ile karelenme iki ayrı belirti olarak sınanabildi.

## Düzeltme

- [Hızlı geçiş gölgelendiricisi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8955f90e183734a31ba20ac9fcfd71c2594dd495/third_party/mochizuki/windows/shaders/renodx-fast/il.comp) 16×16 renk tahminini kullanmıyor. Son renk işlemi, güç eğrisi ve ayrıntı koruması 2.1.17 ile aynı. Önceki kareden taşınan düzeltme, yüzey hareketi ve yakın çevrenin değişimine göre denetleniyor.
- Tam sahne derinliği bulunmadığında ve hareket verisi geçerliyken eski düzeltme güncel konuma taşınıyor. [RenoDX](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8955f90e183734a31ba20ac9fcfd71c2594dd495/third_party/mochizuki/windows/src/core/nr_renodx.cpp) bu geçmişe aynı hareketi ikinci kez uygulamıyor. Göreli HDR’de pozlama değişimi ayrıca ele alınıyor.
- Kameradan hızlı hareket eden geniş bir nesnenin ortasında komşu hareketler aynı olabilir. Bu durumda dört uzak noktadaki hızlardan bir arka plan tahmini elde ediliyor. Yüzey ve renk eşleşiyorsa hareketin kendisi renk değişikliği için yeterli sayılmıyor. Eşleşme kaybolduğunda hız farkı 8 ile 16 piksel arasındayken önceki düzeltmenin katkısı kademeli azalıyor. Örnek merkezi iki piksel arasına düştüğünde bu geçiş 1,5 ile 4,5 piksel aralığında daha erken başlayabiliyor. Göreli HDR’de yalnız pozlama farkı bu kararı tetiklemiyor. 3,00 güçte güvenilmez eşleşmelerin fazladan güçlendirilmesi de kaldırıldı.
- Kamera bir karakteri izlerken karakter ekrandaki konumunu koruyabilir. Duvarın hareketi kamera hızına uyuyorsa, örneğin geldiği noktada hem önceki hem güncel hareket kontrol ediliyor. İki ölçüm de daha yavaş bir yüzey gösteriyorsa o yüzeyin eski renk düzeltmesi duvara aktarılmıyor. Böylece kamera kaydırmasıyla nesnenin tek başına hareketi ayrılıyor.
- Düzeltme oyun adına bağlı değil. Derinlikli yol, hareket verisi eksik olduğundaki yedek yol ve Gerçek geçişler ayrıca sınandı. Yeni ayar eklenmedi.

## 2.1.17’nin tonları

Dört sabit sahne, iki kesintisiz kaydırma, iki filtre, SDR ve göreli FP16, iki güç. Her klibin ilk karesi hariç tutuldu. Geçişte kullandığımız saat 60 Hz’e sabitlendi. Böylece test bilgisayarının hesaplama süresi HDR pozlamasını değiştirmedi. Bu bölümde kanallar 8 bit veya FP16 çıktı biçiminde, görüntüleme dönüşümünden önce karşılaştırıldı. Merkez bölgesi toplam sayıya ikinci kez eklenmedi.

| Karşılaştırma | Farklı kanallar | Toplam |
|---|---:|---:|
| Eski 2.2 ile 2.1.17 | 6.016.552 | 21.233.664 |
| Yeni 2.2 ile 2.1.17 | 0 | 21.233.664 |

Hareketli yüzeylerde değişen pikseller var. Bu karşılaştırma 4K örneğinin son üç karesini kapsıyor. Tablo bir renk kanalının ortalama kaç seviye değiştiğini gösteriyor. Bu karşılaştırma iz düzeltmesinin etkisini de içeriyor. Bu ölçüm, yeni görüntünün görsel açıdan daha iyi ya da kötü olduğunu tek başına göstermiyor.

| 2.1.17’ye göre ortalama mutlak fark, 0–255 | 2,00 | 3,00 |
|---|---:|---:|
| Eski 2.2, nesnenin içi | 0,051 | 0,071 |
| Yeni 2.2, nesnenin içi | 0,035 | 0,041 |
| Eski 2.2, tüm kare | 0,063 | 0,115 |
| Yeni 2.2, tüm kare | 0,052 | 0,069 |

[Kaskın dışındaki duvar](SONUC.md) ayrı bir deney. Bu bölgede yeni 2.2’nin 2.1.17’den ortalama farkı 0,16–0,38 seviye. Dokulu duvarda 2.2.1’deki 16 piksel aralıklı ek ton sıçramasının mutlak büyüklüğü, SDR ve göreli FP16 koşullarının her birinde %98’den fazla azaldı.

## İz ölçümü

İki klipte yalnızca eski karelerin ön plan rengi farklı. Aynı girdiye ulaştıkları andan sonra iki çıktıdaki mutlak RGB farkları toplanıyor. Sayılar kanal değerlerinin fark toplamı. Aynı satırın üç sürümü aynı örnekleri içeriyor. Düşük değer daha az geçmiş etkisi anlamına geliyor. Bu deneylerde gerçek Vulkan görüntü işleme aşamaları, eğitilmiş ağ yerine aynı kareyi kullanan deneme filtreleriyle çalıştı. Sonuçlar gözle algılanan yüzdeyi ölçmüyor.

### İlk 24 hareket sahnesi

İki filtre, 128 × 72 SDR, 14 kare. Her güçte açılan ilk dört kareden temel grupta 316.998, zorlu grupta 531.780 kanal örneği. Tüm görüntü satırı, girişlerin eşitlendiği andan klip sonuna kadar iki kontrol dahil 10.838.016 kanal örneği içeriyor.

| Ölçüm | Güç | 2.1.17 | Eski 2.2 | Yeni 2.2 | 2.1.17’ye göre azalma | Eski 2.2’ye göre azalma |
|---|---:|---:|---:|---:|---:|---:|
| Temel | 2,00 | 250.511 | 114.919 | 2.457 | %99,02 | %97,86 |
| Zorlu | 2,00 | 273.510 | 114.387 | 7.857 | %97,13 | %93,13 |
| Açılan alanların toplamı | 2,00 | 524.021 | 229.306 | 10.314 | %98,03 | %95,50 |
| Tüm görüntü | 2,00 | 2.693.124 | 1.230.096 | 279.425 | %89,62 | %77,28 |
| Temel | 3,00 | 319.090 | 149.012 | 3.110 | %99,03 | %97,91 |
| Zorlu | 3,00 | 345.964 | 117.204 | 10.412 | %96,99 | %91,12 |
| Açılan alanların toplamı | 3,00 | 665.054 | 266.216 | 13.522 | %97,97 | %94,92 |
| Tüm görüntü | 3,00 | 3.267.260 | 1.307.640 | 324.819 | %90,06 | %75,16 |

Kontroller ve nesnenin kendisi de ölçüldüğünde tüm görüntüde azalma %95’in altında kaldı. Tek kanalın bir seviye değiştiği gürültü örneğinde iyileşme görülmedi. Bazı ince kenarlarda da eski 2.2 daha düşük fark verdi. [Sahne, filtre, en yüksek hata ve renk karşılaştırmaları](report.json)

### Sabit kask ve hareketli duvar

192 × 112 SDR, 14 kare. Kask ekranda sabit, duvar iki yönde üç hızda kayıyor. İki dönüşümlü geçişi de ölçmek için girişler 7. veya 8. kare indeksinde eşitlendi. 12 hareket denemesi ve özdeş girdili bir kontrol kullanıldı. Duvarın kaskın arkasından ilk görünen şeridi, hız yuvarlanmadan dört kare boyunca izlendi. Bu deney geliştirme sırasında kullanıldı. Yalnız bu şeritte ilk denemede 2.1.17’ye göre azalma yaklaşık %93’tü. Kamera kontrolü eklendiğinde aynı testte ortalama mutlak fark 2,00 güçte 0,0323’ten 0,0107 ve 3,00 güçte 0,0509’dan 0,0096 seviyesine indi.

| Ölçüm | Güç | 2.1.17 | Eski 2.2 | Yeni 2.2 | 2.1.17’ye göre azalma | Eski 2.2’ye göre azalma |
|---|---:|---:|---:|---:|---:|---:|
| 1,5 piksel/kare | 2,00 | 2.335 | 838 | 37 | %98,42 | %95,58 |
| 4 piksel/kare | 2,00 | 7.885 | 1.352 | 253 | %96,79 | %81,29 |
| 11 piksel/kare | 2,00 | 7.223 | 2.375 | 114 | %98,42 | %95,20 |
| Açılan şerit, toplam | 2,00 | 17.443 | 4.565 | 404 | %97,68 | %91,15 |
| Duvarın tamamı | 2,00 | 291.608 | 64.758 | 35.206 | %87,93 | %45,63 |
| Kaskın içi | 2,00 | 56.289 | 11.644 | 2.333 | %95,86 | %79,96 |
| 1,5 piksel/kare | 3,00 | 3.975 | 1.021 | 25 | %99,37 | %97,55 |
| 4 piksel/kare | 3,00 | 12.230 | 1.564 | 224 | %98,17 | %85,68 |
| 11 piksel/kare | 3,00 | 11.057 | 2.880 | 114 | %98,97 | %96,04 |
| Açılan şerit, toplam | 3,00 | 27.262 | 5.465 | 363 | %98,67 | %93,36 |
| Duvarın tamamı | 3,00 | 409.831 | 36.319 | 37.184 | %90,93 | %2,38 artış |
| Kaskın içi | 3,00 | 78.313 | 12.686 | 2.186 | %97,21 | %82,77 |

Bu şeritte her güçte toplam 37.920 kanal örneği incelendi. 2,00 güçte 404, 3,00 güçte 362 örnekte geçmişten gelen fark kaldı. En büyük farklar 255 üzerinden sırasıyla 1 ve 2 seviyedir. Duvarın tamamı ile kaskın içi ise girişlerin eşitlendiği andan itibaren klip sonuna kadar ölçüldü. Duvarda en yüksek fark sırasıyla 6 ve 9 seviye. İlk şerit duvarın içinde yer aldığı için iki ölçüm toplanmamalı. [Ayrıntılı sonuçlar](behind.json) · [Test kodu](YONTEM.md#fast_behindpy)

### Geniş nesne, 3840 × 2160 SDR

İlk üç kareden sonra iki görüntü dizisinin girdileri eşitleniyor. Sonraki üç karenin tamamı güç başına 74.649.600 kanal örneği. Açılan zemin, arka plan vektörünü izleyerek bir önceki karede nesnenin arkasında kalan piksellerden oluşuyor. [Bölgeler ve örnek sayıları](4k.json)

| Ölçüm | Güç | 2.1.17 | Eski 2.2 | Yeni 2.2 | 2.1.17’ye göre azalma | Eski 2.2’ye göre azalma |
|---|---:|---:|---:|---:|---:|---:|
| Tüm görüntü | 2,00 | 27.284.147 | 12.782.775 | 13.547.123 | %50,35 | %5,98 artış |
| Açılan zemin | 2,00 | 120.794 | 71.882 | 2.067 | %98,29 | %97,12 |
| Tüm görüntü | 3,00 | 47.445.591 | 31.294.494 | 31.853.031 | %32,86 | %1,78 artış |
| Açılan zemin | 3,00 | 148.166 | 111.871 | 2.067 | %98,60 | %98,15 |

**Önemli sınır.** 4K sahnede hızla giden cismin rengi aniden değişiyor. Cismin içindeki rengi 2.1.17’ye yakın tuttuğumuzda eski renk geçişinin etkisi tüm karede eski 2.2’ye göre 2,00 güçte %5,98, 3,00 güçte %1,78 daha fazla kaldı. Bu etki ile cismin arkasından görünen zemindeki iz ayrı ölçüldü. Zemindeki en yüksek fark her iki güçte de tek seviye.

Cismi ve yeni açılan zemini dışarıda bıraktığımızda, kalan arka plandaki geçmiş etkisi eski 2.2’ye göre bir miktar arttı. 0–255 ölçeğinde kanal başına ortalama fark 2,00 güçte 0,0012’den 0,0087 ve 3,00 güçte 0,0016’dan 0,0131 seviyesine çıktı. En büyük fark 14’ten sırasıyla 3 ve 4 seviyesine indi.

### Ek 16 sahne

İki ayrı 256 × 144 SDR dizi, güç başına sekizer sahne ve özdeş geçmişli birer kontrol. İlkinde açılan bölge hem ekran koordinatında hem yüzey hareketi izlenerek ölçüldü. İkincisinde tam kare ölçüldü. Sayıları ilk 24 sahnenin yüzdesine katmadık. [Ayrıntılı sonuçlar](holdout.json)

| Ölçüm | Güç | 2.1.17 | Eski 2.2 | Yeni 2.2 | 2.1.17’ye göre azalma | Eski 2.2’ye göre azalma |
|---|---:|---:|---:|---:|---:|---:|
| Ek 8 sahne, ekran konumu | 2,00 | 46.769 | 18.483 | 1.900 | %95,94 | %89,72 |
| Ek 8 sahne, yüzey takibi | 2,00 | 51.659 | 18.749 | 1.922 | %96,28 | %89,75 |
| Ek 8 sahne, tam kare | 2,00 | 2.274.268 | 272.842 | 207.579 | %90,87 | %23,92 |
| İkinci 8 sahne, tam kare | 2,00 | 1.151.647 | 195.877 | 212.309 | %81,56 | %8,39 artış |
| Ek 8 sahne, ekran konumu | 3,00 | 65.837 | 19.112 | 1.941 | %97,05 | %89,84 |
| Ek 8 sahne, yüzey takibi | 3,00 | 73.230 | 19.444 | 1.948 | %97,34 | %89,98 |
| Ek 8 sahne, tam kare | 3,00 | 3.405.832 | 638.344 | 371.281 | %89,10 | %41,84 |
| İkinci 8 sahne, tam kare | 3,00 | 1.674.089 | 305.822 | 350.818 | %79,04 | %14,71 artış |

Ek setlerde tüm karedeki iyileşme %95’in altında kalabiliyor. Tam kare, açılmış zeminle birlikte hâlâ görünen nesneyi ve arka planı da kapsıyor. Bu ek deneyler geliştirme sırasında da kullanıldı.

## Hareket sırasında renk kararlılığı

- [Kaskın altı piksellik kenar şeridinde](KENAR.md) dokusu ve rengi değişmeyen bir ön plan kullandık. 2.1.17’ye göre ortalama mutlak fark 2,00 güçte eski 2.2’deki 0,62’den 0,36’ya, 3,00 güçte 0,76’dan 0,43’e indi. Duvar kenarındaki fark 0,58 ve 1,03 oldu. Yeni açılan bölgeyi izleyen üç karede 2.1.17’ye göre sapma eski 2.2’den yüksek çıktı. Hareketlilerde tam eşleşme yok.
- [Renk kartı deneyi](KART.md) tek karelik parlamaları da kapsıyor. Daha önceki deneysel bir sürümde, ters hareket durunca göreli FP16 mavi yamanın mavi kanalı bir karede 186,85’ten 245,02’ye çıktı. Yüzeyin kendi renk eşleşmesini kontrol edip güvenilmez düzeltmeyi tekrar güçlendirmeyince aynı sıçrama son kodda görülmedi. Bu örnek, ortalamaların tek karelik değişimleri gizleyebileceğini gösteriyor.

## Denetimler ve sınırlar

- [Ana test akışında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859334837) bu dalda çalışan on iş geçti. Diğer dallara ayrılmış `mochizuki-kaynak` çalışmadı. Windows derlemesindeki iki Hızlı geçiş gölgelendiricisinin SHA-256 değerleri [Vulkan deneyindeki dosyalarla](results.json) eşleşti.
- [Tam kurulumda](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859334837/job/156990882559) arşiv bütünlüğü geçti. 2.1.17, önceki 2.2 ve 2.2.1’den x86 ve x64 güncellemelerinde ayar dosyalarının her baytı korundu. İki model, gölgelendiriciler ve kurulu dosyalar doğrulandı. Denenen ZIP’in 1.609 girdisi var. `SHA256SUMS.txt` dosyasının SHA-256 özeti `420ffc01ad0a24ea31d69ae6a198e31e7a3ce421c6f52ae1b5c5fe4250d2bff8`.
- Yerel 34 denetimin tamamı geçti. Linux üzerinde lavapipe ile yazılımsal Vulkan, iki aşamanın hareket geçmişi, durma, ters dönüş, geçersiz vektörler, yeniden başlatma ve kayıp hareket verisi denendi. Gerçek oynanış, FPS, VRAM ve giriş gecikmesi ölçülmedi.
- Yerel test ortamında LeakSanitizer işlem izleyicisiyle çalışamadığından ilgili yerel testte sızıntı denetimi kapatıldı. GitHub’da aynı denetimler sızıntı kontrolü kapatılmadan çalıştı.
- OptiScaler klasöründe [biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50859336181) başarısız. [Önceki 2.2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50706334938) ile 19.821 tanının konum ve metinleri aynı. Bu klasörde iki paket arasında kaynak değişikliği yok.

## Tekrar çalıştırma

[Kaynak 2.1.17](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/51c9e0a75cec923a9ffc1da4ad832c0cd858244f), [eski 2.2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/0aecc09b881b8f6affc7eed37ff85fecc9399431), [2.2.1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/dc3148bfe20efb498e0c5aecc302fe87ecb717eb) ve [yeni 2.2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/8955f90e183734a31ba20ac9fcfd71c2594dd495) için ayrı kaynak ve derlenmiş RenoDX dizinleri kullanın. Klasör adları aşağıdaki örnekte sırasıyla v217, v22, v221 ve aday. Her spv klasörü ilgili sürümün gölgelendiricilerini içermeli. [Ortam ve kask deneyi](KASK.md) · [Ana karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/8955f90e183734a31ba20ac9fcfd71c2594dd495/tests/fast_compare.py) · [4K testi](YONTEM.md#fast_4kpy) · [Ek sahneler](YONTEM.md#fast_holdoutpy)

```bash
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
args=(--ref217 v217 v217/spv --ref22 v22 v22/spv --candidate aday aday/spv)
python3 -B aday/tests/fast_compare.py "${args[@]}" --strict
python3 -B fast_4k.py --fixture v221 "${args[@]}"
python3 -B fast_behind.py --fixture v221 "${args[@]}"
python3 -B fast_holdout.py --fixture v221 "${args[@]}"
```
