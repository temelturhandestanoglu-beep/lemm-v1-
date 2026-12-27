# Driftwall · Hatalı geçmiş ve kısmi güven

**Mica, dört yeni aday arasında en düşük ortalama RGB ve zaman hatasını verdi.** Mica’nın RGB hatası V3’teki 6,2382’den 5,6999’a, zamansal RMS’si 8,9369’dan 7,5349’a düştü. Ancak ilk açılma izi dört koşulda V3’ten yüksekti. Son duruşta dört aday da 32 koşulun 31’inde geriledi. Mica 764 yeni RGB ve 1.241 yeni renk adımı üretti. Ortalama iyileşme bu kayıpları ortadan kaldırmıyor.

[Üreteç](driftwall_scene.py) ve [geometri testleri](test_driftwall_scene.py) adaylardan önce sabitlendi. Girdilerin SHA-256 özeti `f0ef11d221608f3a3ce5c2522361ae9ddd3bcd17e26dccd9756bf3f8dd827b80`. [Ölçüm](driftwall.py), `028577ca956afb07a83007f137945a717c6ea933` sürümündeki dört adayı aynı girdilerle ayrı ayrı çalıştırdı. [Tam kayıtta](evidence/driftwall.json) iki dizinin de bütün koşulları var. Kabul ölçütleri değişmedi.

## Girdiler

Koyu taş duvarda bakır ve mavi çizgiler, duvarın önünde ise dokuz ince telli bir kasnak var. Duvara düşen gölge, tellerin hareketinden bağımsız ilerliyor. Soğuk ve sıcak ışık 1/16 saniyelik aralıklarla yer değiştiriyor. Kamera iki eksende hareket ederken kasnak 2,14 radyan dönüyor. Hareketin 3/8 saniyesi dolduğunda kamera, kasnak, gölge ve ışık birden duruyor. İlk hareketsiz kareyi ayrıca ölçüyoruz. Eşli karşılaştırma için aynı duvar ve ışığı taşıyan **kasnaksız** bir dizi ürettik. Açık merkezlerin RGB girdileri iki dizide birebir aynı. Her piksel yalnız bir yüzeye ait. Tellerin yarı genişliği 32 piksel tabanında 0,21, 0,34 ve 0,47 piksel.

32 × 24 ve 44 × 33 piksel, 32 ve 56 kare/s ile dört ayrı geometri oluşturuyor. İki hareket rehberi, iki ağ vekili (`wide`, `fine`) ve iki başlangıç fazıyla 32 koşul elde edildi. Dört ısınma karesi ve 5/8 saniye uzunluğundaki gözlem, olay ve kasnaksız eşin **her biri için** 1.008 kare, 1.118.880 piksel verir. Isınma ve dıştaki beş piksel çıkarılınca 479.600 merkez kalır.

- Doğru rehber `exact` kasnakta ters dönme ile kamera hareketini, duvarda yalnız kamera hareketini içerir. Kamera tamsayı, kasnak çoğunlukla kesirli piksel hareketi yapar.
- Gecikmiş rehber `late` aynı ekran yerindeki bir kare önceki vektörü kullanır. Ani duruşta bir kare daha hareket taşır.
- 3 × 2 piksellik karoların güveni hareket boyunca ve ilk duruş karesinde 0, ⅛, ⅜, ⅝, ⅞ ve 1 arasında kayar. Renk, gerçek yüzey ve vektör bu düzeni etkilemez. Her iki rehber ve iki dizi aynı güven haritasını alır. Sonraki sabit karelerde güven 1’dir.

## Geçmişin nereden geldiği

Aynı yüzeyde kalma ve yanlış yüzeyden pay alma ayrımını görüntü kalitesine bakmadan yaptık. Önceki görüntüde dört bilineer örneğin güncel merkezden farklı bir yüzeyde olan ağırlıklarının toplamına m diyoruz. İki kimlik kasnak ve duvardır. **Aynı yüzey aynı noktanın bulunduğunu garanti etmez.** Gecikmiş vektör aynı malzemenin başka bir bölümünü okuyabilir. Doğru vektörle bile açılma veya ince bir telin çevresindeki bilineer örnekleme yanlış yüzeyden katkı getirebilir.

| Kısmi güvenli merkez | Doğru | Gecikmiş |
| --- | ---: | ---: |
| Tümü | 101.584 | 101.584 |
| Yalnız aynı yüzey | 78.292 | 72.852 |
| En az bir yanlış pay | 23.292 | 28.732 |
| İki yüzey karışık | 16.968 | 15.624 |
| Tümü yanlış yüzey | 6.324 | 13.108 |
| Açık duvarda yanlış pay | 5.912 | 11.544 |
| İnce telde yanlış pay | 8.056 | 7.568 |

İki yüzeyin karışması için 10⁻¹⁰ < m < 1−10⁻¹⁰ koşulu kullanıldı. Toplam 203.168 kısmi, 50.848 eksik ve 225.584 tam güvenli gözlem var. Tam güvenli gözlemlerin içinde doğru rehberde 5.936, gecikmiş rehberde 7.284 yanlış paylı merkez de var. Bunlar kısmi grubuna eklenmez.

