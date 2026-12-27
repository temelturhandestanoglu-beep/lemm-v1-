# Drift 30 · Açılan zeminde hatalı hareket ve ani kamera duruşu

**Ön kayıt, güç 3,00.** [Üretici](drift30.py) ve [kaynak kimlikleri](evidence/drift30_plan.json) yalnız girdi düzenini tanımlar. Kamera durduğunda yeni vektör hatası kesilirse açılma izinde nelerin kaldığını inceleyeceğiz. Yöntem listesi ve tek aday ayrıca sabitlenmeden tam sahne üretilmeyecek. Bu aşamada yöntem çıktısı, gerçek konum listesi, sonuç veya kabul kararı yok.

## Önceki sınavlardan farkı

| Düzen | Kamerada ve hareket rehberinde değişen |
|---|---|
| [Eğik yarık](DIAGONAL.md) | Kamera sabit. Örtücünün bazı vektörleri silinir. |
| [Çift saçak](BLIND26.md) | Kamera sabit. Örtülü piksellerde vektör değiştirilir veya kaydırılır. |
| [Fener](LANTERN27.md) | Işık ve hareket örnekleme hızı değişir. |
| [Harbor](HARBOR28.md) | Dünya adresi izlenir. Kamera frenler, bekler ve döner. Vektör doğrudur. |
| Drift | Yeni açılan **arka plan** piksellerinde doğru vektör, ters yöndeki ön katmanın vektörü ve eksik vektör karşılaştırılır. Kamera aniden durur. |

İncelenen eşli sahnelerde bu birleşim veya 448×256 çözünürlük kullanılmamıştı. Hareket rehberini bozma fikri daha önce başka düzenlerde de sınandı. Buradaki bağımsızlık, yeni sahne ve koşulların aday seçimi dışında kalmasına bağlıdır.

## Altı koşul

Her dizide 24 kare vardır. Dünya sabit bir koyu bölge, taneli yüzey ve tek piksellik sıcak çizgilerden oluşur. Önde ortası açık köşeli bir halka, arkasında çentikli eğik çubuk vardır. İkisi 18 kare boyunca ters yönlerde ilerler ve son konumda bekler. Çakışmada öndeki yüzey görünür. Her olayla **aynı kamerayı izleyen örtücüsüz eş** ayrıca yürütülür. Bu eş daima doğru zemin vektörünü alır.

Kamera ilk karede sabittir. Sonra her adımda üç piksel sağa gider. `early` için 8, `late` için 14 son hareketli karedir. İlk duruş kareleri 9 ve 15'tir. İki yolda da örtücüler kamera durduktan sonra hareket etmeyi sürdürür. Dünya sütunu x, kamera konumu c ise ekran sütunu (x−c) mod 448 olur. Dış kenarlarda dünya yatay çevrimlidir. İzlenen bölgeler sarılamaz.

Vektör önceki ekran konumundan güncel konum çıkarılarak hesaplanır. İlk karede sıfırdır. Müdahale yalnız kamera hareket ederken, önceki karede yakın örtücü altında kalmış, şimdi iki örtücüden de kurtulmuş ve sağında 1–6 piksel içinde görünür yakın yüzey bulunan dünya adreslerinde yapılır. Arama kenardan sarılmaz. Başka piksellerin rehberi korunur.

| Koşul | Seçilen zeminin geri vektörü (piksel) | Anlamı |
|---|---|---|
| `exact` | (+3, 0) | Doğru zemin hareketi |
| `spill` | (−7, −2) | Sağdaki ön katmanın ters yönlü hareketi |
| `missing` | (0, 0) | Bu piksel için eksik bilgi sıfırla temsil edilir |

Eksik vektör tüm hareket dokusunu kapatmaz. Üç koşulda renk RGBA8, alfa 255, derinlik R32F ve adresler aynıdır. Yakın, uzak ve zemin derinlikleri 0,25, 0,5625 ve 0,875. Hareket RG16F. İlk duruş karesinden itibaren rehberler de birebir aynıdır. Bu noktadan sonraki ikiz farkı önceki müdahalenin kalan etkisini gösterir. Olay ile örtücüsüz eş arasındaki fark tek başına bu yorumu sağlamaz.

## Sonraki koşucu için sözleşme

