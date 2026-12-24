# Sade'nin beyaz sınır çizgisi: sınır yazımı

24 Aralık 2026. Yeni sahneler ağdan geçmeden önce yazıldı. Bir kez puanlanır, tutmayan sınır "geçti" yazılmaz.

Depo sahibinin üç kıstası (14:27): görüntü bozulmayacak, başka bozulma olmayacak, FPS düşmeyecek.

**Sınanan:** `GoruntuKoruma.h` içindeki `EdgeLine`, ürünün kendi HLSL metni. **Yeni sahneler:** çizilmiş figürlü dört sahne × 6 kare (`yeni_veri.py`), sekiz gerçek oyun ve örnek resmi × 5 kare (`yeni_gercek.py`). Hiçbiri ayarda kullanılmadı. Mochi'nin gerçek büyük ağı, Sade V3, 2,00 ve 3,00.

| | Ölçü | Sınır |
|---|---|---|
| 1 | Beyaz çizgi (çizilmiş sahneler): sınırda iki yandan da 6 basamaktan çok parlak pikselin payı | en çok filtresizin 1/5'i ya da %0,1 |
| 2 | Aynı fazlalığın %99'u | en çok 3 basamak |
| 3 | Gerçek resimlerde 2 basamaktan çok değişen piksel | her resimde en çok %1 |
| 4 | Kalan ince ayrıntı ve NR etkisi | her sahnede en az 0,98 ve 0,99 |
| 5 | Yeni koyu çizgi ya da nokta: 5×5 çevresinin filtresiz en koyusundan 3 basamak daha koyu piksel | 0 |
| 6 | Sınırda kareden kareye oynama | en çok 1,03 × filtresiz |
| 7 | En çok değişen yerlere gözle bakış | yeni kusur yok |
| 8 | Seçenek kapalıyken ve öbür yöntemlerde | eski görüntü, bit bit (GitHub'da, WARP) |
| 9 | Piksel başına ek okuma | bugünkü filtreninkinden çok değil (eski oyun yolu) |

Yazılımsal ölçümdür; oyun ve RX 9070 XT değildir.

## İlk puanlama (14:49): 5. sınır tutmadı

Çizilmiş dört sahnede 1–4 ve 6 tuttu, **5 tutmadı**: `h-gok`'ta 2,00'da 8, 3,00'da 15 piksel, çevresinin en koyusundan 11 basamağa kadar koyu çıktı.
Neden: figürün üstünde beyaz ve sarı şerit yan yana. Oyunda parlaklıkları eşit, NR beyazı daha çok açıyor. Kural "parlak yan" diye ikisinin
ortalamasını alınca beyazın sınırı fazla kısıldı. Gözle küçük kırık benekler olarak seçiliyor, yani gerçek kusur.

Düzeltme: parlak yandaki örnekler grenden (8 basamak) çok ayrılıyorsa parlak olanı sınır alınır; ayrıca sonuç, NR'nin 5×5 çevresindeki en koyu
pikselden aşağı inemez. Gerçek resimler (`gs`) bu sırada henüz ağdan geçiyordu ve puanlanmamıştı.

**İkinci sınav:** `h-*` artık ayar sahnesi sayılır. Yerine, bu kusura özellikle bakan dört yeni çizilmiş sahne (`yeni_veri2.py`: iki renk şerit, kar, gece ve
parlak figür, boyalı duvar önünde koşan kişi) × 6 kare. Sınırlar aynı. Bu bölüm sahneler ağdan geçmeden yazıldı.

### Ek sınır (14:53, `gs` ve yeni çizilmiş sahneler puanlanmadan)

Ayar sahnelerinde kuralın kendisi de benek doğurabiliyor: bir piksel kısılıp yanındaki kısılmayınca. Sayı `benek.py` ile: 3×3 ortancasından en az 8 basamak
ayrılan ve filtresizde öyle olmayan piksel. Bunun üzerine kural değişti: sonuç, pikselin içinde olduğu 3×3 parçaların en aydınlığının altına inemiyor (açma
işlemi), yani yalnız iki pikselden ince çizgi geri alınıyor, geniş ışıma olduğu gibi kalıyor. İki malzeme için ayrı kurala gerek kalmadı.

| | Ölçü | Sınır |
|---|---|---|
| 10 | Kuralın doğurduğu yeni koyu benek | sildiği beneklerin en çok 1/20'si |
| 11 | Kısılmadan kalmış parlak benek | sildiğinden az |

## Sonuç (24 Aralık, 14:57)

Ürünün son metni (`de58ac9a`), Sade V3. Gerçek resimler ve ikinci çizilmiş küme, kuralın son hâline göre bir kez puanlandı.

| | Ölçü | 2,00 | 3,00 | |
|---|---|---|---|---|
| 1 | >6 basamak pay, çizilmiş dört sahne | şerit 1,3→0,1 · kar 0,7→0,0 · gece 0,4→0,3 · boya 0,5→0,3 | 1,5→0,1 · 0,9→0,0 · 0,5→0,4 · 0,5→0,4 | **iki sahnede tutmadı** |
| 2 | Fazlalığın %99'u | 3,2 · 2,4 · 3,5 · 2,5 | 3,2 · 2,5 · 3,6 · 2,7 | **iki sahnede tutmadı** (3,2–3,6) |
| 3 | Gerçek resimde >2 değişen piksel | en çok %0,47 | en çok %0,54 | tuttu |
| 4 | İnce ayrıntı / NR etkisi | en az 0,991 / 0,998 | en az 0,989 / 0,998 | tuttu |
| 5 | Çevresinden koyu piksel | 0 | 0 | tuttu |
| 6 | Kareden kareye oynama | 3,56→3,55 | 3,65→3,64 | tuttu |
| 7 | Gözle | yeni kusur görülmedi | yeni kusur görülmedi | tuttu |
| 8 | Kapalıyken ve öbür yöntemlerde eski görüntü | | | GitHub'daki eski hale sınamaları |
| 9 | Piksel başına okuma, eski oyun yolu | | eskisi 28,5–36,0 → yenisi 5,3–11,0 | tuttu |
| 10 | Yeni koyu benek / silinen | 0,4 / 247 | 1,3 / 336 | tuttu |
| 11 | Kısılmadan kalan parlak / silinen | 45 / 247 | 57 / 336 | tuttu |

**1 ve 2'nin tutmayan sahneleri.** `gece` ve `boya`'da kalan pikseller (3,00'da beş karede 16 ve 48) büyütülüp tek tek bakıldı: duvardaki iki boyanın birleştiği yerde
figüre değen pikseller ve renkli dokunun kendi pikselleri. Ölçü yanı ortalama aldığı için bunları çizgi sayıyor. Görünen bir beyaz çizgi yok, ama sınır
yazıldığı gibi tutmadı ve öyle kaydedildi. Beyaz çizginin gerçekten bulunduğu iki sahnede kural onda dokuzundan çoğunu alıyor.

**Cronos yolu** (doğrusal ışık, yükseltme öncesi) aynı ölçülerle, 3,00: çizginin %99'u 3,8→1,9, >6 pay %0,6→%0,0; gerçek resimde en çok %0,87 piksel
değişti, ince ayrıntı en az 0,983. `gece`'de 1,2 milyon pikselden biri çevresinden 3,5 basamak koyu çıktı. Bu yolda piksel başına okuma bugünkü filtreyle
aynı ya da 2 fazla (8,7/11,0/3,6/3,5 → 9,7/11,0/5,8/5,3).

**Almadığı şeyler.** İki pikselden geniş yumuşak ışıma (figürün karanlık yanındaki açılma, `kar` sahnesinde görülüyor) NR'nin kendi görüntüsüdür; onu da geri alan
denemeler ince demirlerde koyu çizgi yaptı, bırakıldı. İnce direklerin kendi parlaması da kalıyor.

Ekran kartı süresi ölçülmedi. Oyunda denenmedi.

## Puanlamadan sonra (24 Aralık, 15:28–16:13)

- **Sonsuz değer.** 30,7 milyon piksel sonsuz, geçersiz, eksi ve çok büyük değerlerle denendi. NR’nin cevabı sınırdaki bir pikselde sonsuzsa kural geçersiz sayı üretiyordu (1007 piksel). Artık öyle pikselde kural çalışmıyor (`27c214ca`), sonuç 0. Geçerli piksellerin hepsi bit bit aynı.
- **Öbür düzeltmelerle birlikte** (`edge_mix217.py`, WARP): HUD koruması, titreşim azaltma, titretme, ton ve renk eşleme, eski iki güç, tek tek ve birlikte. Kapalıyken ve Sade değilken 83.589.120 değerin hepsi 12:03 paketiyle aynı. Açıkken çizgi 38 → 2,9 ve 42 → 4,7 basamak.
- **Rastgele değişen ayarlar** (`edge_fuzz217.py`): 160 karede aygıt hatası ve geçersiz sayı yok.
- **Yeni sahnelerde** (`arastirma/genel`): göze çarpan sınır pikseli 1793 → 570 ve 2347 → 671. Orada yazılan %25 sınırı tutmadı.