Taşınmış karşı pay H, güven c, eksik pay g = 1−c olsun. [Chase akışı](CHASE.md) A fazında X’i, B fazında kırpılmış X+cH’yi ağ vekiline verir. H burada o fazın karşı katkısıdır. Ağın güncel artışı F ile görüntüdeki karşı katkı cH+0,6gF olur. P ve Q sırayla kırpılır. Geçmişe ölçülen F ile azaltılmış diğer gözlem gider. Aday görüntüsü ve geçici 0,6gF kestirimi yazılmaz. Adayların f girdisi görünür P−X veya Q−P’dir. Kırpma varsa F ile f farklı olabilir. B fazında P ve Q aynı miktarda kaydırıldığı için görünen Q−P farkının korunduğu, A fazında ise P’nin değişmediği her karede denetlendi.

On giriş X, P, Q, boş alan, faz, diğer geçmiş, aynı fazın geçmişi, güven, yaş ve vektördür. Yaş burada 1−c alınır. Önceki merkez farkı yoktur. Boş alana sahte veri vermek denetim karelerinde hiçbir adayı değiştirmedi. V3 adaylardan sonra hesaplandı. Yüzey kimlikleri, doğru vektör, yanlış pay ve hedefler ölçüm içindir. Adaya hareket verisi olarak yalnız seçilen rehber verilir.

Bu CPU koşulunda gerçek işleyicideki komşuluk desteği, piramitten doldurma, yeni açılan duvarın düzeltilmesi ve stil işlemi yoktur. Gerçek işleyicide eksik pay yalnız merkez güveninden bulunmaz. Hedefler vekil ağın güncel karedeki ardışık geçişleridir. Bu kayıt gerçek oyun veya donanım hız ölçümü içermez.

## Olay hatası

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,2382 | 9,4867 | 8,9369 | 5,7603 | 5,2359 | 5,6366 |
| shield | 4,7833 | 7,8970 | 7,7315 | 4,6672 | 4,5720 | 4,1579 |
| galena | 5,9896 | 8,7271 | 8,2443 | 5,3368 | 4,9174 | 5,2642 |
| iris | 6,1590 | 10,4639 | 8,8197 | 6,7739 | 5,4907 | 5,5778 |
| cairn | 5,8913 | 8,6859 | 8,2717 | 5,3010 | 4,7978 | 5,2005 |
| talus | 6,0960 | 8,8602 | 8,4659 | 5,3519 | 4,8608 | 5,3829 |
| mica | 5,6999 | 8,2479 | 7,5349 | 5,0966 | 4,6506 | 5,0239 |
| shale | 5,9189 | 8,4259 | 7,7425 | 5,1420 | 4,7135 | 5,2188 |

Üst tablo FP16 saklama ve RGB8 yuvarlaması, alt tablo ham çıkış içindir. İkisinin birimi 8 bit renk kodudur. Son hedef güncel girişe üç özdeş vekil geçişi uygulayarak hesaplandı. RGB, kanal başına ortalama mutlak hata. RMS, kareli hataların ortalamasının karekökü. Zaman, önceki işaretli hatayı doğru yüzey vektörüyle taşıdıktan sonra kalan farkın RMS değeri. Açılma sırasında taşıma, görünürlük değişimini de yansıtabilir. R−G ve B−G iki renk farkının, Y ise 0,2126, 0,7152 ve 0,0722 ağırlıklı parlaklığın ortalama mutlak hatasıdır.

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,2400 | 9,4811 | 8,9244 | 5,7518 | 5,2278 | 5,6351 |
| shield | 4,7725 | 7,8896 | 7,7220 | 4,6469 | 4,5742 | 4,1387 |
| galena | 5,9857 | 8,7192 | 8,2335 | 5,3243 | 4,9047 | 5,2590 |
| iris | 6,1514 | 10,4604 | 8,8103 | 6,7557 | 5,4888 | 5,5679 |
| cairn | 5,8871 | 8,6783 | 8,2615 | 5,2871 | 4,7866 | 5,1956 |
| talus | 6,0928 | 8,8530 | 8,4559 | 5,3388 | 4,8480 | 5,3788 |
| mica | 5,6952 | 8,2396 | 7,5228 | 5,0828 | 4,6387 | 5,0189 |
| shale | 5,9153 | 8,4179 | 7,7309 | 5,1281 | 4,7003 | 5,2145 |

Aşağıdaki son görüntü tabloları FP16 → RGB8 içindir. Ortalamalar gözlem sayısıyla ağırlıklandırıldı. Sonraki tablodaki son sütun, ilk duruş karesinden sonraki 174.400 sabit gözlemi içerir.

