# R46 ve iki ışık durumu

**Beş v14 modeli dokuz girdinin her birinde bire bir aynı CPU çıktısını üretti.** Hem doğrusal FP32 hem de RGB8 baytlarının SHA-256 özetleri eşleşti. 45 ölçümün tamamında ham karışım katsayısı sıfırın altında kaldı. Sınırlama sonrasında yalnız ortak film kolu etkin oldu. R43 ve R44 doğrudan kolu, R45 ve R46 ölçeri değiştirdi. Bu dokuz karede değişiklikler modeli ayırt etmeye yetmedi.

Açık geliştirme tanısı. Gerçek oyunda yalnız R46 canlıdır. R42–R46, S32 ve G32 CPU sürümlerinin hepsi her anın aynı X girdisini alır. Dört önceki sürümün farklı zamanlardaki canlı görüntüleri karşılaştırılmaz.

Özel, sessiz, çevrimdışı Xvfb ve Mesa llvmpipe kullanıldı. Ortak ölçüm kilidi altında easy, fence ve maze bölümlerinde rota 2’nin 18, 34 ve 52. oyun kareleri alındı. Her an için kamera ve fizik sabit tutularak HUD öncesinde yeniden çizildi. X, GL_LIGHT1 kapalı 320×180 görüntüdür. N iki ışıkla aynı boy. Tek ışıklı L ve iki ışıklı T, sRGB8’den doğrusal uzaya dönüştürülen 640×360 çizimlerin 2×2 ortalamalarıdır. X ile eş aydınlatmada örnekleme hedefi L’dir. Önceki deneyin bölge eşikleri korunur. Kayıtlı ortalamalar bölüm ve kare başına eşit ağırlıktadır.

## Karışım ölçeri

Ölçer tam kareden 32×32 örnek toplar. Tablodaki ham değer [0,1] aralığına sınırlanır. Karışım sıfırda yalnız film kolunu, birde yalnız doğrudan kolu kullanır. Aradaki katsayılar iki kolu doğrusal birleştirir. Katsayılar bağımsız C++ hesabından alınır. Gözlem için iki sayıyı da veren ek CPU kopyasının tam FP32 çıktısı, gözlem eklenmemiş CPU çıktısıyla her model ve karede bayt düzeyinde karşılaştırılır.


| Bölüm | Kare | R42, R43, R44 | R45 | R46 |
|---|---:|---:|---:|---:|
| easy | 18 | -1,3273 → 0,0000 | -1,1593 → 0,0000 | -0,9588 → 0,0000 |
| easy | 34 | -1,1240 → 0,0000 | -0,9039 → 0,0000 | -0,7384 → 0,0000 |
| easy | 52 | -1,2219 → 0,0000 | -1,0049 → 0,0000 | -0,8114 → 0,0000 |
| fence | 18 | -1,2529 → 0,0000 | -1,0323 → 0,0000 | -0,8352 → 0,0000 |
| fence | 34 | -1,2579 → 0,0000 | -1,0455 → 0,0000 | -0,8465 → 0,0000 |
| fence | 52 | -1,0538 → 0,0000 | -0,8266 → 0,0000 | -0,6577 → 0,0000 |
| maze | 18 | -1,8455 → 0,0000 | -2,4742 → 0,0000 | -2,3459 → 0,0000 |
| maze | 34 | -1,2591 → 0,0000 | -1,5987 → 0,0000 | -1,4887 → 0,0000 |
| maze | 52 | -1,2968 → 0,0000 | -1,6461 → 0,0000 | -1,5364 → 0,0000 |

## Doğrusal RGB ortalama mutlak hatası

| Çıktı | N | T | Taa (L) | Işık değişim hatası | T iç bölge | T etkisiz alan |
|---|---:|---:|---:|---:|---:|---:|
| X | 0,01905686 | 0,02250335 | 0,00475599 | 0,01906729 | 0,03144287 | 0,00300469 |
| S32 | 0,03866111 | 0,04046994 | 0,02980194 | 0,03850581 | 0,02733257 | 0,04198643 |
| G32 | 0,01920011 | 0,02210753 | 0,00788782 | 0,01917314 | 0,02924183 | 0,00428051 |
| R42 | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |
| R43 | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |
| R44 | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |
| R45 | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |
| R46 CPU | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |
| R46 canlı | 0,01823207 | 0,02158683 | 0,00653179 | 0,01823172 | 0,02911729 | 0,00325373 |

V14 sonuçları X’e göre T’de %4,07 ve N’de %4,33 daha düşük, aynı lamba altındaki L’de %37,34 daha yüksek hata gösterdi. Işık değişim hatası, çıktı−X ve T−L farklarının karşılaştırmasıdır. 45 gözlemli CPU çıktısının tümü özgün CPU ile bire bir eşleşti. R46 canlı ile R46 CPU arasında 1.555.200 RGB8 bileşeninin üçünde birer kod fark vardı. Bu fark model sıralaması için kullanılmamalıdır. Dokuz anda X/D/E/B ve T/U için tam RGBA eşliği geçti. 54 çizimin her birinde ölçüm tamponunun alfa derinliği arka tamponla eşleşti.

## Tekrar

`compare46.py` sabit `light42game` protokolünü geçici dizinde uyarlar. `lightgame.json` içindeki her karede `checks.meters` alanı [ham, sınırlı] değerlerini, `checks.fp32` ve `checks.rgb8` alanları CPU özetlerini verir. Dokuz birim testi bu kaydı ve ret durumlarını denetler. G2 kökünde yerel SDK ve modellerle yeni ada çalıştırın.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/light46game/test_compare46.py
../.work/fresh/bin/python3 s32/next/light46game/compare46.py .work/lumen/light46game/new-light46.json
```

Ayrı koşularda kamera yolu değişebilir. Özdeşlik aynı anın kendi girdisiyle sınırlıdır. Bu sonuç başka sahnelere genellenemez ve kör kabul sağlamaz.
