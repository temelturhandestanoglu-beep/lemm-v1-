# Bölgesel birleştirme · bağımsız yerel deneme

22 Aralık 2026 · Lemmylevni 2.1.17 · sabit kural [2432a554](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/2432a5540c1d2d748cc14f44ec1d7e2b366a549e/arastirma/claude-ogrenilmis-gecis/bolgesel/KURAL.md) · temel 470134b9

## Karar

**Bölgesel yerel sınavı geçemedi.** İki koşul sağlandı, üçü karşılanmadı. Alan farkının başlangıç değeri negatif olduğu için bir koşul yüzdeyle değerlendirilemiyor.

Bölgesel’in açılan bölgedeki mutlak fark şiddeti Sade’ye göre %8,56 düştü. Aynı karşılaştırmada tam kare hatası %19,53, nesnesiz görüntüdeki hata oynaması %20,33 yükseldi. Tam kare ölçümünde on dizinin tamamında Sade’nin hatası Bölgesel’den düşüktü. Sade bu ölçüde Ortak Hızlı’yı 9/10 dizide geçti. Ortak Hızlı’ya göre Sade’nin tam kare hatası %10,93, açılan yerdeki şiddeti %1,96 azaldı. Gerçek 2’ye yakınlıkta Sade, açılmadaki mutlak fark şiddetinde Ekstrapolasyon öne çıkıyor.

Yerel sette daha önce araştırma için kullandığımız 20–29 numaralı 10 dizi var. Claude’un yeni S2 sınavı ayrı bir veri kümesi. Sayılar yalnız bu deney düzenine aittir. Kabul için altı koşulun tamamı gerekir.

| Koşul | Ölçüm | Bölgesel | Gereken | Sonuç |
|---|---:|---:|---:|---:|
| 1 | Açılan yerde şiddet | 6,117 | < 6,823 | Geçti |
| 2 | Kontrol şiddeti | 5,497 | ≤ 5,697 | Geçti |
| 3 | Alan farkı, puan | −4,940 | %20 azalma | Yorumlanamaz |
| 4 | Tam kare hatası | 5,241 | < 4,923 | Kaldı |
| 5a | Nesnesiz hata | 3,663 | < 3,585 | Kaldı |
| 5b | Nesnesiz hata oynaması | 1,366 | ≤ 1,192 | Kaldı |
| 6 | İz şiddetinde sahne galibiyeti | 7 | ≥ 8 | Kaldı |

**3. koşulun sınırı.** Ortak Hızlı’nın açılan alanı %78,27, kontrolü %80,27. Başlangıç farkı −2,00 puan. Bölgesel’de −4,94 puan. Bu iki sayıyı doğrudan karşılaştırınca 2,94 puan düşüş var. Negatif başlangıçtan “en az %20 daha az iz” çıkarımı yapılamaz. Salt “Bölgesel ≤ 0,8 × Ortak Hızlı” eşitsizliği sağlanıyor. Koşul geçmiş sayılsa da nihai karar değişmiyor.

5a ve 5b aynı koşulun iki parçası. 2. koşulda yazılı kural Sade’ye göre %2 tolerans tanıyor. Sıfır toleransla da kontrol koşulu sağlanıyor. Açılan yerdeki mutlak şiddet doğrudan karşılaştırılırsa Bölgesel, Ortak Hızlı’yı 9/10 dizide geçiyor. 6. koşulda iz şiddeti, açılan şiddetten kontrol şiddeti çıkarılarak hesaplandı. Bu tanımla sayı 7/10 oluyor.

### Claude’un S2 sonucuyla ilişkisi

Kullanıcının aktardığı üç yeni S2 sahnesinde Ortak Hızlı’dan Bölgesel’e alan farkı 25,0 puandan 20,8’e düştü. Bu %16,8 azalma anlamına geliyor. Aynı sette Sade 20,2 puan, açılan yerde şiddet iki adayda da 2,54. S2’de tam kare hatası Sade 2,13, Bölgesel 2,24. Bu verileri yerel ortalamaya katmadım. İki sınavın elenme nedenleri farklı. Tam karede Sade’nin üstünlüğü ikisinde de görülüyor.