| Yöntem | Eksik | ⅛ | ⅜ | ⅝ | ⅞ | Ara | Tam | Son |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,1952 | 7,0034 | 7,1101 | 7,1535 | 7,5286 | 7,1986 | 5,1575 | 4,4472 |
| shield | 4,6513 | 4,6887 | 5,2071 | 5,6391 | 6,2549 | 5,4469 | 4,2153 | 3,5356 |
| galena | 6,0509 | 6,1042 | 6,6097 | 7,1085 | 7,8996 | 6,9297 | 5,1292 | 4,6030 |
| iris | 5,7739 | 5,9338 | 6,5214 | 6,8860 | 7,6922 | 6,7578 | 5,7064 | 5,3098 |
| cairn | 5,5872 | 5,7569 | 6,3940 | 7,0194 | 7,8818 | 6,7622 | 5,1756 | 4,6059 |
| talus | 6,2763 | 6,3389 | 6,7757 | 7,2363 | 7,9432 | 7,0728 | 5,1756 | 4,6059 |
| mica | 5,5872 | 5,7478 | 6,0980 | 6,2314 | 7,1668 | 6,3102 | 5,1756 | 4,6059 |
| shale | 6,2763 | 6,3337 | 6,4931 | 6,5248 | 7,2705 | 6,6548 | 5,1756 | 4,6059 |

### Yüzeyler ve olaylar

| Yöntem | Aynı | Yanlış | Karışık | Tümü yanlış | Duvar¹ | Tel¹ | Gölge¹ | Tam¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,3452 | 9,6780 | 9,4657 | 10,0341 | 8,0835 | 9,9137 | 7,2449 | 10,8460 |
| shield | 4,6638 | 7,7221 | 7,5141 | 8,0709 | 6,1104 | 8,1773 | 5,2589 | 9,6036 |
| galena | 6,2071 | 9,0291 | 8,7764 | 9,4528 | 7,7623 | 9,0232 | 6,9182 | 9,2681 |
| iris | 5,9485 | 9,1090 | 9,1741 | 8,9999 | 7,0707 | 9,2100 | 6,0947 | 9,5091 |
| cairn | 6,0422 | 8,8539 | 8,5591 | 9,3484 | 7,5753 | 8,8298 | 6,7677 | 9,4424 |
| talus | 6,3719 | 9,1090 | 8,8048 | 9,6192 | 7,8963 | 9,0238 | 7,0957 | 9,4424 |
| mica | 5,7157 | 8,0377 | 8,0086 | 8,0864 | 6,6794 | 8,0228 | 5,9408 | 9,4424 |
| shale | 6,0963 | 8,2777 | 8,2231 | 8,3693 | 7,0597 | 8,1748 | 6,3491 | 9,4424 |

Üst simge ¹ yanlış yüzeyden en az bir pay alındığını, ² yalnız kısmi güven koşulunu gösterir. Yüzey sınıfları, tam güven özellikle belirtilmedikçe kısmi güvende ölçüldü. Aynı, yanlış, karışık ve tümü yanlış sütunları yukarıdaki geometri sınıflarıyla aynı. Alt kümeler örtüşebilir.

| Yöntem | Tel | Çember | Gölge | Çıkış | Açılma | Gölge değişimi | Duruş | Son kare |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 8,4812 | 9,9033 | 3,9865 | 9,2579 | 8,0204 | 7,3252 | 6,7716 | 4,4320 |
| shield | 6,9786 | 7,9943 | 2,2908 | 7,3757 | 6,0846 | 5,4039 | 5,0772 | 3,4977 |
| galena | 7,6637 | 9,0929 | 3,7145 | 8,6174 | 7,4793 | 6,8171 | 6,1571 | 4,6205 |
| iris | 8,2915 | 10,3355 | 2,8524 | 8,4434 | 7,0436 | 6,2578 | 6,2111 | 5,3249 |
| cairn | 7,5003 | 9,0230 | 3,8847 | 8,3563 | 7,3501 | 6,7000 | 5,7567 | 4,6205 |
| talus | 7,6394 | 9,1969 | 4,2173 | 8,7106 | 7,6729 | 7,0338 | 6,1062 | 4,6205 |
| mica | 7,1780 | 8,6774 | 3,5988 | 7,9014 | 6,8157 | 6,2151 | 5,5477 | 4,6205 |
| shale | 7,3009 | 8,8225 | 4,0124 | 8,2642 | 7,1726 | 6,5923 | 5,9186 | 4,6205 |

Gölge ve çıkış, duvarın aynı noktasına gölgenin girmesi ve oradan çekilmesidir. Örtü açılırken gölgenin de değiştiği 5.872 merkez var. Duruş, hareketin aniden kesildiği 17.440 merkezi içerir.

### Eşlenen konumlarda rehber etkisi

| Yöntem | Yalnız D | Yalnız G | İkisi D | İkisi G | Duruş D | Duruş G |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,4785 | 8,3432 | 9,7665 | 10,4726 | 5,8007 | 7,5929 |
| shield | 4,7771 | 6,3868 | 7,7753 | 8,5485 | 4,1392 | 5,8222 |
| galena | 6,1809 | 7,9661 | 8,9868 | 9,7804 | 5,3384 | 7,1215 |
| iris | 6,3104 | 7,4169 | 9,4231 | 9,8813 | 5,7931 | 6,7965 |
| cairn | 5,9531 | 7,7607 | 8,7851 | 9,6604 | 4,8650 | 6,7139 |
| talus | 6,2472 | 8,0606 | 9,0272 | 9,8980 | 5,2045 | 7,0536 |
| mica | 5,7102 | 6,8472 | 8,1714 | 8,6743 | 4,8607 | 6,0758 |
| shale | 6,0523 | 7,1929 | 8,3825 | 8,8754 | 5,2343 | 6,4469 |

