# Sade V4 · Koyu yüzeyde renk ve hareket

**V3’te kalıyoruz.** 3.00 için denenen 24 yöntemin her birinde en az bir gerileme var. Glide, sabit NVIDIA örneğine göre ortalama hatayı %14,15 azalttı ve kısa parlamadan sonraki izi büyük ölçüde bastırdı. Renkli duvarda ve ince çizgilerde yeni hareket hataları kaldı. Gerçek ekran kartında süre ölçümü yok.

## Renkli koyu duvarda iz ve titreme

Vulkan deneyi iki farklı vekil model ve dört hareket hızını kapsıyor. Aynı konumu, önünden nesne geçen ve geçmeyen iki görüntüde izliyoruz. İz sütunu geride kalan farkı, dalgalanma sütunu bu farkın kareler arasındaki mutlak değişimini gösteriyor. Birim 8 bit renk kodu. İç ve kenar katkıları birlikte toplam dalgalanmayı veriyor. Kesirler, V3’e göre gerileme görülen koşul sayısını gösteriyor.

| Yöntem | İz | İz arttı | Dalgalanma | Dalgalanma arttı | İç katkı | Kenar katkısı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,4077 | 0/8 | 0,4325 | 0/8 | 0,2430 | 0,1895 |
| Guarded | 0,3633 | 0/8 | 0,5167 | 8/8 | 0,2700 | 0,2467 |
| Shoulder | 0,3633 | 0/8 | 0,5190 | 8/8 | 0,2700 | 0,2490 |
| Glide | 0,3633 | 0/8 | 0,5190 | 8/8 | 0,2700 | 0,2490 |
| Broad | 0,3822 | 3/8 | 0,5032 | 8/8 | 0,2750 | 0,2282 |
| Taper | 0,3822 | 3/8 | 0,5032 | 8/8 | 0,2750 | 0,2282 |
| Woven | 0,3822 | 3/8 | 0,5032 | 8/8 | 0,2750 | 0,2282 |
| Slope | 0,3900 | 3/8 | 0,5013 | 8/8 | 0,2755 | 0,2258 |
| Relative | 0,3866 | 3/8 | 0,5012 | 8/8 | 0,2746 | 0,2266 |
| Closer | 0,3866 | 3/8 | 0,5012 | 8/8 | 0,2746 | 0,2266 |
| Gentle | 0,3866 | 3/8 | 0,5012 | 8/8 | 0,2746 | 0,2266 |
| Gentlenear | 0,3866 | 3/8 | 0,5012 | 8/8 | 0,2746 | 0,2266 |

**Glide ile iz sekiz koşulun tamamında azaldı.** Buna karşılık toplam değişim sekizinde de arttı. Artış hem duvarın içinde hem de kenar çevresinde görülüyor.

## Değişimin kaynağı

Bir renk kanalında art arda iki karenin işaretli hataları u ve v olsun. Mutlak değişim |v − u| üç parçaya ayrılabiliyor.

- Büyüme, hata büyüklüğündeki pozitif artıştır.
- Sönme, hata büyüklüğündeki azalmadır. Hızlı toparlanma da büyük bir değer üretebilir.
- Yön değişimi, işaretler zıtken iki büyüklüğün küçüğünün iki katıdır. Diğer durumlarda sıfırdır.

Bu üç bileşenin toplamı hem ham tamsayı kayıtlarında hem ortalamalarda kontrol edildi. Son sütunlar aynı koşulda V3 değerini aşan ölçümleri sayıyor.

