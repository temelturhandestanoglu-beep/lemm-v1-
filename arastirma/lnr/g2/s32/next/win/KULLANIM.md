# LNG3 Windows x64 özel oyun deneyi

Yalnız bu adayın ağırlıkları ve kaynakları gelir. Windows, RX 9070 XT, oyun hızı, kararlılık ve görüntü kalitesi bu arşivle henüz doğrulanmadı. İlk kurulumda 64 bit Windows PowerShell 5.1, internet ve yeterli boş alan gerekir. Sağlanan arşivi SHA-256 ile doğrulayıp yazılabilir, kısa ve yeni bir dizine çıkarın. Önceki kurulumla birleştirmeyin. İşlemler bu dizindeki local altında kalır. Kişisel oyun, sistem kurulumu ve kullanıcı ayarları kullanılmaz. Neverball 1.6.0 sabit kaynakları, ses içermeyen deneme verisi, araçlar ve bağımlılıklar kimlikleri doğrulanarak yerelde hazırlanır. Oyunun kaynak ve lisansları local/cache içindeki doğrulanmış nesnelerde saklanır.

Aynı PowerShell penceresinde paketin kökünden çalıştırın. Kur sonrasında çevrimdışı tekrara geçebilirsiniz.

```powershell
.\LNR.ps1 Kontrol
.\LNR.ps1 Kur
.\LNR.ps1 Dogrula -Offline
.\LNR.ps1 Oyna -Level easy -Height 1440 -Offline
.\LNR.ps1 Oyna -Level fence -Height 1080 -Offline
.\LNR.ps1 Test -Level easy -Offline
.\LNR.ps1 Test -Level fence -Offline
.\LNR.ps1 Olc -Offline
.\LNR.ps1 Uzun -Offline
.\LNR.ps1 GeriAl -Offline
.\LNR.ps1 Asil -Level easy -Offline
.\LNR.ps1 Kur -Offline
```

Oyna kapalı başlar. F3 ile etkinleştirin ve başlıkta ad, özet ile ON/OFF bilgisini izleyin. İlk değerlendirmeyi yapmadan çıkarsanız tanı başarısız olur. Pencereyi kapatmadan başka işlem başlatmayın. GeriAl yalnız sahiplik kaydı ve bütünlüğü doğrulanmış active kurulumunu kaldırır. Ham kayıtlar, önbellek ve yalıtılmış stock kalır. Asil bu ayrı derlemeyi açar.

Test ayrı 320×180 tanı sürecinde otomatik açma, kapama ve tekrar açmayı, C++ karşılaştırmasını, alfa korunmasını, HUD sonrası görünürlüğü ve WGL ön tamponunu sınar. Masaüstü ve fiziksel ekran sonucunu vermez. Olc aynı ayarlarla 1080p ve 1440p için ayrı süreçlerde AB / BA / AB çalıştırır. Uzun 1440p sürekli etkin rota, açıp kapama ve yeniden giriş rotası ile ardından yeni süreçte fence çalıştırır. İkinci uzun koşuda odak kaybı ve geri dönüşünü ayrıca deneyin. Görünür pencere gereklidir. Ölçümü eğitim, başka oyun, derleme veya ağır görüntü yakalamayla çakıştırmayın.

Özetler local altında *-report.json dosyalarındadır. readable, valid, targets ve native ayrı kararlardır. Başarı kodu veya sayısal eşik tek başına fiziksel kabul vermez. WGL sürücüsü etkin bağlamın LUID bilgisini sunmazsa fiziksel adaptör boş kalır. Haricî izleyici ve bağımsız inceleme bu pakete dahil değildir. Eşzamanlı yük, gerçek VRAM tahsisleri, fiziksel gecikme, siyah ekran ve kaynak sızıntısı gibi eksik kanıtlar olumlu varsayılmaz. İşlemden önce kilitlenen plandaki oturum ve PID ile eşleşen independent.json sağlanırsa yalnız izinli ek alanlar monitor.json içine kaydedilir. Ayrıntılar windows_audit.py ve record.py içindedir. Özel izleri veya görüntüleri paylaşmayın.
