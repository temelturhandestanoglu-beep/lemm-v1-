# Sade V4 · Koyu yüzeyler ve ışık

**V3’te kalıyoruz.** On yazılımsal Vulkan çalışmasında 16 yeni yöntem ve daha önce denenen Round karşılaştırıldı. Hepsinde en az bir gerileme var. V4 adayları ekran sonucunu ortak iki geçişten bağımsız olarak hesaplıyor. Hiçbiri bir pikseli V3’e devretmiyor.

Guarded’ın sabit NVIDIA kaydına göre hatası %13,55 azaldı. Koyu, renk şeritli duvarda hareket izi %10,9 azalırken kareler arası dalgalanma %19,5 arttı. Bu artış sekiz koşulun tamamında görüldü. RX 9070 XT’de FPS ve gecikme ölçümü yok.

## Hareketli nesnenin arkasında kalan iz

Bir cisim duvarı örttükten sonra çekiliyor. Aynı sahneyi cisim olmadan da çalıştırdım. Aynı duvar noktalarındaki iki sonucun farkı geçmiş görüntünün etkisini gösteriyor. Düz koyu yüzeyde ilk üç kareyi, dokuda altı kareyi izledim. Ölçüler 0–255 ölçeğinde. Hata sütunlarında küçük değer daha iyi.

| Yöntem | Düz iz | Dalgalanma | İç katkı | Kenar katkısı | Dalgalanma arttı | Dokuda iz | Dokuda değişim |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0965 | 0,0746 | 0,0485 | 0,0261 | 0/8 | 0,8202 | 0,6493 |
| Round | 0,0951 | 0,0742 | 0,0463 | 0,0279 | 5/8 | 0,6370 | 0,6730 |
| Low37 | 0,0663 | 0,0823 | 0,0561 | 0,0262 | 7/8 | 0,6180 | 0,6609 |
| Spread | 0,0951 | 0,0742 | 0,0463 | 0,0279 | 5/8 | 0,6385 | 0,6667 |
| Limited | 0,0951 | 0,0742 | 0,0463 | 0,0279 | 5/8 | 0,6395 | 0,6683 |
| Ratio | 0,0951 | 0,0743 | 0,0463 | 0,0280 | 5/8 | 0,6370 | 0,6728 |
| Tracking | 0,0951 | 0,0744 | 0,0463 | 0,0280 | 5/8 | 0,6368 | 0,6728 |
| Layer | 0,0951 | 0,0744 | 0,0463 | 0,0280 | 5/8 | 0,6394 | 0,6682 |
| Comp | 0,0951 | 0,0742 | 0,0463 | 0,0279 | 5/8 | 0,6395 | 0,6683 |
| Bridge | 0,0951 | 0,0744 | 0,0463 | 0,0280 | 5/8 | 0,6394 | 0,6682 |
| Window | 0,0951 | 0,0743 | 0,0463 | 0,0280 | 5/8 | 0,6220 | 0,6772 |
| Guarded | 0,0951 | 0,0746 | 0,0463 | 0,0282 | 5/8 | 0,6396 | 0,6681 |
| SignedFix | 0,0951 | 0,0746 | 0,0463 | 0,0282 | 5/8 | 0,6396 | 0,6681 |

Düz yüzeyde Guarded dalgalanması dört ondalığa yuvarlandığında V3 ile eşit. Buna rağmen sekiz koşulun beşinde artış var. Dokulu koyu duvarda iz dört koşulun hepsinde düştü, değişim dört koşulun ikisinde yükseldi. Değişim, düz yüzeyde ardışık hataların mutlak fark ortalaması, dokuda ise karesel ortalama karekökü (RMS). Hızlı sönme de bu ölçüyü artırabilir.

## Işık değişince kaç kare etkileniyor?

Parlaklığın artması, azalması ve kısa parlama için üç yüzeyde iki vekil işlem kullandım. İlk altı karesi düşüş deneyiyle aynı olan ikinci parlama örneği ortalamada tekrar sayılmadı. Son sütun ayrı etkilerin ikinci kare ölçümüdür.