## 1. Nesneli ve nesnesiz eşler

İki görüntüde de aynı arka planın göründüğü açılma noktaları ile nesneye aynı uzaklıkta olup hiç kapanmayan bölge ayrı ölçüldü. Alan sütunları eşik üstündeki yüzdeyi gösterir. Alan farkı yüzde puandır. Şiddet sütunları eşik uygulanmış renk farkının ortalamasıdır. Fark sütunları açılan bölgeden kontrol çıkarılarak elde edildi. Eksi değerler korundu. Sıfıra yakın fark, iki alanın da temiz olduğunu tek başına göstermez.

| Yöntem | Açılan % | Kontrol % | Alan farkı | Açılan şiddet | Kontrol şiddeti | Şiddet farkı | Eski renge % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ortak Hızlı | 78,27 | 80,27 | −2,00 | 6,82 | 5,68 | 1,14 | 33,83 |
| Sade | 75,81 | 79,86 | −4,05 | 6,69 | 5,59 | 1,10 | 33,95 |
| Bölgesel | 74,61 | 79,55 | −4,94 | 6,12 | 5,50 | 0,62 | 30,08 |
| Ekstrapolasyon | 79,29 | 71,44 | 7,85 | 5,97 | 4,78 | 1,19 | 31,35 |
| Gerçek 2 | 79,28 | 78,63 | 0,64 | 6,90 | 5,57 | 1,33 | 35,84 |

## 2. Gerçek 2’ye uzaklık ve zamansal kararlılık

Düşük daha iyi. Birim 8 bit RGB kodudur. Ekstrapolasyon ve Gerçek 2 ek karşılaştırmalardır. Gerçek 2 satırının sıfırdan büyük çıkabilmesinin nedeni bağımsız gürültü dizileridir.

| Yöntem | Tam kare | Renk | Hata oynaması | Nesnesiz hata | Nesnesiz oynama |
|---|---:|---:|---:|---:|---:|
| Ortak Hızlı | 4,92 | 3,79 | 2,43 | 3,58 | 1,46 |
| Sade | 4,38 | 3,55 | 2,08 | 3,12 | 1,14 |
| Bölgesel | 5,24 | 4,04 | 2,19 | 3,66 | 1,37 |
| Ekstrapolasyon | 6,39 | 4,38 | 1,45 | 5,46 | 1,16 |
| Gerçek 2 | 1,77 | 1,08 | 0,77 | 1,53 | 0,80 |

## 3. Sahne bazında sonuçlar

### İz alanı farkı (puan) ve iz şiddeti farkı

| Dizi | Alan O | Alan S | Alan B | Alan E | Şiddet O | Şiddet S | Şiddet B | Şiddet E |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 · Banishers | 0,05 | 0,13 | 0,20 | 1,24 | 2,77 | 2,79 | 0,19 | 1,07 |
| 21 · Upside Down | 7,14 | 3,68 | 2,00 | 29,58 | −0,39 | −0,53 | −0,28 | 0,54 |
| 22 · Retina | 9,81 | 12,76 | 12,68 | 8,26 | 5,28 | 5,30 | 5,14 | 2,44 |
| 23 · Metin | 2,91 | −7,91 | −10,30 | 4,49 | −0,30 | −0,81 | −0,83 | −0,11 |
| 24 · Grace Hopper | −7,05 | −2,50 | −0,10 | 25,52 | 0,48 | 0,52 | 0,65 | 1,58 |
| 25 · Ay | 13,56 | 12,05 | 8,56 | 24,77 | 1,02 | 1,13 | 0,63 | 1,59 |
| 26 · At | −31,20 | −34,28 | −30,01 | −0,03 | −2,07 | −1,97 | −1,81 | −0,34 |
| 27 · Renk kartı | 5,54 | 4,28 | 4,29 | 0,03 | 5,15 | 5,07 | 3,65 | 5,59 |
| 28 · Doku A | −19,79 | −30,79 | −34,02 | −19,03 | −0,76 | −1,09 | −1,34 | −0,78 |
| 29 · Doku B | −0,96 | 2,04 | −2,70 | 3,62 | 0,28 | 0,63 | 0,20 | 0,34 |

