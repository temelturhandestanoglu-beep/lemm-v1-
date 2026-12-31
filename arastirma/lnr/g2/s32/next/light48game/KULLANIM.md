# R48 ve film kolu

Açık geliştirme tanısı, kör kabul oyu yoktur. SHA-256 ile sabitlenen `light46game` protokolü üç v14 ağırlık kümesiyle çalıştırıldı. R48 canlı. X, R42, R47 ve R48’in CPU çıktıları aynı dokuz HUD öncesi girdi üzerinde karşılaştırıldı. Doğrudan kol ile karışım ölçerinin ağırlıkları ortak, film kolu ağırlıkları farklı.

Özel ölçüm kilidi, çevrimdışı Neverball, Xvfb ve llvmpipe. Easy, fence ve maze bölümlerinde rota 2’nin 18, 34 ve 52. kareleri, 320×180. X tek lamba, N eş boy iki lamba. Tek lambalı L ve iki lambalı T, 640×360 çizimlerin doğrusal uzaydaki 2×2 ortalamalarıdır. X ile aynı aydınlatmada örnekleme hedefi L’dir.

## Doğrusal RGB ortalama mutlak hatası

| Çıktı | N | T | L | Işık değişim hatası | T iç bölge | T etkisiz alan | N etkisiz alan |
|---|---:|---:|---:|---:|---:|---:|---:|
| X | 0,01766114 | 0,02094531 | 0,00477681 | 0,01761846 | 0,03122094 | 0,00293530 | 0,00000000 |
| R42 | 0,01685366 | 0,02005651 | 0,00652063 | 0,01680373 | 0,02896374 | 0,00319664 | 0,00040059 |
| R47 | 0,01660714 | 0,01946632 | 0,00788718 | 0,01654580 | 0,02725802 | 0,00362634 | 0,00147980 |
| R48 CPU | 0,01669868 | 0,01952016 | 0,00806686 | 0,01663597 | 0,02727968 | 0,00370601 | 0,00162964 |
| R48 canlı | 0,01669868 | 0,01952015 | 0,00806686 | 0,01663597 | 0,02727967 | 0,00370601 | 0,00162964 |

Işık değişim hatası, çıktı−X ile T−L arasındadır. İç bölge önceden belirlenen ışığa duyarlı kararlı alandır. Etkisiz alanda N=X ve T=L. Her bölüm ve kare eşit ağırlıklı.


**R48 koruma cezası, bu oyunda ışık değişimi ölçülmeyen alanı daha iyi korumadı.** Bu alan ortalama %52,21. R48 için burada N hatası R47’ye göre %10,13 daha yüksek. R48’in tam kare T, N ve L hataları da dokuz anın her birinde R47’den yüksek.

R47, X’e kıyasla T’de %7,06 ve N’de %5,97 daha düşük, L’de %65,11 daha yüksek hata verdi. R42’ye göre T hatası dokuz anın tamamında azaldı. N ortalaması %1,46 azalsa da dokuz anın yalnız üçünde düştü. R48 ise X’e göre T’de %6,80 ve N’de %5,45 daha düşük, L’de %68,88 daha yüksek hata verdi. Tam karedeki ışık kazanımı, aynı ışık altındaki örnekleme hatasını telafi eden bir kabul ölçütü sayılmadı.

Dokuz çiftte RGBA eşliği ve 54 yeniden çizimin alfa depolama uyumu doğrulandı. Ham karışım değeri −2,154 ile −0,945 arasındaydı. 27 CPU hesabında sınırlı katsayı sıfırdı, yalnız film kolu çalıştı. Ölçer gözlemi eklenen CPU ve özgün CPU bire bir aynı sonuçları verdi. Her X üzerinde üç farklı FP32 ve üç farklı RGB8 çıktı özeti var. R48 canlı ve CPU arasında 1.555.200 renk bileşeninin yedisinde bir kod fark görüldü.

G2 kökünde yerel SDK ve üç model hazırken bu altı testi ve ayrı bir ölçümü çalıştırabilirsiniz. Ham görüntüler geçici kopyayla birlikte işlem sonunda kaldırılır.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/light48game/test_compare48.py
../.work/fresh/bin/python3 s32/next/light48game/compare48.py .work/lumen/light48game/new-light48.json
```
