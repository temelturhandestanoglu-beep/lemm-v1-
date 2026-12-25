# 2.1.19 · Hayalet izi sınavı

## Test paketinin derlemeye alındığı sıradaki durum

İlk aday `b6de8325` değişmeden ve varsayılan olarak kapalı. Kullanıcının
erken paket isteği üzerine derleme, yazılımsal görüntü sınavıyla paralel yürütülüyor.
Bu kayıt nihai başarı kararı içermez. [Ön kayıt ve sınırlar](ON-KAYIT.md).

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

Sekiz yeni sahnenin beşinde ilk turda kapı açıldı. Yayımlanan Sade ve aday
bu beşinde üçer kez, diğerlerinde birer kez ölçülüyor. 24 eski sahnenin
gerileme denetimi sürüyor. Değiştirilmemiş `ghost219` geçti. En zor bölge
1,93 kod, uzak bölge 1,24 kod. Sınırlar 2 ve 1,5 kod. Kapalı yolun Sade,
Ekstrapolasyon ve Gerçek geçiş programları 2.1.18 ile aynı.