O Ortak Hızlı, S Sade, B Bölgesel, E Ekstrapolasyon.

### Açılan ve kontrol alanındaki mutlak şiddet

| Dizi | Açılan O | Açılan S | Açılan B | Kontrol O | Kontrol S | Kontrol B |
|---|---:|---:|---:|---:|---:|---:|
| 20 · Banishers | 14,20 | 14,51 | 11,91 | 11,43 | 11,72 | 11,72 |
| 21 · Upside Down | 2,55 | 2,49 | 2,62 | 2,94 | 3,02 | 2,91 |
| 22 · Retina | 12,10 | 12,12 | 11,78 | 6,81 | 6,81 | 6,64 |
| 23 · Metin | 1,88 | 1,67 | 1,53 | 2,18 | 2,48 | 2,36 |
| 24 · Grace Hopper | 4,46 | 3,91 | 4,04 | 3,98 | 3,39 | 3,38 |
| 25 · Ay | 4,09 | 4,13 | 3,33 | 3,07 | 3,00 | 2,70 |
| 26 · At | 3,51 | 3,23 | 3,50 | 5,58 | 5,21 | 5,31 |
| 27 · Renk kartı | 18,01 | 17,51 | 15,99 | 12,86 | 12,45 | 12,34 |
| 28 · Doku A | 2,91 | 2,61 | 2,29 | 3,68 | 3,71 | 3,63 |
| 29 · Doku B | 4,53 | 4,69 | 4,18 | 4,25 | 4,06 | 3,98 |

### Tam kare hatası ve nesne yokken yan etkiler

| Dizi | Tam O | Tam S | Tam B | Boş O | Boş S | Boş B | Oynama O | Oynama S | Oynama B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 · Banishers | 5,28 | 4,46 | 5,68 | 5,40 | 4,95 | 5,31 | 3,16 | 2,40 | 2,61 |
| 21 · Upside Down | 4,24 | 3,67 | 4,88 | 3,48 | 3,30 | 4,19 | 0,99 | 0,85 | 1,25 |
| 22 · Retina | 5,30 | 4,38 | 5,25 | 2,24 | 1,77 | 2,03 | 0,77 | 0,53 | 0,61 |
| 23 · Metin | 3,51 | 3,16 | 3,73 | 3,71 | 3,32 | 3,90 | 1,50 | 1,16 | 1,44 |
| 24 · Grace Hopper | 3,96 | 3,35 | 4,80 | 5,13 | 4,52 | 5,58 | 1,51 | 1,04 | 1,55 |
| 25 · Ay | 3,35 | 3,45 | 4,19 | 2,55 | 2,18 | 2,46 | 0,91 | 0,64 | 1,04 |
| 26 · At | 4,46 | 3,46 | 4,70 | 2,24 | 2,00 | 2,22 | 0,70 | 0,56 | 0,54 |
| 27 · Renk kartı | 8,80 | 8,59 | 9,16 | 3,85 | 3,05 | 3,38 | 1,26 | 1,19 | 1,20 |
| 28 · Doku A | 3,46 | 2,66 | 3,08 | 2,40 | 1,87 | 2,24 | 0,85 | 0,71 | 0,90 |
| 29 · Doku B | 4,45 | 3,68 | 4,60 | 3,17 | 2,46 | 3,25 | 1,26 | 1,04 | 1,34 |

### Bölgesel’in daha düşük değer verdiği dizi sayısı

| Karşı yöntem | Açılan şiddet | Alan farkı | Şiddet farkı | Eski renge | Tam kare | Nesnesiz | Nesnesiz oynama |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ortak Hızlı | 9/10 | 6/10 | 7/10 | 10/10 | 2/10 | 6/10 | 5/10 |
| Sade | 7/10 | 6/10 | 7/10 | 9/10 | 0/10 | 0/10 | 1/10 |
| Ekstrapolasyon | 4/10 | 8/10 | 9/10 | 4/10 | 7/10 | 7/10 | 1/10 |

