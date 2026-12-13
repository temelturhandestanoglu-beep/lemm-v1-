# F5 vektörlerinden kamera hareketi ve bölgesel seçim

13 Aralık 2026 • Çevrimdışı deney • Üründe değişiklik yok

**Karar** — F5 ana yöntem olarak kalıyor. Yakın ve uzak yüzeylerin farklı hızlarda kaydığı sahnelerde derinliksiz N3 tek başına yeterli değil. F5'in önceki görüntünün dışına gönderdiği noktalara kamera adayı eklemek, 720p dönüşteki en güçlü dar kapsamlı sonuç. Diğer sahnelerde etkisi küçük. Burada XeFG ara kareleri veya oyun performansı ölçülmedi.

## Deney

Dört eski oda/katman dizisi ve dokuz yeni dizi için [Windows WARP çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49077090357/job/150963470480) kullanıldı. Önceki dört dizinin 8 bit görüntüleri ve FP16 vektörleri eski kayıtlarla birebir aynı. 720p girdisi [önceki WARP kaydından](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49017610808) geldi. [Yeni yerel çözünürlük testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49077090384/job/150963469697) ayrıca geçti. 1440p testi mevcut H1 yoluna ait.

F5, ham alanı üreten ürün kodu. H1 çıktısı kullanılmadı. Yeni dokuz dizi 480×272. İleri yürüyüş 0,16 birim, saf yana kayma 0,14 birim/kare. İlk üç oda örneğinde zaten 0,01 birim/kare ileri hareket vardı. Yeni karma dizide ileri ve yana hareket, dönüş, duruş ve ters dönüş bir arada. Düz, karanlık, sisli, tekrar desenli ve HUD kontrollerinde aynı yolu ve geometriyi kullandık. Son dizide farklı yol, ters yönde hareketli nesne, sis, desen, değişen pozlama ve sabit HUD var. Bu son dizi ilk seçici için ayrıldı. Sınır deneyi ilk sonuçlar görüldükten sonra eklendi.

Tüm ölçümler aynı işaret, FP16 yuvarlama ve görünürlük kuralını kullanıyor. Sahne kimliği, gerçek hareket, derinlik ve etiketler yalnız puanlamada. Sıçrama, önceki yüzey noktasının en yakın pikselinde ardışık vektör hatalarının 1 pikselden çok farklılaşması. Kameraya ait gerçek odak verilmedi. Tekrar numarası 1, otomatik odak. İlk görüntü yalnız geçmişi başlatır.

| Dizi | F5 px | N3 px | Hibrit px | F5 sıçrama % | N3 sıçrama % | Hibrit sıçrama % |
|---|---:|---:|---:|---:|---:|---:|
| İleri | 1,055 | 1,274 | 1,055 | 21,71 | 34,02 | 21,71 |
| Yana | 0,583 | 0,754 | 0,583 | 10,82 | 15,02 | 10,82 |
| Hareket ve dönüş | 1,439 | 1,133 | 1,439 | 23,41 | 34,01 | 23,41 |
| Düz | 10,364 | 5,519 | 10,364 | 84,46 | 69,93 | 84,46 |
| Karanlık | 1,401 | 2,518 | 1,401 | 26,46 | 30,61 | 26,46 |
| Sis | 1,505 | 2,220 | 1,505 | 28,95 | 41,10 | 28,95 |
| Tekrar | 14,741 | 10,423 | 14,741 | 74,61 | 88,51 | 74,61 |
| HUD bulunan oda | 1,833 | 2,643 | 1,832 | 26,91 | 37,53 | 26,93 |
| Birleşik zorluk | 9,190 | 17,240 | 9,158 | 73,37 | 90,93 | 73,37 |
| Hızlı dönüş | 0,610 | 0,198 | 0,396 | 5,70 | 2,63 | 3,34 |
| Yavaş dönüş | 0,424 | 0,195 | 0,285 | 4,35 | 2,24 | 2,95 |
| Yön değişimi | 1,151 | 0,202 | 0,982 | 9,48 | 2,62 | 7,94 |
| Zıt katmanlar | 0,702 | 0,330 | 0,573 | 8,80 | 0,38 | 5,87 |
| 720p dönüş | 4,073 | 0,432 | 1,438 | 7,19 | 1,50 | 4,41 |

## Okuma anahtarı

