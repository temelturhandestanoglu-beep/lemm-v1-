# İki geçişte ortak adım sınırı

## Ölçüm öncesi tanım

[Önceki yarı taşıma](STILLPAIR.md) geçerli geçmişte duvarın izini azaltırken, özellikle geçmiş yeni geçerli olduğunda dokulu bölgelerde ve ışıkta bazı sert dönüşler üretti. Bu deney aynı iki hedefe doğru giderken bir kanalda büyük adım istendiğinde her iki geçişi birlikte sınar.

P ve Q duvar düzeltmesinden sonraki iki RGB değeri. P₀ ve Q₀ aynı karenin g_first ve g_both değerlerinin [0,1] aralığına kırpılmış hâli. D, her iki RGB farkının altı bileşenindeki en büyük mutlak farkın 255 katı. Sınır L yalnız 1 veya 2 RGB8 kodu. İki sürüm için ayrı eşik ayarı yapılmayacak.

    D = 255 max(‖P₀−P‖∞, ‖Q₀−Q‖∞)
    w = L / max(2L, D)
    P′ = (1−w)P + wP₀
    Q′ = (1−w)Q + wQ₀

D ≤ 2L iken önceki w = 0,5 aynen korunur. D > 2L iken wD = L. Bu seçim gerçek sayılarda iki geçişin kanal başına uygulanan adımını sınırlar ve 6 boyutlu hareketin yönünü korur. D = 0 için de tanımlıdır. Q−P farkındaki değişim en çok 2L olabilir. Daha sonra uygulanan ton, RGB sınırlaması, FP16 saklama ve yuvarlamanın son pikselde veya ardışık kareler arasında L kadar sınır sağlayacağı iddia edilmiyor.

Müdahale koşulu öncekiyle aynı. Güç 3,00, grup içi çalışma, geçmiş geçerli, boşluk sıfır, g_new pozitif, hareket 0,25 pikselin altında ve v4_change sıfır. İki geçiş dışında değişiklik yapılmayacak. V3, Beech ve önceki yarı taşıma karşılaştırmaları iki ağda düz 30, düz 60, dokulu 30 ve koyu aydınlanmadaki aynı altı açık yaşı kapsayacak. Önceki gibi işaretli hata, uzaklaşma ve geri dönüş, geçmiş geçerliliği ve en kötü piksel ile 5 × 5 pencere raporlanacak. Bu dar tanı için yeni bir kabul eşiği yok.

## Ölçüm sonuçları

**1 kod sınırı ilk geçerli geçişin hatasını azalttı, iki uç da geçerliyken hatayı tekrar artırdı.** Bu durum iki ağın dokulu duvar ve ışık koşullarının dördünde de görüldü. En belirgin değişim alt ağın dokulu 30 koşulunda. V3'e göre en kötü 5 × 5 geçiş artışı yarı taşımada 158, 1 kod sınırında 109 ve 2 kod sınırında 155 kod². Beech'in 67 kod² değeri aşıldı.

İki sınır da sekiz koşulda ortalama iz, zamansal RMS ve sıfırdan uzaklaşmayı V3'ün altında tuttu. Düz duvarlarda iki tanının ve önceki yarı taşımanın ölçülen altı yaştaki RGB8 sonuçları tamamen eşleşti. Düz duvardaki iyileşme önceki yarı taşıma ile zaten elde edilmişti. Buradaki karşılaştırma yeni bir aday seçmek için kullanılmadı.

### Ortalama iz ve değişim

Her hücrede **ortalama mutlak iz / zamansal RMS** var. İşaretli hata aynı yöntemin olaylı ve olaysız çıktıları arasındaki RGB8 farkı. İz altı yaşın mutlak kanal hatası ortalaması. RMS ardışık beş geçişte işaretli hatadaki değişimin kare ortalamasının kökü. Birim RGB8 kodu. Yarı sütunu önceki sınırsız w = 0,5 sonucudur.

| Ağ ve koşul | V3 | Beech | Yarı | 1 kod | 2 kod |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,03027 / 0,16100 | 0,03027 / 0,16100 | 0,03027 / 0,16100 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,02568 / 0,13048 | 0,02568 / 0,13048 | 0,02568 / 0,13048 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,46419 / 0,59150 | 0,46815 / 0,59003 | 0,46441 / 0,59131 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,43320 / 1,01037 | 0,43656 / 1,00710 | 0,43327 / 1,01017 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,03500 / 0,18236 | 0,03500 / 0,18236 | 0,03500 / 0,18236 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,01929 / 0,13612 | 0,01929 / 0,13612 | 0,01929 / 0,13612 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,42043 / 0,62087 | 0,42205 / 0,61748 | 0,42043 / 0,62078 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,33005 / 0,81717 | 0,33079 / 0,81681 | 0,33005 / 0,81717 |