### En kötü değişim ve tek dizinin etkisi

Bölgesel eksi Ortak Hızlı. Artı değer kötüleşmedir. Son iki sütunda bir diziyi sırayla dışarıda bıraktıktan sonra kalan dizilerdeki farkın en düşük ve en yüksek değerleri var.

| Ölçüm | Birleşik | Medyan | En kötü dizi | Değişim | Alt | Üst |
|---|---:|---:|---:|---:|---:|---:|
| Açılan şiddet | −0,71 | −0,39 | 21 · Upside Down | 0,07 | −0,79 | −0,53 |
| Alan farkı | −2,94 | −1,49 | 24 · Grace Hopper | 6,95 | −4,04 | −1,69 |
| İz şiddeti | −0,53 | −0,26 | 26 · At | 0,26 | −0,61 | −0,30 |
| Tam kare | 0,32 | 0,30 | 24 · Grace Hopper | 0,84 | 0,27 | 0,37 |
| Nesnesiz oynama | −0,09 | −0,01 | 21 · Upside Down | 0,26 | −0,12 | 0,03 |

### Her seferinde bir dizi çıkarıldığında

Her satırda bir koşulun kalan dokuz dizide kaç kez sağlandığı gösterilir. Son sütunda koşulun kaybedildiği denemelerde dışarıda bırakılan diziler bulunur. Hiçbir dışlama ana kararı değiştirmek için kullanılmadı.

| Koşul | Ölçüm | Geçti | Yorumlanamaz | Kaldığı denemede çıkarılan dizi |
|---|---:|---:|---:|---:|
| 1 | Açılan yerde şiddet | 10/10 | 0 | — |
| 2 | Kontrol şiddeti | 10/10 | 0 | — |
| 3 | Alan farkı, puan | 1/10 | 9 | — |
| 4 | Tam kare hatası | 0/10 | 0 | Hepsi |
| 5a | Nesnesiz hata | 0/10 | 0 | Hepsi |
| 5b | Nesnesiz hata oynaması | 0/10 | 0 | Hepsi |
| 6 | İz şiddetinde sahne galibiyeti | 3/10 | 0 | 20, 22, 23, 25, 27, 28, 29 |

## 4. Açılmadan sonra kare kare

Yaş, gerçek nesne maskesine göre belirlenir. Her açılma yedi kare veya yeniden kapanana kadar izlenir. Nokta sayısı tek geçiş sırası içindir. Her yaşta tüm diziler eşit ağırlıktadır.

### Açılan yerde mutlak şiddet

| Kare | Nokta | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon | Gerçek 2 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 225.728 | 7,96 | 7,72 | 7,40 | 6,97 | 8,11 |
| 2 | 186.103 | 6,57 | 6,72 | 5,92 | 5,76 | 6,84 |
| 3 | 151.900 | 6,46 | 6,39 | 5,72 | 5,54 | 6,39 |
| 4 | 114.574 | 6,55 | 6,31 | 5,72 | 5,57 | 6,37 |
| 5 | 86.124 | 6,15 | 5,84 | 5,33 | 5,28 | 5,99 |
| 6 | 56.905 | 5,98 | 5,71 | 5,14 | 5,46 | 6,04 |
| 7 | 28.905 | 5,98 | 5,77 | 5,09 | 5,79 | 6,43 |

### Alan farkı (puan)

| Kare | Nokta | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon | Gerçek 2 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 225.728 | 0,46 | 0,42 | −0,39 | 10,87 | 5,38 |
| 2 | 186.103 | −0,02 | −2,38 | −3,22 | 9,30 | 3,12 |
| 3 | 151.900 | −1,58 | −6,27 | −7,19 | 8,15 | −1,20 |
| 4 | 114.574 | −5,81 | −7,65 | −8,69 | 4,66 | −3,41 |
| 5 | 86.124 | −6,58 | −9,23 | −10,69 | 4,85 | −4,96 |
| 6 | 56.905 | −5,54 | −7,99 | −8,57 | 1,89 | −4,53 |
| 7 | 28.905 | −3,59 | −4,13 | −4,26 | 2,70 | −1,36 |