| Yöntem | İlk kare | İkinci kare | Altı kare | Gerileme | Parlama 5 · üçüncü kare | Ayrı test · ikinci kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,4596 | 0,6454 | 0,7145 | 0/18 | 0,0000 | 1,2473 |
| Round | 2,1381 | 0,5467 | 0,4653 | 2/18 | 0,0000 | 1,2458 |
| Low37 | 2,1772 | 0,5560 | 0,4733 | 2/18 | 0,0000 | 1,2456 |
| Spread | 2,1585 | 0,5467 | 0,4684 | 2/18 | 0,0000 | 1,2458 |
| Limited | 2,1585 | 0,5468 | 0,4684 | 2/18 | 0,0000 | 1,2458 |
| Ratio | 2,1365 | 0,4731 | 0,4528 | 1/18 | 0,0010 | 1,2395 |
| Tracking | 2,1341 | 0,4823 | 0,4561 | 1/18 | 0,0408 | 1,2416 |
| Layer | 2,1561 | 0,4845 | 0,4590 | 1/18 | 0,0249 | 1,2416 |
| Comp | 2,0790 | 0,5468 | 0,4552 | 0/18 | 0,0000 | 1,2458 |
| Bridge | 2,0746 | 0,4845 | 0,4455 | 1/18 | 0,0249 | 1,2416 |
| Window | 2,0753 | 0,4758 | 0,4419 | 0/18 | 0,0042 | 1,2408 |
| Guarded | 2,1566 | 0,4845 | 0,4592 | 1/18 | 0,0250 | 1,2416 |
| SignedFix | 2,0663 | 0,4845 | 0,4441 | 1/18 | 0,0250 | 1,2416 |

**Window** altı kare ortalamasında 18 koşulun hiçbirinde gerilemedi. İkinci kare tek başına incelenince 2/18, kısa parlamanın üçüncü karesinde 2/6 gerileme var. Guarded’da en büyük ortalama kayıp, ikinci vekil işlemin karanlık yüzeydeki ani kararmasında +0,1253 kod. Kısa parlama sonrası üçüncü karede V3 sıfıra döndüğünde Guarded’ın en yüksek koşul ortalaması 0,0819 koddu.

## Eski nesnenin rengi

Alttaki CPU testinde geçmişteki cismin yönüne kayan renk ile o rengin tersine kayan kısmı ayrı ölçtüm. Son iki grup aynı yöntemi başka renk ve parlaklıklarla sınar. JPEG’lerdeki NVIDIA hedefi burada kullanılmaz.

| Yöntem | Sıcak | Soğuk | Parlak | 56 çift | Ters yön | 96 çift | 160 çift | Son grupta gerileme |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1201 | 0,0537 | 1,9664 | 0,3213 | 0,2148 | 0,3571 | 0,4371 | 0/160 |
| Round | 0,1094 | 0,0543 | 2,0495 | 0,3293 | 0,2269 | 0,3733 | 0,4424 | 73/160 |
| Low37 | 0,1059 | 0,0530 | 1,9836 | 0,3192 | 0,2268 | 0,3600 | 0,4232 | 38/160 |
| Spread | 0,1093 | 0,0544 | 2,0575 | 0,3305 | 0,2274 | 0,3746 | 0,4435 | 86/160 |
| Limited | 0,1093 | 0,0544 | 2,0575 | 0,3305 | 0,2274 | 0,3746 | 0,4435 | 86/160 |
| Ratio | 0,0747 | 0,0718 | 0,2938 | 0,0760 | 0,1060 | 0,0819 | 0,1371 | 30/160 |
| Tracking | 0,0337 | 0,0596 | 0,2916 | 0,0661 | 0,0406 | 0,0697 | 0,1020 | 32/160 |
| Layer | 0,0375 | 0,0612 | 0,2980 | 0,0675 | 0,0409 | 0,0723 | 0,1133 | 33/160 |
| Comp | 0,1093 | 0,0544 | 2,0575 | 0,3305 | 0,2274 | 0,3746 | 0,4435 | 86/160 |
| Bridge | 0,0375 | 0,0612 | 0,2980 | 0,0675 | 0,0409 | 0,0723 | 0,1133 | 33/160 |
| Window | 0,0619 | 0,0735 | 0,3096 | 0,0762 | 0,0652 | 0,0795 | 0,1257 | 23/160 |
| Guarded | 0,0375 | 0,0612 | 0,2980 | 0,0675 | 0,0413 | 0,0706 | 0,0247 | 33/160 |
| SignedFix | 0,0375 | 0,0612 | 0,2980 | 0,0675 | 0,0413 | 0,0706 | 0,0247 | 33/160 |

