# Daniel NR başlangıç ve gönderim

2.3.7'den gelen özel Daniel FFX kopya yolu, hostun native komut nesnesi
sahipliği ve ilk Present kuyruk keşfi korunur. Daniel NR, seçilen FG
sağlayıcısından bağımsız olarak aynı aygıta ait DIRECT kuyruk ilişkisini
oturum başında doğrular.

2.3.8.1'de hızlı filtre doğrulanmış Daniel çıktısını, o karenin kaynak ve
istek kimliğiyle eşleştirir. Ayar isteği eşleşme kurulmadan değişirse o
karede filtre atlanır. Yükseltme öncesi yol açık sRGB aktarım bilgisi,
Present yolu doğrulanmış swapchain SDR durumu ister. İşlem ayrı çıktı
üretir ve geçici GPU kaynakları mevcut backend fence ömrüne bağlıdır.
Durum bildirimi hosta yazılan geçiş isteğini ve filtre kararını gösterir.
Fiziksel model çalıştırma ve ekran sunumu ayrı gözlem gerektirir.

Kurucu mevcut Daniel INI, kullanıcı model kayıtları, `DataPath` ve
`RuntimePath` değerlerini korur. Model içe aktarma adımları
`DANIEL-KURULUM.md` dosyasındadır.