### Uzaklaşma ve geri dönüş

Her hücrede beş geçişin **sıfırdan uzaklaşma / sıfıra dönüş** toplamları var. Ortak birim kanal kodu. Uzaklaşma mutlak hatadaki artışı, dönüş azalışı sayar. İşaret tersine döndüğünde iki mutlak hatanın küçüğü iki sayıya da eklenir. Toplamları kanal başına mutlak değişimi verir. Örnek sayıları koşullara göre değişir.

| Ağ ve koşul | V3 | Beech | Yarı | 1 kod | 2 kod |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 4.518 / 1.794 | 3.254 / 5.716 | 639 / 3.705 | 639 / 3.705 | 639 / 3.705 |
| base düz 60 | 1.157 / 209 | 367 / 1.086 | 209 / 1.003 | 209 / 1.003 | 209 / 1.003 |
| base dokulu 30 | 11.334 / 41.716 | 7.916 / 38.251 | 4.714 / 39.481 | 4.769 / 39.536 | 4.716 / 39.483 |
| base ışık | 48.368 / 669.253 | 41.129 / 433.689 | 18.913 / 423.498 | 19.651 / 424.236 | 18.925 / 423.510 |
| alt düz 30 | 1.929 / 8.757 | 2.469 / 5.522 | 903 / 4.650 | 903 / 4.650 | 903 / 4.650 |
| alt düz 60 | 366 / 2.535 | 499 / 1.442 | 53 / 1.212 | 53 / 1.212 | 53 / 1.212 |
| alt dokulu 30 | 14.599 / 38.044 | 9.579 / 36.277 | 6.680 / 36.894 | 6.631 / 36.845 | 6.678 / 36.892 |
| alt ışık | 42.990 / 477.770 | 34.523 / 331.883 | 14.933 / 320.537 | 15.133 / 320.737 | 14.934 / 320.538 |

### Geçmiş ilk geçerli olduğunda

Aşağıdaki değerler sınırsız yarı taşımaya göre toplam zamansal kare hata farkı. Birim kod². Negatif sayı kazanç. 0→1 geçersiz geçmişten geçerli geçmişe, 1→1 her iki uçta da geçerli geçmişe karşılık geliyor. Diğer geçişler ve dört düz duvar satırı sıfır.

| Ağ ve koşul | 1 kod 0→1 | 1 kod 1→1 | 1 kod net | 2 kod 0→1 | 2 kod 1→1 | 2 kod net |
|---|---:|---:|---:|---:|---:|---:|
| base dokulu 30 | −1.073 | +783 | −290 | −82 | +44 | −38 |
| base ışık | −12.581 | +4.959 | −7.622 | −665 | +195 | −470 |
| alt dokulu 30 | −733 | +31 | −702 | −10 | −8 | −18 |
| alt ışık | −1.331 | +655 | −676 | +3 | +1 | +4 |

İki ağın dokulu ve ışık koşullarında 1 kod sınırı yarı taşımaya göre net kare hatayı azalttı, ancak altı yaşın ortalama izini her defasında artırdı. Alt ışıkta 2 kod sınırı sadece bir pikselin ikinci yaştaki RGB8 çıktısını değiştirdi ve net kare hata 4 kod² arttı. Üstteki yuvarlanmış ortalamalar bu kadar küçük ayrımları saklayabilir.

### Kötü konumlar

Aşağıda V3'e göre en büyük **tek piksel / 5 × 5 pencere** zamansal kare hata artışları var. Birim kod². Her konumda kanallar toplanır. Pencerenin tüm merkezleri aynı yaş ve kareye aittir. Her yöntemin en kötü konumu farklı olabilir.

