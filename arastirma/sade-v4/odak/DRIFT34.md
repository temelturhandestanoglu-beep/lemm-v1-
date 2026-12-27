# Drift · İlk bağımsız sonuç · Pinion 3,00

**Pinion, 12 koşulun 3’ünde dalgalanma ölçütünü geçemedi.** İki ağ, iki duruş zamanı ve üç vektör seçeneğinde iz ve renk hatası ortalamalarının tümü V3’ün altında. Alt ağ erken duruş yolunda doğru vektörle de kayıp var. Kamera dururken oluşan etkiyi bütün kaybın nedeni olarak göstermek için dayanak yok.

[Ön kayıt](DRIFT30.md) · [Tek aday seçimi](SELECT31.md) · [Sabit yöntem listesi](evidence/drift31_methods.json) · [Girdi](evidence/drift31_input.json) · [6.912 kare](evidence/drift31_record.json) · [Puan](evidence/drift31_score.json) · [Ham iz denetimi ve dilimler](evidence/drift31_review.json)

## Ayrılmış sınav

448×256, 24 karelik 6 dizi, her dizinin hareketli ve örtücüsüz görüntüsü, iki vekil ağ ve 12 yöntem. İki ağda 12 koşul, yöntem başına 196.824 açılma merkezi, her birinde 6 gözlem ve 5 geçiş. Aynı yüzeylerin tekrarları bağımsız oyun sahneleri sayılmaz. Ölçüye giren tek yeni aday, ilk 52 geliştirme koşulunda seçilmiş Pinion. Heddle, Axle ve Rudder bu sayıları devralamaz.

| Yöntem | İz MAE | Dalga RMS | Renk RMS | Kayıp koşul | Yeni renk sıçraması | Taşma işareti |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,77836 | 0,92147 | 1,08179 | — | — | — |
| Shuttle | 0,21698 | 0,77865 | 0,72058 | 3 | 4.783 | 1.221 |
| Pinion | 0,21689 | 0,77650 | 0,71716 | 3 | 4.783 | 1.221 |

Pinion’un V3’e göre düşüşü sırasıyla %72,13, %15,73 ve %33,71. Bu üç sayı örtücülü görüntünün aynı programın örtücüsüz eşinden farkından hesaplanır. Her geçişte V3 olay görüntüsünde R−G ve B−G aynı kalırken adayda bunlardan en az birinin değişimi bir kodu aştığında sıçrama kaydedildi. Karşılaştırmalar tek tek her koşulun aynı adreslerindedir.

| Hareket vektörü | İz azalması | Dalga azalması | Renk hatası azalması | Sıçrama | Taşma |
|---|---:|---:|---:|---:|---:|
| Doğru | %72,78 | %15,97 | %34,71 | 1.162 | 398 |
| Öndeki yüzeyden taşan | %70,75 | %14,99 | %31,73 | 2.455 | 421 |
| Eksik | %72,89 | %16,26 | %34,76 | 1.166 | 402 |

## İkinci ağda erken duruş

| Rehber | V3 dalga | Pinion dalga | Tüm dizide artış | Hareketliyken | Duruşa giriş | İki durağan kare |
|---|---:|---:|---:|---:|---:|---:|
| Doğru | 0,78803 | 0,81391 | %3,28 | +%4,07 | −%11,66 | +%3,71 |
| Öndeki yüzey | 0,79673 | 0,82840 | %3,98 | +%5,15 | −%4,63 | +%3,44 |
| Eksik | 0,78948 | 0,81087 | %2,71 | +%2,96 | −%11,67 | +%3,71 |

Her oran kendi zaman dilimindeki V3’e göre. Adım, ikinci ucuna atanıyor. Üçünde de duruşun ilk karesine giren adımda ortalama iyileşiyor. Kayıpları yalnız o kareye yönelen bir çözümle hedeflemek yetersiz olur.

**Geçmişten kalan etki.** Hareket sırasında yalnız seçilmiş yeni açılan yüzeylerin kılavuzu değiştirildi. Duruştan itibaren ikizlerin girdileri aynı, örtücüsüz izleri de her yöntemde aynı. Doğru kılavuz ile taşan kılavuz arasındaki artık farkı duruştan itibaren 216.788 gözlemde V3’te 847, Pinion’da 547 kez sıfırdan farklı. Fakat aynı farkın hareket RMS’i V3’te 0,07513 ve Pinion’da 0,09451. Bu kıyas kılavuz değişimine duyarlılığı ölçüyor. İlk duruş karesine girerken önceki uç hâlâ hareketlidir. Doğru ve eksik kılavuz ikizinde etkilenen gözlem sayısı V3’te 9 ve Pinion’da 5. Tüm kılavuz ve ağların ilk duruşa girişinde 193, sonraki adımlarda 1.624 sıçrama kaldı.

## Aynı yer ve zamanda en ağır kayıplar

| Ölçü | Koşul | V3 | Pinion |
|---|---|---:|---:|
| Piksel | İkinci ağ, ön yüzeyden taşma, geç duruş, dünya (143,101), kare 11 | 6 | 677 |
| 5×5 toplam | İlk ağ, doğru, erken duruş, dünya (71,105), kare 4 | 955 | 2.439 |
| 1.095 merkezde kare toplamı | İkinci ağ, ön yüzeyden taşma, erken duruş, kare 2 | 5.218 | 9.722 |

Birim kod². Kareler merkez başına farkla sıralandı. V3’ün kendi en yüksek piksel hatası farklı bir yerde, ilk ağ, doğru vektör, geç duruş (194,110), 16. karede 329, orada Pinion 1. Hatanın bir yerden başka yere taşınması başarısızlığı gidermez.

İlk puanlama [plan kimliğini yanlış yazdığı](DRIFTFIX34.md) için doğrulama durdu. Sabit ilk izler korunarak iki ayrı süreçte yeniden hesaplanan JSON dosyaları ve günlükleri birebir aynı. Puan SHA-256 `757998ec3294090cc71d3b250991e7b44ecde266d117d8a5f7453d594fd85cc9`. [Okuyucu](DRIFTREAD32.md) aracılığıyla özgün doğrulayıcı ve iki ham kayıtla yeniden denetlendi. Yeni çalışmalarda bu veri artık geliştirme sınavıdır. Gerçek NVIDIA ve RX 9070 XT ölçümü yapılmadı.
