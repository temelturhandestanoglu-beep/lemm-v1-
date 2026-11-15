# Lemmylevni 1.5.6

Bu tam ana pakettir. Önceki 1.5.5 düzeltmelerini içerir; ayrıca yama kurmanız gerekmez.

ZIP'i oyun klasörünün dışında yeni bir klasöre tamamen çıkarın. Oyunu ve OptiScalerDx9Host yardımcısını kapatın. `KUR.bat` dosyasını çalıştırıp **oyunun EXE dosyasını** ve “Kur veya yükselt” işlemini seçin. Mevcut kurulum aynı EXE üzerinden yükseltilir.

ANR V.B15, Streamline ve gerekli `nvngx_dlss.dll` SR taşıyıcısı ana kurulumla birlikte kopyalanır. x64 oyunlarda mevcut giriş DLL'sinin yanına; x86 oyunlarda 64 bit çalışma zamanı `OptiScaler64` altına kurulur. 32 bit yardımcısı, ana DLL, Mochizuki çalışma zamanı ve NR ölçüm aracı aynı kaynak sürümünden yeniden derlenir.

Mevcut NR/FG seçimleri, kullanıcı ayarları ve ANR `nr_fg.ini` korunur. Mochizuki tek NR motorudur. Doğrulanmış mevcut modeller kullanılır; model ağırlıkları bu ZIP'te bulunmaz. Yalnız FG kurulumu NR modeli gerektirmez. XeMFG ve ANR ayrı FG çıkışlarıdır. Kullanılabilirlik oyunun grafik API'sine ve sağladığı kaynaklara bağlıdır.

Gerekli Microsoft Visual C++ x64 çalışma zamanı pakettedir. Kurulu sürüm yeterliyse atlanır; eksik veya eskiyse kurucu Microsoft imzasını doğrulayıp paketteki kurulumu başlatır. Yeniden başlatma istenirse oyunu açmadan Windows'u yeniden başlatın.

Önceki sürüme dönmek için `KUR.bat` içindeki “Önceki sürüme dön” işlemini kullanın. `KALDIR.bat` kurulum öncesindeki dosyaları geri getirir. `lemmylevni-h024-history` klasörünü silmeyin; geri alma ve kesinti kurtarma kayıtları oradadır.

Yeni NR kayıtları için bu paketteki `Olcum-Araclari/NR-TEKRAR.exe`, `nr-compare-136.py` ve `nr-benchmark-155.py` araçlarını kullanın. Önceki paketlerin ölçüm araçları genişletilmiş kayıt biçimini okuyamayabilir.

Güncel kaynak, derleme ve test kimlikleri `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `installer/release-manifest.json` ve `evidence/1.5.6` altındadır. Önceki sürüm kanıtları ve notları `Tarihsel` altında korunur. Kurulum/CPU testleri fiziksel GPU ve oyun performansı doğrulaması değildir.