D doğru, G gecikmiş rehberdir. Yalnız gecikmede yanlış yüzeyden pay alan 9.856 eş konumu ve iki rehberde de yanlış pay alan 18.876 eş konumu ayrı karşılaştırdık. Duruşta kısmi güvenli 5.672 eş konum var. Tabloda aynı yöntem, aynı kare, aynı hedef ve aynı güvenle iki farklı geçmiş zincirinin RGB hatası yer alır. Fark, geçmişteki vektör hatalarının birikimini de içerir.

## Ham karşı katkı

| Bölge | N | Etkin | m | c·m | Pay | Pay hatası | Geçmiş hatası |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ara | 203168 | 51999 | 0,1609 | 0,0812 | 0,5435 | 0,6035 | 1,9952 |
| Aynı yüzey | 151144 | 0 | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 1,7293 |
| Yanlış pay | 52024 | 51999 | 0,6285 | 0,3172 | 2,1226 | 2,3569 | 2,7678 |
| Karışık | 32592 | 32578 | 0,4070 | 0,2059 | 1,3618 | 1,5308 | 2,1867 |
| Tümü yanlış | 19432 | 19421 | 1,0000 | 0,5039 | 3,3987 | 3,7424 | 3,7424 |
| Açık duvar¹ | 17456 | 17456 | 0,8230 | 0,4166 | 2,8614 | 2,9828 | 3,2546 |
| İnce tel¹ | 15624 | 15617 | 0,6132 | 0,3105 | 2,0410 | 2,2220 | 2,6269 |
| Gölge¹ | 5796 | 5796 | 0,8087 | 0,4121 | 2,8240 | 2,8522 | 3,1944 |
| Yalnız gecikmede | 19712 | 9854 | 0,3781 | 0,1921 | 1,3363 | 1,4195 | 2,3773 |
| İki rehberde | 37752 | 37730 | 0,5878 | 0,2967 | 1,9497 | 2,2193 | 2,6493 |
| Açılma² | 11824 | 9384 | 0,6648 | 0,3347 | 2,2575 | 2,3273 | 3,0174 |
| Duruş² | 11344 | 1616 | 0,1123 | 0,0552 | 0,3634 | 0,4000 | 1,2711 |
| Tam güven¹ | 13220 | 13217 | 0,6238 | 0,6238 | 4,1981 | 4,7033 | 5,4999 |

İçinde yanlış yüzeyin bulunduğu bilineer terimlerin önceki karşı katkıya uygulanmasıyla Hᵧ elde edilir. Her terim kendi ağırlığını korur. Etkin sütunu, cHᵧ’nin mutlak kanal ortalamasının 10⁻¹⁰ kodu aştığı merkezleri sayar. Pay, cHᵧ’nin ortalama mutlak büyüklüğüdür. Hedef karşı katkı H∗ aynı güncel girişte ölçülen B veya A artışıdır. Pay hatası c(Hᵧ−mH∗), geçmiş hatası ise c(H−H∗) için mutlak kanal ortalamasıdır. Yanlış paylı 52.024 merkezin 51.999’unda yabancı yüzeyin katkısı sayısal olarak da etkindir. Bu farklar hedefin tam katkısını kullanır. Aynı yüzeyde kalan önceki bir ölçüm de ışık veya malzeme farkından ötürü hedeften sapabilir.

### İki geçişe uzaklık

| Bölge | Önce | Cairn | Talus | Mica | Shale |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ara | 2,9705 | 2,2289 | 2,5067 | 1,7373 | 2,0215 |
| Aynı yüzey | 2,5625 | 1,8890 | 2,1761 | 1,5092 | 1,8151 |
| Yanlış pay | 4,1561 | 3,2165 | 3,4673 | 2,4000 | 2,6214 |
| Karışık | 3,6728 | 2,6897 | 2,9307 | 2,1692 | 2,3795 |
| Tümü yanlış | 4,9666 | 4,1001 | 4,3673 | 2,7869 | 3,0271 |
| Açık duvar¹ | 4,0839 | 3,2888 | 3,6304 | 2,2538 | 2,6212 |
| İnce tel¹ | 4,1408 | 3,3016 | 3,4697 | 2,5390 | 2,6527 |
| Gölge¹ | 3,7417 | 3,0455 | 3,3806 | 2,0514 | 2,4156 |
| Yalnız gecikmede | 3,2601 | 2,4930 | 2,8196 | 1,8477 | 2,1933 |
| İki rehberde | 4,1794 | 3,1988 | 3,4277 | 2,4372 | 2,6234 |
| Açılma² | 3,8704 | 3,0620 | 3,4050 | 2,1619 | 2,5254 |
| Duruş² | 2,3508 | 1,5568 | 1,8913 | 1,2404 | 1,6164 |
| Tam güven¹ | 5,7031 | 5,7031 | 5,7031 | 5,7031 | 5,7031 |