### Şiddet farkı

| Kare | Nokta | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon | Gerçek 2 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 225.728 | 1,10 | 0,82 | 0,61 | 0,80 | 1,22 |
| 2 | 186.103 | 0,97 | 1,14 | 0,40 | 1,08 | 1,34 |
| 3 | 151.900 | 1,45 | 1,51 | 0,89 | 1,47 | 1,52 |
| 4 | 114.574 | 1,37 | 1,36 | 0,86 | 1,45 | 1,37 |
| 5 | 86.124 | 0,94 | 0,92 | 0,50 | 1,14 | 1,08 |
| 6 | 56.905 | 1,05 | 0,93 | 0,48 | 1,43 | 1,20 |
| 7 | 28.905 | 0,95 | 0,94 | 0,28 | 1,66 | 1,63 |

### Eski nesnenin rengine doğru alan (%)

| Kare | Nokta | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon | Gerçek 2 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 225.728 | 41,97 | 41,47 | 39,52 | 37,88 | 43,17 |
| 2 | 186.103 | 32,55 | 35,83 | 30,45 | 31,55 | 37,72 |
| 3 | 151.900 | 31,40 | 31,99 | 26,87 | 30,08 | 34,16 |
| 4 | 114.574 | 31,32 | 30,18 | 26,48 | 28,00 | 32,58 |
| 5 | 86.124 | 29,29 | 27,20 | 23,12 | 26,65 | 29,32 |
| 6 | 56.905 | 26,48 | 24,34 | 21,33 | 24,94 | 25,86 |
| 7 | 28.905 | 26,13 | 23,78 | 21,35 | 23,28 | 25,98 |

## 5. A ve B geçişleri

İlk tabloda o karede ölçülen geçiş dikkate alınır. İkinci tabloda ilk açılmanın hangi geçişe denk geldiği esas alınır. Normal sıra B, ters sıra A ile açılır. B ölçüldüğünde shader yaşı 1 ise Bölgesel ağırlığı sıfırdır. Gerçek açılma zamanı ile shader tarafından algılanan zaman farklı olabilir.

| O karede ölçülen | Yöntem | Açılan şiddet | Kontrol şiddeti | Alan farkı | Şiddet farkı | Eski renge % |
|---|---:|---:|---:|---:|---:|---:|
| A | Ortak Hızlı | 6,72 | 5,71 | −2,72 | 1,02 | 33,52 |
| A | Sade | 6,45 | 5,43 | −4,03 | 1,02 | 33,13 |
| A | Bölgesel | 5,76 | 5,30 | −5,76 | 0,45 | 27,65 |
| B | Ortak Hızlı | 6,92 | 5,66 | −1,42 | 1,27 | 33,97 |
| B | Sade | 6,94 | 5,75 | −4,00 | 1,19 | 34,80 |
| B | Bölgesel | 6,50 | 5,70 | −4,00 | 0,80 | 32,45 |

| İlk açılmadaki sıra | Yöntem | Açılan şiddet | Kontrol şiddeti | Alan farkı | Şiddet farkı | Eski renge % |
|---|---:|---:|---:|---:|---:|---:|
| A | Ortak Hızlı | 7,03 | 5,83 | −1,21 | 1,20 | 34,77 |
| A | Sade | 6,92 | 5,78 | −4,07 | 1,14 | 34,53 |
| A | Bölgesel | 6,47 | 5,66 | −4,21 | 0,81 | 33,06 |
| B | Ortak Hızlı | 6,61 | 5,52 | −2,78 | 1,09 | 32,88 |
| B | Sade | 6,45 | 5,39 | −4,04 | 1,07 | 33,36 |
| B | Bölgesel | 5,76 | 5,33 | −5,67 | 0,43 | 27,10 |

| Tam kare hatası | Normal sıra | Ters sıra |
|---|---:|---:|
| Ortak Hızlı | 4,964 | 4,881 |
| Sade | 4,272 | 4,494 |
| Bölgesel | 5,232 | 5,250 |

