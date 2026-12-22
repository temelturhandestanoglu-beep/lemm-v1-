# Sade ekran rengi deneyi

[Ön karar](RENK-PLAN.md) · [Karar ve sayılar](RENK.md) · [Sabit Python uygulaması](sade_renk.py) · [Özgün Sade](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/41f5f01395b56c863d442646bf54c48f5689cfde/arastirma/claude-ogrenilmis-gecis/model/sade.py)

**Deney için referans uygulama. Kabul koşullarını geçmedi.** Yalnız Python ekran kuralı veriliyor. Ürün shader'ı, sürüm veya oyun ayarı içermiyor.

## Claude için çağrı

Özgün `sade.py` ve `sade_renk.py` aynı dizinde olmalı. Dışarıdan verilen ağ dışında yalnız NumPy ve OpenCV gerekir.

```python
from sade_renk import SadeRenk

s = SadeRenk()
# Her karede aynı nesne kullanılır.
ekran = s.kare(x, mv, ag)
```

`x` ve ekran, H×W×3 RGB float32, 0–255. `mv` H×W×2, geriye doğru piksel. `ag(girdi, gecis)` tam görüntüyü döndürür. Geçiş numarası 1 veya 2. Sıfırlamak için yeni nesne oluşturulur. Dönüş değeri veya aşağıdaki ekrana özel katkılar ağa ya da sonraki kareye yazılmaz. Ağırlık eğitimi yapılmaz.

## Shader'a aktarırken işlem sırası

1. Sade'nin `hazirla` çağrısını ve ağ geçmişini olduğu gibi koru. İlk karede A ve B çalışır. Sonrasında tek karede B girdisi her zaman `clip(x + hazırlanmış_A)`, çift karede A girdisi `x`. Katkı yuvalarına yalnız Sade'nin orijinal değerleri yazılır.
2. Sade'nin piramitten önceki taşınmış, sabit HUD ile karışmış iki katkısını `m`, piramitten çıkmış karşılıklarını `p` olarak al. Python uygulaması özgün fonksiyonu değiştirmemek için `m` değerini aynı örneklemeyle tekrar kurar. Güven `T` her iki yolda özgün Sade'den gelir.
3. Önceki RGB'yi hareketle örnekle. Hareket uyumunda önceki kare vektörünü önceki konumda en yakın komşuyla oku. Ekran dışı uyumu sıfırla. Renk değişiminde üç kanalın en büyük mutlak farkını al. Yüzey benzerliğinde 5×5 parlaklık korelasyonu ve iki karede de düz, renk değişimi yerel olarak tutarlı olan alanların güveninden büyük olanı kullan.
4. `s` hareket uyumu, `c` renk değişimi, `h` yapı benzerliği olsun. Yumuşak ağırlıklar `L = s*c*h` ve `O = (1-s) + s*c*(1-h)`. İkisi toplamı en fazla 1 olur. Güven yüksekken piramidin etkisi zaten azdır. Işık etkisi ayrıca `1-T` ile azaltılır. Derinlik olmadığı için O gerçek açılmanın kestirimidir. Hareket sıçraması, görüntü sınırı ve farklı görünen aynı yüzey de O üretebilir.
5. Ekrandaki her iki katkı için orijinal dolgu denetimi `q = p`. Koru kolu `q = m + O*(p-m)`. Ölçekle kolu buna `L*(1-T)*(r-1)*m` ekler. `r`, bugünkü ve hareketle örneklenmiş önceki 5×5 ortalama parlaklıklara 8 kod eklenip oranlarının 0,5–2 arasına sıkıştırılmasıdır. Renk kanalları aynı oranı alır. `O=1` ise tam Sade dolgusu, `L=1` ise komşu dolgusu olmadan taşınan katkı kullanılır.
6. `f` taze katkı, `d = f - q_aynı`, `Y = dot(d, (0.2126, 0.7152, 0.0722))`. Ortak kısım her kanala aynı Y değerini ekler. Tablodaki `F` son terimdir. Ekranı `clip(x + f + q_diğer + F, 0, 255)` olarak döndür. `T=1` için doğrudan özgün ekranı kullan.

| Kural | F |
|---|---|
| a | `(1-T)*0.6*d` |
| b | `(1-T)*0.6*Y` |
| c | `(1-T)*(0.6*Y + 0.3*(d-Y))` |
| d | `(1-T)*0.6*Y + clamp(dot(w,v)/max(dot(v,v),1e-6),0,1)*v` |