| Yöntem | Büyüme | Sönme | Yön değişimi | Toplam | Büyüme arttı | Yön farkı arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0576 | 0,3550 | 0,0200 | 0,4325 | 0/8 | 0/8 |
| Shoulder | 0,0498 | 0,4467 | 0,0225 | 0,5190 | 1/8 | 5/8 |
| Glide | 0,0498 | 0,4467 | 0,0225 | 0,5190 | 1/8 | 5/8 |
| Nodetail | 0,0519 | 0,4303 | 0,0225 | 0,5048 | 3/8 | 5/8 |
| Editonly | 0,0502 | 0,4223 | 0,0232 | 0,4956 | 1/8 | 6/8 |
| Inputonly | 0,0510 | 0,4467 | 0,0233 | 0,5210 | 3/8 | 6/8 |
| Support | 0,0485 | 0,4300 | 0,0190 | 0,4975 | 1/8 | 3/8 |
| Bandpass | 0,0514 | 0,4298 | 0,0221 | 0,5033 | 3/8 | 5/8 |
| Linked | 0,0514 | 0,4297 | 0,0221 | 0,5033 | 3/8 | 5/8 |
| Broad | 0,0508 | 0,4309 | 0,0215 | 0,5032 | 3/8 | 5/8 |
| Woven | 0,0508 | 0,4309 | 0,0215 | 0,5032 | 3/8 | 5/8 |
| Slope | 0,0494 | 0,4307 | 0,0212 | 0,5013 | 3/8 | 5/8 |
| Relative | 0,0507 | 0,4292 | 0,0213 | 0,5012 | 3/8 | 5/8 |
| Closer | 0,0507 | 0,4292 | 0,0213 | 0,5012 | 3/8 | 5/8 |

Glide ile toplam değişim yaklaşık %20 arttı. Sönme tek başına 0,3550’den 0,4467’ye çıktı. Büyümenin ortalaması geriledi ancak yön değişimi sekiz koşulun beşinde yükseldi. Bu nedenle toplam değişimdeki artışı doğrudan oyuncunun göreceği titreme yüzdesi olarak kullanamayız. Yön değişimi de tek başına görünürlük ölçmez.

## Düz ve dokulu yüzeyler

| Yöntem | Düz iz | Düz dalgalanma | Dokuda iz | Dokuda değişim | Değişim arttı | Kamera hareketi | Durma |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0,0965 | 0,0746 | 0,8202 | 0,6493 | 0/4 | 0,5656 | 0,4212 |
| Guarded | 0,0951 | 0,0746 | 0,6396 | 0,6681 | 2/4 | 0,5651 | 0,4124 |
| Shoulder | 0,0951 | 0,0748 | 0,6398 | 0,6686 | 2/4 | 0,5651 | 0,4124 |
| Glide | 0,0951 | 0,0747 | 0,6397 | 0,6683 | 2/4 | 0,5651 | 0,4124 |
| Broad | 0,0951 | 0,0747 | 0,6429 | 0,6695 | 2/4 | 0,5651 | 0,4124 |
| Taper | 0,0951 | 0,0747 | 0,6429 | 0,6695 | 2/4 | 0,5651 | 0,4124 |
| Woven | 0,0951 | 0,0747 | 0,6429 | 0,6694 | 2/4 | 0,5651 | 0,4124 |
| Slope | 0,0951 | 0,0747 | 0,6472 | 0,6726 | 3/4 | 0,5651 | 0,4124 |
| Relative | 0,0951 | 0,0747 | 0,6433 | 0,6701 | 2/4 | 0,5651 | 0,4124 |
| Closer | 0,0951 | 0,0747 | 0,6432 | 0,6700 | 2/4 | 0,5651 | 0,4124 |
| Gentle | 0,0951 | 0,0747 | 0,6433 | 0,6701 | 2/4 | 0,5651 | 0,4124 |
| Gentlenear | 0,0951 | 0,0747 | 0,6432 | 0,6701 | 2/4 | 0,5651 | 0,4124 |

Düz duvarda Glide ortalama izde az farkla önde, fakat sekiz koşulun beşinde iz artıyor. Hatanın yeniden büyümesi sekiz koşulun yedisinde daha yüksek. Dokulu duvarda açılan yüzeyin ilk altı karesinde iz dört koşulda da azalıyor. Aynı yüzeyi izlerken kareler arası değişim dört koşulun ikisinde artıyor. Kamera hareketi ve durma ölçümlerinin her birinde de 12 koşulun altısında gerileme var. Küçük bir ortalama avantaj bütün sahneleri korumuyor.

## Ani aydınlanma ve kararma

