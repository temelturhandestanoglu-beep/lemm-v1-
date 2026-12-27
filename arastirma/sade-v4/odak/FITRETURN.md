# 20. seri · Erken dönüşün ışık ve hareket üzerindeki etkisi

**Yerel yazılımsal Vulkan tanısı. GitHub koşularıyla birebir eşleşme reddedildi.** İki yerel tekrardaki V3 ve Larch çıktılarının 176 kontrol satırı kendi aralarında eşleşti. Ayrı GitHub ortamıyla 192 satırın 57’si farklı. İki ölçüm kümesi birleştirilmedi. Sonuçlara aday veya sürüm puanı verilmedi.

## Eşlenmiş müdahale

[Önceki gözlemde](OCCUPANCY.md) hareket düzeltmesi çoğu zaman merkez değişimi ölçülmeyen yerlerde çalıştı. Aynı Larch kaynağından geçici kopyalar ürettik. Güç 3,00. Önceki geçişin veri yazımı, okuma sayısı, kuyruk ve kare ayarları korunuyor.

- `nofit` yalnızca `fits ≥ 1` erken dönüşünde değişimi sıfıra ayarlayarak **tanı için** bu yoldaki hareket düzeltmesini kesiyor. Geçmişin kendisi ve diğer renk hesapları aynen kalıyor. Bu kopya kullanıma alınmadı.
- `openlamp` merkez değişimi çarpanını bire eşitliyor. Genlik, geçerlilik ve işaret sınırlamaları sürüyor.
- `paired` ölçüm varsa merkez değişimiyle iki katkı farkının ortak parlaklık genliğini karşılaştırıyor. İki genliğin küçüğüyle merkez değişiminin büyüğünü aynı geçiş eğrisinden geçiriyor.

Üç değişiklik de düz ve kademeli renkli yüzeyde Larch’la bütün ölçü alanlarında birebir aynı sonucu verdi. Her satır iki ağ ve iki hareket hızı üzerinden eşit koşul ağırlıklı. Zaman sütunu eşli altı karedeki zamansal RMS. Ana rapordaki diğer düzeneklere ait dalgalanma ölçüleriyle birbirinin yerine kullanılmamalı.

| Yüzey | Yöntem | İlk | İkinci | Üçüncü | Altı kare | Zaman |
|---|---|---:|---:|---:|---:|---:|
| Düz koyu | V3 | 0,142241 | 0,092596 | 0,077171 | 0,102826 | 0,197459 |
| Düz koyu | Larch ve üç müdahale | 0,074302 | 0,047171 | 0,110470 | 0,063346 | 0,233803 |
| Kademeli | V3 | 0,357876 | 0,139049 | 0,107318 | 0,200002 | 0,375373 |
| Kademeli | Larch ve üç müdahale | 0,391289 | 0,143007 | 0,100706 | 0,143926 | 0,349504 |

İki karelik parlama beşinci karede bittiğinde `nofit` altı koşulun her birinde üçüncü kare hatasını sıfıra indirdi. İkinci kare ortalaması 1,72944’ten 1,72947’ye çıktı. Dönüş altıncı kareye kaydığında üçüncü kare zaten sıfırdı. `openlamp` daha önce sıfır olan ikinci kareyi 0,26160’a çıkardı. `paired` aynı yerde 0,14038 hata verdi. Yalnız merkez çarpanını açmak yanlış karede de işlem yapıyor. Sonraki tasarımda geçerli geçmiş, dolgu kullanımı ve ölçülmeyen merkez değişimi ayrı temsil edilmeli.

## Kayıtların karşılaştırılması

