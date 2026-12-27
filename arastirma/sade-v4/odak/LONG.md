# Sade 3,00 · Kesintisiz kamera deneyi

**Geçiş yok.** Flux, Orient, Split ve Equal her akışın bütününde V3'e göre hem RGB hem zamansal hatayı düşürdü. Her birinde kusurlu vektörlerle hızlı kamera hareketi sırasında 32 akışın 16'sında zamansal hata arttı. Bu dört yöntem arasında en az yeni renk sıçramasını üreten Split bile doğru vektörlerle 57.281, kusurlu vektörlerle 64.472 yeni olay verdi.

## Düzen

İki vekil ağ, iki başlangıç fazı, 48 × 27 ve 80 × 45 piksel, 30/45/60/90 kaynak kare/sn. Her 24 saniyelik akışta aynı 12 saniyelik kamera yolu iki kez oynatıldı. İlkinde doğru hareket vektörleri, ikincisinde yarım piksele yuvarlanan vektörler kullanıldı. İkinci geçişte bazı bölgelerde vektörler sıfırlandı, iki kare geciktirildi veya %60 büyüklüğe indirildi. Güven sinyali tam kaldı. İki geçiş arasında geçmiş silinmedi. Koyu yüzey, ince çizgiler, hızlanma, ani duruş, hareketli gölge, parlama ve yüksek kontrastlı yeni sahne aynı akışta yer aldı.

32 akışta 43.200 kare işlendi. Her yarının ilk 0,2 saniyesi ve dıştaki altı piksel değerlendirme dışında. Yarı başına 21.240 kare var. 7,4 ve 19,4 saniyedeki kesmelerde sahneler arası eşleme olmadığı için kesme anındaki kareyi zamansal ölçümden çıkardık. Böylece her yarıda 21.208 zaman farkı kaldı.

Hedef, aynı karede vekilin üç ardışık uygulamasıdır. RGB hatası ile zamansal hata ham 8 bit kod biriminde RMS olarak hesaplandı. Zamansal hata için önceki RGB hatasını kameranın gerçek hareketiyle taşıyıp güncel hatadan çıkardık. Doğru ve kusurlu akışlarda ölçüm için aynı hareket kullanıldı. V3 yalnız karşılaştırmaya girdi. Bu küçük sentetik sahneler gerçek NVIDIA görüntüsü, oyun kalitesi veya donanım performansı için kanıt sağlamaz.

## Akış ortalamaları

Her çift **doğru / kusurlu vektör** sırasındadır. Akışların ağırlıkları eşit. Parantezde 32 akıştan kaçında V3'ün aşıldığı yazıyor. Duruş sütunları yalnız ani duruşta zamansal hatanın arttığı akışları sayıyor. Renk adımında kamera ve giriş pikseli sabitken FP16 → RGB8 sonrasında V3'te R−G ve B−G değişiminin sıfır kaldığı 8.761.999 / 8.697.241 geçiş seçildi. En az bir eksende bir kodu aşan olaylar sayıldı.

| Yöntem | RGB doğru | Zaman doğru | RGB kusurlu | Zaman kusurlu | Duruş doğru | Duruş kusurlu | Yeni adım doğru | Yeni adım kusurlu |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,7655 (0) | 5,4283 (0) | 7,3099 (0) | 5,7813 (0) | 0 | 0 | 0 | 0 |
| Shield | 6,2037 (0) | 4,9838 (0) | 6,7589 (0) | 5,3609 (0) | 12 | 9 | 2981 | 3632 |
| Arc | 5,7094 (0) | 5,1959 (5) | 6,4803 (0) | 5,7481 (13) | 32 | 32 | 1073 | 1962 |
| Secant | 6,0314 (0) | 5,1735 (2) | 6,7086 (0) | 5,6297 (4) | 24 | 27 | 739 | 1933 |
| Grad | 5,3675 (0) | 5,1914 (5) | 6,1950 (0) | 5,7489 (13) | 32 | 32 | 1261 | 1915 |
| Firm | 7,2077 (16) | 5,1875 (8) | 7,8545 (19) | 5,7885 (18) | 32 | 32 | 1500 | 1935 |
| Bridge | 5,3368 (0) | 5,1982 (5) | 6,1739 (0) | 5,7632 (14) | 31 | 32 | 1364 | 2005 |
| Chord | 5,3569 (0) | 5,2122 (5) | 6,2291 (0) | 5,8070 (21) | 24 | 32 | 17823 | 24066 |
| Slew | 5,3979 (0) | 5,2406 (6) | 6,4104 (0) | 5,9215 (25) | 16 | 32 | 18285 | 24591 |
| Lead | 5,3074 (0) | 5,1494 (4) | 6,0967 (0) | 5,6764 (10) | 32 | 32 | 9499 | 12448 |
| Flux | 3,7780 (0) | 3,1625 (0) | 4,1427 (0) | 3,4801 (0) | 6 | 0 | 58061 | 65067 |
| Orient | 3,7871 (0) | 3,1929 (0) | 4,1399 (0) | 3,5064 (0) | 5 | 0 | 60057 | 68875 |
| Split | 3,7809 (0) | 3,1589 (0) | 4,1305 (0) | 3,4703 (0) | 3 | 0 | 57281 | 64472 |
| Equal | 3,7763 (0) | 3,1846 (0) | 4,1235 (0) | 3,4998 (0) | 5 | 0 | 63991 | 72728 |

