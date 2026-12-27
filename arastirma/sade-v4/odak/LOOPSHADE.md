# Orchard · İki kez aynı kadraja dönüş

[Bağımsız sahne](LOOPSHADE-SCENE.md) a35f932, adaylar 3caa5ab kaydında sabitlendi. [Karşılaştırıcı](loopshade.py), [denetimler](test_loopshade.py) ve [sonuçlar](evidence/loopshade.json) yalnız 3,00 düzeyini kapsar.

## Bulgular

**Dönüşler ortalamada daha tutarlı, görüntü hedefe daha uzak.** FP16 → RGB8 ile ilk dönüşte başlangıca göre RGB farkı V3’te 0,9003, Orchard’da 0,5486–0,5553. İkinci dönüşte aynı fark 2,4183’ten 1,7151–1,7934’e indi. Buna rağmen ilk dönüşte sekiz, ikincide sekiz veya dokuz koşulda fark büyüdü. İki dönüş birbiriyle karşılaştırıldığında V3’te değişmeyen yerlerde yeni adaylar 13–14 RGB ve 62–109 renk olayı üretti.

**İkinci dönüşte en fazla sapma arada açık kalan duvarda görüldü.** Arada örtülmüş duvarda başlangıca göre RGB farkı V3’te 1,6149, adaylarda 1,1283–1,1456. Hep açık duvarda bu değerler 2,8780 ve 1,7823–1,8928. Karakterli akışta önceki ışığın etkisi V3’te 2,3471, adaylarda 1,6581–1,7502 kod. İkinci dönüşün en büyük yerel RGB farkı artışı `35x25/39/fine/1/broken` koşulunda 24. karede (17, 13) noktasında Plum ile 8 koddan 14’e çıktı.

**Üç geçiş hedefine göre RGB hatası** tüm olayda V3’te 2,2176, Hazel’da 2,5026, Olive ve Cherry’de 2,7220 ile 2,7208, Plum ve Quince’te 2,5322 ile 2,5308 oldu. İlk çift 32, ikinci çift 30 koşulda V3’ün gerisinde kaldı. En büyük 5×5 hata artışı Olive’de `28x20/39/wide/0/broken` koşulunun 22. karesinde (9, 11) merkezinde 0,8086’dan 4,7613’e çıktı. Tam güvende iki rehberin ayrıldığı noktalarda ve son sabit bölümde dört adayın RGB hatası 32 koşulun tamamında arttı. Sabit bölümde yeni RGB adımı yoktu. İlk çift 41, ikinci çift 45 yeni renk adımı üretti.

**Açılma izi** V3’te 0,6554 iken adaylarda 0,5702–0,5794’e düştü. Açık duvarda 126–146 yeni RGB ve 245–282 yeni renk adımı kaldı. Zaman ve kenar hataları toplamda düştü. Kanal açıklığı kaybı ve R−G hatası yükseldi. Kısmi güvenli 45.840 merkezde Cherry, Olive’e göre 664 noktada RGB hatasını azaltıp 32 noktada artırdı. Quince ile Plum karşılaştırmasında sayılar 782 ve 28 oldu.

## Düzen ve ölçüler

Kamera eğri bir yolda yavaşlar, durur ve iki kez yön değiştirir. Başlangıç kadrajından ilk geri geçişte ve ikinci dönüşte üç akışın her biri kendi başlangıç görüntüsünü birebir tekrarlar. Ana olayda (`event`) saç ve dar yarıkların önünden geçen ışık gölgeden parlamaya döner. `wall` karakteri kaldırır, `steady` ışığı sabit tutar. Her akışta 32 koşul, 816 kare ve 190.920 iç merkez vardır. Dört farklı dizinin çözünürlük, hız, vekil, faz ve hareket rehberiyle oluşan tekrarları bağımsız çekim sayılmaz.

[Önceki CPU sınavındaki](LATTICEWALL.md) geçmiş hesabı ve eşikler korunur. Ham hedef güncel görüntüye aynı ağ vekilinin art arda üç kez uygulanmasıdır. İki geçmiş katkısı ayrı taşınır. Eksik katkıyı okurken güncel artışın 0,6 × (1 − güven) katı eklenir. Bu geçici ekleme ve gösterim sonucu geçmişe yazılmaz. Onlu girdi X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, 1 − güven ve hareket vektöründen oluşur. Adaylar V3 sonucunu, eş akışları, dönüş zamanlarını, maskeleri veya hedefi almaz. Gösterim çiftleri Olive ile Cherry ve Plum ile Quince tam güvende, tam boşlukta veya yaş sıfırken aynı olmalıdır. CPU’da yaş 1 − güven olduğundan sıfır boşluk ve pozitif yaş birlikte sınanmaz. Gerçek duvar katmanının, gölgelendiricinin ve donanım hızının ölçümü bu sınava dahil değildir.

- **Dönüş** (`cycle`) aynı fazdaki son ısınma karesinden işaretli çıktı farkıdır. 26 kare/sn için başlangıç 3, dönüşler 13 ve 17. 39 kare/sn için başlangıç 2, dönüşler 18 ve 24. `between` iki dönüşün birbirine göre farkıdır. İlk dört kare ana ölçümün dışındadır. Yalnız aynı fazdaki referans karşılaştırması için kullanılır. Bu üç anda tüm ham giriş kareleri ve üç geçişli hedefler birebir eşleşir.
- **Örtülen ve açık duvar** dönüşte karakterin görünmediği aynı fiziksel merkezleri aradaki örtülmeye göre ayırır. İlkinde 5.328 açık duvar merkezinden 2.280’i, ikincide 1.216’sı arada en az bir alt örnekte örtülür. Düz alt grupta her iki dönüşte 1.744 merkez vardır. **Önceki ışık** (`post`) tüm ham görüntü ve hedefler eşitken olay ile sabit ışık arasındaki farktır.
- **İz** (`trail`) karakterli ve karaktersiz çıktının aynı açık merkezdeki mutlak farkıdır. `pair_error` ve `pair_colour` ölçülerinde komşuların hedefteki etkisi de çıkarılır. İlk üç kare kamera kıpırdamadan açık kalan aynı 672 noktadır. Eş farkının aynı adreste art arda iki açık karedeki değişimi ve son sabit bölümde akışın doğrudan adımı ayrıca ölçülür.
- **Yeni olaylar** V3 farkı sıfırken yöntemin en büyük mutlak RGB veya renk farkı bir kodu aştığında sayılır. Dönüş tablolarında Olay RGB adedi, Kromatik renk adedidir. Yeni alanda V3 izi en fazla iki kodken yöntemin izi ikiyi aşar. Karşılaştırma payı 10⁻¹⁰ koddur. Renk R−G ile B−G, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklıktır.
- **Hata** ortalamalarında RGB ve renk mutlak fark, RMS kare ortalamasının kareköküdür. Zaman, işaretli hatanın doğru vektörle taşınan önceki hatadan farkının RMS değeridir. Kenar sağ ve alt komşulara göre fark hatasını, kayıp ile ek kenar genliğindeki azalma ile artışı, solma ile artış kanal açıklığındaki azalma ile artışı izler. Ortalamalar geçerli merkez veya iç komşu çifti sayısıyla ağırlıklandırılır.
- **Yerel tepe** için 5×5 iç pencerede işaretli kanal ortalamalarının RMS değeri alınır. Pencereyi merkez maskesi belirler. Kare ölçüsü seçili merkezlerin RMS hatasıdır. `peaks` dizisi sırasıyla ölçü, V3, yöntem, koşul indisi, kare, x ve y içerir. `_growth` aynı adreste V3’e göre artıştır. İndisler sıfırdan başlar, kare adresi (−1, −1) olur.

