# 17. seri başlangıcı · Kısmi destekte aynı bilgiyi iki kez karıştırmak

**Ara çıktıda hata azaldı, tam bir aday henüz yok.** [Çalışma](share.py) 96 eğitim bölgesinde birinci ve ikinci geçiş için eksik geçmişi taklit ediyor. Yalnız X, P, Q kullanıldı. Bu deneyin hedefi tam iki geçişteki Q. N1, N3, V3, ekran çıkışı ve hareketli sahneler bu tanıda kullanılmadı.

## Veri nerede kayboluyor?

Güncel katkı f, karşı geçişin geçerli katkısı H, eksik pay g olsun. Doyum ve stil dönüşümü olmayan basit bir karışımda görünen karşı pay R = (1−g)H + 0,6gf. [Chase](chase.py) bu tür bir işlemci vekili kullanır. Bu tanıda H tam ve doğru tutuluyor. 16. seri, görünür katkılardan çifti tekrar kurduğu için R yerine (1−g)R + gf kullanıyor. H katsayısı (1−g)² oluyor. İki katkı aynıysa beklenen toplam 2f yerine [2−0,4g(1−g)]f elde ediliyor. Yarım güvende fark 0,1f.

Yeni deneme yalnız eksik bölüme 0,4gf ekliyor. Böylece R′ = (1−g)H + gf. Tam çifte göre kırpma öncesi işaretli hata g(f−H). Bu değer f=H olduğunda sıfır. Güncel katkının eksik katkıyı iyi açıkladığı ise garanti değil.

- A fazında f=P−X. P sabit kalır, Q′=kırp(Q+0,4gf).
- B fazında f=Q−P. 0,4gf artışı kanal başına [−P,1−P] ve [−Q,1−Q] kesişimine kırpılır, P ve Q’ya aynı artış eklenir. Böylece Q′−P′ değişmez. Bu eşitlik gözlenebilir f içindir. Kırpma öncesindeki ağ çıkışının bilindiği varsayılmaz.

## Ölçüm

Her satırda 1.119.744 piksel. Q hatası 8 bit kod RMS. Son sütun yeni düzeltmenin 16. serinin ikinci karışımına göre daha küçük ve daha büyük Q hatası verdiği bölge sayıları. Ek işlem yok sütunu gelen eksik çifti olduğu gibi bırakır. [Tüm ara düzeyler, renk hataları, en kötü bölge ve kanal](evidence/share.json).

| Faz | Eksik pay | Ek işlem yok | İkinci karışım | Payı tamamlama | İyi / kötü |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 0,25 | 0,86767 | 1,59802 | 1,06569 | 96 / 0 |
| A | 0,50 | 1,73492 | 2,81402 | 2,12878 | 96 / 0 |
| A | 0,75 | 2,60062 | 3,67403 | 3,18478 | 96 / 0 |
| A | 1 | 3,46257 | 4,22282 | 4,22282 | 0 / 0 |
| B | 0,25 | 1,21062 | 1,88523 | 1,06042 | 96 / 0 |
| B | 0,50 | 2,41649 | 3,18972 | 2,11008 | 96 / 0 |
| B | 0,75 | 3,61346 | 3,93270 | 3,14224 | 96 / 0 |
| B | 1 | 4,79841 | 4,15220 | 4,15654 | 0 / 96 |

B fazında g=0,50 iken ikinci karışım 123.251 kanalda gözlenen katkıyı değiştirdi. En büyük değişim 10,6 koddu. Yeni denemede 10⁻¹⁰ kodu aşan değişim olmadı. Fakat g=1 iken B fazında 96 bölgenin hepsinde Q hatası çok az arttı. A fazında tüm pozitif eksiklik düzeylerinde gelen çifti olduğu gibi tutmak iki kestirimden de daha düşük ortalama hata verdi. İki fazda aynı varsayımı sürdürmek iyi bir çözüm görünmüyor.

## Gerçek hesapla arasındaki fark

[İşleyicide](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L786-L822) g=(1−wide)(1−used). Merkez güveninden farklıdır. Dokuz noktadan elde edilen komşuluk, değişim eğimi, kare duruşu, hareket ve duvar hesabı girdiye etki eder. [Görünür P ve Q](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L2061-L2087) ayrıca iki ayrı stil işleminden geçer. Dolayısıyla 0,6gf ayrışımı bu vekil için kesindir. Her oyun pikselinde aynı kayıp kanıtlanmış değildir.

Sonraki deney, iki faz için ayrı bir karşı katkı kestirimini gözlenebilir f korunarak değerlendirmeli. Geriye taşınan payın hatalı olduğu koşullar ayrıca üretilmeli. 16. serinin 288 bölgesi ve bilinen hareket sınavları eğitimde kullanılamaz. [Tam bilgi altında N3 alt sınırı](ORACLEBOUND.md) yalnız teorik referanstır.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B share.py "$DATA"
python3 -B share.py
python3 -B -m unittest test_share
~~~