Split'te kusurlu vektörlerle görülen olayların 26.700'ü duruşta, 19.554'ü parlama grubunda ve 18.218'i yeni sahneye geçildikten sonra ortaya çıktı. Doğru vektörlerle ani duruştaki zamansal hata ortalamada 0,7073'ten 0,5870'e indi ama üç akışta arttı. Lead'de aynı hata 0,8489'a çıktı ve 32 akışın tümünde arttı.

## En kötü kareler ve bölgeler

Bölge hatası, kayan her 5 × 5 pencerede üç kanalın işaretli hata ortalamalarının RMS değeridir. Böylece aynı yönde biriken sapma görünür. Aşağıda ilgili adayın en kötü örneği ve **aynı kare ve konumdaki** V3 sonucu var. Akış sırası çözünürlük, Hz, vekil, başlangıç fazıdır. Kare ve bölgenin sol üst köşesi sıfırdan başlar.

| Yöntem ve ölçü | Vektör | Akış | Kare | Saniye | x, y | Aday | V3 |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: |
| Lead, RGB kare | Kusurlu | 48×27/60/fine/0 | 1300 | 21,667 | tüm iç alan | 23,575 | 22,290 |
| Lead, RGB bölge | Kusurlu | 80×45/30/wide/0 | 582 | 19,400 | 13, 8 | 32,677 | 26,981 |
| Lead, zamansal bölge | Kusurlu | 80×45/30/wide/0 | 583 | 19,433 | 13, 8 | 29,952 | 20,748 |
| Split, RGB kare | Doğru | 48×27/90/fine/0 | 883 | 9,811 | tüm iç alan | 13,548 | 20,401 |
| Split, RGB bölge | Doğru | 80×45/45/fine/1 | 333 | 7,400 | 34, 19 | 14,880 | 24,114 |
| Split, RGB kare | Kusurlu | 48×27/60/fine/1 | 1300 | 21,667 | tüm iç alan | 15,170 | 22,212 |
| Split, zamansal kare | Kusurlu | 48×27/90/fine/0 | 1963 | 21,811 | tüm iç alan | 16,429 | 24,657 |
| Split, RGB bölge | Kusurlu | 80×45/90/fine/0 | 1746 | 19,400 | 34, 19 | 14,875 | 24,109 |
| Split, zamansal bölge | Kusurlu | 80×45/90/fine/0 | 1747 | 19,411 | 34, 19 | 11,490 | 15,125 |

Split'in kusurlu vektörlerle RGB hatasının en yüksek olduğu akış 48×27/60/fine/1, RMS 6,8421. Her iki koşunun altı ortak yönteminde 74.880 akış alanı ve 7.200 özet alanı birebir eşleşti. Her koşuda V3 ve dört yeni yönteme ait toplam 40 uç değeri yalnız NumPy ile yeniden hesapladık.

## Teknik notlar ve tekrar

[Echo sonuçları](evidence/longrun.json) ve [Residual sonuçları](evidence/longrun_residual.json) aynı sahneleri içeriyor. Bu iki çalıştırma toplam 32 farklı akışı kapsıyor. İlk koşunun sonuçları görüldükten sonra aynı testin tekrarları yeni bağımsız kanıt sayılmaz.

İlk başlatmada Python aynı adlı modüllerden `koruma/quiet/axis.py` dosyasını buldu. Gerekli `batch` işlevi bulunmadığı için hiçbir akış tamamlanmadı. Yalnız arama sırasını düzelterek `eksen/axis.py` seçildi. Başarılı iki koşunun [betiği](longrun.py) ve ölçütleri aynı. Hızlandırılmış hesabı olay, faz ve vektör durumuna göre NumPy ile kontrol ettik. Özetler, örnek sayıları ve en kötü karelerin seçimi yeniden doğrulandı.

Python 3, NumPy ve g++ 14 ile Odak klasöründe çalıştırıldı. İki CPU işçisiyle geçen süre Echo için 4 dakika 1 saniye, Residual için 4 dakika 25 saniyeydi. Bunlar test süreleridir.

```sh
python3 -B longrun.py --candidate echomodel.py --out evidence/longrun.json --jobs 2
python3 -B longrun.py --candidate residualmodel.py --out evidence/longrun_residual.json --jobs 2
```

Kaynak özetleri sonuç dosyalarında. Residual ayrıca Echo'yu ve `evidence/residualweights.json` dosyasını kullanıyor. İki ek bağımlılığın SHA-256 özetleri sırasıyla `ffa088f3aca04f97a8e6f420b47f2e0008b7558df284e886e2d3f46778124c7e` ve `46ad769d946eed0205a57497974e6f2f62d1b163b8c582c8a653c028ed227a5c`.