[Asıl deneme](fitreturn.py) iki ağ × 18 durum × 5 yöntem × 2 akış × 12 kare ile 4.320 kare. [Denge düz ve renkli yüzeyleri](returnflat.py) dört ek durumla 960 kare. [Yerel ikinci kontrol](returnreplay.py) yalnız V3 ve Larch ile 2.112 kare. Aynı derlenmiş shader dosyaları ve ayrı derlenen ölçüm programıyla iki kez çalışan her kontrolün 22 koşulunda AAGE ve AROW satırları eşleşti. Ek 16 RROW denetimi yalnız ilk yerel çalışmayla GitHub arasında incelendi.

| Kayıt | Satır | GitHub’dan farklı |
|---|---:|---:|
| Birinci ağ, ana | 72 | 21 |
| Birinci ağ, ek | 24 | 3 |
| İkinci ağ, ana | 72 | 26 |
| İkinci ağ, ek | 24 | 7 |

En büyük tek karelik ortalama fark 0,000210704 kod. İkinci ağdaki orta ton yürüyüşünde V3’ün üçüncü kare ölçümü. Altı kare ortalamaları arasında en büyük fark 0,0000351173 kod. Yalnız bu küçük farklara bakarak donanım veya sürücü nedenini belirleyemiyoruz. [Tam fark listesi](evidence/returnaudit.json) her satırı sıfırdan başlayan alan numarası, eski ve yeni metin değeri ve sayısal farkla saklar.

İlk derleme GLSL’de ayrılmış bir değişken adı yüzünden durdu. Adı değiştirip baştan derledik. Ardından ilk denetim V3 base/dark/rise beşinci karede birebir eşitliği reddetti. Bu ret nedeniyle ana JSON oluşmadığı için ek koşu doğrulayıcısı da durdu. İki koşunun tam günlükleri diskte kaldı. [Arşivleyici](returnaudit.py) derlenmiş dosyaları, günlük özetlerini ve bütün ölçü satırlarını ayrı sakladı. Eşitlik kuralı değişmedi. `returnaudit.py --require-identical` hâlâ 1 ile reddeder. [Ana kayıt](evidence/fitreturn.json) · [Ek kayıt](evidence/returnflat.json) · [Tekrar](evidence/returnreplay.json).

## Altı karelik eşli koşular

İlk ışık grubu eski 18 koşulu (rise, fall, flash5), hareket grubu üç yüzeyde iki hız ve iki ağdan 12 koşulu kapsar. Her etkinliğin ayrı satırı altı koşuldur. Tepe sütunu her koşuldaki tepenin aritmetik ortalaması. Son üç sütun altı karede Larch’a göre iyileşen, Larch’a göre gerileyen ve V3’e göre gerileyen koşul sayılarıdır. Küçük değer daha iyi.

