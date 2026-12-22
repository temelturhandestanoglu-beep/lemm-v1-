# Deneyi yeniden çalıştırma

Komutların başlangıç dizini `arastirma/ikinci-gecis-ogrenci`. Kaynak sürümü [470134b9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57). [Sabit öğretmen ve dosya özeti](../large/README.md) önceki büyük ağ çalışmasındakiyle aynı. Bu turda iki geçişte de otomatik maske açık.

## Tek dosya ile kullanım

Yalnız [tahmin.py](tahmin.py) ve NumPy yeterli. Sabit ağırlıklar dosyanın içindedir. Girişler aynı karede hizalanmış, son boyutu üç kanallı RGB olan kayan noktalı dizilerdir. Girdi `x` ağın gördüğü 0–1 SDR aralığındadır. Katkı `olculen` işaretlidir. 1 veya `"A"` o karede A'nın ölçüldüğünü, 2 veya `"B"` B'nin ölçüldüğünü belirtir. Sonuç işaretli eksik katkıdır. Geçiş kimliği, tahmin edilmesi istenen geçişi belirtmez.

```python
import numpy as np
from tahmin import tahmin

def birlestir(x, olculen, tasinan, gecis, bolge):
    # bolge bir H×W bool dizi. Seçimi çağıran kod yapar.
    eksik = tasinan.copy()
    eksik[bolge] = tahmin(x[bolge], olculen[bolge], gecis)
    return np.clip(x + olculen + eksik, 0.0, 1.0)
```

Tek piksel, N×3 seçilmiş pikseller ve H×W×3 dizi de desteklenir. Renkler 0–255 kodları olarak girişe verilmez. Eksik katkıyı toplama öncesi 0–1'e kırpmak negatif düzeltmeleri kaybettirir. Sonucu ağ geçmişine veya sonraki kareye taşınacak ölçüme yazmayın.

## Öğretmen, zaman dizileri ve veri ayrımı

- Araştırma için özgün 71 bloklu Silver FP8 kullanıldı. [Ağ girişi](../../../third_party/mochizuki/windows/shaders/rdna4/include/image_input.glsl), [özellik ayarlaması](../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) ve [RenoDX yolu](../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) esas alındı. `MochizukiRenoAutoMask=true`, `Pass2FollowPass1=true`, yerel ton ve yapı 1, cilt yapısı −1 olduğunda iki geçişte de 11–14 numaralı özellikler 1. Haricî kontrol dokusu kullanılmadı. İlk deneyler tekrar üretilebilsin diye [outer.py](../outer.py) eski çağrılarda eski ayarı kabul ediyor. [capture.py](capture.py) bu deneyde her çağrıda maskeyi açıkça etkinleştiriyor.
- 256×256 çalışma alanı, 10 kare, ilk 3 kare yalnız geçmiş için. A ve B sırayla bir kez çağrılır. Bir önceki gerçek ölçüm, mevcut yüzeyin koordinatlarıyla geri örneklenir. Tur başına geçmiş, aynı geçişin iki kare önceki ham ağ çıkışıdır. Yüzey o konumda kapalıysa taşıma yanlış görüntüyü alabilir. Doğrudan iki karelik eşleme kullanılır. Önceki karelerden iki kez örnekleme yapılmaz. Hareket tamsayı, sınırlar döngüseldir. Gerçek oyunun kesirli hareket, derinlik ve vektör hataları modellenmedi.
- İlk A için önceki katkı sıfır. B girdisi `clip(x + taşınan A)`. B, ağın bu kırpılmış girdiye eklediği miktar. Tam referansın iki geçişi her karede kendi bir önceki ham geçmişlerini kullanır. Yöntemin iki geçmişine, referansın hiçbir görüntüsü girmez.
- Eğitim ve doğrulama tamamen işlemsel hareketli dizilerden oluşur. Nesne hareketi, kamera kayması, ters dönüş, ayrıntılı yüzey ve ışık değişimi içerir. [train.py](train.py) split listesini, öğretmen özetini, maske bayrağını, yeniden üretilen kareleri, hareket alanlarını ve seçim maskelerini denetler. Örnekler bağımsız fotoğraf sayısını ifade etmez. [freeze.json](freeze.json) yaş ve yön sayılarını, verinin özetlerini ve seçim puanlarını içerir.
- Bağımsız testte 20 ve 21 depo görselleri Banishers ve Upsidedown, 22 retina, 23 yazı, 24 portre, 25 Ay, 26 at, 27 renk paleti, 28 ve 29 yeni işlemsel yüzeylerdir. Her birinin üzerinde hareketli nesne, ışık ve kamera dizisi oluşturuldu. Bunlar oyun içinden alınmış hareketli kayıtlar değildir. 20, 21, 24 ayrıca nesnesiz oynatılır. Ayrılmış beş kaynak hiçbir adımda kullanılmaz.
- Açılan bölge, önceki karede arka plan eşlemesinin ön planla örtüştüğü ve şimdi görülen arka plan pikselleridir. Hızlı değişim, iki karede de açık olan arka planın hareket telafisi sonrası bir kanalda 24 koddan fazla değişmesidir. İkisi ayrıdır. Bu iki olay yaşı 1 yapar. Aynı yüzey görünür kaldıkça yaş 6'ya kadar ilerler. Yeni olay yaşı sıfırlar ve 1'den başlatır. Kapanmış veya süresi dolmuş piksel kullanılmaz. Maske gerçek geometriyi bildiği için bir oyun algılayıcısına göre iyimser olabilir.