Bu tabloda her adayın düzelttiği Q′ ile güncel iki geçişin ham RGB farkı ölçülür. Önce sütunu değişmemiş Q’dur. Bir sonraki renk hesabı ve son sınırlama henüz uygulanmadı. Bu yüzden üç geçişli görüntü hatasının yerine kullanılamaz.

### Uyuşmazlığa duyarlı düzeltmenin etkisi

| Bölge | Çift | RGB | A | B | Renk | Daha iyi | Daha kötü |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ara | Mica−Cairn | -0,4519 | -0,3951 | -0,5088 | -0,4151 | 62739 | 8403 |
| Ara | Shale−Talus | -0,4180 | -0,2628 | -0,5731 | -0,4215 | 58640 | 23580 |
| Aynı yüzey | Mica−Cairn | -0,3266 | -0,3007 | -0,3524 | -0,3469 | 40898 | 7144 |
| Aynı yüzey | Shale−Talus | -0,2757 | -0,1425 | -0,4088 | -0,3413 | 37472 | 19729 |
| Yanlış pay | Mica−Cairn | -0,8162 | -0,6692 | -0,9632 | -0,6132 | 21841 | 1259 |
| Yanlış pay | Shale−Talus | -0,8314 | -0,6124 | -1,0504 | -0,6543 | 21168 | 3851 |
| Karışık | Mica−Cairn | -0,5504 | -0,4809 | -0,6199 | -0,4102 | 11941 | 694 |
| Karışık | Shale−Talus | -0,5818 | -0,4450 | -0,7186 | -0,4608 | 11828 | 2299 |
| Tümü yanlış | Mica−Cairn | -1,2620 | -0,9849 | -1,5390 | -0,9538 | 9900 | 565 |
| Tümü yanlış | Shale−Talus | -1,2499 | -0,8931 | -1,6068 | -0,9789 | 9340 | 1552 |
| Açık duvar¹ | Mica−Cairn | -0,8959 | -0,6598 | -1,1320 | -0,8068 | 7969 | 558 |
| Açık duvar¹ | Shale−Talus | -0,8366 | -0,4682 | -1,2050 | -0,7977 | 7247 | 1561 |
| İnce tel¹ | Mica−Cairn | -0,8070 | -0,6799 | -0,9341 | -0,6119 | 6454 | 408 |
| İnce tel¹ | Shale−Talus | -0,8490 | -0,6410 | -1,0570 | -0,6885 | 6431 | 1237 |
| Gölge¹ | Mica−Cairn | -0,8269 | -0,5940 | -1,0598 | -0,7685 | 2524 | 195 |
| Gölge¹ | Shale−Talus | -0,7465 | -0,4084 | -1,0847 | -0,7290 | 2198 | 583 |
| Yalnız gecikmede | Mica−Cairn | -0,5782 | -0,4565 | -0,6998 | -0,5040 | 6708 | 790 |
| Yalnız gecikmede | Shale−Talus | -0,5313 | -0,3029 | -0,7597 | -0,4982 | 6273 | 2341 |
| İki rehberde | Mica−Cairn | -0,7999 | -0,6768 | -0,9230 | -0,5733 | 15562 | 786 |
| İki rehberde | Shale−Talus | -0,8336 | -0,6537 | -1,0136 | -0,6261 | 15281 | 2553 |
| Açılma² | Mica−Cairn | -0,7874 | -0,6005 | -0,9743 | -0,7525 | 5041 | 360 |
| Açılma² | Shale−Talus | -0,7372 | -0,4118 | -1,0626 | -0,7453 | 4580 | 1013 |
| Duruş² | Mica−Cairn | -0,3212 | -0,2780 | -0,3644 | -0,3001 | 2217 | 290 |
| Duruş² | Shale−Talus | -0,2885 | -0,1692 | -0,4078 | -0,2964 | 2266 | 1277 |
| Tam güven¹ | Mica−Cairn | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |
| Tam güven¹ | Shale−Talus | 0,0000 | 0,0000 | 0,0000 | 0,0000 | 0 | 0 |

Mica, Cairn ile aynı karşı katkı kestirimini, Shale ise Talus ile aynı öğrenilmiş kestirimi kullanır. Negatif fark hatanın azaldığını gösterir. A ve B, faza göre RGB hata değişimi. Renk iki kanal farkının ortalama mutlak hatasındaki değişimdir. Daha iyi ve daha kötü sütunları aynı pikseldeki RGB hata değişimini sayar. Eşit kalanlar sayılmaz. Uyuşmazlık düzeltmesi, yanlış yüzeyden pay alınan 52.024 merkezde Mica için 21.841 kez iyileşme, 1.259 kez gerileme getirdi. Shale için bu sayılar 21.168 ve 3.851. Aynı yüzeyde de ortalama düştü ancak yerel kayıplar büyük olabiliyor. 32 × 24, 32 kare/s, ince ağ, faz 0 ve gecikmiş rehberle 8. karenin (5, 17) merkezinde Talus’un RGB hatası 7,3333 iken Shale’in hatası 15,6667. Aynı noktada Cairn 5,6667, Mica 11 kod hata verdi.

