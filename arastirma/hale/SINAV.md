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

### Ek sınır (14:55, `gs` ve yeni çizilmiş sahneler puanlanmadan)

Ayar sahnelerinde kuralın kendisi de benek doğurabiliyor: bir piksel kısılıp yanındaki kısılmayınca. Sayı `benek.py` ile: 3×3 ortancasından en az 8 basamak
ayrılan ve filtresizde öyle olmayan piksel. Bunun üzerine kural değişti: sonuç, pikselin içinde olduğu 3×3 parçaların en aydınlığının altına inemiyor (açma
işlemi), yani yalnız iki pikselden ince çizgi geri alınıyor, geniş ışıma olduğu gibi kalıyor. İki malzeme için ayrı kurala gerek kalmadı.

| | Ölçü | Sınır |
|---|---|---|
| 10 | Kuralın doğurduğu yeni koyu benek | sildiği beneklerin en çok 1/20'si |
| 11 | Kısılmadan kalmış parlak benek | sildiğinden az |