## Puanlama

Her test dizisinde sıfırdan üç Gerçek 2 akışı kurulur. Yöntem t, aynı tohumlu tarihsel karşılaştırma t, R1 t+1009 ve R2 t+2027 kullanır. Her referansta P1 ve P2 aynı kare tohumunu paylaşır. Her referans kendi iki geçmişini sıfırdan üretir. Tohumlar diziler arasında tekrar kullanılır. Bağımsız gürültü yaklaşımı istatistiksel bir varsayımdır.

```python
e1 = (M.astype("float64") - R1) * 255
e2 = (M.astype("float64") - R2) * 255
kalici = np.mean(e1[bolge] * e2[bolge])
```

Kod kanal çarpımlarını ve toplamları float64 ile hesaplar. Toplamlar piksel sayısına göre havuzlanır. Eşit ağırlıklı dB ortalaması yalnız tam kare karşılaştırma için ek bilgi olarak verilir. Birim kod². Pozitif çapraz hata için dB karşılığı 10 log10(255² / hata). Negatif veya sıfır değerde dB boş bırakılır. Referanslar bağımsız ve aynı koşullu ortalamaya sahipse çapraz çarpım bağımsız referans gürültüsünün beklenen katkısını siler. Yöntemin rastgeleliği, sabit yanlılık ve ortak bağımlılıklar kalabilir. R1–R2 PSNR bir değişkenlik ölçüsüdür.