Shoulder düzeltmeyi her kanalın siyah ve beyaza kalan mesafesine göre sınırlar. Glide, ikinci geçişteki geçmiş düzeltmesine ek bir güven katsayısı uygular. B ile tahmininin en büyük kanal farkı durağan bölgede 2,5 kodun altında kaldığında bu düzeltmeyi bastırır. 4 kodda tam ağırlığa ulaşır. Hareket 0,05 ile 0,5 piksel/kare arasında artarken bu kısıt kademeli olarak kalkar. Bwide aynı sınırı hareketten bağımsız uygular.

| Yöntem | İlk kare | İkinci kare | Altı kare | Altı kare arttı | Parlama 5 · üçüncü | Üçüncü arttı | Diğer efekt · ikinci |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,4596 | 0,6454 | 0,7145 | 0/18 | 0,0000000 | 0/6 | 1,2473 |
| Shoulder | 1,9110 | 0,4962 | 0,4202 | 2/18 | 0,0249677 | 2/6 | 1,2416 |
| Bothwin | 1,9110 | 0,4903 | 0,4180 | 2/18 | 0,0041924 | 2/6 | 1,2408 |
| Bonly | 1,9110 | 0,4868 | 0,4174 | 2/18 | 0,0041924 | 2/6 | 1,2408 |
| Bstrong | 1,9110 | 0,4853 | 0,4170 | 2/18 | 0,0007535 | 2/6 | 1,2387 |
| Bscale | 1,9110 | 0,4878 | 0,4184 | 2/18 | 0,0180128 | 2/6 | 1,2362 |
| Bwide | 1,9110 | 0,4850 | 0,4169 | 2/18 | 0,0000036 | 1/6 | 1,2351 |
| Glide | 1,9110 | 0,4850 | 0,4169 | 2/18 | 0,0000036 | 1/6 | 1,2351 |
| Relative | 1,9112 | 0,4853 | 0,4171 | 2/18 | 0,0000036 | 1/6 | 1,2351 |
| Gentle | 1,9112 | 0,4859 | 0,4173 | 2/18 | 0,0012064 | 2/6 | 1,2407 |

İlk altı karesi aynı olan iki ışık dizisini iki kez saymamak için ana ortalama 18 koşuldan geliyor. Beş karelik parlama bittikten sonraki üçüncü karede ortalama kalıntı Shoulder ile 0,0249677, Glide ile 0,0000036 kod oldu. V3 sıfır. Glide’da altı koşulun birinde yaklaşık 0,0000216 kod kaldı. Bunun gözle seçildiğine dair kanıt yok. Altı karelik genel ışık hatasında hâlâ 2/18, diğer efektlerin ikinci karesinde 6/8 gerileme bulunuyor.

## İnce çizgi komşunun rengini etkiliyor mu?

CPU deneyinde eş parlaklıktaki iki farklı renkle aynı çizgiyi hareket ettirdik. Çizgi ölçülen pikselleri hiçbir karede örtmüyor. Normal akış iki ara aşamanın ve geçmişin doğal tepkisini içeriyor. Yalıtılmış ölçümde çizginin yolu dışındaki ara sonuçlar ve geçmiş sabit tutuluyor. Böylece son aşamanın komşu renge tepkisini görebiliyoruz.

Dikey çizgi için 64 durum var. Tabloda R−G ve B−G eksenlerindeki değişimin RMS değeri kullanılıyor. Son iki sütun yalıtılmış akışta V3 sabitken adayın bir kodu aştığı geçişleri sayıyor. Her konumda 4.224 geçiş değerlendirildi.