| Grup | Yöntem | İlk | İkinci | Üçüncü | Altı kare | Tepe ort. | Renk | Zaman | İyi | Kötü | V3 kaybı |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Işık | V3 | 3,459556 | 0,645386 | 0,066827 | 0,714525 | 10,611111 | 2,496406 | 1,971922 | 12 | 6 | 0 |
| Işık | larch | 3,521524 | 0,628004 | 0,121962 | 0,722421 | 9,888889 | 2,653674 | 2,032972 | 0 | 0 | 12 |
| Işık | nofit | 3,521524 | 0,628012 | 0,041871 | 0,709074 | 9,888889 | 2,652066 | 2,025226 | 10 | 0 | 10 |
| Işık | openlamp | 3,521524 | 0,801285 | 0,124535 | 0,751730 | 9,888889 | 2,656862 | 2,099493 | 2 | 16 | 11 |
| Işık | paired | 3,521524 | 0,703859 | 0,121994 | 0,735069 | 9,888889 | 2,654361 | 2,063241 | 2 | 16 | 12 |
| Hareket | V3 | 1,577952 | 1,126321 | 0,949043 | 0,942308 | 13,000000 | 1,499819 | 0,808952 | 0 | 12 | 0 |
| Hareket | larch | 1,385990 | 0,856389 | 0,649629 | 0,665917 | 12,416667 | 1,276808 | 0,800574 | 0 | 0 | 0 |
| Hareket | nofit | 1,385990 | 0,856379 | 0,649727 | 0,665932 | 12,416667 | 1,276822 | 0,800545 | 2 | 5 | 0 |
| Hareket | openlamp | 1,385990 | 0,856293 | 0,649591 | 0,665895 | 12,416667 | 1,276801 | 0,800647 | 7 | 2 | 0 |
| Hareket | paired | 1,385990 | 0,856378 | 0,649623 | 0,665914 | 12,416667 | 1,276813 | 0,800596 | 4 | 2 | 0 |
| rise | V3 | 3,902771 | 0,236981 | 0,200482 | 0,781064 | 11,666667 | 2,589234 | 2,023969 | 3 | 3 | 0 |
| rise | larch | 3,721723 | 0,154565 | 0,125612 | 0,698503 | 11,000000 | 2,588737 | 1,963068 | 0 | 0 | 3 |
| rise | nofit | 3,721723 | 0,154562 | 0,125612 | 0,698502 | 11,000000 | 2,588737 | 1,963068 | 2 | 0 | 3 |
| rise | openlamp | 3,721723 | 0,404516 | 0,125612 | 0,740161 | 11,000000 | 2,591816 | 1,974406 | 0 | 6 | 3 |
| rise | paired | 3,721723 | 0,292987 | 0,125612 | 0,721573 | 11,000000 | 2,590042 | 1,966781 | 0 | 6 | 3 |
| fall | V3 | 3,410906 | 0,000000 | 0,000000 | 0,568484 | 9,666667 | 2,226902 | 1,812793 | 4 | 2 | 0 |
| fall | larch | 3,421259 | 0,000003 | 0,000000 | 0,570210 | 9,000000 | 2,398642 | 1,826801 | 0 | 0 | 4 |
| fall | nofit | 3,421259 | 0,000000 | 0,000000 | 0,570210 | 9,000000 | 2,398642 | 1,826801 | 2 | 0 | 4 |
| fall | openlamp | 3,421259 | 0,261604 | 0,000000 | 0,613811 | 9,000000 | 2,404445 | 1,842040 | 0 | 6 | 4 |
| fall | paired | 3,421259 | 0,140376 | 0,000000 | 0,593606 | 9,000000 | 2,400333 | 1,831128 | 0 | 6 | 4 |
| flash5 | V3 | 3,064992 | 1,699177 | 0,000000 | 0,794028 | 10,500000 | 2,673084 | 2,079005 | 5 | 1 | 0 |
| flash5 | larch | 3,421591 | 1,729443 | 0,240274 | 0,898551 | 9,666667 | 2,973643 | 2,309048 | 0 | 0 | 5 |
| flash5 | nofit | 3,421591 | 1,729474 | 0,000000 | 0,858511 | 9,666667 | 2,968820 | 2,285808 | 6 | 0 | 3 |
| flash5 | openlamp | 3,421591 | 1,737734 | 0,247992 | 0,901220 | 9,666667 | 2,974324 | 2,482033 | 2 | 4 | 4 |
| flash5 | paired | 3,421591 | 1,678216 | 0,240369 | 0,890029 | 9,666667 | 2,972707 | 2,391815 | 2 | 4 | 5 |
| flash6 | V3 | 3,410906 | 0,000000 | 0,000000 | 0,568484 | 9,666667 | 2,226902 | 1,812793 | 4 | 2 | 0 |
| flash6 | larch | 3,421259 | 0,000003 | 0,000000 | 0,570210 | 9,000000 | 2,398642 | 1,826801 | 0 | 0 | 4 |
| flash6 | nofit | 3,421259 | 0,000000 | 0,000000 | 0,570210 | 9,000000 | 2,398642 | 1,826801 | 2 | 0 | 4 |
| flash6 | openlamp | 3,421259 | 0,261604 | 0,000000 | 0,613811 | 9,000000 | 2,404445 | 1,842040 | 0 | 6 | 4 |
| flash6 | paired | 3,421259 | 0,140376 | 0,000000 | 0,593606 | 9,000000 | 2,400333 | 1,831128 | 0 | 6 | 4 |
| walk30 | V3 | 1,587530 | 1,148894 | 1,002536 | 0,955193 | 13,833333 | 1,508019 | 0,835719 | 0 | 6 | 0 |
| walk30 | larch | 1,394667 | 0,871579 | 0,699174 | 0,679595 | 13,333333 | 1,276907 | 0,816709 | 0 | 0 | 0 |
| walk30 | nofit | 1,394667 | 0,871559 | 0,699323 | 0,679617 | 13,333333 | 1,276924 | 0,816688 | 0 | 3 | 0 |
| walk30 | openlamp | 1,394667 | 0,871375 | 0,699169 | 0,679560 | 13,333333 | 1,276899 | 0,816840 | 3 | 2 | 0 |
| walk30 | paired | 1,394667 | 0,871544 | 0,699174 | 0,679589 | 13,333333 | 1,276914 | 0,816749 | 3 | 1 | 0 |
| walk60 | V3 | 1,568373 | 1,103748 | 0,895549 | 0,929422 | 12,166667 | 1,491619 | 0,782185 | 0 | 6 | 0 |
| walk60 | larch | 1,377312 | 0,841200 | 0,600084 | 0,652239 | 11,500000 | 1,276708 | 0,784439 | 0 | 0 | 0 |
| walk60 | nofit | 1,377312 | 0,841200 | 0,600131 | 0,652247 | 11,500000 | 1,276720 | 0,784403 | 2 | 2 | 0 |
| walk60 | openlamp | 1,377312 | 0,841211 | 0,600014 | 0,652230 | 11,500000 | 1,276704 | 0,784454 | 4 | 0 | 0 |
| walk60 | paired | 1,377312 | 0,841211 | 0,600073 | 0,652239 | 11,500000 | 1,276711 | 0,784442 | 1 | 1 | 0 |

