# R52 canlı ışık tanısı

Dokuz an, önceki açık karşılaştırmanın bölüm ve oyun kareleriyle eşleşen yeni Neverball oturumlarından geldi. Yalnız R52 canlı çalıştı. Sabit X üzerinde R42, R49, R51, R52, S32 ve G32 için ayrı C++ CPU çıktıları alındı. Önceki oturumlarla görüş açısının birebir eşleşmesi beklenmez. Ortak ölçüm kilidi altında özel ve çevrimdışı Xvfb, Mesa llvmpipe ve sessiz oyun kullanıldı.

X tek, N çift ışıkla 320×180 çizim. L ile T aynı anın 640×360 tek ve çift ışıklı çizimlerinden doğrusal RGB'de 2×2 ortalama alıyor. Rota 2, her bölümde oyun kareleri 18, 34, 52. İç alan en büyük kanal farkıyla |T−L| ≥ 0,01, |L−X| ≤ 0,01 ve |T−N| ≤ 0,01. Etkisiz alanda X=N ve T=L. Işık değişimi hatası, çıktı−X ile T−L farklarının mutlak ortalaması. Bölüm ve kareler eşit ağırlıklıdır.

## Ölçer kararları

R49, R51 ve R52 tek ölçeri paylaşır. Dört adayda film kolu aynı. R42 ile R49 doğrudan uzmanı da paylaşır. 0 film, 1 doğrudan uzman. Arada iki uzman karışır. ΔT aynı X üzerinde R52 CPU ile R49 arasındaki T hatası farkı.

| Bölüm | Kare | R42 ham | R42 sınırlı | R49/51/52 ham | R49/51/52 sınırlı | ΔT |
|---|---:|---:|---:|---:|---:|---:|
| easy | 18 | -1,451799 | 0,000000 | -1,205093 | 0,000000 | 0,00000000 |
| easy | 34 | -1,135407 | 0,000000 | -0,887980 | 0,000000 | 0,00000000 |
| easy | 52 | -1,511546 | 0,000000 | -1,224187 | 0,000000 | 0,00000000 |
| fence | 18 | -0,930022 | 0,000000 | -0,649201 | 0,000000 | 0,00000000 |
| fence | 34 | -0,326862 | 0,000000 | -0,035974 | 0,000000 | 0,00000000 |
| fence | 52 | -0,403992 | 0,000000 | -0,099091 | 0,000000 | 0,00000000 |
| maze | 18 | -1,997924 | 0,000000 | -2,419230 | 0,000000 | 0,00000000 |
| maze | 34 | -1,373844 | 0,000000 | -1,592647 | 0,000000 | 0,00000000 |
| maze | 52 | -1,412721 | 0,000000 | -1,630601 | 0,000000 | 0,00000000 |

## Doğrusal RGB ortalama mutlak hataları

| Çıktı | N | T | L | Işık değişimi | İç bölge T | Etkisiz bölge T |
|---|---:|---:|---:|---:|---:|---:|
| X | 0,01947424 | 0,02267069 | 0,00454667 | 0,01942883 | 0,02948955 | 0,00329749 |
| S32 | 0,03799124 | 0,03950133 | 0,02861773 | 0,03776629 | 0,02554844 | 0,04235262 |
| G32 | 0,01943645 | 0,02211456 | 0,00795594 | 0,01935147 | 0,02723536 | 0,00463061 |
| R42 | 0,01856396 | 0,02167231 | 0,00632832 | 0,01851101 | 0,02723559 | 0,00350216 |
| R49 | 0,01856396 | 0,02167231 | 0,00632832 | 0,01851101 | 0,02723559 | 0,00350216 |
| R51 | 0,01856396 | 0,02167231 | 0,00632832 | 0,01851101 | 0,02723559 | 0,00350216 |
| R52 CPU | 0,01856396 | 0,02167231 | 0,00632832 | 0,01851101 | 0,02723559 | 0,00350216 |
| R52 canlı | 0,01856395 | 0,02167231 | 0,00632832 | 0,01851100 | 0,02723558 | 0,00350216 |

Dokuz anda X/D/E/B ve T/U tam RGBA eşliği doğrulandı. Ölçerin ham ve sınırlı değerlerini veren ek C++ gözlemcisi, 36/36 sınamada özgün CPU ile aynı FP32 baytlarını üretti. Canlı R52 ve CPU arasında 1.555.200 RGB8 bileşeninden 3 tanesinde bir kod farkı görüldü.

**Dokuz anda da ölçer yalnız film uzmanını seçti.** Dört adayın FP32 ve RGB8 CPU çıktıları her girdide birebir aynı kaldı. Sıfıra en yakın R49 ölçer değeri Fence 34'te −0,035974. Yeniden eğitilen doğrudan uzmanların açık oyunda performansını bu dokuz gözlem belirleyemiyor. İki ışıklı T ve N hataları X'e göre azaldı. Aynı ışıkta örnekleme hedefi L ile etkisiz bölgede T hataları arttı.

## Tekrar

G2 kökünde, yerel SDK ve Xvfb erişimi olan Linux ortamında çalışır. İlk komut kayıtlı sonucu bellekte denetler. İkinci komutla yeni oyun oturumu oluşturulur. Yeni dosya adı gerekir. Karşılaştırma betiği ham oyun görüntülerini ve geçici derlemeyi çalışmanın sonunda temizler.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS=1 MESA_SHADER_CACHE_DISABLE=true
../.work/fresh/bin/python3 -B s32/next/light52game/test_compare52.py
../.work/fresh/bin/python3 -B s32/next/light52game/compare52.py .work/lumen/light52game/new-light52.json
```

Dokuz test kimlikleri, bileşen sabitliğini, kapı ve CPU eşleşmelerini, hatalı veya eksik kayıtların reddini kapsar. Sonuç açık geliştirme tanısıdır. Oyun hızı ve kör kabul bu çalışmanın kapsamı dışındadır.
