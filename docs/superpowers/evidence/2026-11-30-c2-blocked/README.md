# C2 — mevcut arayüz davranışıyla uygulanamadı

Kullanıcının iş emri, mevcut tasarım değiştirilmeden uygulama; uygulanamayan maddeyi dosya/satırla durdurma talimatı içerir. Yeni Measure üretim kodu eklenmedi.

1. `Config.h:930` MfgTelemetryEnabled varsayılan false; `menu_common.cpp:11519` bu değeri alır. Start'ın emredilen SetEnabled(true) işleminden sonra `MfgTelemetryMenu.h:102–104` aynı çizimde SetEnabled(false) çağırır. Ölçüm başlatılan karede kapanır.
2. `MfgTelemetry.h:90–95` SetEnabled(false) → Clear yapar. `:204–209` kapalı Read boş snapshot verir. Talimattaki Finish restore→özet sırası, başlangıç false iken bütün FG örneklerini okumadan siler.

Gerçek Recorder ve gerçek menü/CustomOptional parçaları çalıştırıldı: Start sonrası true, menü sonrası false; restore öncesi sampleCount=2/gameFps.known=true, restore sonrası sampleCount=0/known=false. Tekrar açmak silinen örnekleri geri getirmedi. Bu, çelişki kanıtıdır; C2 kabul GREEN sonucu değildir.

Kaynak kodu genişletilmedi, yeni kısayol/sarmalayıcı eklenmedi, bitmeyen madde ürün içine alınmadı. Windows/GPU/oyun çalıştırılmadı.