## Larch’a göre en küçük ve en büyük imzalı farklar

| Yöntem | Ölçü | En küçük koşul | Fark | En büyük koşul | Fark |
|---|---|---|---:|---|---:|
| nofit | first6 | base/colour/flash5 | -0,067180 | base/mid/walk60 | 0,000070 |
| nofit | age2 | alt/colour/walk30 | -0,000119 | alt/mid/flash5 | 0,000186 |
| nofit | age3 | base/colour/flash5 | -0,403081 | base/mid/walk60 | 0,000421 |
| nofit | temporal | base/colour/flash5 | -0,064592 | alt/dark/walk30 | 0,000038 |
| nofit | peak | alt/colour/fall | 0,000000 | base/mid/walk60 | 0,000000 |
| openlamp | first6 | alt/mid/flash5 | -0,049705 | alt/colour/rise | 0,145223 |
| openlamp | age2 | alt/mid/flash5 | -0,313600 | alt/colour/rise | 0,871338 |
| openlamp | age3 | alt/colour/walk60 | -0,000140 | alt/dark/flash5 | 0,017778 |
| openlamp | temporal | alt/colour/fall | -0,013726 | alt/mid/flash5 | 0,394389 |
| openlamp | peak | alt/colour/fall | 0,000000 | base/mid/walk60 | 0,000000 |
| paired | first6 | alt/mid/flash5 | -0,032737 | alt/colour/rise | 0,107173 |
| paired | age2 | alt/mid/flash5 | -0,196645 | alt/colour/rise | 0,643039 |
| paired | age3 | alt/dark/walk60 | -0,000070 | alt/dark/flash5 | 0,000350 |
| paired | temporal | alt/colour/fall | -0,008323 | alt/colour/flash5 | 0,263615 |
| paired | peak | alt/colour/fall | 0,000000 | base/mid/walk60 | 0,000000 |
