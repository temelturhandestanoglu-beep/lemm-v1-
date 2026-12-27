# 26. seri için çift saçaklı açılma sınavı

**Kör girdi kaydı.** Bu aşamada yalnız sahne üreten C++ kodu, Python karşılığı ve yapay adres dizileri sınandı. Hiçbir aday, ağ, GLSL derlemesi veya Vulkan çalıştırılmadı. Ölçüm için yöntem listesi ve ikili dosyalar ayrıca dondurulacak. Sahne önceden incelenmiş kaynak görüntüden, yöntem çıktısından veya hedeften türetilmedi.

## Bağımsız değişkenler

384×216 boyutunda, 12 karelik olay ve aynı zeminin iki örtücü de bulunmayan eşi kullanılır. Güç 3,00. Aynı fiziksel merkezin altı açık yaşı ve aralarındaki beş adım izlenir. Kamera sabittir. İki örtücü farklı eğriler boyunca karşı yönlere çekilir. Dörtte piksel konumları ilk yedi karede değişir ve 6–11. karelerin konumları aynıdır. Gövdeler kırpılmış elipslerden ve uçları farklı uzunlukta, bir pikselden ince eğik kıllardan oluşur.

Her piksel 4×4 örnekle hesaplanır. Yakın örtücü örnek başına önceliklidir. Görünür yakın, görünür uzak ve açık örneklerin kod değerleri ağırlıklı ortalanır. Tam yarımlar yukarı yuvarlanır. Örtücüler için tek hareket ve derinlik özniteliği bulunduğundan daha çok görünür örnek sağlayan örtücü seçilir. Eşitlikte yakın olan önceliklidir. Birleştirilmiş kenar örneğinin bütün renk bileşenlerini tek vektörle izlemek mümkün değildir.

Zeminin solunda koyu düz yüzey, ortasında sıklığı değişen ince eğik çizgiler, sağında renkli örgü vardır. Örgünün iki rengi (62,26,16) ve (14,33,88) aynı kod parlaklığını verir. İki örtücüdeki (231,147,98) ve (36,198,167) çifti de kendi içinde eş parlaklıktadır. Hesap (2126 R + 7152 G + 722 B) / 10000. Örtüşme sonrasında RGB8'e yuvarlanan ara değerler renk çiftleri arasında en fazla bir kod parlaklık farkı verebilir.

Üç bağımsız ikili değişim sekiz koşul oluşturur. `blind26run.TWINS` her satırda diğer ikisini sabit tutan dört karşılaştırmayı listeler.

| Değişim | Sabit kalan | Değişen |
|---|---|---|
| Öteleme | Fiziksel sahne, zaman, vektör, renk | RGBA, derinlik ve vektör düzlemleri birlikte (+7,+5) piksel döngüsel ötelenir. Merkezler kenardan sarılmaz. |
| Hareket | Renk, derinlik, örtülme, açılış | Doğru ters vektöre karşı 1–6. karelerde bazı örtülü merkezlerde diğer örtücünün vektörü veya değişen işaretle (+0,75,−0,50) piksel sapma |
| Renk | Yörünge, örtülme, derinlik ve hareket | Yakın ve uzak örtücülerin renkleri yer değiştirir. Örtücüsüz eş aynı kalır. |

Doğru vektör önceki konum eksi şimdiki konumdur. Zemin, ilk kare ve hareketsiz son aralıkta sıfırdır. Bozuk vektör konumları ötelenmeden önceki fiziksel koordinatlarla seçilir. Hareket RG16F, derinlik R32F, renk RGBA8, alfa 255. Yakın, uzak ve zemin derinlikleri sırasıyla 0,25, 0,5625 ve 0,8125.

## Önceden sabitlenen adresler

Bir merkez en son örtüldüğü kareyi izleyen ilk açık karede alınır. O kareden dizinin sonuna dek 5×5 çevresi tamamen açık kalır. Beş piksellik görüntü sınırı ve x ≥ 330 sessiz şeridi korunur. `coordinates(case)` satır sırasında sıfır tabanlı (x, y, ilk açık kare) dizisi verir. Sekiz koşulda aynı dizinin aynı satırı aynı fiziksel noktadır.