| Yöntem | Normal iç | Normal kenar | Yalıtılmış iç | Yalıtılmış kenar | Yeni adım iç | Yeni adım kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 3,3602 | 3,3166 | 0,0000 | 0,0000 | 0 | 0 |
| Shoulder | 3,2150 | 3,3108 | 1,1499 | 1,0628 | 758 | 696 |
| Glide | 3,1458 | 3,2590 | 1,1499 | 1,0628 | 758 | 696 |
| Nodetail | 3,7219 | 3,7048 | 0,0000 | 0,0000 | 0 | 0 |
| Editonly | 3,5453 | 3,5121 | 0,5266 | 0,4943 | 328 | 328 |
| Inputonly | 3,2379 | 3,3727 | 1,0303 | 0,9678 | 704 | 704 |
| Support | 3,6815 | 3,7019 | 0,3421 | 0,1238 | 40 | 0 |
| Bandpass | 3,6904 | 3,6945 | 0,2498 | 0,1544 | 56 | 32 |
| Linked | 3,6125 | 3,6308 | 0,2498 | 0,1544 | 56 | 32 |
| Broad | 3,3922 | 3,4588 | 0,6567 | 0,6387 | 446 | 372 |
| Woven | 3,5547 | 3,5833 | 0,4085 | 0,3923 | 164 | 120 |
| Slope | 3,6242 | 3,5836 | 0,2525 | 0,3923 | 24 | 120 |
| Relative | 3,4122 | 3,4585 | 0,6460 | 0,6387 | 410 | 372 |
| Closer | 3,5737 | 3,5828 | 0,3854 | 0,3923 | 108 | 120 |

Glide’ın normal ortalaması iyi olsa da sabit girdili merkezde renk değişiyor. Nodetail iki komşu ayrıntı terimini kapatınca yalıtılmış etki kayboluyor. Normal akışta ise renk değişimi artıyor. İki terimi birlikte kapatmak uygun bir çözüm vermedi.

## NVIDIA sabit görüntü karşılaştırması

[Kaynak görüntüler](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) aynı The Witcher 3 sahnesinin üç stil ve üç geçişteki dokuz JPEG çıktısıdır. N3, üç geçişli hedefe RGB uzaklığını ölçer. Birinci ve ikinci geçişler hesapta kullanılır. 12 grupta 32’şer bölge ölçüldü. Aynı sahne tasarım sırasında da kullanıldığı için bu sonuç bağımsız oyun başarısını veya gerçek DLSS 5 ile eşdeğerliği göstermez.

| Yöntem | N3 RMS | Koyu RMS | Koyu renk | Yatay fark | Kötü bölge | Renk arttı | Yatay arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0161 | 2,5947 | 1,9898 | 2,5016 | 0/384 | 0/12 | 0/12 |
| Shoulder | 3,4479 | 2,4842 | 1,8936 | 2,4417 | 89/384 | 0/12 | 0/12 |
| Glide | 3,4479 | 2,4842 | 1,8936 | 2,4417 | 89/384 | 0/12 | 0/12 |
| Nodetail | 3,4590 | 2,5003 | 1,9258 | 2,4715 | 107/384 | 2/12 | 4/12 |
| Editonly | 3,4509 | 2,4872 | 1,9028 | 2,4490 | 93/384 | 1/12 | 0/12 |
| Inputonly | 3,4616 | 2,5047 | 1,9427 | 2,4805 | 110/384 | 2/12 | 5/12 |
| Support | 3,4536 | 2,4918 | 1,9096 | 2,4558 | 95/384 | 2/12 | 1/12 |
| Bandpass | 3,4521 | 2,4908 | 1,9089 | 2,4514 | 97/384 | 2/12 | 0/12 |
| Linked | 3,4521 | 2,4908 | 1,9089 | 2,4514 | 97/384 | 2/12 | 0/12 |
| Broad | 3,4479 | 2,4843 | 1,8939 | 2,4419 | 89/384 | 0/12 | 0/12 |
| Woven | 3,4487 | 2,4853 | 1,8964 | 2,4433 | 89/384 | 0/12 | 0/12 |
| Slope | 3,4507 | 2,4889 | 1,9047 | 2,4489 | 96/384 | 2/12 | 0/12 |
| Relative | 3,4483 | 2,4849 | 1,8956 | 2,4426 | 90/384 | 0/12 | 0/12 |
| Closer | 3,4486 | 2,4851 | 1,8961 | 2,4429 | 90/384 | 0/12 | 0/12 |

Glide ile N3 RMS 4,0161’den 3,4479’a düştü. 384 bölgenin 89’unda hata arttı. Nodetail ile ortalama hata 3,4590 ve kötüleşen bölge sayısı 107 oldu. Özellikle 12 grubun dördünde yatay ayrıntı ve ikisinde koyu renk hatası V3’ü aştı. Komşu bilgisinin görüntüye ölçülebilir katkısı var.