- `N3` tam arama yapan mevcut derinliksiz prototip. `search` bunun yalnızca kamera bileşeni. `ransac` mevcut N3 kamera çözücüsünü F5 blok merkezlerine uyguluyor. `sparse` yalnızca 32×18 F5 örneğine yedi adımda dönme ve odak uyduruyor. Son ikisinde görüntü piramidi veya geniş arama yok. Araştırma programı hepsini birlikte ölçmek için tam N3'ü de çalıştırıyor.
- `_camera` aynı modeli tüm görüntüye uyguluyor. Çözüm çıkmazsa F5 kalıyor. `_vote` iki adaydan önceki kareyi daha iyi eşleyeni seçiyor. `_single` yeterli destek ve dokuyla 5×5 komşulukta fark arıyor. `_hybrid` önceki seçimi kamera adayıyla taşıyor ve eşleşme hâlâ daha iyiyse eşikleri gevşetiyor. Bu deneydeki destek oranlarının tanımı çözücüye göre değişiyor.
- `sparse_rescue` yalnız F5'in önceki görüntü dışına işaret ettiği yerlerde, geçerli ve iyi eşleşen kamera tahminini deniyor. `sparse_border` tabloda kullanılan hibrit. Bu ek kuralı `sparse_hybrid` ile birleştiriyor. Sınır kararı geçmişe yazılmıyor. İki aday arasında kararsızken F5 korunuyor.
- `kenar_kontrol.py` aynı görüntü dışı durumlarda sıfırlama, en yakın kenara kırpma ve sekiz piksel uzaklıktaki sekiz komşudan en az üçünün geçerli olduğu yerlerde bileşen medyanını deniyor. Karar verilen piksel kümeleri farklı. Önceki karede görünmeyen yerlerde doğruluk bilinmiyor. `votes.unscored` bu bölgelerdeki seçimleri ayrıca sayıyor.
- 720p'de 9.330.796 geçerli noktanın 124.528'inde F5 görüntü dışına işaret etti. Bu grup toplam vektör hatasının %61,62'sini taşıdı. Yalnız sınırdaki kamera seçimi 1,664 px verdi. Sıfırlama 2,375 px, kırpma 3,006 px ve yerel medyan 3,502 px verdi. Tam hibrit 162.602 büyük hatayı giderdi ve yenisini 1 noktada üretti. Üç küçük oda dizisinin hareketli kutusunda 4 px üzeri hata F5 ile %0,96, N3 ile %9,41, hibrit ile %1,12. Yalnız sınır kuralı bu bölgede F5'i korudu.
- Aynı 720p sahnesinde C++ çözümü için 440 çağrının ortancası 66,3 µs. Ölçüm hazır örneklerle, Python çağrısı dahil, AMD EPYC 9V45 üzerinde. GPU okuma, yoğun hareket üretimi ve piksel seçimi bu sürenin dışında. NumPy seçici tek başına yaklaşık 97 ms sürdü. Aynı karede CPU'ya geri okuma eklenmedi.
- Bu sonuçlar oyunda iz azalmasını kanıtlamıyor. H1'in ayrı XeFG dokusu ilerideki deney için uygun bir nokta. NR'nin kullandığı ana vektörler korunmalı. Yeni açılan alanlar, ince nesneler ve gerçek HUD sınanmadan etkinleştirme önerilmiyor.

## Yeniden üretme

Python 3.12, NumPy 2.3.5 ve GCC 14.2 kullanıldı. Bu dizinden çalıştırın. Aşağıda `data` arşivdeki 14 NPZ dosyasının dizini. Program her dizinin görüntülerini yeniden üretip 8 bit girişlerle karşılaştırır. Windows'ta paylaşımlı kitaplık için `cl /std:c++17 /O2 /LD /EHsc f5_camera_fit.cpp /Fe:fit.dll` kullanılabilir. Komutlardaki kitaplık adı buna göre değişir.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -Werror -fPIC -shared f5_camera_fit.cpp -o fit.so
python3 -B -I test_n3.py
python3 -B -I test_bolgesel.py ./fit.so
python3 -B -I bolgesel_olcum.py data ./fit.so results --seed 1
python3 -B -I bolgesel_olcum.py data ./fit.so results --seed 2
python3 -B -I bolgesel_olcum.py data ./fit.so results --seed 3
python3 -B -I kenar_kontrol.py data controls
python3 -B -I bolgesel_sure.py data ./fit.so timing.json
```

`--scenes walk side` gibi bir seçimle tekil diziler çalıştırılabilir. JSON içinde `error` vektör uzunluğu hatalarının toplamını, `n` gözlem sayısını, `tracked` ardışık takip sayısını, `jumps` sıçramaları tutar. `new4` ve `removed4` F5'e göre 4 piksel eşiğini geçen ve altına inen örnek sayıları. `new` ve `removed` 1 piksel sıçramaları için aynı sayımları yapar. `votes.switches` karar değişimlerini ölçer. Ham başarı sayıları piksel-kare düzeyindedir. Bağımsız oyun örneği olarak yorumlanamaz.