Guarded eski renk yönündeki ortalamayı 160 çiftte 0,4371’den 0,0247’ye düşürdü. Aynı ölçü 33 çiftte arttı. Ters yöndeki izdüşümde 105 çiftte gerileme var. Ortalama düşüş bu yerel riskleri örtebiliyor.

## Kamera yön değiştirirken

36 eşleştirilmiş denemede, olay sona erdiğinde iki geçmiş arasındaki farkı ve hareketli üç geçişli CPU hedefinden sapmayı ayrı hesapladım. İz değişimi ardışık farkı, iz büyümesi sıfırdan uzaklaşmayı ölçer.

| Yöntem | Kalan iz RMS | İz değişimi | İz büyümesi | Üç geçişli hedef RMS | Hedef hatasının değişimi |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,1772 | 0,2255 | 0,0115 | 1,7935 | 0,4240 |
| Round | 0,1965 | 0,2420 | 0,0095 | 1,7274 | 0,4598 |
| Low37 | 0,1900 | 0,2349 | 0,0095 | 2,0315 | 0,4634 |
| Spread | 0,1968 | 0,2424 | 0,0095 | 1,5705 | 0,5595 |
| Limited | 0,1968 | 0,2424 | 0,0095 | 1,5705 | 0,5595 |
| Ratio | 0,1858 | 0,2302 | 0,0095 | 1,7151 | 0,4529 |
| Tracking | 0,1563 | 0,1989 | 0,0103 | 1,6766 | 0,4910 |
| Layer | 0,1574 | 0,2001 | 0,0103 | 1,5620 | 0,5859 |
| Comp | 0,1968 | 0,2424 | 0,0095 | 1,5705 | 0,5595 |
| Bridge | 0,1574 | 0,2001 | 0,0103 | 1,5620 | 0,5859 |
| Window | 0,1714 | 0,2145 | 0,0095 | 1,5595 | 0,5514 |
| Guarded | 0,1574 | 0,2001 | 0,0103 | 1,5616 | 0,5862 |
| SignedFix | 0,1574 | 0,2001 | 0,0103 | 1,5616 | 0,5862 |

Guarded’ın ortalama iz hatası 0,1772’den 0,1574’e indi. Ancak 12 çiftte arttı. Üç geçişli hedefe uzaklık azalırken bu uzaklığın kareler arası değişimi 0,4240’tan 0,5862’ye çıktı.

## Sabit NVIDIA karşılaştırması

[Mochizuki’nin The Witcher 3 kayıtlarında](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) giriş, Mochi ve NVIDIA panelleri bulunuyor. Dokuz JPEG’deki eşleşen tek sahnede üç stil ve stil başına 128 bölge kullandım. N3 ve N1 sütunları **3.00 çıkışının** üç ve tek geçişli kayıtlarla RMS farkı. Bu sahne yöntem geliştirmede de kullanıldı. Ölçüler başka oyunlara veya hareketli DLSS 5 görüntüsüne genellenemez.

| Yöntem | N3 RMS | N1 RMS | N3 gerileme | Koyu renk gerileme | Yatay ayrıntı gerileme |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0161 | 7,5763 | 0/384 | 0/12 | 0/12 |
| Round | 3,6561 | 8,3492 | 183/384 | 2/12 | 0/12 |
| Low37 | 3,7399 | 8,2061 | 198/384 | 2/12 | 0/12 |
| Spread | 3,5157 | 8,6366 | 89/384 | 0/12 | 0/12 |
| Limited | 3,5166 | 8,6358 | 89/384 | 0/12 | 0/12 |
| Ratio | 3,6561 | 8,3492 | 183/384 | 2/12 | 0/12 |
| Tracking | 3,6561 | 8,3492 | 183/384 | 2/12 | 0/12 |
| Layer | 3,5166 | 8,6358 | 89/384 | 0/12 | 0/12 |
| Comp | 3,5166 | 8,6358 | 89/384 | 0/12 | 0/12 |
| Bridge | 3,5166 | 8,6358 | 89/384 | 0/12 | 0/12 |
| Window | 3,5175 | 8,6355 | 89/384 | 1/12 | 0/12 |
| Guarded | 3,4719 | 8,7011 | 89/384 | 0/12 | 0/12 |
| SignedFix | 3,4719 | 8,7011 | 89/384 | 0/12 | 0/12 |

