# Drift 31 için sonuç denetimi

[Okuyucu](driftread32.py) V3, Shuttle ve tek yeni aday Pinion'u [Drift ön kaydındaki](DRIFT30.md) 12 koşulda karşılaştırır. Güç 3,00. İki kamera yolu, üç hareket rehberi ve iki vekil ağ aynı sahne ailesini kullanır. Bir konum birden fazla koşulda sayılabilir. Denetim ağı veya Vulkan'ı çalıştırmaz.

## İlk kayıt ve puan sabitlendikten sonra

Odak dizininde `record` ve `score` değişkenlerine ayrı ayrı doğrulanmış ilk kayıt ve puan SHA-256 değerlerini verin. Program `evidence/drift31_{record,score,input,prepared,methods}.json` dosyalarını okur. JSON çıktısı standart çıktıya gider. `--brief` koşul ayrıntılarını çıkarır, gruplara ve rehber türüne göre toplamları korur.

```bash
source /workspace/scratch/env.sh
reader=(taskset -c 3 python3 -B driftread32.py --record-sha "$record" --score-sha "$score")
"${reader[@]}" --brief
```

Kayıt, hazırlık, giriş, puan ve yöntem dosyalarının bağları, 11 eski yöntem kimliği, Pinion'un kaynak ve iki SPIR-V özeti denetlenir. [Koşucunun](driftrun31.py) kaynak, eşik, giriş, ikiz ve sonuç denetimleri de uygulanır. Bu işlem imzalı bir dosya kaynağını doğrulamaz. İlk iki özeti bağımsız biçimde sabitlemek gerekir.

Ham izler de mevcutsa `cap`, doğrudan `base.bin` ve `alt.bin` dosyalarını içeren dizindir.

```bash
"${reader[@]}" --traces "$cap"
```

Yalnız bu seçenek her ağın dosya boyutunu, SHA-256 özetini ve 12 yöntemin her birinin altı vaka bloğunu denetler. Dünya adresi, ekran dönüşümü ve maske özetleri kontrol edilir. Seçili üç yöntemin puanları, karşılaştırmaları, iz değişiminin kareleri toplamı, renk adımları, taşmaları ve aynı adresteki müdahale farkları tekrar hesaplanır. Bu değerlerle sabit puanlar uyuşmazsa rapor üretilmez. Kırpılmış ham veride tam kare günlükleri yoktur.

## Rapor nasıl okunur

- `overall` bütün koşulları, `by_mode` doğru (`exact`), taşan (`spill`) ve eksik (`missing`) vektörleri ayrı özetler. `records` ağ, rehber ve duruş zamanına göre her koşulu verir.
- `methods.pinion.means` içindeki iz MAE, dalga RMS ve renk RMS için tamsayı paylar birleştirilir. Paydalar sırasıyla toplam merkez sayısının 18, 15 ve 12 katıdır. RMS için bölme sonrası karekök alınır. `losses`, üç ortalamadan en az birinin V3'ü kesin aştığı koşul sayısıdır. Eşitlik kayıp sayılmaz.
- `new.scene_colour`, olay çıktısında V3 renk farkı sabitken bir kodu aşan yeni R−G veya B−G adımlarını sayar. `new.halo`, örtücüsüz eşin 3×3 parlaklık aralığını bir koddan fazla aşan ve V3'te bulunmayan taşmaları sayar. Bu sayımlar farklı paydalara dayanır.
- `worst` altında tek ad yöntem hatasını, `V3/pinion` veya `shuttle/pinion` gibi ikililer sağdaki yöntem eksi soldakinin aynı konumdaki hatasını verir. `worst`, `worst_step`, `worst_chroma` sırasıyla mutlak RGB toplamı, hareket ve renk hatasının kareleri toplamıdır. Piksel ve aynı yaşta 5×5 pencere toplamları için `delta`, kare için `mean = delta/count` kullanılır. Kareler sıfırdan, yaşlar birden başlar. `x` dünya adresi, `screen_x` o karedeki ekran sütunudur. Bir karenin tek piksel konumu yoktur.

## Hareketi duruştan ayırma

**Mutlak performans** her yöntemin olay ile kendi örtücüsüz eşi arasındaki hatasıdır. `methods.pinion.cohorts` daima kullanılabilir. `during` altı yaşı da kamera hareket ederken görülen, `straddle` duruşu kesen, `at_stop` ilk durağan karede açılan ve `after` daha geç açılan merkezlerdir. Bu dört grubun yaş başına toplamları ana puana eşit olmalıdır. Duruşu kesen grupta farklı açılış zamanları birlikte tutulur. Ham iz olmadan bu grubun ara yaşları kesin kamera zamanlarına ayrılamaz. Bu yüzden yalnız `--traces` ile `methods.pinion.windows` gelir.

**Müdahale duyarlılığı** aynı dünya adresi ve yaşta, hatalı rehberli çıktı eksi doğru rehberli çıktıdır. `sensitivity.spill` ve `sensitivity.missing` bu iki kıyası ayrı tutar. Aynı ağda ve aynı duruş zamanında `event` olay farkını, `bare` örtücüsüz eş farkını, `residual` ise işaretli olay−eş hatasındaki değişimi ölçer. Doğru durum ortak başvurudur. Örneğin `sensitivity.spill.methods.pinion.residual.post` kamera durduktan sonra kılavuz müdahalesinden kalan farkı gösterir. Küçük duyarlılık tek başına düşük mutlak hata göstermez. `pairs` içinde `unmatched_bare` boş değilse eşin kendi değişimi de incelenmelidir. Duyarlılığın kesin dönem toplamları puan kaydında bulunduğundan iki kullanımda da verilir.

Her iki bölümde `moving` son kamera hareketine kadar, `stop` ilk durağan kare, `after` sonraki durağan kareler içindir. `post = stop + after` ve **`all = moving + post`**. İlk durağan kare ikinci kez eklenmez. Tepe değerleri için toplam yerine en büyük değer kullanılır. Geçiş ikinci karesine atanır. Duruşa giriş adımı `stop` içinde, iki durağan kare arasındaki adım `after` içindedir. `n` merkez-yaş, `transitions` geçiş sayısıdır. Her dönem içindeki `moving` alanı hareket hata enerjisinin tamsayı toplamıdır. `means.temporal` bu toplamı geçiş sayısının üç katına bölüp karekökünü alır. Boş payda için `null` verilir.

## Yapay sınamalar

```bash
taskset -c 3 python3 -B -m unittest -v test_driftread32
```

[Sekiz test](test_driftread32.py) bellekte kurulan küçük dizilerle geçti. Duruşa girişin tek sayımı, eş farkı, sonradan kalan enerji, ham dosya ve blok bütünlüğü, değiştirilmiş puanların reddi denetlendi. Okuyucu hazırlanırken ilk Drift ölçümü, günlükleri ve ham arşivi açılmadı. Gerçek koşunun doğrulanması ayrıca yapılmalıdır.