## Açılan yüzey ve iki farklı geçmiş

CPU benzetiminde açılan alanın 96 koşulu ile hareketli duvarın 36 koşulu ayrı değerlendirildi. Eski nesnenin rengine doğru kalan fark ile ters yöne taşma ayrıca sayıldı.

| Yöntem | Açılma RMS | İz arttı | Adım RMS | Eski yöne arttı | Ters yöne arttı | Hareket RMS | Hareket arttı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,1134 | 0/96 | 2,4611 | 0/96 | 0/96 | 0,1772 | 0/36 |
| Guarded | 1,2464 | 1/96 | 1,3649 | 31/96 | 14/96 | 0,1574 | 12/36 |
| Shoulder | 1,3749 | 1/96 | 1,4965 | 23/96 | 25/96 | 0,1574 | 12/36 |
| Glide | 1,4165 | 1/96 | 1,5196 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Broad | 1,4169 | 1/96 | 1,5201 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Taper | 1,4197 | 1/96 | 1,5228 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Woven | 1,4198 | 1/96 | 1,5228 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Slope | 1,4208 | 1/96 | 1,5236 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Relative | 1,4171 | 1/96 | 1,5202 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Closer | 1,4199 | 1/96 | 1,5229 | 22/96 | 31/96 | 0,1648 | 14/36 |
| Gentle | 1,3807 | 1/96 | 1,4912 | 22/96 | 28/96 | 0,1648 | 14/36 |
| Gentlenear | 1,3833 | 1/96 | 1,4938 | 22/96 | 28/96 | 0,1648 | 14/36 |

Glide’ın açılma RMS ortalaması düşerken 22 koşulda eski renk yönünde daha büyük hata ve 31 koşulda daha fazla ters yöne taşma var. Aynı koşul birden fazla sütunda yer alabilir. Hareketli duvarda iki geçmiş arasındaki fark 36 koşulun 14’ünde arttı.

## Yatay çizgi ve dört parlaklık seviyesi

Çizgi bu kez sabit piksellerin üstünden veya altından geçiyor. Dört renk çiftiyle toplam 256 durum denendi. Her çift kendi içinde aynı ağırlıklı parlaklığa sahip. Çiftler arasında renk yönü ve doygunluk da değişiyor.

| Yöntem | Normal iç | Normal kenar | Yalıtılmış iç | Yalıtılmış kenar | Normal yeni adım iç | Normal yeni adım kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 2,0714 | 2,0482 | 0,0000 | 0,0000 | 0 | 0 |
| Guarded | 2,1459 | 2,1473 | 1,1483 | 1,0897 | 198 | 254 |
| Shoulder | 2,1000 | 2,1157 | 1,1815 | 1,1329 | 180 | 262 |
| Glide | 2,0582 | 2,0040 | 1,1815 | 1,1329 | 234 | 258 |
| Broad | 2,1196 | 2,0539 | 0,8394 | 0,8057 | 228 | 260 |
| Taper | 2,1380 | 2,0733 | 0,7043 | 0,6499 | 214 | 244 |
| Woven | 2,1380 | 2,0745 | 0,6997 | 0,6499 | 214 | 244 |
| Slope | 2,2128 | 2,0727 | 0,5899 | 0,6532 | 142 | 244 |
| Relative | 2,1357 | 2,0539 | 0,8186 | 0,8057 | 214 | 260 |
| Closer | 2,1543 | 2,0733 | 0,6831 | 0,6499 | 200 | 244 |
| Gentle | 2,1362 | 2,1103 | 0,8186 | 0,8057 | 188 | 264 |
| Gentlenear | 2,1687 | 2,1321 | 0,6831 | 0,6499 | 192 | 240 |

Bu tablonun son iki sütunu normal akışı ölçüyor. V3’ün sabit kaldığı geçişlerde Glide, iç bölgede 3.840 adımın 234’ünde ve kenarda 3.840 adımın 258’inde bir kodu aşan yeni değişim üretti. Doğal akışın ortalamasındaki iyileşme bu yerel hatayı gizliyor.

## Dört komşuyu ayrı değerlendiren yedi ek deney