## Açılma, son duruş ve ayrıntı

| Yöntem | İz | Ara iz | Gölge izi | İlk | İkinci | Üçüncü | Hata farkı | Renk farkı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,5429 | 4,4014 | 3,9307 | 4,5322 | 2,8714 | 2,6535 | 5,0259 | 5,4619 |
| shield | 4,6230 | 4,5043 | 3,8386 | 4,6142 | 2,9717 | 2,8021 | 4,1953 | 4,5451 |
| galena | 4,4046 | 4,3284 | 3,8474 | 4,3962 | 2,8572 | 2,6809 | 4,5709 | 5,1231 |
| iris | 4,2994 | 4,1896 | 3,7433 | 4,2978 | 2,8030 | 2,7173 | 4,4135 | 4,9012 |
| cairn | 4,4608 | 4,3657 | 3,8945 | 4,4544 | 2,8650 | 2,6846 | 4,5589 | 5,0599 |
| talus | 4,4360 | 4,3415 | 3,8751 | 4,4275 | 2,8475 | 2,6554 | 4,6596 | 5,1499 |
| mica | 4,2783 | 4,0968 | 3,6820 | 4,2729 | 2,7623 | 2,6571 | 4,0308 | 4,5729 |
| shale | 4,2503 | 4,0678 | 3,6486 | 4,2423 | 2,7244 | 2,6197 | 4,1244 | 4,6562 |

İz, olay ve kasnaksız eş arasında açık merkezdeki mutlak RGB farkıdır. 17.424 açılmanın 11.824’ü kısmi güvenlidir. Gölge izi açılma sırasında gölgenin değiştiği örnekleri kapsar. Art arda üç kare açık kalan 16.320 açılmada aynı duvar noktası hareketle takip edildi. Açık komşuya kasnaktan gerçek bir etki gelebilir. Hata farkı ve renk farkı sütunları iki görüntünün kendi üç geçişli hedefini çıkararak ilk açılmadaki farkı ölçer.

| Yöntem | Yeni alan | Yeni RGB | Yeni renk | Son RGB | Son renk | Son zaman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 1,3758 |
| shield | 5058 | 514 | 1376 | 680 | 863 | 1,2726 |
| galena | 3826 | 1286 | 1974 | 3208 | 1157 | 1,4381 |
| iris | 6428 | 673 | 1213 | 1728 | 113 | 1,0466 |
| cairn | 3912 | 762 | 1247 | 2154 | 142 | 1,2738 |
| talus | 3827 | 851 | 1438 | 2175 | 215 | 1,3615 |
| mica | 4066 | 764 | 1241 | 2163 | 143 | 1,0876 |
| shale | 3937 | 882 | 1469 | 2203 | 247 | 1,1924 |

Yeni alan 385.416 açık merkezde V3’ün en büyük mutlak kanal izi iki kodu geçmezken yöntemin bu sınırı geçtiği sayıdır. Yeni adımlar, ardışık iki karede aynı ekran noktası açıkken V3’ün eşli farkı sabit kaldığı halde yöntemin bir kodu aştığı olaylardır. Son duruş için görüntünün kendisindeki adımlar sayılır. 348.032 açık geçişte V3’ün RGB farkı 249.673, renk farkı 251.745 kez sabitti. Son sabit bölümde bu sayılar 151.985 ve 152.908.

| Yöntem | Kenar | Renk kenarı | Y kenarı | Kayıp | Ek | Renk kaybı | Renk artışı | Yanlış¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 7,3756 | 7,8715 | 6,4693 | 5,8134 | 1,3372 | 5,3075 | 2,5140 | 11,3553 |
| shield | 6,2852 | 6,7681 | 5,4104 | 4,8740 | 1,2341 | 4,4661 | 1,9719 | 9,6969 |
| galena | 6,8646 | 7,2113 | 5,8357 | 5,4657 | 1,1988 | 4,9558 | 2,4522 | 10,4749 |
| iris | 7,8989 | 8,6870 | 6,8713 | 6,5977 | 1,0959 | 6,9257 | 2,1070 | 11,0008 |
| cairn | 6,8589 | 7,1086 | 5,8747 | 5,5417 | 1,1160 | 4,8759 | 2,4390 | 10,5120 |
| talus | 6,9945 | 7,1734 | 5,9982 | 5,6299 | 1,1532 | 4,8820 | 2,4784 | 10,6886 |
| mica | 6,5395 | 6,8271 | 5,5839 | 5,3384 | 1,0404 | 4,7006 | 2,3446 | 9,4562 |
| shale | 6,6697 | 6,8792 | 5,7073 | 5,4252 | 1,0766 | 4,6901 | 2,3917 | 9,5928 |

İç alanda kalan sağ ve alt komşularla 918.280 kenar ölçüldü. Kenar, renk kenarı ve Y kenarı, hedefin işaretli komşu farklarına göre ortalama mutlak hatadır. Kayıp ve ek, mutlak RGB kenar büyüklüğünde hedeften eksilen ve onu aşan payları gösterir. Renk kaybı ve artışı, aynı pikselde en büyük ve en küçük kanal arasındaki açıklığın hedefe göre eksik ve fazla kısımlarıdır. Yanlış sütunu kısmi güvende yanlış pay alan merkezlerin RGB kenar hatasıdır.