## 6. Işık olayları ve kapanış

Aşağıda Bölgesel’in Sade’den ne kadar ayrıldığı gösterilir. Yalnız iki çıktının farkını ölçer. Nesnesiz sütunu aynı koordinatlardaki karşı klibi gösterir.

| Bölge | Mutlak fark (kod) | Farklı piksel % | Nesnesiz fark (kod) |
|---|---:|---:|---:|
| Tüm görüntü | 0,742 | 21,110 | 0,147 |
| Hızlı ışık | 1,367 | 48,678 | 1,296 |
| Açıldığı kare | 1,438 | 51,833 | 0,044 |

### Nesne yokken ışık değişimi

Bu ek inceleme kabul koşullarını değiştirmez. Açılan arka plan, ışık olayı, ön plan ve diğer pikseller birbirini dışlayan sınıflar olarak ele alındı. Bir arka plan noktası değiştiğinde son olayın etiketi hareketle taşınır. Nesnesiz dizilerde örtülme yoktur. Işık sınıfı, kaynak renginin tek bir kanalda 24 koddan fazla değiştiği noktaları ve bu noktaların ölçüm süresindeki devamını içerir. Etkin oranı, shader'ın o bölgede Bölgesel için sıfırdan büyük ağırlık uyguladığı gözlem payıdır.

| Bölge | Etkin % | Sade’den farklı % | Mutlak fark | Sade hata | Bölgesel hata | Sade oynama | Bölgesel oynama |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nesnesiz · ışık | 73,10 | 72,79 | 6,460 | 12,30 | 17,70 | 4,77 | 6,95 |
| Nesnesiz · diğer | 0,04 | 0,04 | 0,000 | 2,55 | 2,55 | 0,89 | 0,89 |
| Nesneli · açılan | 85,14 | 84,98 | 2,891 | 5,29 | 7,16 | 2,70 | 2,68 |
| Nesneli · ışık | 72,64 | 72,37 | 6,205 | 11,99 | 17,82 | 5,29 | 7,21 |
| Nesneli · ön plan | 20,34 | 20,28 | 0,409 | 4,59 | 4,74 | 2,16 | 2,16 |
| Nesneli · diğer | 0,69 | 0,64 | 0,009 | 3,45 | 3,45 | 1,59 | 1,59 |

Nesnesiz görüntülerde ışık değişimi görülen noktaların tüm gözlemler içindeki payı %2,26. Sadece Bölgesel’in devreye girdiği gözlemlere bakıldığında bu oran %97,41. Işık bölgesinin Sade ile Bölgesel arasındaki toplam mutlak fark içindeki payı %99,70. İki yöntem arasındaki ortalama kareli oynama artışında bu bölgenin payı %99,96. Bu bir konum eşleşmesidir. Aydınlatma olaylarını kapatan yeni bir kural sınanmadı.

Nesneli dizilerde Bölgesel ile Sade arasındaki kareli hata artışında ışık sınıfının payı %44,67, yeni açılan arka planın payı %52,24. Işık sınıfındaki pikselleri yalnızca puanlamadan çıkarınca Sade 4,065, Bölgesel 4,603 kod. Bu hesap görüntüleri değiştirmiyor. Işığa tepkiyi azaltmanın tek başına tam kare farkını kapatacağı bu veriden çıkarılamaz.

| Nesnesiz dizi | Etkin noktaların ışık payı % | Mutlak farkın ışık payı % | Işıkta Sade oynama | Işıkta Bölgesel oynama |
|---|---:|---:|---:|---:|
| 20 · Banishers | 95,34 | 99,80 | 7,02 | 9,86 |
| 21 · Upside Down | 98,64 | 99,97 | 5,33 | 8,10 |
| 22 · Retina | 92,18 | 95,83 | 2,54 | 3,20 |
| 23 · Metin | 99,94 | 100,00 | 5,60 | 7,94 |
| 24 · Grace Hopper | 98,00 | 99,97 | 6,00 | 9,73 |
| 25 · Ay | 100,00 | 100,00 | 4,02 | 6,75 |
| 26 · At | 95,89 | 99,83 | 3,15 | 3,03 |
| 27 · Renk kartı | 97,05 | 99,91 | 3,87 | 3,98 |
| 28 · Doku A | 98,57 | 99,90 | 3,43 | 5,06 |
| 29 · Doku B | 98,39 | 99,86 | 4,68 | 7,24 |

