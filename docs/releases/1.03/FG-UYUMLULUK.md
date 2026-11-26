# FG uyumluluğu ve geçiş

FG sağlayıcısı swapchain oluşturulurken sabitlenir. XeFG, Daniel/DLSSG veya FSRFG değişimi kaydedilir ve oyunun yeniden başlatılmasıyla uygulanır. Eski sağlayıcının canlı kuyruğuna yeni sağlayıcı bağlanmaz.

NR motor/model değişimi desteklenen yollar üzerinde canlıdır: yeni iş durdurulur, mevcut iş tamamlanır, eski kaynaklar emekli edilir, yeni model hazırlanır ve ilk geçerli çıktı nesli yayımlanır. Kaynak veya fence kanıtı yoksa gerçek oyun karesi korunabilir.

Interop ve x86 oyunları mimariye uygun proxy ve x64 host kullanır. Wire kimliği, SDK token'ı ve fiziksel OS Present kimliği birbirine sayısal benzerlikten eşlenmez. Ayarlar ve seçilmiş model korunur; gerçek destek/ölçüm sınırları KNOWN-LIMITATIONS.md dosyasındadır.