### V3’ten kötü koşul sayısı

| Yöntem | RGB | Zaman | R−G | B−G | Eksik | Ara | Aynı | Yanlış | İz | Son | Kenar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| shield | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24 | 0 | 0 |
| galena | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 5 | 31 | 0 |
| iris | 16 | 8 | 16 | 16 | 16 | 16 | 16 | 16 | 13 | 16 | 16 |
| cairn | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 | 31 | 0 |
| talus | 1 | 0 | 0 | 0 | 0 | 8 | 22 | 1 | 6 | 31 | 0 |
| mica | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 31 | 0 |
| shale | 0 | 0 | 0 | 0 | 0 | 1 | 13 | 0 | 2 | 31 | 0 |

Her sütun 32 koşul üzerinden hesaplandı. İz ilk açılmadaki eşli farkı, kenar RGB komşu farkının hatasını ölçer.

### Kasnaksız eş

| Yöntem | RGB | RMS | Zaman | R−G | B−G | Y | Ara | Son |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 5,4051 | 7,8214 | 7,0605 | 5,1216 | 4,2573 | 4,6416 | 6,1797 | 3,9647 |
| shield | 4,0097 | 6,3546 | 5,9852 | 4,2721 | 3,8378 | 3,2521 | 4,4929 | 3,1106 |
| galena | 5,3362 | 7,4405 | 6,6486 | 4,8702 | 4,0517 | 4,4956 | 6,0779 | 4,2356 |
| iris | 5,2387 | 8,7089 | 7,0309 | 6,1051 | 4,3435 | 4,5669 | 5,7453 | 4,5596 |
| cairn | 5,2420 | 7,3640 | 6,6559 | 4,8465 | 3,9231 | 4,4521 | 5,9191 | 4,2361 |
| talus | 5,4667 | 7,5726 | 6,8665 | 4,9076 | 4,0001 | 4,6481 | 6,2636 | 4,2361 |
| mica | 5,1094 | 7,0625 | 6,1146 | 4,6692 | 3,8132 | 4,3415 | 5,6063 | 4,2361 |
| shale | 5,3576 | 7,2895 | 6,3476 | 4,7265 | 3,8959 | 4,5575 | 6,0063 | 4,2361 |

## En büyük yerel artışlar

Shale için 44 × 33 çözünürlükte 56 kare/s, ince ağ, faz 1 ve doğru vektörlerle 23. karenin (21, 10) noktasında renk hatası V3’teki 27’den 52 koda çıktı. Mica’da 44 × 33 çözünürlükte 56 kare/s, ince ağ, faz 0 ve gecikmiş vektörlerle 23. karede (27, 24) merkezli 5 × 5 bölge hatası 4,5728’den 7,7422’ye yükseldi.