Guarded ve SignedFix 12 grubun hepsinde toplam hata, koyu renk, kenar ve yatay ayrıntı hatasını düşürdü. 384 küçük bölgenin 89’unda N3 hatası arttı. N1’e uzaklığın artması 3.00 görüntüsü için ölçüldü. Test edilen 1.00 ve 2.00 uçlarının RGB8 çıktıları ve denetlenen ağ girdileri korundu.

## Aynı parlaklıkta renkli duvar

Düz yüzeyin renk bileşenlerini şeritler halinde değiştirdim. Her satırda R + 2G + B toplamını ve nesnenin hareketini korudum. Bu ek sınamaya son dört grubun 14 farklı yöntemi ve V3 girdi. İç ve kenar katkılarının toplamı dalgalanmayı verir. İki piksellik kenar maskesi bir önceki kareye göre hesaplanır.

| Yöntem | İç katkı | Kenar katkısı | Dalgalanma | Dalgalanma arttı | İz | İz arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,2430 | 0,1895 | 0,4325 | 0/8 | 0,4077 | 0/8 |
| Round | 0,2667 | 0,2159 | 0,4826 | 8/8 | 0,3809 | 4/8 |
| Spread | 0,2697 | 0,3037 | 0,5734 | 8/8 | 0,3630 | 0/8 |
| Fade | 0,2669 | 0,3023 | 0,5692 | 8/8 | 0,3601 | 1/8 |
| Bound | 0,2697 | 0,2288 | 0,4986 | 7/8 | 0,3630 | 0/8 |
| Limited | 0,2698 | 0,2438 | 0,5136 | 8/8 | 0,3632 | 0/8 |
| Ratio | 0,2667 | 0,2160 | 0,4827 | 8/8 | 0,3809 | 4/8 |
| Tracking | 0,2667 | 0,2161 | 0,4828 | 8/8 | 0,3809 | 4/8 |
| Layer | 0,2698 | 0,2439 | 0,5138 | 8/8 | 0,3632 | 0/8 |
| Comp | 0,2698 | 0,2438 | 0,5136 | 8/8 | 0,3632 | 0/8 |
| Bridge | 0,2698 | 0,2439 | 0,5138 | 8/8 | 0,3632 | 0/8 |
| Nearby | 0,2799 | 0,2221 | 0,5020 | 8/8 | 0,4000 | 4/8 |
| Window | 0,2799 | 0,2223 | 0,5021 | 8/8 | 0,4000 | 4/8 |
| Guarded | 0,2700 | 0,2467 | 0,5167 | 8/8 | 0,3633 | 0/8 |
| SignedFix | 0,2700 | 0,2467 | 0,5167 | 8/8 | 0,3633 | 0/8 |

**Ana engel renkli yüzeydeki dalgalanma.** Guarded’ın V3’e göre fazladan 0,0842 kodluk değişiminin yaklaşık %68’i kenardan, %32’si iç bölümden geliyor. Kenardaki artış tek başına bütün farkı açıklamıyor. En büyük artış ikinci vekil işlemde, 90 hız ayarında +0,1344 kod. Bu ayar donanım FPS ölçümü değildir.

## Yüzey açılırken pozlama değişirse

İki başlangıç sırası, iki vekil işlem, iki nesne rengi, üç yüzey ve dört ışık durumu 96 alt koşul oluşturuyor. Her koşulda aynı 216 noktayı açılıştan sonra altı kare takip ettim. Bu sınama 96 farklı oyunu temsil etmez.