### Kapanış denetimi

Sönüşte 7. yaşta ağırlık en çok 1, 8. yaşta 0,5, 9. yaşta 0 olur. Son görüntü üç kez sabit tutuldu. Sadece ilk açılmadan beri görünen ve rengi değişmeyen noktalarda, shader yaşının gerçekten 7→8 veya 8→9 olduğu anlar seçildi. Aşağıda mutlak RGB değişimleri kod cinsindedir. Son sütun iki yöntem arasındaki farkın kareden kareye değişimidir.

| Yaş | Gözlem | Sade | Bölgesel | Farkın değişimi |
|---|---:|---:|---:|---:|
| 7 → 8 | 53.202 | 1,606 | 2,206 | 1,963 |
| 8 → 9 | 53.178 | 0,662 | 1,395 | 1,138 |

Bir değişimin oyuncu tarafından fark edilip edilmediği bu ölçümle belirlenemez. Hızlı ışıkta tetiklenme ve devreden çıkarken hareketli bir ton sınırı oluşması ayrıca oyun içinde denetlenmelidir.

## 7. Aynı görüntü, farklı geçmiş

10 dizi, 28.946 arka plan noktası. Nesne ilk üç karede farklı konumda durdu. Sonraki yedi karede kaynak RGB görüntüleri tamamen aynıydı. İlk eşleşmede ön planın geriye hareketi farklı, arka plan hareketi aynıdır. Sonraki karelerde ön planın hareketi de eşleşir. Eski nesnenin rengine yönelen fark, görünür iz için yardımcı bir göstergedir.

| Yöntem | Eski renge 1 % | 2 % | 1–2 % | 3–7 % | 1–7 % | Tüm fark 1–7 % | Şiddet 1–7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ortak Hızlı | 28,85 | 9,69 | 19,27 | 5,08 | 9,13 | 34,85 | 1,47 |
| Sade | 23,07 | 10,99 | 17,03 | 5,17 | 8,56 | 30,17 | 1,27 |
| Bölgesel | 19,91 | 15,33 | 17,62 | 6,62 | 9,76 | 40,32 | 1,68 |
| Ekstrapolasyon | 9,04 | 11,06 | 10,05 | 4,18 | 5,85 | 25,99 | 0,91 |
| Gerçek 2 | 10,26 | 5,31 | 7,79 | 7,86 | 7,84 | 27,27 | 0,95 |

| Eski renge 1–7 % | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon | Gerçek 2 |
|---|---:|---:|---:|---:|---:|
| 20 · Banishers | 9,25 | 7,99 | 5,57 | 0,26 | 1,61 |
| 21 · Upside Down | 11,66 | 8,30 | 9,32 | 0,05 | 0,12 |
| 22 · Retina | 14,24 | 16,93 | 21,64 | 7,79 | 38,58 |
| 23 · Metin | 6,53 | 3,53 | 4,34 | 0,67 | 4,68 |
| 24 · Grace Hopper | 7,07 | 7,76 | 5,74 | 1,48 | 7,10 |
| 25 · Ay | 1,06 | 0,16 | 0,26 | 0,09 | 2,13 |
| 26 · At | 3,40 | 0,51 | 1,24 | 28,24 | 6,24 |
| 27 · Renk kartı | 24,77 | 30,13 | 41,54 | 12,83 | 7,62 |
| 28 · Doku A | 7,61 | 3,05 | 3,08 | 0,20 | 0,22 |
| 29 · Doku B | 5,74 | 7,22 | 4,89 | 6,94 | 10,09 |

Bölgesel’in eski renge doğru alanı Sade ile karşılaştırıldığında 3/10 dizide daha küçüktü. Bölgesel’in eski renge doğru alanı Ekstrapolasyon ile karşılaştırıldığında 2/10 dizide daha küçüktü. 

