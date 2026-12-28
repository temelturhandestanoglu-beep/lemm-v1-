# #503 doku erişimi ve erken çıkışlar

`python3 -IB tests/lab222/ghost_traffic.py` Linux’ta PATH üzerindeki Slang 2026.19 ve g++ ile çalışır. `d0cff78` ve adayın özgün HLSL programları CPU için C++’a çevrilir. Yalnız geçici C++ çıktısında koşullar, UV hesapları ve dönüş yolları sayılır. Doku arayüzü her `Load` ve yazma adresini izler. ASan ve UBSan ile 27 karede 217.728 ham renk ve 159.999 paketli kılavuz pikseli birebir eşleşti. Test, WARP sahnesinin hareket veya derinlik yüzeyi eksik iki karesini atlar ve dört özel kare ekler. Model yerine aynı sentetik FP16 sonuç iki programa verilir.

## Bölge başına erişimler

İlk kare ve ikinci karedeki dört ayrık bölge aşağıda. 131×47 etkin alan 144×56 dokuya yazılıyor. İkinci karede kamera 4 piksel ilerlerken kutu sabit kalıyor. Son satır tüm denemenin etkin alan dışıdır. Okuma sayıları iki sürümde eşit. Koşullar yalnızca `guide503`, `age503` ve `ReduceGhost503` gövdelerindeki C++ if değerlendirmeleridir.

| Bölge | Piksel | NR | Derinlik | Hareket | Önceki kılavuz | Özgün renk | Koşul eski → yeni |
|---|---:|---:|---:|---:|---:|---:|---:|
| İlk kare | 6.157 | 6.157 | 6.157 | 6.157 | 0 | 0 | 80.041 → 86.198 |
| Sabit kutu | 1.504 | 1.504 | 1.504 | 1.504 | 1.504 | 0 | 27.072 → 28.576 |
| Hareketli kesintisiz alan | 4.277 | 4.277 | 4.277 | 4.277 | 4.277 | 0 | 76.986 → 81.263 |
| Sol kenar | 188 | 188 | 188 | 188 | 0 | 0 | 2.632 → 2.820 |
| Sağda yeni açılan şerit | 188 | 188 | 564 | 564 | 252 | 188 | 7.648 → 8.212 |
| 27 karenin dış alanı | 57.729 | 57.729 | 0 | 0 | 0 | 0 | 173.187 → 173.187 |

Yeni açılan şeritte 188 uç ve 188 orta nokta okuması var. 64 ek tanık okundu. 188 pikselin tamamı yaş 4 ile başladı. Sabit ve hareketli kontrol alanlarında yeni iz algılanmadı. İlk kare geçmiş okumadan sonraki kare için 6.157 kılavuz yazdı. Dış alanda yalnızca özgün NR cevabı kopyalandı.

## Tüm dizi

- 191.168 derinlik ve 190.980 hareket okuması yapıldı. Bunlar 21.431 uç ve 9.738 orta nokta derinlik örneğini içeriyor. Önceki kılavuz 117.720 kez okundu. Bunun 4.578’i ek tanık. Özgün renk yalnız yaş pozitifken 18.015 kez okundu.
- `age503` içinde 35.902 geçmişsiz, 10.814 sınır dışı, 92 boş geçmiş, 89.949 aynı yüzey çıkışı görüldü. 1.717 geçersiz uç, 11.646 uç uyuşmazlığı, 47 geçersiz orta nokta, 47 düzlem ve 799 tanık reddi var. 8.845 yeni yaş başladı. Dış alan ve 141 geçersiz ilk örnekte bu işlev çağrılmadı.
- UV hesapları eş boyutlu ana dizide 117.349 → 0, dört ek karede 36.237 → 0, ölçekli dizide 37.582 → 37.582. Toplam 191.168 → 37.582. Karşılığında her geçerli konumda bir ortak boyut koşulu var. C++ koşulları 3.161.690 → 3.352.858.
- Her iki sürümde renk dokusunun tamamı ve etkin kılavuz alanı yazıldı. RGBA16F ve R32G32_UINT için sekiz, R32_FLOAT ve RG16F için dört bayt üzerinden mantıksal toplam 4.356.296 bayt okuma ve 3.021.816 bayt yazma. Bu sayılar önbelleği, fiziksel bellek trafiğini, GPU dal ayrışmasını veya FPS kazancını ölçmez.