| Yöntem | İz RMS | İz artışı | Renk RMS | Adım RMS | Adım artışı | Kenar | İç yüzey |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1134 | 0/96 | 2,7986 | 2,4611 | 0/96 | 2,3525 | 2,0362 |
| Round | 2,1501 | 58/96 | 2,8535 | 2,4783 | 47/96 | 2,3897 | 2,0524 |
| Low37 | 2,1338 | 56/96 | 2,8359 | 2,4574 | 48/96 | 2,3724 | 2,0339 |
| Spread | 2,1349 | 50/96 | 2,8095 | 2,4721 | 46/96 | 2,3130 | 2,0507 |
| Limited | 2,1411 | 50/96 | 2,8174 | 2,4750 | 46/96 | 2,3375 | 2,0511 |
| Ratio | 1,3274 | 1/96 | 1,6922 | 1,4577 | 0/96 | 1,7602 | 1,1063 |
| Tracking | 1,2602 | 1/96 | 1,5903 | 1,3847 | 0/96 | 1,7043 | 1,0188 |
| Layer | 1,2877 | 1/96 | 1,6049 | 1,4092 | 0/96 | 1,6990 | 1,0660 |
| Comp | 2,1411 | 50/96 | 2,8174 | 2,4750 | 46/96 | 2,3375 | 2,0511 |
| Bridge | 1,2877 | 1/96 | 1,6049 | 1,4092 | 0/96 | 1,6990 | 1,0660 |
| Window | 1,2966 | 1/96 | 1,6148 | 1,4219 | 0/96 | 1,7241 | 1,0680 |
| Guarded | 1,2464 | 1/96 | 1,4776 | 1,3649 | 0/96 | 1,6610 | 1,0257 |
| SignedFix | 1,2464 | 1/96 | 1,4776 | 1,3649 | 0/96 | 1,6610 | 1,0257 |

Guarded’ın toplam iz RMS değeri 2,1134’ten 1,2464’e indi. Tek gerileme, ince ayrıntı işlemi ve ilk geçiş sırasıyla, ışık yükselirken kehribar renkli cismin arkasındaki mozaikte oluştu. Tüm bölgelerin ortalaması yerine tek koşula bakınca sonuç değişebiliyor.

## Dört sayısal sınır testi

Tam destek kaybında siyaha eklenen miktar, kırmızı 0’dan 1’e geçince yeşildeki değişim, kırpma yüzünden aynı geçmişten farklı sonuç çıkması ve yarı hassasiyetli çıktıdan 8 bite dönüşüm ölçüldü. Son sütun 28 başlangıç seviyesi ile 29 koyulaşma adımında kararma yönünün kaç kez tersine döndüğünü sayar.

| Yöntem | Siyaha ek | Yeşilde sıçrama | Geçmiş farkı | Beyaz RGB8 | Ters tepki / 812 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Layer | 0,0000 | 5,1000 | 5,4900 | 255 | 0 |
| Bridge | 1,7206 | 5,1000 | 5,4900 | 255 | 105 |
| Guarded | 0,0000 | 0,0000 | 0,0000 | 254 | 0 |
| SignedFix | 0,0000 | 0,0000 | 0,0000 | 254 | 0 |

Guarded ve SignedFix, ham geçmişi ham güncel katkıyla karşılaştırıyor. Bir kanalın diğerlerini tamamen durdurmasını önlemek için 0,75 kod pay bırakıyor. FP16 yuvarlama payı 0,51’den 0,60’a çıktı. Bu dört örnekte sorunlar giderildi. İzleyen tarama daha geniş bir sorun gösterdi.

## Renk kanallarının birbirini etkilemesi

37 taramada 9.472 düz alan örneği üretildi. İlk dört sütun, tek kanal bir kod değişince diğer iki kanaldaki en büyük adımı verir. Gri sütununda giriş artarken çıkışın gerilediği adımlar sayılıyor. Boş hücreler, o koşulda V3 için aynı varsayımla bir sonuç elde edilmediğini gösterir.

| Yöntem | Düz ±6 | Düz ±24 | Desteksiz ±16 | Koyu renk | Gri ters adım |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 3 | 5 | — | — | 0 |
| Layer | 3 | 13 | 13 | 10 | 1 |
| Guarded | 1 | 4 | 6 | 6 | 1 |
| SignedFix | 1 | 4 | 6 | 3 | 1 |
| Channel | 0 | 0 | 0 | 1 | 1 |
| Aligned | 0 | 0 | 0 | 1 | 0 |
| Shoulder | 0 | 0 | 0 | 1 | 0 |

İki ara görüntü sabitken girişin kırmızısı 1’den 2’ye ilerledi. Guarded ve SignedFix çıktısı (0, 205, 83) değerinden (0, 201, 87) değerine geçti. Yeşil ile mavi arasındaki fark sekiz kod değişti. 4.590 yerleşik geçişte V3 ve Layer sabitken bu iki yeni adayın her birinde 12 sıçrama görüldü. Başka bir koyu renk örneğinde SignedFix kırmızıyı sıfırdan 3’e çıkardı.

## Üç ek CPU deneyi

