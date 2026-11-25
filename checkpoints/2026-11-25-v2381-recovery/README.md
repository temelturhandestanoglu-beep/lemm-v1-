# 2.3.8.1 kurtarma ara kaydı

Bu bir sürüm paketi değildir. Kullanıcıya teslim edilmeyen eski ZIP kullanıcıdan istenmeyecek. Doğrulanmış 2.3.8 kaynağından düzeltmeler yeniden uygulanıyor. Eski 2.3.8.1 test iddiaları yeni kodun kanıtı değildir.

Temel kaynak db4365a4acaaeae8f4da425e7565c6e4b5c79420; kaynak zinciri checkpoints/2026-11-24-v238-integrated altında korunuyor. Bu temel geri yüklendikten sonra `git bundle verify source-after-v238.bundle` ve `git fetch source-after-v238.bundle HEAD` ile bu kaydın kaynak commit'i geri alınabilir. Tam SHA ve dosya özetleri manifest.json içindedir.

Tamamlananlar: ANR options cache/live-count yaması; Daniel NR/MFG per-queue fence ve kayıt rezervasyonu düzeltmesi. Yeni GPU harness'i gerçek üretim C++ dosyasını kontrollü COM/queue/fence sınırlarında çalıştırır; 23 senaryo ve içlerinden birinde 3000 deterministik akış geçmiştir. Bunlar Windows, vendor DLL veya gerçek GPU çalıştırması değildir. Canlı NR ve resize entegrasyonu, derleme ve paketleme sürüyor.