| Ağ ve koşul | Beech | Yarı | 1 kod | 2 kod |
|---|---:|---:|---:|---:|
| base düz 30 | 2 / 47 | 1 / 25 | 1 / 25 | 1 / 25 |
| base düz 60 | 2 / 25 | 1 / 25 | 1 / 25 | 1 / 25 |
| base dokulu 30 | 30 / 112 | 48 / 181 | 39 / 174 | 48 / 181 |
| base ışık | 43 / 184 | 129 / 422 | 75 / 411 | 100 / 422 |
| alt düz 30 | 2 / 39 | 2 / 39 | 2 / 39 | 2 / 39 |
| alt düz 60 | 3 / 25 | 3 / 15 | 3 / 15 | 3 / 15 |
| alt dokulu 30 | 13 / 67 | 31 / 158 | 17 / 109 | 31 / 155 |
| alt ışık | 49 / 603 | 49 / 603 | 49 / 603 | 49 / 603 |

* Dokulu 30’da yarı ve iki sınırlı tanı için en kötü pencere base ağda (73,112), 4 numaralı karede, alt ağda (106,101), 6 numaralı karede. Bunlar ikinci yaşa geçişler.
* Base ışıkta (107,71), 7 numaralı karede ikinci yaşın pencere artışı 422'den 411 kod²'ye indi. Aynı ağda 1 kod sınırının yarıya göre en büyük ek pencere kaybı bir kare sonra (156,185) konumunda +93 kod². İlk geçişin yumuşaması hatanın bir kısmını sonraya taşıdı.
* Alt ışıkta (371,207), 7 numaralı karedeki en kötü pencere Beech ve üç tanıda da +603 kod². Bu bölgede müdahale, V3'e göre kaybı gideremedi.

### Kayıt ve tekrar

[Tanım ve ölçüm betiği](pairlimit.py), [ham toplamlar](evidence/pairlimit.json) ve [denetim](test_pairlimit.py) aynı sabit koşulları kullanır. Ölçüm öncesi bölümün SHA-256 özeti `d794074a2deb8f33af05509630f854098e853fb0e309af9802e9c6b3db959fb8`. Betik bu bölümü sonuç başlığından önceki son boş satır dahil doğrular.

Yerel llvmpipe, LLVM 20.1.2, Mesa 25.2.8 ile 384 × 216 çözünürlükte 2 ağ × 4 koşul × 2 eş × 3 yöntem × 12 kare = **576 yeni kare** işlendi. Bu üç yöntem V3 ve iki sınırlı tanıdır. Beech ve yarı taşımanın önceki hazır çıktıları SHA-256 özetleriyle karşılaştırıldı. V3'ün ölçülen 7.497.648 kanalı ve 24 satırı iki eski yerel kayıtla aynı. Beech ve V3 için 48 CI satırı, yarı taşıma için önceki yerel 24 satır doğrulandı. Bu iki tanı yerel yazılımsal Vulkan deneyi. Fiziksel GPU, oyun veya süre ölçümü yapılmadı.

Çalışan SPIR-V'de Beech, yarı ve iki sınırlı tanı için 173 görüntü okuma, 47 yazma ve 18 bariyer var. Matematik komutu sayısı aynı sırayla 1.987, 1.993, 1.999 ve 1.999. Hiçbir olaysız eşte, geçersiz geçmişte veya g_new pozitif değilken yarı taşımadan ayrılan kanal bulunmadı. [Önceki deneydeki](STILLPAIR.md) gibi v4_change = 0, doğrudan renk ölçümü veya yüksek uyum nedeniyle erken dönüşten gelebilir. Geçerlilik, ek müdahalenin tüm koşullarının sağlandığını tek başına göstermez.

Kayıttaki `contrasts` sağdaki yöntem eksi soldaki yöntemi gösterir. `worst_step` geçişin, `worst` mutlak izin en büyük artışını verir. `spots` tepe merkezlerinin altı işaretli RGB hata vektörünü taşır. x, y ve kare sıfırdan, yaş birden başlar. `changes` sınırsız yarıya göre değişen merkezleri sayar.

Kayıttan doğrulama için ilk komut yeterlidir. Yeniden ölçüm için [Glade](GLADESURFACE.md) ve [yarı taşıma](STILLPAIR.md) klasörlerini kullanın. Odak dizininde aynı yerel Mesa ortamıyla `v3` dondurulmuş ikililer, `result` Glade geçici klasörü, `half` önceki yarı taşımanın `record.json` ve iki ham ağ dosyasını içeren geçici klasörüdür.

```bash
taskset -c 3 python3 -B test_pairlimit.py
export TMPDIR=/workspace/scratch/pairlimit
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B pairlimit.py --capture "$v3" "$result" | tee "$log"
limited=$(head -1 "$log")
taskset -c 3 python3 -B pairlimit.py --collect "$limited" "$result" "$half"
taskset -c 3 python3 -B test_pairlimit.py
```