## 8. Uygulama ve doğrulama

- Özel araştırma dalındaki bolgesel.patch ve sade.patch, 470134b9 kodundaki il.comp dosyasına uygulandı. Ortak Hızlı için değişmemiş il.comp kullanıldı. Bölgesel’in üçüncü piramit karosu il_pp.comp aşamalarına da verildi. 57 parametreli kazanç, bölge eşiği ve düzeltme katsayıları değiştirilmedi.
- Gerçek birleştirme ve doldurma shader’ları SwiftShader ile yazılımsal Vulkan’da çalıştı. Büyük CC_SILVER_AARDWOLD ağı CPU üzerinde çalıştı. Ağa giren görüntü ve önceki kare koordinatlarındaki geçmiş shader’dan okundu. Ağ tarafında yerel sahnenin tam sayı hareketiyle hizalandı. İlk kare iki geçiş, kalan her kare bir ölçüm. Ağ geri beslemesi üç yöntem arasında ortak.
- Toplam 720 karede üç yöntemin girdisi, geçmişi, güveni ve taşınmış diğer katkısı sayısal olarak eşit çıktı. Bölgesel ağırlığının sıfır olduğu 40.784.705 piksel gözleminde Sade’ye göre 0 farklı çıktı görüldü. Bu sayı iki sırayı ve sabit ek kareleri de kapsar.
- Yazılımsal Vulkan testinde bir derleme yolunda işlem adımı, diğerinde işlem adımıyla birlikte sabit parametreler ve yuva numarası derleme sırasında verildi. Aynı kod ve katsayılar kullanıldı. İlk yedi klip diğer derlemeyle de oynatıldı. 546 ekran çıktısı, 504 girdi ve geçmiş özeti, 168 yaş haritası birebir eşleşti. Denetim kodu pakettedir.
- Ürün yamasının iki geçişli yolunda piramit için üçüncü karo gerekiyor. Altı düzey RGBA16F varsayımıyla ek ham depolama, NR yüzeyi 2560 × 1440 iken yaklaşık 9,37 MiB, 3840 × 2160 iken yaklaşık 21,09 MiB. Bu değerler bellekteki gerçek tahsis ölçümü değildir.
- Birincil ölçümde 851.648 açılan piksel gözleminden 850.239 tanesi için aynı uzaklıkta kontrol bulundu. Açılma ve kontrolün uzaklığa göre dağılımı kare başına eşitlendi. Her yöntemde aynı noktalar kullanıldı.
- Ekranlar önce 3 × 3 ortalamayla süzüldü ve CIELAB uzayına dönüştürüldü. Alan, ΔE76 ≥ 2,3 görülen yüzde. Şiddet, max(ΔE76 − 1, 0) ortalaması. Eski renge doğru pay, nesnenin önceki rengine doğru izdüşümün en az 2,3 olduğu yüzde. Ham seviyeler ve kontrol farkları ayrı tutuldu.
- Dizi içinde gözlemler piksel sayısıyla, diziler ve A/B sıraları eşit ağırlıkla birleştirildi. Tam karede iki ayrı Gerçek 2 referansı kullanıldı. Hata (aday − R1) × (aday − R2) ortalamasının işaretli karekökü. Hata oynaması için önce hareketle hizalanmış ikinci zaman farkı dörde bölündü. Renk hatasında her kanalın parlaklıktan farkı kullanıldı.
- Uzunluk 10 asıl ve 3 sabit ek kare. İlk 3 kare hazırlık. SDR, 256 × 256, güç 2,00, otomatik maske, derinlik verisi yok. Ekstrapolasyon 2.1.17’nin CPU karşılığıdır. GPU performansı, FPS, gerçek oyun, XeFG, HDR ve RX 9070 XT ölçülmedi.
- Ölçülerin ayrıntıları yerel protokolde sabitlendi. Aynı uzaklık aynı doku veya aynı ağ tepkisi anlamına gelmez. Alanların eşikte doyduğu veya kontrolün daha fazla değiştiği sahnelerde çıkarma tek başına yeterli değildir.