- Sıra `exact/early`, `exact/late`, `spill/early`, `spill/late`, `missing/early`, `missing/late`. Altı olay × iki eş × 24 kare, ağ ve yöntem başına 288 kare yapar. İki yazılımsal ağda yöntem başına 576 kare ve 12 koşul vardır. Bunlar aynı fiziksel sahnenin tekrarlarıdır.
- `drift30.fixture()`, `harness()`, `staged()` ve `check()` Harbor arayüzlerini izler. Önce yöntemler, kaynaklar ve iki SPIR-V her yönteme bağlanmalı. Ön kayıt ile liste doğrulandıktan sonra gelecekteki koşucu `check()` çağırıp dönen giriş kaydına iki özeti eklemeli. Şimdiki komut satırı yalnız planı yazar veya karşılaştırır.
- İlerideki CPU denetimi, aynı C++ sahne metnini kullanan ağsız bir programla satır dolgulu renk, vektör ve derinlik düzlemlerini Python karşılıklarıyla bayt bayt eşler. Bütün dünya adresleri, altı yaştaki ekran adreslerini kodlayan yapay izler, sınıf maskeleri ve kırpım sırası denetlenir. İkizlerde renk ve derinlik sabit, örtücüsüz eş özdeş, vektör farkı tam olarak izin verilen maskede olmalıdır. `guide_support` her kare için olası müdahale alanıdır. Doğru koşulda da aynı sayı kaydedilir.
- C++ yalnız bütün dizi işlendikten sonra gösterilen RGB ve giriş renklerini dünya adresine hizalar. Geçmişe, ağ çağrılarına ve seçimlere müdahale etmez. `coordinates(case)` satır sırasıyla (x, y, ilk açık kare) verir. Son örtülmeyi izleyen bu kare 1–18 aralığında olmalı, 5×5 çevre o kareden sona kadar açık kalmalıdır. Altı yaş ve beş geçiş izlenir. `blocks` sırası yöntem, olay veya eş, yaş, merkez, RGB'dir.
- `groups` içindeki `would_edit` aynı kamera yolunun üç koşulunda da ilk açık karesinde müdahaleye uygun olan merkezleri verir. `moving_unedited` hareket sırasında kalanlardır. `during` altı yaşın tamamı hareketli, `straddle` duruşu kesen, `at_stop` tam ilk duruşta açılan, `after` daha geç açılan merkezlerdir. Son iki grupta da çevreden taşınan geçmiş etkisi kalabilir. Fiziksel koyu bölge ve çizgi sınırı çiftleri `detail_pairs` ile belirlenir. Bu bilgiler aday girdileri arasında yoktur.

## Puanlama sınırları

Puanlama ayrı kalır. [Phaseveil](phaseveilscore.py) ve [Harbor](harbor28run.py) kuralları korunur. Yeni koşucuda geometri üst sınırı 18, dizi uzunluğu 24 ve dünya sütunu 330'dan başlayan sessiz bant sayısı 23 × 246 × 113 × 3 = 1.918.062 olmalı. Günlük toleransı 10⁻¹⁰. V3 her koşulun ilk yöntemidir. İz MAE, dalga ve renk RMS, V3 sabitken bir kodu geçen yeni renk adımları, taşmalar, en kötü piksel, aynı yaşlı 5×5 pencere ve kare kayıpları koşul bazında korunur.

`TWINS` aynı ağ ve duruş zamanında doğru rehberle diğer iki rehberi ayrı eşler. Önce olay ve örtücüsüz eşin değişimlerini ayrı kaydetmek, ardından aynı adres ve yaşta işaretli olay−eş hatasının değişimini hesaplamak gerekir. Eşin ham çıktısında fark varsa onu da gösterip kaynağını araştırın. Duruş öncesi ve sonrası farkları ayrı tutun. Bu deney fiziksel GPU hızı veya gerçek oyun etkisi ölçmez.

## Şimdi izin verilen denetim

Odak dizininde aşağıdaki komutlar yalnız planı, küçük yapay dizileri ve kaynak bağlarını denetler.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B drift30.py --check-plan
taskset -c 3 python3 -B -m unittest -v test_drift30
```

[Denetimler](test_drift30.py) gerçek geometrinin üretimini engeller. C++20 sözdizimi CPU ve Vulkan host metinlerinde ayrı denetlendi. Uygulama yürütülmedi. Gerçek girdi baytlarının eşitliği ve maske kapsamı ancak yöntemler sabitlendikten sonra doğrulanabilir.
