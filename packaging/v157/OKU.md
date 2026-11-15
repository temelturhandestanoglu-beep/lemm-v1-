# Lemmylevni 1.5.7 — FG ve kararlılık düzeltmeleri

Tam paket. KUR.bat ile kur veya 1.5.6 üzerine yükselt. Kullanıcı INI ayarları ve model dosyaları korunur. GERI-AL.bat önceki kuruluma döner; KALDIR.bat kurulumu kaldırır.

Bu sürüm ANR/XeMFG girişlerini düzeltir: geçmiş reseti, derinlik yönü, optik akışın doğru tanıtılması ve FFX kare numarası eşlemesi. Phantom Blade'de bildirilen soruna yönelik swapchain kaynak ömrü ve COM sahipliği hataları giderildi. Genel kararlılık taramasında factory referanslarının iki kez bırakılması ve yabancı pencereye ait FG sağlayıcısının benimsenmesi de düzeltildi.

Mochizuki runtime yeniden derlendi: kuyruk kaydı büyürken bellek ayırma başarısız olduğunda geçici COM referansları artık bırakılır. NR modeli, görüntü işleme ve renk ayarları değiştirilmedi. Kurucu, yeniden kullanılan x86 yardımcı host'un gerçek 1.5.6 kimliğini doğrular; aynı dosyalarla tekrar kurulum önceki yükseltmenin geri alma kaydını örtmez.

Windows D3D12 WARP yazılım aygıtında üretim shader'ının 11 vakası ve önceki shader ile 11 karşılaştırma geçti; toplam 23 dispatch/readback çalıştı. Kaliteyi bozan deneysel aday beklenen hatayla reddedildi. Ham sonuçlar, kaynak kimliği ve satır sonu eşdeğerliği `evidence/1.5.7/windows-warp-{results,source,equivalence}.json` dosyalarındadır.

**Oyun içi sonuç henüz doğrulanmadı.** CPU sözleşme testleri, derleme ve WARP başarısı fiziksel GPU'yu, ANR/XeFG motorlarının sentezini veya gerçek oyunu doğrulamaz; ghosting'in tamamen bittiğini ya da Phantom Blade'in kesin düzeldiğini kanıtlamaz. Güvenilmeyen geçiş karelerinde ara kare üretilmeyebilir. Donanım ve oyun doğrulaması gereken bir sürümdür.

TEST-SONUCLARI.json otomatik testleri, BUILD-INFO.json yeni core/runtime derlemelerini ve korunmuş bağımlılıkları, DEVIR-1.5.7.md teknik değişiklikleri açıklar. Model ağırlıkları dahil değildir. ANR ve XeMFG motor DLL'leri, x86 host/proxy, replay ve diğer NR dosyaları hash ile sabitlenmiş 1.5.6'dan korunur.