Channel, her kanalın düzeltmesini ayrı sınırlar. Aligned son düzeltmenin yönünü ve boyunu ilk iki geçişin toplam değişimine bağlar. Shoulder ise en yakın siyah veya beyaz sınırına kalan mesafeyi kullanır. Bu üç hesap henüz Vulkan’a taşınmadı.

| Yöntem | N3 RMS | Bölge gerilemesi | İz RMS | İz arttı | Adım RMS | Eski yöne arttı | Ters yöne arttı | Kamera adımı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0161 | 0/384 | 2,1134 | 0/96 | 2,4611 | 0/96 | 0/96 | 0,2255 |
| Guarded | 3,4719 | 89/384 | 1,2464 | 1/96 | 1,3649 | 31/96 | 14/96 | 0,2001 |
| Channel | 3,4472 | 89/384 | 1,2417 | 1/96 | 1,3602 | 31/96 | 14/96 | 0,2001 |
| Aligned | 3,4564 | 94/384 | 1,6874 | 2/96 | 1,8417 | 19/96 | 17/96 | 0,1962 |
| Shoulder | 3,4479 | 89/384 | 1,3749 | 1/96 | 1,4965 | 23/96 | 25/96 | 0,2001 |

**Shoulder sonraki karşılaştırma için en yararlı aday.** 42.075 parlak yüzey geçişinde diğer kanallara sıçramayı önledi. Channel’da kalan gri 255 → 254 ters adımını giderdi. Koyu renk taramasında bir kodluk hareket sürüyor. Sabit N3 hatası %14,15 azaldı. Pozlama değişirken 96 koşulun birinde iz RMS, 23’ünde eski renk yönü, 25’inde ters renk yönü geriledi. Tek RMS gerilemesinde 3,4173’ten 3,4338’e çıkıldı. Bu sonuçlarla geçiş önerilmiyor.

Bir sonraki deneyde Shoulder’ın karanlık uçta düzeltmeyi ne kadar bastırdığını, mozaik ve renkli duvarda sınamak gerekiyor. Kenarı değiştirmeden içerideki dalgalanmayı ayrı ölçmek önemli. Shoulder’ın titremeyi çözdüğüne dair Vulkan kanıtı yok.

## Ölçüm kapsamı ve karar

- Araştırma dalı work/lemmylevni-2.1.19-sade-v4. V3 karşılaştırma için ayrı çalıştırıldı. Ürün dosyaları, kuyruk ve gecikme ayarları değişmedi. Yeni sürüm yayımlanmadı.
- Beş grup, iki vekil işlem, yazılımsal Vulkan, 384 × 216. Denetimler dahil 81.600 kare çalıştırması. V3’ün 630 ve Round’un 252 ana ölçüm satırı önceki kayıtlarla eşleşti. 22 kasıtlı bozuk örnek reddedildi. On işin tamamlanması, görüntü koşullarının geçildiği anlamına gelmiyor.
- Ana CPU dizilerinde 34.096 adım var. Bunun 16.384 adımı uzun akışa ait. Ek kanal deneylerinde 768 ve 960 adımlık iki sınama yeniden çalıştırıldı. Hareket [beş kaynak görüntüde](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) ve yapay yüzeylerde üretildi. CPU, hareket geçmişini, sınırları ve onarımı yaklaşık hesaplıyor. Dört sabit duvarda geçmiş kontrolü eklenmemiş örnek en kötü durumda 12.144 kanalın 2.607’sini değiştirdi. Korunan 17 yöntemde bu testte kanal değişmedi.
- 17 normal ve 17 hata eklenmiş shader derlemesi denetlendi. Optimize SPIR-V’de 674 görüntü okuması, 131 yazma ve 15 bariyer sabit. Matematik işlemi sayısı V3’te 10.754, Guarded’da 10.882, SignedFix’te 10.895. Bu sayılar GPU süresini vermez. Ek ağ çağrısı veya yeni bir kare bekleme adımı eklenmedi.
- **RX 9070 XT’de oyun içi FPS, düşük yüzdelikler, kare süresi ve giriş gecikmesi ölçülmedi.** Gerçek hareketli NVIDIA eş kaydı da yok. Kabul için bu ölçümler ve görüntüdeki gerilemelerin giderilmesi gerekiyor.
- GitHub çalışmaları [1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52014905663), [2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52015093594), [3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52015217929), [4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52015353742) ve [5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52016222487). Tekrar adımları arşivdeki HOW.md dosyasında.