## Tekrar

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B test_loopshade.py Arithmetic -v
taskset -c 2 python3 -B loopshade.py --check
taskset -c 2 python3 -B test_loopshade.py --case 28x20/39/wide/0/broken 35x25/39/fine/1/broken
taskset -c 2 python3 -B test_loopshade.py --report
taskset -c 2 python3 -B test_loopshade.py -v
```

`loopshade.py` kaydı yazar. `--check` yeni ölçümü kayıtla birebir karşılaştırır. Testte `--case` sonrasında verilen anahtarları ve o koşullardan gelen tepe adreslerini tekrar hesaplar.

Ana ölçüm 182,4 saniye duvar saati, 143,9 saniye CPU süresi aldı. Aday çalıştırmadan önceki sentetik testte eski model adına bağlı karşılaştırma düzeltilerek son yöntem çifti kullanıldı. Yedi işlem ve altı kayıt testi geçti. En büyük bölge artışını ve ikinci dönüşteki en büyük RGB artışını içeren iki koşulun bağımsız tekrarı da birebir eşleşti. Kayıt SHA-256 özeti `0ebce9f4b9fa473b658a41ac98814c436500a0d1e42241285a72a0edb803d7b0`.

## Tablolar

Ham tabloda 255 ölçeği kullanılır. Diğer tablolarda çıktı ve hedef ayrı ayrı önce FP16’ya, sonra en yakın RGB8 koduna yuvarlanır. Tam ortada çift kod seçilir. D doğru, B bozuk hareket rehberidir. Kayıp sütunu tam güvenli 2.400 merkezde bozuk rehberle baskın yüzeye desteğin sıfıra indiği alanı gösterir.

### Olay · FP16 → RGB8

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,2176 | 3,1061 | 2,8094 | 1,7324 | 1,0476 | 1,9002 |
| shield | 2,0331 | 2,7532 | 2,1925 | 3,0664 | 1,7027 | 1,1355 |
| ash | 2,4776 | 3,2216 | 2,3672 | 2,3630 | 1,2234 | 1,9780 |
| beech | 2,4854 | 3,2271 | 2,3738 | 2,3403 | 1,2106 | 1,9899 |
| hazel | 2,5026 | 3,1322 | 2,3592 | 1,8713 | 0,9833 | 2,1380 |
| holly | 2,5009 | 3,1285 | 2,3524 | 1,8692 | 0,9828 | 2,1367 |
| aspen | 2,6485 | 3,2849 | 2,3537 | 1,7416 | 0,9645 | 2,2944 |
| rowan | 2,6465 | 3,2809 | 2,3464 | 1,7388 | 0,9640 | 2,2929 |
| olive | 2,7220 | 3,3808 | 2,3986 | 1,8475 | 1,0138 | 2,3474 |
| cherry | 2,7208 | 3,3781 | 2,3934 | 1,8454 | 1,0133 | 2,3468 |
| plum | 2,5322 | 3,2300 | 2,4367 | 1,8371 | 1,2405 | 2,0735 |
| quince | 2,5308 | 3,2267 | 2,4315 | 1,8347 | 1,2399 | 2,0727 |

### Olay · ham

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,2034 | 3,0652 | 2,7755 | 1,7331 | 0,9841 | 1,8727 |
| shield | 2,0329 | 2,7198 | 2,1523 | 3,0738 | 1,6635 | 1,1053 |
| ash | 2,4576 | 3,1751 | 2,3272 | 2,3460 | 1,1549 | 1,9630 |
| beech | 2,4671 | 3,1818 | 2,3345 | 2,3214 | 1,1421 | 1,9763 |
| hazel | 2,4807 | 3,0912 | 2,3221 | 1,8746 | 0,9668 | 2,1068 |
| holly | 2,4789 | 3,0873 | 2,3151 | 1,8722 | 0,9664 | 2,1055 |
| aspen | 2,6214 | 3,2364 | 2,3139 | 1,7484 | 0,9150 | 2,2662 |
| rowan | 2,6195 | 3,2326 | 2,3066 | 1,7460 | 0,9146 | 2,2649 |
| olive | 2,7013 | 3,3427 | 2,3633 | 1,8724 | 0,9716 | 2,3249 |
| cherry | 2,7000 | 3,3400 | 2,3583 | 1,8702 | 0,9711 | 2,3242 |
| plum | 2,4995 | 3,1738 | 2,3947 | 1,8147 | 1,2177 | 2,0395 |
| quince | 2,4982 | 3,1707 | 2,3895 | 1,8126 | 1,2173 | 2,0387 |

### Karakter yok

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,4206 | 3,5591 | 4,0593 | 1,8251 | 1,1159 | 2,0101 |
| shield | 2,1723 | 3,0342 | 2,9061 | 3,0939 | 1,7385 | 1,2469 |
| ash | 2,6469 | 3,5141 | 3,2041 | 2,5458 | 1,3349 | 2,0414 |
| beech | 2,6578 | 3,5236 | 3,2188 | 2,5241 | 1,3228 | 2,0555 |
| hazel | 2,6941 | 3,4226 | 3,1809 | 2,0328 | 1,0815 | 2,2226 |
| holly | 2,6918 | 3,4177 | 3,1717 | 2,0300 | 1,0807 | 2,2211 |
| aspen | 2,8164 | 3,5478 | 3,1937 | 1,9165 | 1,0852 | 2,3511 |
| rowan | 2,8140 | 3,5432 | 3,1849 | 1,9133 | 1,0848 | 2,3494 |
| olive | 2,9063 | 3,6621 | 3,2233 | 2,0177 | 1,1390 | 2,4165 |
| cherry | 2,9048 | 3,6586 | 3,2168 | 2,0150 | 1,1383 | 2,4158 |
| plum | 2,7332 | 3,5389 | 3,2467 | 2,0235 | 1,3600 | 2,1605 |
| quince | 2,7314 | 3,5351 | 3,2405 | 2,0207 | 1,3592 | 2,1596 |

### Sabit ışık

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,9187 | 2,4723 | 1,0630 | 1,3230 | 0,8909 | 1,6829 |
| shield | 1,9109 | 2,3803 | 1,0581 | 3,1023 | 1,6710 | 0,9638 |
| ash | 2,3659 | 2,8864 | 0,8985 | 2,1159 | 1,1357 | 1,9402 |
| beech | 2,3746 | 2,8911 | 0,8976 | 2,0901 | 1,1211 | 1,9535 |
| hazel | 2,4235 | 2,8326 | 0,8765 | 1,5689 | 0,8878 | 2,1351 |
| holly | 2,4229 | 2,8319 | 0,8762 | 1,5680 | 0,8876 | 2,1346 |
| aspen | 2,5583 | 3,0062 | 0,8926 | 1,4194 | 0,8623 | 2,2857 |
| rowan | 2,5575 | 3,0052 | 0,8922 | 1,4178 | 0,8619 | 2,2852 |
| olive | 2,6584 | 3,1271 | 0,8981 | 1,5424 | 0,9303 | 2,3581 |
| cherry | 2,6581 | 3,1266 | 0,8978 | 1,5415 | 0,9300 | 2,3579 |
| plum | 2,4419 | 2,9123 | 0,9223 | 1,5020 | 1,2312 | 2,0454 |
| quince | 2,4412 | 2,9114 | 0,9221 | 1,5011 | 1,2305 | 2,0450 |

### İnce ayrıntı ve renk

| Yöntem | Kenar | Renk | Y | Kayıp | Ek | Solma | Artış | Saç | Yarık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,8702 | 0,8532 | 0,8259 | 0,4745 | 0,3561 | 0,8406 | 0,7574 | 0,9012 | 1,0678 |
| shield | 0,8464 | 0,9160 | 0,7704 | 0,4056 | 0,4059 | 1,5596 | 1,3191 | 0,8927 | 1,0463 |
| ash | 0,8159 | 0,8551 | 0,7666 | 0,4319 | 0,3579 | 1,3237 | 0,8852 | 0,8851 | 1,1019 |
| beech | 0,8178 | 0,8566 | 0,7688 | 0,4318 | 0,3597 | 1,3165 | 0,8717 | 0,8887 | 1,1031 |
| hazel | 0,7990 | 0,8348 | 0,7670 | 0,4289 | 0,3440 | 1,0483 | 0,7902 | 0,8787 | 1,0759 |
| holly | 0,7979 | 0,8342 | 0,7659 | 0,4285 | 0,3434 | 1,0465 | 0,7900 | 0,8776 | 1,0748 |
| aspen | 0,8077 | 0,8507 | 0,7649 | 0,4319 | 0,3493 | 0,9509 | 0,7890 | 0,8823 | 1,0940 |
| rowan | 0,8064 | 0,8501 | 0,7637 | 0,4314 | 0,3488 | 0,9486 | 0,7887 | 0,8811 | 1,0926 |
| olive | 0,8310 | 0,8545 | 0,7995 | 0,4571 | 0,3472 | 1,0305 | 0,8233 | 0,9146 | 1,1259 |
| cherry | 0,8303 | 0,8540 | 0,7988 | 0,4568 | 0,3468 | 1,0288 | 0,8230 | 0,9137 | 1,1249 |
| plum | 0,8534 | 0,8672 | 0,8218 | 0,4527 | 0,3745 | 0,9281 | 0,9417 | 0,9190 | 1,1526 |
| quince | 0,8525 | 0,8665 | 0,8212 | 0,4525 | 0,3740 | 0,9262 | 0,9412 | 0,9183 | 1,1515 |

### Bölgeler ve güven

| Yöntem | Saç | İnce | Yarık | Gölge | Parlama | Geçiş | Eksik | Kısmi | Tam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1894 | 2,1601 | 2,1013 | 1,9254 | 4,8486 | 5,8300 | 2,8829 | 2,4509 | 2,0566 |
| shield | 1,9435 | 1,9619 | 1,8562 | 1,6196 | 4,2811 | 5,2272 | 1,4207 | 1,7835 | 2,1936 |
| ash | 2,3002 | 2,2741 | 2,1639 | 1,9430 | 4,8319 | 5,4906 | 1,9530 | 2,4107 | 2,5632 |
| beech | 2,3034 | 2,2783 | 2,1651 | 1,9478 | 4,8499 | 5,5006 | 1,9746 | 2,4213 | 2,5685 |
| hazel | 2,3056 | 2,2719 | 2,1280 | 1,9608 | 4,6879 | 5,2981 | 2,0072 | 2,4313 | 2,5863 |
| holly | 2,3040 | 2,2702 | 2,1267 | 1,9591 | 4,6740 | 5,2758 | 2,0072 | 2,4242 | 2,5863 |
| aspen | 2,4640 | 2,4215 | 2,3354 | 2,1444 | 4,6186 | 5,2293 | 2,1541 | 2,5748 | 2,7329 |
| rowan | 2,4622 | 2,4199 | 2,3336 | 2,1427 | 4,6048 | 5,2078 | 2,1541 | 2,5667 | 2,7329 |
| olive | 2,5403 | 2,4985 | 2,3236 | 2,1404 | 4,9268 | 5,5268 | 2,2396 | 2,6578 | 2,8016 |
| cherry | 2,5390 | 2,4971 | 2,3225 | 2,1395 | 4,9162 | 5,5097 | 2,2396 | 2,6528 | 2,8016 |
| plum | 2,3447 | 2,3119 | 2,1298 | 1,9297 | 5,0200 | 5,6355 | 2,0031 | 2,4458 | 2,6253 |
| quince | 2,3437 | 2,3108 | 2,1288 | 1,9285 | 5,0092 | 5,6175 | 2,0031 | 2,4397 | 2,6253 |

### Hareket ve duruş

| Yöntem | Hareket | Fren | Duruş | Ters-1 | Ters-2 | Sabit | RGB | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,9380 | 1,0462 | 4,1836 | 3,8525 | 5,8422 | 1,9238 | 1,7015 | 0 | 0 |
| shield | 2,3081 | 1,0793 | 3,7227 | 2,5398 | 5,1747 | 0,7986 | 1,9753 | 96 | 161 |
| ash | 2,5117 | 0,8541 | 3,5883 | 3,4131 | 5,1137 | 1,4838 | 2,4988 | 1 | 30 |
| beech | 2,5190 | 0,8512 | 3,5882 | 3,4387 | 5,1122 | 1,4992 | 2,5012 | 1 | 31 |
| hazel | 2,5137 | 0,8222 | 3,5092 | 3,5692 | 5,0546 | 1,4766 | 2,5444 | 1 | 43 |
| holly | 2,5070 | 0,8218 | 3,4915 | 3,5605 | 5,0312 | 1,4766 | 2,5444 | 1 | 43 |
| aspen | 2,5043 | 0,8462 | 3,4598 | 3,5242 | 4,9424 | 1,5181 | 2,6965 | 3 | 49 |
| rowan | 2,4973 | 0,8455 | 3,4396 | 3,5150 | 4,9196 | 1,5181 | 2,6965 | 3 | 49 |
| olive | 2,5616 | 0,8359 | 3,5850 | 3,6719 | 5,1627 | 1,4660 | 2,7643 | 0 | 41 |
| cherry | 2,5567 | 0,8356 | 3,5703 | 3,6664 | 5,1456 | 1,4660 | 2,7643 | 0 | 41 |
| plum | 2,6103 | 0,8685 | 3,7171 | 3,6880 | 5,3738 | 1,3778 | 2,5838 | 0 | 45 |
| quince | 2,6057 | 0,8683 | 3,7003 | 3,6831 | 5,3575 | 1,3778 | 2,5838 | 0 | 45 |

### Duvar izi

| Yöntem | Açık | Açılan | Saç | Düz | İlk | İkinci | Üçüncü | Alan | Adım | Renk |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1331 | 0,6554 | 0,5840 | 0,4832 | 1,5263 | 0,5456 | 0,5957 | 0 | 0 | 0 |
| shield | 0,1145 | 0,4968 | 0,4405 | 0,3881 | 0,5804 | 0,5937 | 0,6667 | 311 | 171 | 382 |
| ash | 0,1278 | 0,5846 | 0,4934 | 0,4397 | 1,1037 | 0,5640 | 0,5615 | 444 | 125 | 248 |
| beech | 0,1285 | 0,5902 | 0,5018 | 0,4469 | 1,1151 | 0,5680 | 0,5675 | 459 | 112 | 238 |
| hazel | 0,1274 | 0,5839 | 0,4954 | 0,4543 | 1,1042 | 0,5704 | 0,5317 | 412 | 128 | 304 |
| holly | 0,1273 | 0,5828 | 0,4934 | 0,4528 | 1,1042 | 0,5729 | 0,5322 | 413 | 125 | 301 |
| aspen | 0,1287 | 0,6072 | 0,5050 | 0,4833 | 1,1176 | 0,5575 | 0,5496 | 447 | 139 | 313 |
| rowan | 0,1287 | 0,6056 | 0,5022 | 0,4809 | 1,1181 | 0,5585 | 0,5501 | 443 | 134 | 315 |
| olive | 0,1233 | 0,5794 | 0,4873 | 0,4485 | 1,0764 | 0,5342 | 0,4965 | 431 | 128 | 246 |
| cherry | 0,1233 | 0,5781 | 0,4854 | 0,4476 | 1,0759 | 0,5337 | 0,4975 | 434 | 126 | 245 |
| plum | 0,1264 | 0,5711 | 0,4760 | 0,4324 | 1,0437 | 0,5556 | 0,5332 | 451 | 143 | 278 |
| quince | 0,1265 | 0,5702 | 0,4747 | 0,4312 | 1,0437 | 0,5551 | 0,5332 | 453 | 146 | 282 |

### Açılmada hedef farkı çıkarıldıktan sonra

| Yöntem | Açılan | Saç | Düz | İlk | İkinci | Üçüncü | Renk-1 | Renk-2 | Renk-3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,7244 | 0,6868 | 0,5651 | 1,6612 | 0,5615 | 0,3785 | 1,1949 | 0,5595 | 0,4732 |
| shield | 0,5164 | 0,5046 | 0,4168 | 0,6905 | 0,5779 | 0,4236 | 0,7284 | 0,5982 | 0,5335 |
| ash | 0,6257 | 0,5833 | 0,5196 | 1,2108 | 0,5392 | 0,4355 | 1,0625 | 0,5915 | 0,4576 |
| beech | 0,6282 | 0,5894 | 0,5241 | 1,2202 | 0,5412 | 0,4355 | 1,0632 | 0,5930 | 0,4688 |
| hazel | 0,6131 | 0,5679 | 0,5104 | 1,1954 | 0,5387 | 0,4306 | 1,1034 | 0,5737 | 0,4918 |
| holly | 0,6122 | 0,5670 | 0,5092 | 1,1954 | 0,5362 | 0,4301 | 1,1034 | 0,5677 | 0,4903 |
| aspen | 0,6376 | 0,5825 | 0,5413 | 1,2376 | 0,5377 | 0,4167 | 1,1094 | 0,5945 | 0,5216 |
| rowan | 0,6356 | 0,5787 | 0,5389 | 1,2371 | 0,5367 | 0,4162 | 1,1079 | 0,5915 | 0,5179 |
| olive | 0,6167 | 0,5665 | 0,5116 | 1,1815 | 0,5174 | 0,4152 | 1,0997 | 0,5670 | 0,4918 |
| cherry | 0,6159 | 0,5647 | 0,5107 | 1,1820 | 0,5179 | 0,4152 | 1,0997 | 0,5662 | 0,4911 |
| plum | 0,6121 | 0,5512 | 0,5077 | 1,1369 | 0,5169 | 0,3973 | 1,0365 | 0,5193 | 0,4658 |
| quince | 0,6111 | 0,5498 | 0,5066 | 1,1369 | 0,5174 | 0,3973 | 1,0365 | 0,5164 | 0,4658 |

### Olay · aynı kadraja dönüş

| Yöntem | RGB-1 | Renk-1 | Olay-1 | Kromatik-1 | RGB-2 | Renk-2 | Olay-2 | Kromatik-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,9003 | 0,6677 | 0 | 0 | 2,4183 | 1,9890 | 0 | 0 |
| shield | 0,6970 | 0,4181 | 53 | 50 | 1,0806 | 0,7368 | 14 | 53 |
| ash | 0,6016 | 0,6563 | 3 | 21 | 1,8590 | 1,7370 | 18 | 52 |
| beech | 0,6084 | 0,6545 | 3 | 23 | 1,8765 | 1,7428 | 18 | 58 |
| hazel | 0,5769 | 0,6935 | 2 | 39 | 1,8461 | 1,8658 | 16 | 65 |
| holly | 0,5769 | 0,6935 | 2 | 39 | 1,8461 | 1,8658 | 16 | 65 |
| aspen | 0,5867 | 0,6758 | 1 | 57 | 1,9184 | 1,8561 | 19 | 73 |
| rowan | 0,5867 | 0,6758 | 1 | 57 | 1,9184 | 1,8561 | 19 | 73 |
| olive | 0,5486 | 0,6740 | 5 | 41 | 1,7934 | 1,8272 | 4 | 55 |
| cherry | 0,5486 | 0,6740 | 5 | 41 | 1,7934 | 1,8272 | 4 | 55 |
| plum | 0,5553 | 0,6197 | 1 | 77 | 1,7151 | 1,6630 | 15 | 84 |
| quince | 0,5553 | 0,6197 | 1 | 77 | 1,7151 | 1,6630 | 15 | 84 |

### Duvar · aynı kadraja dönüş

| Yöntem | RGB-1 | Renk-1 | Olay-1 | Kromatik-1 | RGB-2 | Renk-2 | Olay-2 | Kromatik-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,0746 | 0,7281 | 0 | 0 | 4,4375 | 2,8730 | 0 | 0 |
| shield | 0,8081 | 0,4231 | 58 | 53 | 1,3419 | 0,6723 | 10 | 30 |
| ash | 0,6969 | 0,7081 | 0 | 11 | 2,7365 | 2,3896 | 17 | 35 |
| beech | 0,7082 | 0,7072 | 0 | 8 | 2,7953 | 2,4126 | 19 | 40 |
| hazel | 0,6664 | 0,8206 | 4 | 14 | 2,7284 | 2,6521 | 13 | 27 |
| holly | 0,6664 | 0,8206 | 4 | 14 | 2,7284 | 2,6521 | 13 | 27 |
| aspen | 0,6676 | 0,7728 | 2 | 37 | 2,8251 | 2,6195 | 17 | 33 |
| rowan | 0,6676 | 0,7728 | 2 | 37 | 2,8251 | 2,6195 | 17 | 33 |
| olive | 0,6211 | 0,7645 | 5 | 14 | 2,6545 | 2,5631 | 5 | 21 |
| cherry | 0,6211 | 0,7645 | 5 | 14 | 2,6545 | 2,5631 | 5 | 21 |
| plum | 0,6240 | 0,6894 | 2 | 31 | 2,4637 | 2,3803 | 11 | 27 |
| quince | 0,6240 | 0,6894 | 2 | 31 | 2,4637 | 2,3803 | 11 | 27 |

### Sabit ışık · aynı kadraja dönüş

| Yöntem | RGB-1 | Renk-1 | Olay-1 | Kromatik-1 | RGB-2 | Renk-2 | Olay-2 | Kromatik-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,4834 | 0,4924 | 0 | 0 | 0,4660 | 0,4659 | 0 | 0 |
| shield | 0,4691 | 0,4153 | 84 | 129 | 0,4648 | 0,4157 | 80 | 136 |
| ash | 0,4088 | 0,4532 | 0 | 15 | 0,4105 | 0,4496 | 0 | 11 |
| beech | 0,4054 | 0,4559 | 0 | 15 | 0,4082 | 0,4508 | 0 | 13 |
| hazel | 0,3950 | 0,4646 | 0 | 13 | 0,3967 | 0,4381 | 0 | 26 |
| holly | 0,3950 | 0,4646 | 0 | 13 | 0,3967 | 0,4381 | 0 | 26 |
| aspen | 0,4145 | 0,4694 | 0 | 42 | 0,4123 | 0,4572 | 1 | 35 |
| rowan | 0,4145 | 0,4694 | 0 | 42 | 0,4123 | 0,4572 | 1 | 35 |
| olive | 0,3829 | 0,4431 | 0 | 18 | 0,3883 | 0,4346 | 0 | 41 |
| cherry | 0,3829 | 0,4431 | 0 | 18 | 0,3883 | 0,4346 | 0 | 41 |
| plum | 0,3982 | 0,4036 | 1 | 45 | 0,4053 | 0,3902 | 2 | 50 |
| quince | 0,3982 | 0,4036 | 1 | 45 | 0,4053 | 0,3902 | 2 | 50 |

### İlk dönüş · arada örtülen ve açık kalan duvar

| Yöntem | Tümü | Örtülen | Açık | Düz | Düz-örtülen | Düz-açık | Renk-örtülen | Renk-açık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,0512 | 1,6015 | 0,6397 | 1,1657 | 1,5714 | 0,2708 | 0,9941 | 0,5559 |
| shield | 0,7601 | 1,0537 | 0,5406 | 0,8614 | 1,0886 | 0,3603 | 0,4875 | 0,3747 |
| ash | 0,6468 | 0,9244 | 0,4391 | 0,7108 | 0,9108 | 0,2696 | 0,9897 | 0,5157 |
| beech | 0,6581 | 0,9564 | 0,4349 | 0,7424 | 0,9514 | 0,2812 | 0,9879 | 0,5116 |
| hazel | 0,6132 | 0,8944 | 0,4029 | 0,6948 | 0,9217 | 0,1942 | 1,1533 | 0,4961 |
| holly | 0,6132 | 0,8944 | 0,4029 | 0,6948 | 0,9217 | 0,1942 | 1,1533 | 0,4961 |
| aspen | 0,6236 | 0,8791 | 0,4324 | 0,6596 | 0,8631 | 0,2108 | 1,0610 | 0,5272 |
| rowan | 0,6236 | 0,8791 | 0,4324 | 0,6596 | 0,8631 | 0,2108 | 1,0610 | 0,5272 |
| olive | 0,5655 | 0,7873 | 0,3996 | 0,5744 | 0,7572 | 0,1710 | 1,0456 | 0,5085 |
| cherry | 0,5655 | 0,7873 | 0,3996 | 0,5744 | 0,7572 | 0,1710 | 1,0456 | 0,5085 |
| plum | 0,5761 | 0,7981 | 0,4100 | 0,6099 | 0,7764 | 0,2426 | 0,9708 | 0,4052 |
| quince | 0,5761 | 0,7981 | 0,4100 | 0,6099 | 0,7764 | 0,2426 | 0,9708 | 0,4052 |

### İkinci dönüş · arada örtülen ve açık kalan duvar

| Yöntem | Tümü | Örtülen | Açık | Düz | Düz-örtülen | Düz-açık | Renk-örtülen | Renk-açık |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5897 | 1,6149 | 2,8780 | 2,5369 | 0,7135 | 3,0517 | 1,5493 | 2,2237 |
| shield | 1,0394 | 0,7626 | 1,1213 | 1,1292 | 0,5729 | 1,2863 | 0,5888 | 0,7080 |
| ash | 1,8316 | 1,2511 | 2,0033 | 1,8394 | 0,7535 | 2,1461 | 1,2850 | 1,8852 |
| beech | 1,8581 | 1,2632 | 2,0340 | 1,8710 | 0,7604 | 2,1846 | 1,2837 | 1,8948 |
| hazel | 1,8015 | 1,2113 | 1,9760 | 1,8685 | 0,6962 | 2,1995 | 1,3355 | 2,0235 |
| holly | 1,8015 | 1,2113 | 1,9760 | 1,8685 | 0,6962 | 2,1995 | 1,3355 | 2,0235 |
| aspen | 1,8812 | 1,2856 | 2,0573 | 1,9436 | 0,7352 | 2,2848 | 1,3721 | 2,0069 |
| rowan | 1,8812 | 1,2856 | 2,0573 | 1,9436 | 0,7352 | 2,2848 | 1,3721 | 2,0069 |
| olive | 1,7223 | 1,1456 | 1,8928 | 1,7137 | 0,5339 | 2,0468 | 1,3388 | 1,9656 |
| cherry | 1,7223 | 1,1456 | 1,8928 | 1,7137 | 0,5339 | 2,0468 | 1,3388 | 1,9656 |
| plum | 1,6331 | 1,1283 | 1,7823 | 1,7343 | 0,7387 | 2,0154 | 1,1949 | 1,7668 |
| quince | 1,6331 | 1,1283 | 1,7823 | 1,7343 | 0,7387 | 2,0154 | 1,1949 | 1,7668 |

### İkinci dönüş eksi birinci dönüş

| Yöntem | RGB | Renk | RGB-olay | Renk-olay | Duvar | Örtülen | Açık | Düz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,5438 | 2,2265 | 0 | 0 | 2,7376 | 1,5359 | 3,0929 | 2,7756 |
| shield | 0,9592 | 0,8064 | 25 | 58 | 0,8766 | 0,6412 | 0,9463 | 0,9543 |
| ash | 2,1012 | 1,9720 | 18 | 75 | 2,1432 | 1,2796 | 2,3986 | 2,2399 |
| beech | 2,1191 | 1,9792 | 19 | 79 | 2,1692 | 1,2908 | 2,4290 | 2,2705 |
| hazel | 2,0920 | 2,0832 | 15 | 77 | 2,1127 | 1,2670 | 2,3628 | 2,2391 |
| holly | 2,0920 | 2,0832 | 15 | 77 | 2,1127 | 1,2670 | 2,3628 | 2,2391 |
| aspen | 2,1650 | 2,1057 | 15 | 89 | 2,1912 | 1,3204 | 2,4487 | 2,3265 |
| rowan | 2,1650 | 2,1057 | 15 | 89 | 2,1912 | 1,3204 | 2,4487 | 2,3265 |
| olive | 2,0568 | 2,0655 | 14 | 62 | 2,0593 | 1,2092 | 2,3107 | 2,1489 |
| cherry | 2,0568 | 2,0655 | 14 | 62 | 2,0593 | 1,2092 | 2,3107 | 2,1489 |
| plum | 1,9894 | 1,9181 | 13 | 109 | 1,9819 | 1,1905 | 2,2160 | 2,1229 |
| quince | 1,9894 | 1,9181 | 13 | 109 | 1,9819 | 1,1905 | 2,2160 | 2,1229 |

### Önceki ışığın etkisi

| Yöntem | İlk | İkinci | Sabit | Son | Renk-1 | Renk-2 | Olay-1 | Olay-2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,7276 | 2,3471 | 0,0551 | 0,0000 | 0,5411 | 1,8729 | 0 | 0 |
| shield | 0,4565 | 0,9528 | 0,0593 | 0,0000 | 0,3528 | 0,7332 | 9 | 5 |
| ash | 0,5118 | 1,8104 | 0,0480 | 0,0000 | 0,5181 | 1,6548 | 13 | 22 |
| beech | 0,5188 | 1,8289 | 0,0470 | 0,0000 | 0,5203 | 1,6611 | 13 | 22 |
| hazel | 0,4783 | 1,7905 | 0,0421 | 0,0000 | 0,5350 | 1,7730 | 15 | 22 |
| holly | 0,4783 | 1,7905 | 0,0421 | 0,0000 | 0,5350 | 1,7730 | 15 | 22 |
| aspen | 0,5048 | 1,8712 | 0,0444 | 0,0000 | 0,5409 | 1,7873 | 13 | 29 |
| rowan | 0,5048 | 1,8712 | 0,0444 | 0,0000 | 0,5409 | 1,7873 | 13 | 29 |
| olive | 0,4675 | 1,7502 | 0,0436 | 0,0000 | 0,5247 | 1,7477 | 14 | 17 |
| cherry | 0,4675 | 1,7502 | 0,0436 | 0,0000 | 0,5247 | 1,7477 | 14 | 17 |
| plum | 0,4833 | 1,6581 | 0,0445 | 0,0000 | 0,5033 | 1,5817 | 17 | 25 |
| quince | 0,4833 | 1,6581 | 0,0445 | 0,0000 | 0,5033 | 1,5817 | 17 | 25 |

### Tam güven ve iki hareket rehberi

| Yöntem | RGB D | RGB B | Kayıp D | Kayıp B | İz D | İz B | İlk D | İlk B | İkinci D | İkinci B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1628 | 2,3872 | 2,4286 | 3,5886 | 0,1078 | 0,2751 | 0,8101 | 0,9905 | 2,1528 | 2,6838 |
| shield | 2,2759 | 2,3842 | 2,2936 | 2,6767 | 0,0976 | 0,1920 | 0,6450 | 0,7491 | 0,9585 | 1,2026 |
| ash | 2,5661 | 2,6984 | 2,5053 | 3,5439 | 0,1156 | 0,2507 | 0,5444 | 0,6588 | 1,6498 | 2,0682 |
| beech | 2,5722 | 2,7045 | 2,5025 | 3,5475 | 0,1162 | 0,2523 | 0,5505 | 0,6663 | 1,6641 | 2,0889 |
| hazel | 2,5838 | 2,6982 | 2,4389 | 3,5142 | 0,1167 | 0,2493 | 0,5245 | 0,6294 | 1,6223 | 2,0700 |
| holly | 2,5838 | 2,6982 | 2,4389 | 3,5142 | 0,1167 | 0,2493 | 0,5245 | 0,6294 | 1,6223 | 2,0700 |
| aspen | 2,7277 | 2,8486 | 2,6647 | 3,7625 | 0,1179 | 0,2522 | 0,5291 | 0,6442 | 1,7038 | 2,1330 |
| rowan | 2,7277 | 2,8486 | 2,6647 | 3,7625 | 0,1179 | 0,2522 | 0,5291 | 0,6442 | 1,7038 | 2,1330 |
| olive | 2,7976 | 2,9061 | 2,6319 | 3,6800 | 0,1150 | 0,2435 | 0,4984 | 0,5989 | 1,5752 | 2,0116 |
| cherry | 2,7976 | 2,9061 | 2,6319 | 3,6800 | 0,1150 | 0,2435 | 0,4984 | 0,5989 | 1,5752 | 2,0116 |
| plum | 2,6249 | 2,7318 | 2,4819 | 3,4933 | 0,1165 | 0,2456 | 0,5031 | 0,6076 | 1,5148 | 1,9155 |
| quince | 2,6249 | 2,7318 | 2,4819 | 3,4933 | 0,1165 | 0,2456 | 0,5031 | 0,6076 | 1,5148 | 1,9155 |

### V3’e göre gerileyen koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Kenar | Kayıp | Sabit | İlk | İkinci | İz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 16 | 0 | 32 | 32 | 9 | 6 | 16 | 10 | 0 | 0 |
| ash | 27 | 4 | 32 | 32 | 6 | 19 | 32 | 8 | 10 | 4 |
| beech | 27 | 4 | 32 | 32 | 6 | 20 | 32 | 8 | 11 | 4 |
| hazel | 20 | 6 | 16 | 6 | 3 | 16 | 32 | 8 | 11 | 6 |
| holly | 20 | 5 | 16 | 6 | 3 | 16 | 32 | 8 | 11 | 6 |
| aspen | 32 | 5 | 16 | 6 | 6 | 24 | 32 | 8 | 14 | 7 |
| rowan | 32 | 4 | 16 | 6 | 6 | 24 | 32 | 8 | 14 | 7 |
| olive | 32 | 6 | 16 | 6 | 12 | 23 | 32 | 8 | 9 | 4 |
| cherry | 32 | 6 | 16 | 6 | 11 | 23 | 32 | 8 | 9 | 4 |
| plum | 30 | 8 | 16 | 32 | 16 | 14 | 32 | 8 | 8 | 3 |
| quince | 30 | 8 | 16 | 32 | 16 | 14 | 32 | 8 | 8 | 3 |

### Aynı noktada yöntem farkları

| Bölge | Çift | RGB | Faz 0 | Faz 1 | Renk | İyileşen | Gerileyen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tümü | olive−hazel | 0,2194 | 0,2188 | 0,2200 | 0,0033 | 13805 | 88355 |
| Tümü | cherry−hazel | 0,2182 | 0,2173 | 0,2191 | 0,0020 | 14030 | 88100 |
| Tümü | plum−hazel | 0,0296 | 0,0030 | 0,0562 | 0,1115 | 44812 | 55163 |
| Tümü | quince−hazel | 0,0282 | 0,0011 | 0,0552 | 0,1100 | 44976 | 54905 |
| Tümü | olive−aspen | 0,0735 | 0,0702 | 0,0768 | 0,0776 | 32474 | 67967 |
| Tümü | cherry−aspen | 0,0723 | 0,0686 | 0,0759 | 0,0763 | 32577 | 67729 |
| Tümü | plum−aspen | -0,1163 | -0,1456 | -0,0870 | 0,1857 | 71630 | 40907 |
| Tümü | quince−aspen | -0,1177 | -0,1475 | -0,0880 | 0,1842 | 71744 | 40737 |
| Tümü | cherry−olive | -0,0012 | -0,0015 | -0,0009 | -0,0013 | 664 | 32 |
| Tümü | quince−plum | -0,0015 | -0,0019 | -0,0010 | -0,0015 | 782 | 28 |
| Kısmi | cherry−olive | -0,0051 | -0,0063 | -0,0039 | -0,0054 | 664 | 32 |
| Kısmi | quince−plum | -0,0061 | -0,0079 | -0,0043 | -0,0063 | 782 | 28 |

### En yüksek hata

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| olive | Piksel | `35x25/39/fine/0/broken` | 23 | 17, 7 | 26,0000 | 29,0000 | 3,0000 |
| olive | Renk | `35x25/26/fine/1/broken` | 8 | 8, 10 | 35,0000 | 37,0000 | 2,0000 |
| olive | Kare | `28x20/39/fine/1/broken` | 22 | — | 5,8763 | 6,7741 | 0,8978 |
| olive | Zaman | `35x25/26/fine/1/exact` | 17 | — | 8,5243 | 7,7079 | -0,8164 |
| olive | Bölge | `35x25/26/fine/1/broken` | 8 | 8, 7 | 9,3717 | 11,5463 | 2,1747 |
| olive | Destek | `35x25/39/fine/0/broken` | 23 | 18, 9 | 5,9159 | 7,3038 | 1,3879 |
| olive | İz | `35x25/39/wide/0/exact` | 23 | 21, 7 | 19,0000 | 20,0000 | 1,0000 |
| olive | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 18 | 4,0000 | 5,0000 | 1,0000 |
| olive | Dönüş-2 | `35x25/26/fine/0/broken` | 17 | 20, 17 | 12,0000 | 15,0000 | 3,0000 |
| olive | Dönüşler | `35x25/26/fine/0/broken` | 17 | 10, 17 | 6,0961 | 7,2255 | 1,1294 |
| olive | Sabit | `35x25/26/wide/0/broken` | 19 | — | 2,9191 | 4,1687 | 1,2496 |
| cherry | Piksel | `35x25/39/fine/0/broken` | 23 | 17, 7 | 26,0000 | 29,0000 | 3,0000 |
| cherry | Renk | `35x25/26/fine/1/broken` | 8 | 8, 10 | 35,0000 | 37,0000 | 2,0000 |
| cherry | Kare | `35x25/39/fine/1/broken` | 22 | — | 5,5341 | 6,7523 | 1,2182 |
| cherry | Zaman | `35x25/26/fine/1/exact` | 17 | — | 8,5243 | 7,6721 | -0,8522 |
| cherry | Bölge | `35x25/26/fine/1/broken` | 8 | 8, 7 | 9,3717 | 11,4996 | 2,1279 |
| cherry | Destek | `35x25/39/fine/0/broken` | 23 | 18, 9 | 5,9159 | 7,3038 | 1,3879 |
| cherry | İz | `35x25/39/wide/0/exact` | 23 | 21, 7 | 19,0000 | 20,0000 | 1,0000 |
| cherry | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 18 | 4,0000 | 5,0000 | 1,0000 |
| cherry | Dönüş-2 | `35x25/26/fine/0/broken` | 17 | 20, 17 | 12,0000 | 15,0000 | 3,0000 |
| cherry | Dönüşler | `35x25/26/fine/0/broken` | 17 | 10, 17 | 6,0961 | 7,2255 | 1,1294 |
| cherry | Sabit | `35x25/26/wide/0/broken` | 19 | — | 2,9191 | 4,1687 | 1,2496 |
| plum | Piksel | `35x25/39/fine/0/broken` | 23 | 17, 7 | 26,0000 | 31,0000 | 5,0000 |
| plum | Renk | `28x20/39/fine/1/broken` | 22 | 18, 5 | 32,0000 | 42,0000 | 10,0000 |
| plum | Kare | `35x25/39/fine/1/exact` | 22 | — | 5,5299 | 7,4561 | 1,9262 |
| plum | Zaman | `35x25/26/fine/1/exact` | 17 | — | 8,5243 | 7,8768 | -0,6474 |
| plum | Bölge | `35x25/26/fine/1/exact` | 8 | 8, 7 | 9,3915 | 12,9272 | 3,5358 |
| plum | Destek | `35x25/39/fine/0/broken` | 23 | 18, 9 | 5,9159 | 7,9409 | 2,0250 |
| plum | İz | `35x25/39/wide/0/exact` | 23 | 21, 7 | 19,0000 | 20,0000 | 1,0000 |
| plum | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 9 | 2,0000 | 5,0000 | 3,0000 |
| plum | Dönüş-2 | `35x25/26/fine/0/broken` | 17 | 16, 11 | 11,0000 | 16,0000 | 5,0000 |
| plum | Dönüşler | `35x25/26/fine/0/broken` | 17 | 10, 17 | 6,0961 | 7,8737 | 1,7776 |
| plum | Sabit | `35x25/26/wide/0/exact` | 19 | — | 2,9191 | 3,9090 | 0,9899 |
| quince | Piksel | `35x25/39/fine/0/broken` | 23 | 17, 7 | 26,0000 | 31,0000 | 5,0000 |
| quince | Renk | `28x20/39/fine/1/broken` | 22 | 18, 5 | 32,0000 | 42,0000 | 10,0000 |
| quince | Kare | `35x25/39/fine/1/broken` | 22 | — | 5,5341 | 7,4300 | 1,8960 |
| quince | Zaman | `35x25/26/fine/1/exact` | 17 | — | 8,5243 | 7,8508 | -0,6734 |
| quince | Bölge | `35x25/26/fine/1/exact` | 8 | 8, 7 | 9,3915 | 12,8657 | 3,4742 |
| quince | Destek | `35x25/39/fine/0/broken` | 23 | 18, 9 | 5,9159 | 7,9084 | 1,9925 |
| quince | İz | `35x25/39/wide/0/exact` | 23 | 21, 7 | 19,0000 | 20,0000 | 1,0000 |
| quince | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 9 | 2,0000 | 5,0000 | 3,0000 |
| quince | Dönüş-2 | `35x25/26/fine/0/broken` | 17 | 16, 11 | 11,0000 | 16,0000 | 5,0000 |
| quince | Dönüşler | `35x25/26/fine/0/broken` | 17 | 10, 17 | 6,0961 | 7,8737 | 1,7776 |
| quince | Sabit | `35x25/26/wide/0/exact` | 19 | — | 2,9191 | 3,9090 | 0,9899 |

### V3’e göre en büyük yerel artış

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Aday | Fark |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| olive | Piksel | `35x25/39/wide/0/broken` | 12 | 14, 5 | 1,0000 | 9,0000 | 8,0000 |
| olive | Renk | `28x20/26/fine/1/exact` | 16 | 12, 12 | 24,0000 | 33,0000 | 9,0000 |
| olive | Kare | `35x25/39/wide/1/broken` | 25 | — | 2,6590 | 3,9713 | 1,3124 |
| olive | Zaman | `35x25/39/fine/1/exact` | 22 | — | 5,4838 | 6,7619 | 1,2781 |
| olive | Bölge | `28x20/39/wide/0/broken` | 22 | 9, 11 | 0,8086 | 4,7613 | 3,9527 |
| olive | Destek | `35x25/39/wide/1/exact` | 23 | 25, 8 | 4,7004 | 6,5353 | 1,8349 |
| olive | İz | `35x25/39/wide/0/exact` | 22 | 21, 5 | 5,0000 | 12,0000 | 7,0000 |
| olive | Dönüş-1 | `28x20/26/fine/0/exact` | 13 | 10, 5 | 1,0000 | 3,0000 | 2,0000 |
| olive | Dönüş-2 | `28x20/26/wide/0/broken` | 17 | 11, 12 | 6,0000 | 11,0000 | 5,0000 |
| olive | Dönüşler | `35x25/26/wide/0/broken` | 17 | 11, 12 | 0,7196 | 2,8256 | 2,1060 |
| olive | Sabit | `35x25/39/wide/1/broken` | 25 | — | 2,6590 | 3,9713 | 1,3124 |
| cherry | Piksel | `35x25/39/wide/0/broken` | 12 | 14, 5 | 1,0000 | 9,0000 | 8,0000 |
| cherry | Renk | `28x20/26/fine/1/exact` | 16 | 12, 12 | 24,0000 | 33,0000 | 9,0000 |
| cherry | Kare | `35x25/39/wide/1/broken` | 25 | — | 2,6590 | 3,9713 | 1,3124 |
| cherry | Zaman | `35x25/39/fine/1/exact` | 22 | — | 5,4838 | 6,7374 | 1,2535 |
| cherry | Bölge | `28x20/39/wide/0/broken` | 22 | 9, 11 | 0,8086 | 4,7613 | 3,9527 |
| cherry | Destek | `35x25/39/wide/1/exact` | 23 | 25, 8 | 4,7004 | 6,5353 | 1,8349 |
| cherry | İz | `35x25/39/wide/0/exact` | 22 | 21, 5 | 5,0000 | 12,0000 | 7,0000 |
| cherry | Dönüş-1 | `28x20/26/fine/0/exact` | 13 | 10, 5 | 1,0000 | 3,0000 | 2,0000 |
| cherry | Dönüş-2 | `28x20/26/wide/0/broken` | 17 | 11, 12 | 6,0000 | 11,0000 | 5,0000 |
| cherry | Dönüşler | `35x25/26/wide/0/broken` | 17 | 11, 12 | 0,7196 | 2,8256 | 2,1060 |
| cherry | Sabit | `35x25/39/wide/1/broken` | 25 | — | 2,6590 | 3,9713 | 1,3124 |
| plum | Piksel | `35x25/39/wide/0/broken` | 12 | 14, 5 | 1,0000 | 8,0000 | 7,0000 |
| plum | Renk | `28x20/39/fine/1/broken` | 22 | 13, 14 | 25,0000 | 39,0000 | 14,0000 |
| plum | Kare | `35x25/39/fine/1/exact` | 22 | — | 5,5299 | 7,4561 | 1,9262 |
| plum | Zaman | `35x25/39/fine/1/exact` | 22 | — | 5,4838 | 7,4772 | 1,9934 |
| plum | Bölge | `28x20/39/wide/0/broken` | 22 | 9, 11 | 0,8086 | 4,5980 | 3,7894 |
| plum | Destek | `35x25/26/fine/1/broken` | 16 | 17, 17 | 5,1323 | 7,7311 | 2,5988 |
| plum | İz | `35x25/39/wide/0/exact` | 22 | 21, 5 | 5,0000 | 13,0000 | 8,0000 |
| plum | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 9 | 2,0000 | 5,0000 | 3,0000 |
| plum | Dönüş-2 | `35x25/39/fine/1/broken` | 24 | 17, 13 | 8,0000 | 14,0000 | 6,0000 |
| plum | Dönüşler | `28x20/26/fine/0/broken` | 17 | 9, 11 | 5,7489 | 7,6990 | 1,9501 |
| plum | Sabit | `35x25/26/wide/0/exact` | 19 | — | 2,9191 | 3,9090 | 0,9899 |
| quince | Piksel | `35x25/39/wide/0/broken` | 12 | 14, 5 | 1,0000 | 8,0000 | 7,0000 |
| quince | Renk | `28x20/39/fine/1/broken` | 22 | 13, 14 | 25,0000 | 39,0000 | 14,0000 |
| quince | Kare | `35x25/39/fine/1/exact` | 22 | — | 5,5299 | 7,4292 | 1,8993 |
| quince | Zaman | `35x25/39/fine/1/exact` | 22 | — | 5,4838 | 7,4516 | 1,9678 |
| quince | Bölge | `28x20/39/wide/0/broken` | 22 | 9, 11 | 0,8086 | 4,5980 | 3,7894 |
| quince | Destek | `35x25/26/fine/1/broken` | 16 | 17, 17 | 5,1323 | 7,6623 | 2,5301 |
| quince | İz | `35x25/39/wide/0/exact` | 22 | 21, 5 | 5,0000 | 13,0000 | 8,0000 |
| quince | Dönüş-1 | `35x25/26/fine/0/broken` | 13 | 13, 9 | 2,0000 | 5,0000 | 3,0000 |
| quince | Dönüş-2 | `35x25/39/fine/1/broken` | 24 | 17, 13 | 8,0000 | 14,0000 | 6,0000 |
| quince | Dönüşler | `28x20/26/fine/0/broken` | 17 | 9, 11 | 5,7489 | 7,6990 | 1,9501 |
| quince | Sabit | `35x25/26/wide/0/exact` | 19 | — | 2,9191 | 3,9090 | 0,9899 |