| Alan | Nasıl hesaplandı |
|---|---|
| `cross` | Toplanıp 0–1 aralığına kırpılan sonuç ile iki referansın çapraz RGB hatası |
| `missing_cross` | Tahmin edilen eksik katkının iki gerçek eksik katkıya çapraz hatası. A ölçülünce hedef P2 − P1, B ölçülünce P1 − x |
| `A_cross`, `B_cross` | İlgili geçişin ölçüldüğü karelerde son RGB hatası |
| `chroma_cross` | R−G ve B−G artıklarının çapraz çarpımlarının ortalaması. Algısal renk uzayı kullanılmaz |
| `bias_rgb`, `frame_bias_cross` | Kanal başına işaretli ortalama sapma ve her kare içindeki ortalama RGB artıklarının çapraz hatası |
| `detail_cross` | İki ucu da aynı bölgede kalan yatay ve dikey komşu farklarının çapraz hatası |
| `parity` | Aynı yüzey üç kare görünürken (2e[t] − e[t−1] − e[t+1])/4 işlemi iki artık için ayrı uygulanır, sonra çarpılır. Tam ters fazlı sinyalde genliğin karesini verir. Hareketli diğer yüksek frekansları da içerir. Merkez yaş 2–5 |
| `trail` | Nesneli ve nesnesiz tekrarların artık farklarının çapraz hatası. Yalnız o anda açılan pikseller, aynı girdi ve aynı uygulama maskesi. Görüntünün başka yerindeki nesne genel ton ve bağlamı da etkileyebilir. Salt iz süresi veya görülür piksel yüzdesi çıkarılamaz |
| `phase.json` | Ayrı bir denetimde ilk çağrı B olacak şekilde dizi tekrar edilir. Her akışta kare başına bir çağrı vardır. Aynı kaynak, zaman, tohum ve hareket altında iki fazın çıkış farkının yarısının karesi. İki referans aynı faz farkı alınırken cebirsel olarak sadeleşir. Başlangıç geçmişinin etkisi de kalabilir |

## Sonradan eklenen tanı ölçümleri

Bu iki kontrol ilk test dizileri görüldükten sonra hatayı yorumlamak için eklendi. Eğitim, aday seçimi veya yönlendirme için kullanılmadı.

- `weak.json` yalnız olay bölgelerini ölçülen katkı ve girdi parlaklığına göre ayırır. Zayıf sinyalde en büyük mutlak kanal katkısı en fazla 1 kod, koyu grupta en yüksek giriş kanalı en fazla 0,05. Aynı dosyada orta griye sıfır katkı verildiğinde tahmincinin cevabı da bulunur.
- `decomposition.json` ölçülen katkının ve eksik katkının iki referansa göre ayrı hatalarını kaydeder. A karelerinde ölçülen bileşen P1−x, eksik bileşen P2−P1. B karelerinde roller tersine döner. `with_exact_missing` her referans için o referansın gerçek eksik bileşeni eklenip kırpıldığında kalan ekran hatasının çapraz çarpımıdır. Bu bir tanı ölçüsüdür, çalıştırılabilir yeni bir yöntem veya ulaşılabilir hatanın alt sınırı değildir. Başka bir değer eklemek, hatalı ölçülmüş bileşeni telafi edebilir.
- İleriye dönük sonuç çıkarmak için aynı sahnelerde sonradan eşik veya ağırlık ayarlamayın. Farklı bir model değerlendirilirse yeni bağımsız diziler ayırın.

## Yeniden üretim

[Önceki ortam](../REPRODUCE.md) ve `NR_BIG` ile özgün `dlssnr-amd/dlssnr.bin` dosyası gerekir. Aşağıdaki komutlarla yerel çıktılar git dışında tutulur. Test ve ölçümler depodaki sabit modeli yükler. NumPy sürelerini ölçerken başka ağır işlem çalıştırmayın.

```bash
export OPENBLAS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q
mkdir -p local/alt/frozen
python -m alternating.capture "$NR_BIG" local/alt train
python -m alternating.capture "$NR_BIG" local/alt valid
python -m alternating.train local/alt local/alt/frozen
cmp alternating/freeze.json local/alt/frozen/freeze.json
cmp alternating/tahmin.py local/alt/frozen/tahmin.py
python -m alternating.capture "$NR_BIG" local/alt test
python -m alternating.capture "$NR_BIG" local/alt paired
python -m alternating.score local/alt local/alt/results.json
python -m alternating.phase_probe "$NR_BIG" local/alt
python -m alternating.phase_probe "$NR_BIG" local/alt --collect local/alt/phase.json
python -m alternating.weak local/alt local/alt/weak.json
python -m alternating.decompose local/alt local/alt/decomposition.json
python -m alternating.cost local/alt local/alt/cpu.json
```
