# Lemmylevni 2.3.1 — doğrulama kayıtları

Paketin kaynak sürümü `SOURCE_REVISION.txt`, ürün kimliği `BUILD-INFO.json`
ve `installer/release-manifest.json` içindedir. Kaynak dosyalarının SHA-256
özetleri `evidence/2.3.1/source-manifest.json` ile kaydedilir.

Altı sahipli Windows bileşeninin ayrı derleme raporları aynı revizyona ve
kaynak manifestine bağlıdır. Çekirdeğin menü başlığı ve PE ProductVersion
kaynağı 2.3.1 final kimliğiyle denetlenir. F5 Match ve Smooth üretim shader'ları
kaynaklarından derlenir; çekirdeğe bağlanan bytecode da doğrulanır.

`TEST-SONUCLARI.json`, dondurulan kaynağın gerçek CPU workflow komutlarını,
çıkış kodlarını ve log kimliklerini özetler. İlgili komut ve log dosyaları
`evidence/2.3.1/cpu/` altındadır. ANR B20, MFG 1.7.2.19 ve isteğe bağlı
NeuralHub arşivinin dosya kimlikleri kendi kilit ve makbuzlarıyla korunur.

Kurulum doğrulaması son paket üzerinde gerçek PowerShell işlemlerini çalıştırır:
temiz kurulum, 2.3.0 ve C4 yükseltmesi, yeniden kurulum, onarma, geri alma,
kaldırma ve bozuk/eksik dosyaların reddi. Kullanıcı ayarları, özel modeller ve
Daniel dosyaları bu işlemler boyunca bayt düzeyinde karşılaştırılır. Bu ayrı
kurulum sonuçları teslim doğrulama kayıtlarında bulunur.

CPU/API sınır testleri, yazılım shader çalıştırması, Windows WARP readback'i
ve fiziksel oyun ölçümü ayrı kapsamlardır. Eski bir revizyonun kaydı son
kaynağın sonucu sayılmaz. Derlemenin ve kontrollü testlerin başarılı olması
fiziksel RX 9070 XT üzerinde ölçülmüş FPS, 1% low, giriş gecikmesi, HDR,
ghosting veya VRAM sonucu değildir. Mevcut sınırlar `KNOWN-LIMITATIONS.md`
içinde açıklanır.
