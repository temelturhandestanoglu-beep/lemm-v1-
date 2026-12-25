# 2.1.19 · Hayalet izi sınavı

**Karar — seçenek çıkarıldı.** İlk denemede perde ve gece sahnelerinde iz arttı.
Depo sahibi [erken test paketini](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51826918741/artifacts/17867391678)
beğendi ve seçeneğin çıkarılmasını istedi. İkinci adayın sınavı bu kararla
durduruldu. Üçüncü aday denenmedi. [Ön kayıt ve sınırlar](ON-KAYIT.md).

Hazır kaldırma yamasıyla menü yazıları, ayar anahtarı, motor yolu, iki program ve
yalnız bu seçeneğe ait sınama kaldırıldı. İki hızlı ağın 232 dosyası kaldı.
Temiz kurulumda NR dizini 2.092 + 232 = 2.324 dosya. Kaldırılan özelliğin
programları ve ayarı için pakette yokluk denetimi var. Altı GLSL programı
yeniden derlendi. Dört sabit programın SHA-256 değeri 2.1.18 ile, iki siyah
düzeyi düzeltmesininki onaylanan 2.1.19 özetleriyle aynı.

## İlk aday ve zorunlu Sade sınırları

Gerçek standart CC_SILVER_AARDWOLD modeli, 640×384, FP16 çalışma yüzeyi,
derinliksiz yazılımsal Vulkan. On sahnede onar kare. Karşılaştırma aynı modelin
kendi Gerçek 2 çıktısıyla yapıldı. Kayıp kaynaklar için önceden kaydedilen ikame
görüntüler kullanıldı. Bunlar oyunda ölçülen değerler değildir.

| Güç | İz seçeneği | Kenar izi | Açık duvar | Kask arkası ton | Titreme | İnce ayrıntı | Renk ΔE |
|---|---|---:|---:|---:|---:|---:|---:|
| 2,00 | Kapalı | 1,557 | 0,134 | 0,672 | 0,590 | 1,017 | 1,271 |
| 2,00 | Açık | 1,585 | 0,129 | 1,126 | 0,594 | 1,017 | 1,270 |
| 3,00 | Kapalı | 1,615 | 0,140 | 0,748 | 0,621 | 1,019 | 1,525 |
| 3,00 | Açık | 1,646 | 0,121 | 1,048 | 0,630 | 1,019 | 1,516 |
| 3,00 | Üst sınır | 2,836 | 1,000 | 1,351 | | | |

Üç sınır geçti. Açık duvar izi düştü. Ortalama kenar izi ve kask arkasındaki
ton farkı arttı. Bu üç ölçü tek başına seçeneğin başarılı olduğunu göstermez.
Titreme hareketle hizalanmış hatanın değişimi, ayrıntı Gerçek 2'ye oran,
renk Lab uzaklığıdır. Karakterli ve karaktersiz eşlerden hesaplanan iz sınavı
ayrı değerlendirilir.

## Yeni sekiz sahne ve tamamlanan altı gerileme sahnesi

İlk sekiz satır çifti yeni sınav, kalan altı çift h2 gerilemesidir. Her değer
karakterli ve karaktersiz çizimlerden gelir. İlk değer yayımlanan Sade, ikincisi
ilk aday. Pay yüzde, basamak kod cinsindendir. Etkin sahneler üçer kez ölçüldü.
Tek tekrarlı satırlarda aday, düzeltmesi zorla engellenen programla birebir
aynıydı. Bu satırlardaki ham farklar kurala göre seçeneğin etkisi sayılmadı.