| Yöntem | Ölçü | Koşul | Kare | x, y | V3 | Hata | Artış |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cairn | Piksel | `44x33/56/fine/0/exact` | 16 | 7, 6 | 22,0000 | 38,0000 | 16,0000 |
| cairn | Renk | `44x33/32/fine/0/late` | 13 | 25, 8 | 38,0000 | 57,0000 | 19,0000 |
| cairn | Kare | `44x33/32/wide/1/late` | 14 | — | 7,0886 | 7,5708 | 0,4822 |
| cairn | Zaman | `32x24/32/fine/1/late` | 17 | — | 6,7396 | 8,2905 | 1,5509 |
| cairn | Bölge | `44x33/56/fine/1/late` | 8 | 9, 21 | 4,9394 | 8,1188 | 3,1793 |
| cairn | Yanlış pay | `44x33/56/fine/0/late` | 23 | 11, 12 | 4,4760 | 7,0231 | 2,5471 |
| cairn | Açılma | `32x24/56/fine/1/late` | 12 | 18, 12 | 21,0000 | 37,0000 | 16,0000 |
| cairn | Duruş | `44x33/56/wide/0/late` | 25 | 14, 24 | 1,5147 | 3,1972 | 1,6824 |
| cairn | Son | `44x33/32/wide/1/late` | 17 | — | 4,8789 | 5,1972 | 0,3183 |
| talus | Piksel | `32x24/56/fine/1/exact` | 18 | 20, 8 | 42,0000 | 58,0000 | 16,0000 |
| talus | Renk | `44x33/32/fine/0/late` | 13 | 25, 8 | 38,0000 | 57,0000 | 19,0000 |
| talus | Kare | `44x33/32/wide/0/late` | 13 | — | 6,8782 | 7,4384 | 0,5602 |
| talus | Zaman | `32x24/32/fine/1/late` | 17 | — | 6,7396 | 8,3673 | 1,6277 |
| talus | Bölge | `44x33/56/fine/0/exact` | 8 | 10, 21 | 4,3736 | 8,4030 | 4,0295 |
| talus | Yanlış pay | `44x33/56/fine/1/late` | 23 | 11, 12 | 4,5568 | 7,6835 | 3,1267 |
| talus | Açılma | `44x33/56/fine/1/exact` | 12 | 26, 24 | 37,0000 | 59,0000 | 22,0000 |
| talus | Duruş | `44x33/56/wide/0/late` | 25 | 14, 24 | 1,5147 | 3,1342 | 1,6195 |
| talus | Son | `44x33/32/wide/1/late` | 17 | — | 4,8789 | 5,1972 | 0,3183 |
| mica | Piksel | `44x33/56/fine/0/exact` | 16 | 7, 6 | 22,0000 | 38,0000 | 16,0000 |
| mica | Renk | `44x33/32/fine/0/late` | 13 | 25, 8 | 38,0000 | 57,0000 | 19,0000 |
| mica | Kare | `32x24/56/wide/0/exact` | 7 | — | 6,1817 | 6,5219 | 0,3402 |
| mica | Zaman | `44x33/32/wide/0/late` | 18 | — | 0,0000 | 1,0064 | 1,0064 |
| mica | Bölge | `44x33/56/fine/0/late` | 23 | 27, 24 | 4,5728 | 7,7422 | 3,1694 |
| mica | Yanlış pay | `44x33/56/fine/0/late` | 23 | 11, 12 | 4,4760 | 7,1735 | 2,6975 |
| mica | Açılma | `32x24/56/fine/0/exact` | 6 | 14, 16 | 5,0000 | 22,0000 | 17,0000 |
| mica | Duruş | `44x33/32/fine/0/late` | 16 | 12, 15 | 0,8842 | 2,3062 | 1,4219 |
| mica | Son | `44x33/32/wide/1/late` | 17 | — | 4,8789 | 5,1972 | 0,3183 |
| shale | Piksel | `44x33/56/fine/1/exact` | 23 | 21, 10 | 16,0000 | 33,0000 | 17,0000 |
| shale | Renk | `44x33/56/fine/1/exact` | 23 | 21, 10 | 27,0000 | 52,0000 | 25,0000 |
| shale | Kare | `32x24/56/wide/1/exact` | 7 | — | 6,7436 | 7,2947 | 0,5511 |
| shale | Zaman | `44x33/32/wide/0/late` | 18 | — | 0,0000 | 1,0064 | 1,0064 |
| shale | Bölge | `44x33/56/fine/0/late` | 16 | 27, 19 | 2,4566 | 6,6056 | 4,1490 |
| shale | Yanlış pay | `44x33/56/fine/1/late` | 23 | 11, 12 | 4,5568 | 8,0677 | 3,5109 |
| shale | Açılma | `44x33/56/fine/1/exact` | 12 | 26, 24 | 37,0000 | 59,0000 | 22,0000 |
| shale | Duruş | `32x24/32/fine/1/late` | 16 | 9, 8 | 1,2157 | 2,4680 | 1,2524 |
| shale | Son | `44x33/32/wide/1/late` | 17 | — | 4,8789 | 5,1972 | 0,3183 |

V3 ile aday aynı örnekte karşılaştırıldı. Piksel en yüksek mutlak kanal hatası, renk en yüksek mutlak R−G veya B−G hatasıdır. Kare ve zaman ilgili hata RMS değerleridir. Bölge, yanlış pay ve duruş satırları 5 × 5 penceredeki işaretli kanal ortalamalarının RMS değerini gösterir. Kısmi güven ve yüzey koşulu pencerenin merkezine uygulanır. Açılma, ilk açık karede iki görüntünün en büyük kanal farkıdır. Son satır sabit bölümdeki en büyük kare RMS artışıdır. Kare numarası ve x, y sıfırdan başlar.

## Tekrar

[Denetim dosyası](test_driftwall.py) kaynakları, bölgeleri, eşli karşılaştırmaları, tepe konumlarını ve tabloları doğrular. Kayıt kökündeki `cases` ve `peaks` olaya, `wall` altındaki aynı alanlar kasnaksız eşe aittir. Her koşulda `transport` dizilerinin sırası ve `contrast` aday çiftleri kökte yazılıdır. Uç örnekler ölçü, aynı konumdaki karşılaştırma değeri, yöntem, koşul sırası, kare, x ve y içerir. `_growth` son eki en büyük artışı gösterir. Mutlak tepeler ayrı saklandı. Koşul anahtarları genişlik ve yükseklik, hız, ağ vekili, başlangıç fazı ve rehberden oluşur.

`odak` dizininde ilk iki komut testleri, üçüncü komut seçili koşulları, sonuncusu kaydı değiştirmeden tüm koşulları denetler. Yeni kayıt için `--check` kaldırılır.

```sh
taskset -c 1 python3 -B test_driftwall_scene.py
taskset -c 1 python3 -B test_driftwall.py
taskset -c 1 python3 -B test_driftwall.py --case 32x24/32/fine/0/late 44x33/32/fine/1/exact 44x33/56/fine/1/exact
taskset -c 1 python3 -B driftwall.py --check
```

İlk ölçüm tek CPU iş parçacığıyla yaklaşık 411 saniye sürdü. `evidence/driftwall.json` SHA-256 özeti `be6a07a6c87616c51209727a547623d4322e5a9eb752f8dad5e70b3761f960e4`.