Bu yöntemler yalnız CPU’da denendi. Glide ortak kontrol. Son dört sütun iç bölgedeki renk adımını gösteriyor.

| Yöntem | N3 RMS | Yatay hata arttı | Dikey normal | Dikey yalıtılmış | Yatay normal | Yatay yalıtılmış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,0161 | 0/12 | 3,3602 | 0,0000 | 2,0714 | 0,0000 |
| Glide | 3,4479 | 0/12 | 3,1458 | 1,1499 | 2,0582 | 1,1815 |
| Before | 3,4485 | 0/12 | 3,4593 | 0,4169 | 2,1557 | 0,4528 |
| Matched | 3,4486 | 0/12 | 3,4985 | 0,3127 | 2,1749 | 0,3677 |
| Trimmed | 3,4489 | 0/12 | 3,3937 | 0,2179 | 2,1272 | 0,3132 |
| Luma | 3,4678 | 8/12 | 3,9062 | 0,0000 | 2,3734 | 0,0000 |
| Opponent | 3,4613 | 5/12 | 3,6515 | 0,0000 | 2,2846 | 0,1177 |
| Luminance | 3,4549 | 0/12 | 3,6993 | 0,1202 | 2,2648 | 0,1752 |
| Split | 3,4572 | 3/12 | 3,7013 | 0,1172 | 2,2643 | 0,2521 |

Trimmed her renk kanalında dört katkının ortadaki ikisini alıyor. Yalıtılmış dikey çizgi etkisi 1,1499’dan 0,2179’a düşüyor. Ancak normal akışta iki yönde de V3’ü aşıyor. Luma yalıtılmış etkiyi iki yönde sıfırlıyor, bu kez 12 sabit grubun sekizinde yatay ayrıntı kaybı var.

**Bir sonraki deney için karar**

Glide’ın ikinci geçişteki ışık düzeltmesini ayrı değişken olarak koru. Komşu görüntünün ve komşu ağ düzeltmesinin renk katkısını ayrı ayrı sınayarak normal akışta yeni adım üretmeyen bir yöntem ara. Dikey ve yatay çizgilerle birlikte dokulu yüzeydeki hata büyümesini kontrol et. Başarı için aynı yöntemin tüm koşulları geçmesi gerekiyor. V3 yalnızca karşılaştırma için kullanılıyor.

## Test kapsamı ve sınırlar

- Altı GitHub Actions çalışmasında iki modelle 12 yazılımsal Vulkan işi tamamlandı. Her iş 384 × 216 çözünürlükte 8.256 kare işledi. Kontroller dahil toplam 99.072 kare ve 8.292 kayıt satırı var. Tekrarlar aynı olayları içeriyor. Bunlar bağımsız oyun sahneleri sayılmaz.
- V3 ve önceki Guarded kayıtları karşılaştırıldı. 26 kasıtlı kayıt bozukluğu reddedildi. 1.00 ile 2.00 denetimlerinde ölçülen RGB8 çıktıları ve ağ girdileri aynı kaldı. Araştırma 3.00 üzerinde yürütüldü.
- 16.384 adımlık uzun CPU akışına ek olarak ışık, gürültü, renk, hareket, kesilme ve [beş dış dokuda](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) yapay hareket sınandı. Fiziksel oyun kaydı veya hareketli NVIDIA hedefi kullanılmadı.
- Derlenmiş SPIR-V üzerinde V3 ve Glide için 674 görüntü okuması, 131 yazma ve 15 bariyer sayıldı. Matematik komutu 10.754’ten 10.887’ye çıktı. Yeni ağ çağrısı veya bekleme eklenmedi. Bu sayılar FPS, kare süresi ya da giriş gecikmesi ölçümü sağlamaz. RX 9070 XT üzerinde oyun içi performans ve görüntü henüz doğrulanmadı.
- Kullanımdaki V3 kaynakları korundu. Yalnız araştırma dalında çalışıldı. Oyun kurulumu veya sürüm yayımlanmadı.

[Koşu 1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018349200) · [Koşu 2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018450293) · [Koşu 3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018526248) · [Koşu 4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018672040) · [Koşu 5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018751415) · [Koşu 6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52018843239)
