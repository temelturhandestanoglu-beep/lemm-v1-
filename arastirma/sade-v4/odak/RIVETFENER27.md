# Sade V4 3,00 · Tenon, Latch ve Rivet ışık değişiminde

**V3 kullanımda kalıyor.** Tenon, Filament'e göre 126 renk sıçramasını giderdi. Başka merkez veya zamanlarda 12 yeni sıçrama üretti. Net azalma 114 olay (%5,53). Rivet aynı sekiz koşulda 109 olayı giderdi ve Filament'e göre yeni olay üretmedi. V3 sabitken Rivet'te hâlâ 1.951 renk sıçraması var. Hiçbir aday renk ve artefakt koşulunu sağlamadı.

[İlk 36 koşul](RIVET27.md) · [Filament'in bağımsız sınavı](FENER27.md) · [Sabit NVIDIA görüntüleri](STILL27.md) · [Yeniden çalıştırma](RERUNLANTERN27.md) · [Yakalama](evidence/fener27b_record.json) · [Puanlar](evidence/fener27b_score.json) · [Karşılaştırma kodu](assess27.py) · [Merkez ve zaman eşleştirmesi](evidence/assess27.json)

## Aynı sekiz koşulun geliştirmede tekrarı

İki ağda 30 ve 60 Hz parlama ve gölge çiftleri, 400×224, 20 kare. Olay ve örtücüsüz eş ayrı çalıştı. Yazılımsal Vulkan'da V3 ve yeni üç aday için 1.280 yeni kare işlendi. Yedi eski kontrolün izleri ilk kayıttan geldi. Yeniden çalıştırılan V3, ilk kaydın tüm eşleşen RGB8 örneklerini aynen verdi. Ham izlerden ikinci hesapta puan dosyasının SHA-256 özeti yine `246b744302d278da191d0839bd6221823572265f2f1c05de021a43c3cbc3b0e7` oldu. İlk sınav Filament seçildikten sonra açıldı. Bu tekrar yeni modeller için bağımsız sınav sayılmaz.

|Yöntem|İz, dalga ve renk RMS ortalamalarının üçü de V3'ten düşük|V3 sabitken renk sıçraması|Taşma işareti|En büyük adım (RGB kod²)|
|---|---:|---:|---:|---:|
|Echo|8/8|2.303|832|1.522|
|Filament|8/8|2.060|961|1.522|
|Rivet|8/8|1.951|959|1.522|
|Latch|8/8|1.947|959|1.522|
|Tenon|8/8|1.946|959|1.522|

Renk sıçraması, V3'te R−G ve B−G sabitken adayda bu farklardan en az birinin bir RGB8 kodundan fazla değişmesi. Taşma işareti görsel olarak doğrulanmış bir halenin varlığını tek başına kanıtlamaz. En büyük adımda ilerleme yok. Echo'ya göre üç yeni adayda da daha fazla taşma işareti var.

## Filament'e göre nerede kayıp var?

Her olayın aynı ağ, koşul, merkez ve görünürlük yaşı üzerinden eşini aradık. Son üç sütun Filament'e göre daha iyi, eşit ve daha kötü koşul sayılarını bu sırayla gösteriyor.

|Yöntem|Giderilen|Yeni|İkisinde de var|Örtücüsüz eşte değişen RGB örneği|İz|Dalga|Renk RMS|
|---|---:|---:|---:|---:|---:|---:|---:|
|Rivet|109|0|1.951|2|4 / 4 / 0|4 / 4 / 0|4 / 4 / 0|
|Latch|115|2|1.945|265|7 / 0 / 1|7 / 0 / 1|7 / 0 / 1|
|Tenon|126|12|1.934|937|8 / 0 / 0|6 / 0 / 2|7 / 0 / 1|

Örtücüsüz eşte toplam 392.952 RGB örneği var. Değişim tek başına hata sayılmaz. Rivet'te iki fark aynı base gölge 60 Hz merkezinin 3. ve 5. görünür karelerinde çıktı. Her ikisinde de olaylı görüntü ve örtücüsüz eş kendi yöntemleri içinde aynı rengi verdi.

Tenon'un V3'e göre koşul başına azalmaları izde %51,31–79,55, dalgalanmada %16,81–50,55 ve renk RMS hatasında %14,65–55,30. Filament'e göre ilk ağın 30 Hz parlama ve gölgesinde dalgalanma, ikinci ağın 30 Hz parlamasında renk RMS hatası arttı. Bu nedenle ilk 36 koşuldaki iyileşme her sahneye taşınmadı.

## Sıradaki deney

İki saçak grubundaki 16 koşulda Tenon'un 2.930 sıçramasının 1.995'i ilk, 905'i ikinci geçişte kaldı. İlk iki geçişte aynı merkezin iki katkısı da güvenilir biçimde bilinmiyorsa merkezin rengini kestirmek için hangi gözlemlerin güvenilir olduğunu ölç. Örtücünün açtığı yüzeyi ışık değişimi ve kamera kaymasından ayrı incele. Rivet ve Tenon'u ayrı kontrol olarak sakla. Bu 44 koşul artık geliştirme verisi. Yeni aday seçimini sabitleyip daha uzun ve farklı çözünürlükte görülmemiş bir dizide ölç.

3,00 için yerel renk, NVIDIA yakınlığı, ayrıntı, performans, gecikme ve uzun oyun doğrulaması birlikte sağlanmadı. Fiziksel RX 9070 XT ölçümü yok. 2,00 ve 1,00'a geçilmedi.