d kolunda `w = (1-T)*0.6*(d-Y)`. `v`, diğer katkının `p - T*m` değerinden kendi ortak parlaklığı çıkarıldığında kalan renk yönüdür. Sınır, sadece son terimin renk düzeltmesine uygulanır. Tüm görüntünün rengini tek yöne zorlamaz. Tam eşikler ve sınır örneklemesi [sade_renk.py](sade_renk.py) içindedir. `light` ve `reveal` tanı haritaları sırasıyla `(1-T)*L` ve `(1-T)*O`. Bunların 0,5 üzeri veya eşit payları rapor içindir. Uygulamada sert eşik kullanılmaz.

## Ölçüm

[Önceki deneyin](SADE-TEKRAR.md) büyük Silver ağı, otomatik maskesi, SDR ayarları, hareketi ve ayrı geçmişleri kullanılır. t=0,1,2 ısınma, t=3…9 puanlama. Yöntem her geçişin kendi sayacını kullanır. İki Gerçek 2 referansı t+1009 ve t+2027 ile çalışır. Ölçüler 0–255 ölçeğinde ortalama `(M-R1)*(M-R2)` olarak hesaplanır. Renk hatası farkı R−G ve B−G bileşenlerinde ölçer. Titreme hareketle hizalanmış artıkların zamansal ikinci farkının dörde bölünmesiyle, iz ise aynı arka planın nesneli ve nesnesiz tekrarlarında artıkların farkıyla hesaplanır. Çarpım bu işlemlerden sonra alınır. RGB, renk ve titreme ayrı ölçülerdir. Her grup içinde örnekler piksel sayısına göre ağırlıklıdır. İz puanı görsel iz yüzdesi değildir.

Yerelde hızlı ışık etiketi iki karede de açık arka planda herhangi bir kanalın 24 koddan fazla değişmesidir. Yerel olay kümesi bu örneklerle ilk açılmanın ayrık birleşimidir. Ortak dizilerde olay maskesi hareket sonrası ortalama mutlak RGB farkı 10 kodu aşan veya kadraj dışına giden örneklerdir. Geometrik açılma ortakta ayrıca katmanlardan bulunur. Etiketler ekran hesabına girmez. Hızlı ışık için ortakta bağımsız etiket yoktur. İz için 20, 21 ve 24 eşlenmiştir.

## Tekrarlama

[Önceki komutlardaki](SADE-TEKRAR.md) `args`, `teacher`, `S`, `SOURCES` ve varsa hızlandırma ortamıyla, araştırma klasöründen çalıştırılır. `CLAUDE` sabit sade.py dosyasının yoludur. İki CPU işi kullanılırsa üretim adımları `--shard 0` ve `--shard 1` olarak bölünür. Burada her işlem dört iş parçacığı ve `--accelerated` ile çalıştı. Kayıt dosyaları yerel ve özeldir.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export CLAUDE="$CLA/model/sade.py"
C=local/color
mkdir -p "$C"
python -m pytest -q alternating/test_color.py
python -m alternating.color_capture "$C/train" "$CLAUDE" "$NR_BIG" --accelerated
python -m alternating.color_train "$C/train" "$CLAUDE" "$C/color_training.json"
```

Seçim kaydı [color_training.json](color_training.json) ile karşılaştırılır. Sınav kodu sabit seçimin adını denetler. Önceki deneyin kontrol ve Gerçek 2 kayıtları korunur. Yeni ekran bir kez çalışır. Paralel Sade, aynı girişe aynı yanıtı alır. Önce ağ girdileri, sıra ve yuvalar, ardından önceki kayıttaki iki katkı ve ekran denetlenir.

```bash
python -m alternating.color_run "${args[@]}" "${teacher[@]}" --cache "$S/exam" --candidate "$C/exam" --accelerated
python -m alternating.color_eval "${args[@]}" --cache "$S/exam" --sources "$SOURCES" --candidate "$C/exam" --out "$C/out"
python -m alternating.color_verdict "$C/exam" "$C/out"
```

[Karar kaydı](color_verdict.json) tam kesinlikteki değerleri kullanır. [Dizi sonuçları](color_clips.json) ve [grup sonuçları](color_summary.json) yalnız sayısal özetler içerir. Oyun kaydı, ağırlık ve ekran görüntüleri paylaşılmaz.