| Sahne | Güç | Tekrar | İz payı (%) kapalı → açık | Basamak kapalı → açık | En yüksek titreme oranı | Duvar / figür ayrıntısı | Uzak / boş ton farkı |
|---|---:|---:|---:|---:|---:|---:|---:|
| y-buz | 2,00 | 3 | 20,0919 → 19,9156 | 1,1569 → 1,1551 | 1,0022 | 1,0002 / 0,9880 | 0,0155 / 0,0052 |
| y-buz | 3,00 | 3 | 23,8477 → 23,8368 | 1,3249 → 1,3235 | 1,0021 | 1,0001 / 0,9877 | 0,0087 / 0,0009 |
| y-iskele | 2,00 | 1 | 3,1709 → 2,2845 | 0,5105 → 0,5159 | 0,9995 | 0,9987 / 1,0091 | 0,0148 / 0,0375 |
| y-iskele | 3,00 | 1 | 3,6091 → 3,0940 | 0,5501 → 0,5451 | 0,9994 | 0,9984 / 1,0094 | 0,0004 / 0,0255 |
| y-teras | 2,00 | 1 | 9,5104 → 11,1606 | 0,9237 → 0,9703 | 1,0104 | 1,0012 / 1,0133 | 0,1023 / 0,0694 |
| y-teras | 3,00 | 1 | 12,8831 → 15,1847 | 1,0329 → 1,0695 | 1,0117 | 1,0013 / 1,0159 | 0,0960 / 0,0997 |
| y-kirec | 2,00 | 3 | 0,0692 → 0,0000 | 0,2376 → 0,1486 | 1,0007 | 0,9958 / 0,9953 | 0,1178 / 0,0279 |
| y-kirec | 3,00 | 3 | 0,1966 → 0,0000 | 0,2470 → 0,1622 | 1,0015 | 0,9938 / 0,9950 | 0,1422 / 0,0405 |
| y-alci | 2,00 | 3 | 0,0000 → 0,0000 | 0,1346 → 0,0890 | 0,9966 | 0,9945 / 0,9960 | 0,0016 / 0,0042 |
| y-alci | 3,00 | 3 | 0,0000 → 0,0000 | 0,1408 → 0,0997 | 0,9959 | 0,9932 / 0,9956 | 0,0086 / 0,0063 |
| y-sis | 2,00 | 3 | 0,0000 → 0,0000 | 0,1773 → 0,1643 | 0,9987 | 0,9970 / 1,0024 | 0,0737 / 0,0285 |
| y-sis | 3,00 | 3 | 0,0000 → 0,0000 | 0,1978 → 0,1873 | 0,9998 | 0,9951 / 1,0031 | 0,0896 / 0,0382 |
| y-atlas | 2,00 | 3 | 0,0000 → 0,0000 | 0,1957 → 0,1828 | 1,0011 | 0,9979 / 0,9927 | 0,0320 / 0,0032 |
| y-atlas | 3,00 | 3 | 0,0000 → 0,0000 | 0,1950 → 0,1865 | 1,0012 | 0,9962 / 0,9924 | 0,0544 / 0,0098 |
| y-kafes | 2,00 | 1 | 25,7154 → 26,2328 | 1,5938 → 1,7034 | 1,0036 | 0,9938 / 1,0118 | 0,0126 / 0,0506 |
| y-kafes | 3,00 | 1 | 25,9337 → 26,4430 | 1,6763 → 1,7873 | 1,0039 | 0,9934 / 1,0135 | 0,0122 / 0,0543 |
| g-kar | 2,00 | 1 | 21,2715 → 19,4612 | 1,3348 → 1,2974 | 1,0016 | 1,0024 / 0,9972 | 0,0689 / 0,0045 |
| g-kar | 3,00 | 1 | 24,2472 → 21,9522 | 1,4276 → 1,3761 | 1,0019 | 1,0027 / 0,9970 | 0,0940 / 0,0106 |
| g-mermer | 2,00 | 1 | 9,1601 → 7,9502 | 0,7137 → 0,6876 | 1,0015 | 1,0022 / 1,0072 | 0,0265 / 0,0387 |
| g-mermer | 3,00 | 1 | 11,0534 → 9,4947 | 0,8199 → 0,7929 | 1,0007 | 1,0022 / 1,0074 | 0,0335 / 0,0400 |
| g-sponza | 2,00 | 3 | 31,6664 → 30,1343 | 2,5415 → 2,2887 | 1,0014 | 1,0006 / 1,0018 | 0,0939 / 0,0000 |
| g-sponza | 3,00 | 3 | 34,0905 → 32,8540 | 2,6661 → 2,4068 | 1,0031 | 1,0003 / 1,0006 | 0,1287 / 0,0000 |
| g-perde | 2,00 | 3 | 0,9620 → 2,2940 | 0,5106 → 0,5004 | 1,0354 | 0,9965 / 0,9941 | 0,0100 / 0,0047 |
| g-perde | 3,00 | 3 | 1,1090 → 2,5258 | 0,5372 → 0,5388 | 1,0416 | 0,9945 / 0,9929 | 0,0137 / 0,0058 |
| g-gece | 2,00 | 3 | 1,7457 → 2,3323 | 0,3525 → 0,3840 | 1,0001 | 1,0021 / 0,9991 | 0,0132 / 0,0304 |
| g-gece | 3,00 | 3 | 2,6009 → 3,4808 | 0,4045 → 0,4342 | 1,0006 | 1,0014 / 0,9988 | 0,0141 / 0,0430 |
| g-duz | 2,00 | 3 | 0,0000 → 0,0000 | 0,1754 → 0,1214 | 1,0003 | 0,9954 / 1,0021 | 0,0505 / 0,0109 |
| g-duz | 3,00 | 3 | 0,0000 → 0,0000 | 0,1709 → 0,1285 | 1,0004 | 0,9967 / 1,0024 | 0,0502 / 0,0169 |

## Sınırların sonucu

| Ölçü | Sınır | Tamamlanmış sahnelerde sonuç |
|---|---|---|
| İz payı, basamak | +0,2 puan, +0,05 kod | g-perde ve g-gece iki güçte de paydan kaldı. Basamak geçti. |
| Kumaş | İz payı en az yarıya inmeli | y-atlas iki güçte de 0 → 0. Kazanç kanıtlanamadı. g-perde kötüleşti. |
| Titreme | En fazla 1,03 | g-perde iki güçte de kaldı. |
| Ayrıntı | Duvar ve figür en az 0,98 | Geçti. |
| Ton | Uzak ortalama 0,3, tek sahne 0,6, karakter yokken 0,15 kod | Geçti. |
| Üç Sade sınırı | 2,836 / 1,000 / 1,351 | İlk aday ve ikinci aday geçti. |
| Değiştirilmemiş ghost219 | Zor 2 ve uzak 1,5 kod | İki aday da 1,93 ve 1,24 kod ile geçti. |
| Kapalı yol | Korumalı programlarda fark yok | Dört yayımlanmış özet aynı. |

Güç 2,00 için tamamlanan 14 sahnede uzak ton farkı ortalama 0,0452, en çok 0,1178, karaktersiz en çok 0,0694 kod.

Güç 3,00 için tamamlanan 14 sahnede uzak ton farkı ortalama 0,0533, en çok 0,1422, karaktersiz en çok 0,0997 kod.

İkinci adayın üç zorunlu sonucu sırasıyla 1,648 / 0,121 / 1,069.
Yeni sekizli ikinci aday için tamamlanmadı. h4, h5 ve h6 kümeleri de
tamamlanmadı. Eski görüntülerle alınmış sonuçlar bu ölçümlerin yerine
kullanılmadı. Son pakette açılıp kapatılacak deneysel bir ayar yok.
