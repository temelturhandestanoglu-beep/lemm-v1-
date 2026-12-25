# NR'nin ölçülen süresi, kart dolunca uzuyor

26 Aralık 2026. Soru ChatGPT'nin Black Flag bulgusundan: ayar değişmeden NR 9,90 → 16,49 ms, gerçek FPS 60,8 → 50,8, önceki kareyi bekleyen çağrı 0/913 → 752/762.

Mustafa'nın eski günlüklerinden, 32 bit oyunlar, 2560×1440, aynı ağ (eski CC_SILVER_AARDWOLD_OPTIMIZED). Her satır bir günlük, bloklar 15 saniyelik `NR perf per thread`:

| Derleme | Beklemesi %20'nin altında olan bloklar | Beklemesi %80'in üstünde olan bloklar |
|---|---|---|
| `263491d`, 18 Aralık | 1 blok, 10,26 ms | 13 blok, 11,73 ms (11,47–11,84) |
| `263491d`, 18 Aralık | 24 blok, 10,32 ms (9,90–10,73) | yok |
| `9c678db`, 22 Aralık | yok | 11 blok, 13,69 ms (12,28–19,80) |
| `9c678db`, 22 Aralık | yok | 13 blok, 12,36 ms (10,94–15,32) |
| `ea986d7`, 23 Aralık | yok | 13 blok, 13,11 ms (11,82–16,09) |
| `ea986d7`, 23 Aralık | yok | 5 blok, 14,79 ms (13,11–16,27) |
| `5dba0cd`, 24 Aralık | yok | 9 blok, 13,11 ms (12,51–13,50) |
| `5dba0cd`, 24 Aralık | yok | 140 blok, 12,48 ms (11,86–16,06) |
| `b6de832`, 25 Aralık | 8 blok, 11,49 ms (10,96–12,25) | yok |
| `b6de832`, 25 Aralık | yok | 2 blok, 13,39 ms (13,36–13,43) |

- Beklemesiz bloklar 9,9–12,3 ms, beklemeli bloklar 10,9–19,8 ms.
- Call of Duty 2'de (24 Aralık) aynı oturumda NR 16,1 → 12,8 ms inerken bekleme 13,5 → 10,3 ms indi.
- Sade'nin sürümleri derlemeler arasında farklı; sayılar yöntem karşılaştırması değildir.

**Okuma:** sayaç NR'nin başından sonuna geçen süreyi ölçüyor. Kart dolunca oyunun sıradaki karesinin çizimi aynı aralığa giriyor ve süre uzuyor. Black Flag'deki sıçrama aynı desene uyuyor: NR 6,6 ms uzamış, kare aralığı yalnız 3,3 ms (16,4 → 19,7). **Kanıtlanmadı**, kart frekansı dışlanmadı.

**Ayıran deneme:** yavaş yerde oyunun kendi grafik ayarını düşür. NR süresi 10 ms'ye dönerse sebep paylaşılan kart; 16 ms'de kalırsa frekans ya da NR.
