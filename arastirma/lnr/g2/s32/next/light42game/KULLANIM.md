# R42 canlı oyun karşılaştırması

Açık geliştirme tanısı. Dokuz eşlenik an, üç bölüm ve model başına aynı girişler kullanıldı. Bu çalışma model seçimi, eğitim, kör kabul, hız veya fiziksel ekran kartı kanıtı sunmaz.

## Tasarım ve kimlik

`compare42.py` önceki dokuz çiftli deneyi ve bölge hesabını SHA-256 ile sabitler. Geçici çalışma dizininde R42 v14 için ayrı oyun ve CPU ikilisi hazırlanır. R32 ile R39 v13 için dışa aktarılan CPU kodunun ve model başlıklarının bire bir eşleşmesi denetlenir. Bu iki aday kendi ağırlıklarıyla ayrı v13 CPU ikilisini kullanır. S32 ve G32 aynı tam karede G2 CPU’suyla çalışır. Oyun içinde çalışan model yalnızca R42’dir. Ağırlıklar ve model işleme kodu değişmedi.

Özel Xvfb, Mesa llvmpipe, çevrimdışı ve sessiz Neverball, 320×180. `client.exclusive` kilidi tüm oyun çekimi boyunca tutuldu. Easy, fence ve maze bölümlerinde rota 2 ile hareket sürerken 18, 34 ve 52. oyun kareleri seçildi. HUD öncesi X için ikinci yönlü lamba GL_LIGHT1 kapatıldı. Eş boy iki lambalı N ile yalnız ışık değişir. 640×360 boyutunda L tek lambalı, T ve U iki lambalı çizimlerdir. sRGB8 değerleri doğrusal uzaya açıldı ve her 2×2 blok ortalandı. Tek ışıklı X ile aynı aydınlatmadaki **örnekleme hedefi L’dir**. T hem aydınlatmayı hem örneklemeyi değiştirir. Deney oyunun ikinci lambasının etkisini sınar. Gerçek dünya ışınımı veya uzaktaki belirli bir fiziksel ipucunu tek başına ölçemez.

Hatalar doğrusal RGB ortalama mutlak farkıdır. Her kare ve her bölüm eşit ağırlıklıdır. Işık değişim hatası çıktı−X ile T−L arasındadır. İç bölge için en yüksek mutlak renk bileşeninde |T−L|≥0,01 ve hem |T−N| hem |L−X|≤0,01. Işık etkisi gözlenmeyen bölgede N=X ve T=L. Bu iki maske bütün görüntüyü kapsamak zorunda değildir.

## Bulgular

**İki ışıklı hedeflerde R42 daha düşük tam kare hatası verdi. Tek ışıklı L hedefinde hata arttı.** R42, T için X’e kıyasla %4,52, R39’a kıyasla %2,63 ve R32’ye kıyasla %1,86 daha düşük hata gösterdi. Eş boy N için bu oranlar sırasıyla %4,92, %3,10 ve %3,54. R42 hem T hem de N’de dokuz anın tamamında X’i ve R39’u geçti. R32’ye kıyasla T’de yedi, N’de sekiz karede daha düşük hata verdi. Işık değişim hatası X’e göre %4,98 azaldı.

Aynı aydınlatmadaki L hatası R39’a göre %14,71 ve X’e göre %39,10 arttı. R42 bu hedefte dokuz anın tamamında her ikisinden daha yüksek hata verdi. Hedefin hangi ışık durumunu temsil ettiği sonucu değiştiriyor.

Önceden seçilen iç bölge piksellerin ortalama %42,69’u. R42’nin mutlak düzeltmesinin %84,44’ü burada, %9,93’ü ışık etkisi gözlenmeyen alanda. İkinci alan piksellerin %52,21’i. R39’un bu alandaki düzeltme payı %16,81. Fakat bölgenin mutlak T hatası R42 ve R39 için çok yakın. Düzeltme payının düşmesi, tek başına bu alanda hata azalması göstermiyor. S32, iç bölgede T için en düşük hatayı verirken aynı hedefte tam karede en yüksek hatayı verdi.

### Tam kare

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,01685496 | 0,02023471 | 0,00465598 | 0,01684551 |
| S32 | 0,03585800 | 0,03755894 | 0,02959405 | 0,03567833 |
| G32 | 0,01701318 | 0,01986030 | 0,00786438 | 0,01696140 |
| R32 | 0,01661295 | 0,01968695 | 0,00631236 | 0,01658404 |
| R39 | 0,01653746 | 0,01984322 | 0,00564560 | 0,01652137 |
| R42 | 0,01602490 | 0,01932046 | 0,00647632 | 0,01600600 |

### Kararlı iç bölge

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,02843635 | 0,02843623 | 0,00059843 | 0,02843235 |
| S32 | 0,02411601 | 0,02409132 | 0,01149258 | 0,02410246 |
| G32 | 0,02625284 | 0,02623313 | 0,00659697 | 0,02624073 |
| R32 | 0,02659624 | 0,02661131 | 0,00366641 | 0,02659403 |
| R39 | 0,02728337 | 0,02730234 | 0,00261050 | 0,02728153 |
| R42 | 0,02605522 | 0,02604990 | 0,00460745 | 0,02604706 |

### Işıktan etkilenmeyen alan

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,00000000 | 0,00292513 | 0,00292513 | 0,00000000 |
| S32 | 0,04137698 | 0,04108223 | 0,04108223 | 0,04137698 |
| G32 | 0,00216654 | 0,00416966 | 0,00416966 | 0,00216654 |
| R32 | 0,00123519 | 0,00359698 | 0,00359698 | 0,00123519 |
| R39 | 0,00040332 | 0,00318742 | 0,00318742 | 0,00040332 |
| R42 | 0,00040339 | 0,00318746 | 0,00318746 | 0,00040339 |

## Eşlik ve ortam

Dokuz çiftin tamamında kamera, fizik adımı ve sahne zamanı aynı tutuldu. Toplam 54 yeniden çizimde arka tampon ve FBO alfa derinliği eşleşti. X, tek ışıklı eş boy tekrarları D ve E ile dönüşteki B bayt bayt aynı RGBA verdi. T ile U da bire bir eşleşti. Y alfası korundu. HUD ölçümden sonra çizildi.

R42 oyun çıktısı ile R42 CPU arasında 1.555.200 RGB8 bileşeninin yalnız birinde bir kod fark görüldü. Diğerleri aynıydı. Tek kodun doğrusal farkı 0,009’dan küçük olduğu için tam kare ortalama hatasına olası katkı 0,000000006’dan küçük.

## Tekrar

Yerel SDK, kayıtlı modeller, önceki iki protokol ve yeni bir çıktı adı gerekir. G2 kökünden ilk komut dokuz kanıt ve hata durumu testini yürütür. İkinci komut ayrı bir özel Xvfb oturumu açar. Oyun çekimi ortak kilit içindedir, CPU analizi kilit bırakıldıktan sonra çalışır. Geçici kareler ve ikililer işlem sonunda kaldırılır. Zamanlamadaki yük kamerayı ayrı koşularda değiştirebilir. Yalnız aynı an içindeki görüntüler eşleniktir.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/light42game/test_compare42.py
../.work/fresh/bin/python3 s32/next/light42game/compare42.py .work/lumen/light42game/new-light42.json
```