- **8.486 ayrı merkez.** Başlangıçlar 1–6. karelerde sırasıyla 1.388, 722, 665, 1.846, 2.470 ve 1.395. Ötelenince 5.120 merkez başka bir 16×16 çalışma grubuna düşer.
- Önceki karede 1.525 merkezde 1–4, 3.391 merkezde 5–15, 3.570 merkezde 16 örtülü alt örnek vardır. İki örtücü de aynı pikselde 209 merkezde görünür. 134 merkezde en az bir uzak örnek yakın örtücü arkasındadır.
- 2.068 düz, 3.400 tellerin arası, 1.084 tel, 965 mavi ve 969 kırmızı örgü merkezi. `would_swap` ve `would_bias` bozuk vektörlü akışta önceki karenin 1.070 ve 2.434 merkezini işaretler. Aynı seçimler doğru akışta da verilir.
- Sekiz koşulda toplam 67.888 merkez-koşul ve 407.328 eşli merkez-yaş. Bunlar 67.888 bağımsız konum değildir. Ağ ve yöntem başına 192 görüntü karesi, 2.443.968 iz baytı.

Adaylar yalnız görüntü, hareket ve derinlik girdilerini görebilir. Maskeler, alt örnek sayıları, öteleme eşlemesi ve hatalı vektör sınıfları tanı içindir. Gelecekte önce olay ile yöntemin kendi örtücüsüz eşini karşılaştırın. İkizler arasında aynı adres ve yaşta **işaretli olay−eş farkının değişimini** ayrıca ölçün. Ötelemede olay ve eşin kendi değişimlerini de ayırın. Grupta kalan ve grup değiştiren merkezleri, tek telli bölgeleri ve koyu zemini ayrı tutun. Renk değişiminde R−G ve B−G kalıntılarını, vektör değişiminde bozulmuş adresleri ve diğer merkezleri ayırın. Bir ikizdeki kazanç öbüründeki kaybı silmez. Öteleme ve renk tanıları tek başına görüntü kalitesi veya görsel kusur kanıtı sağlamaz.

## Şimdi çalıştırılabilen CPU denetimleri

Odak dizininde aşağıdaki komutlar aday veya ağ kullanmaz.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B -m unittest -v test_blind26 test_blind26run
taskset -c 3 python3 -B blind26.py --check
```

Dokuz sınama geçti. C++ sürümü satır dolguları farklı olan üç düzleme yazar. Python her karede renk, hareket, derinlik baytlarını, bütün başlangıç adreslerini ve adres kodlu yapay izleri karşılaştırır. Ötelemeler ayrıca tam düzlemler üzerinde denetlenir. [Girdi kaydı](evidence/blind26_scene.json) SHA-256 değeri `fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0`. Gelecekte kullanılacak C++ metni `blind26.harness()` ile üretilir. SHA-256 değeri `ee82729ecdedd2639e3d8af494cb032dbfd637b7e59b22011c1ecd709d480093`. [Phaseveil](PHASEVEIL.md) ölçüm, eşleme ve ikili iz yardımcıları özel bağlamda kullanıldı. Eski sahne ve kayıtları değişmez.

## Gelecekteki ayrı çalıştırma

Bu bölüm henüz uygulanmadı. Aşağıdaki örnekte `candidate_dir` ve `label` önceden sabitlenecek gerçek dizin ve etikettir. Kontrol sırası [Phaseveil çalıştırıcısı](PHASEVEILRUN.md) ile aynıdır. Yeni kontrol ve adayları `ad=dizin` biçiminde sonuna ekleyin. Kaynak ve iki SPV'nin yanı sıra V3 destek dosyaları denetlenir. GLSL yeniden derlenmez.

```bash
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
old=/workspace/scratch/orchardsurface/tmpil6ayty9
work=$(mktemp -d /workspace/scratch/blind26.XXXXXX)
taskset -c 3 python3 -B blind26run.py manifest "$work/methods.json" \
  V3=/workspace/scratch/v3 aspen="$old/aspen" \
  plum=/workspace/scratch/weight24/plum variance=/workspace/scratch/weight24/variance \
  "$label=$candidate_dir"
```

Çıkan liste ve `manifest_sha` özeti yöntem seçimiyle birlikte ölçümden önce kaydedilir. Hazırlamada yalnız C++ hostu derlenir. Hazırlama çıktısı `prepared_sha` olarak ayrıca saklanır. Sadece `run` komutu ağları çalıştırır.

```bash
taskset -c 3 python3 -B blind26run.py prepare "$old" "$work/methods.json" "$manifest_sha" "$work/run"
taskset -c 3 python3 -B blind26run.py inspect "$work/run" "$prepared_sha"
taskset -c 3 python3 -B blind26run.py run "$work/run" "$prepared_sha"
taskset -c 3 python3 -B blind26run.py verify "$work/run" "$prepared_sha"
```

İzler `blind26.blocks(path, names)` ile koşul sırasına göre okunur. Eksenler yöntem, olay/eş, yaş, merkez ve RGB. Farklardan önce işaretli tamsayıya dönüştürün. Girdi üreticisinin bu kaydı, gelecekteki bir yönteme ait ölçüm veya kabul değildir.
