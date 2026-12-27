# Prism · 21. seri için bağımsız girdi

Karakter geçerken aynı düz duvar noktasının bir anda aydınlandığı ve koyu kaldığı iki durumu ayırıyoruz. Kamera sabit. Alt bölümdeki yumuşak gölge karakterden ve üst bölümdeki ışık değişiminden bağımsız ilerliyor. Canopy görüntülerini veya hareket alanlarını kullanmadık. Üretici model, ağırlık, hedef ya da karşılaştırma sonucu okumuyor.

## Dört eş akış

| Akış | Kapüşonlu karakter, ince çubuk ve süs | Anlık lamba | Hareketli gölge |
|---|---|---|---|
| event | var | var | var |
| wall | yok | var | var |
| dark | var | yok | var |
| blank | yok | yok | var |

`event−wall` ile `dark−blank` karakterin etkisini aynı konumda ayrı ayrı gösterir. `event−dark` ve `wall−blank` ışık geçmişinin etkisini ayırır. Her çiftin güncel renk farkı lamba söndüğünde tam sıfırdır. Karakter kapsamı 4×4 alt örnekten gelir. Çubuk ve süs gövdenin arkasında kalır. Üstte açık duvarın koyu RGB kodları (19,24,32), aydınlık kodları (111,73,49). Girdi kayan noktalıdır.

Her akışta 28×21 ve 32×24, 24 ve 36 kare/sn, iki vekil işlemci (`wide`, `fine`), iki başlangıç fazı ve iki rehberin tüm 32 birleşimi var. Akış başına 768 kare, 520.704 piksel, 161.920 puanlanabilir iç merkez. Tekil sahne sayısı dört. Faz, işlemci ve rehber tekrarları bağımsız gözlem sayılmıyor. İlk dört kare ısınma, dıştaki beş piksel ölçüm dışı. Yerel 5×5 pencereler için merkezin kenara uzaklığı en az yedi piksel.

| Kare/sn | Işık açılışı | İlk sönük kare | İlk duruş 28 / 32 | Son sabit bölüm |
|---|---:|---:|---:|---:|
| 24 | 9 | 14 | 13 / 15 | 17–19 |
| 36 | 12 | 19 | 18 / 20 | 23–27 |

Kare numarası sıfırdan başlar. Karakter ilk kez durduğunda (`halt`) gölge hâlâ hareketlidir. `final` bölümünde görüntü sabit, tüm vektörler sıfır ve tüm güvenler birdir. `last` her akışın son karesidir.

## Rehber ve maskeler

`inputs(w,h,hz)` salt okunur görüntüleri, güncel noktadan bir önceki kareye giden piksel vektörlerini ve ortak güven dizisini verir. Güven blokları 0, ¼, ½, ¾, 1 değerlerini alır. `exact` vektörü, merkezde karakter kapsamı en az yarıysa karakter ötelemesini, aksi halde sıfırı verir. Yeni açılmış bir noktada doğru duvar vektörü bile önceki karede karaktere ulaşabilir. `broken` önceki vektörü bir kare gecikmeyle çeyrek piksele yuvarlar. Yedi blok türünden birine (0,75, −0,5) ekler, birini sıfırlar, ikisini (+2, 0) ile değiştirir. Son iki blok türü her çözünürlük ve hızda tam yanlış yüzeyin 5×5 iç bölgede örneklenmesini sağlamak üzere yalnız geometrik kapsama bakılarak seçildi.

`layers` ayrıca şu tanı maskelerini verir. Tüm akışlar aynı karakter geometrisine göre bölünür. Eş duvar akışlarında maskeler olay akışındaki konumu belirtir. Bu ek bilgi yalnız ölçüme aittir.

- `reveal` bir önceki karede örtülü, şimdi tam açık 5.144 merkezdir. `fine_reveal` ince ayrıntı arkasındaki 1.680 açılmayı içerir. `flat_trail` son üç kare içinde örtülmüş, şimdi dört komşusu da açık 4.616 düz duvar merkezidir. Komşu etkisinin üç geçişte tamamen sıfır olması şart koşulmaz.
- `open0/1/2` üç kare boyunca açık kalan aynı 4.000 merkezi izler. `reopen0/1/2` bunlardan ışık açıldığı anda üst düz duvarda açılan aynı 216 merkezi izler. `rise0/1/2` ve `fall0/1/2` ışık değişiminin ilk üç karesinin tamamıdır.
- `full_wrong` tam güvende iki vektörün farklı olduğu 31.472 ortak merkez, `full_wrong_wall` bunların açık duvardaki 23.352 üyesidir. İki rehberde de aynı konumlar seçilir. Bu maske tek başına farklı yüzeyden renk çekildiğini göstermez.
- `other` açık duvardan ilgili vektörle geriye örneklenen karakter kapsamı pozitif, `entirely_other` tam birdir. Bunların tam güvendeki alt kümeleri `full_other` ve `full_entirely_other` adlarını taşır. İkinci kümede doğru rehberde 96, bozukta 144 merkez bulunur. Bu kümelerin konumları rehbere göre değişir. Ölçü bir önceki görüntünün geometrisidir, geçmiş katkının gerçek içeriğini bilmez.

## Sabitleme

```sh
taskset -c 1 python3 -B test_prism_scene.py -v
taskset -c 1 python3 -B prism_scene.py
```

Altı test içerik, eş görüntüler, zaman, açılmalar, bağımsız geri örnekleme ve kapsamı denetler. Çözünürlük, hız, her dizinin yolu, biçimi ve küçük uçlu sayısal içeriği için SHA-256 değeri `389808f58fadaf5e6f1abc63831c900986dc8e5309d189eb71392d4e1253b09e`. Tanım dosyasının SHA-256 değeri `8324951bd919898719b9026ea5d119aff90e8d607cb72e5e5bd5b6a65cfceb3e`.
