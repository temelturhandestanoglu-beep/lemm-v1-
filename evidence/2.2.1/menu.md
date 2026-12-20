# Lemmylevni 2.2.1 · AMD MFG menüsü

## Kullanım ve sınırlar

Insert ile OptiScaler'ı açıp Kare Üretimi bölümünden AMD MFG çıkışını seçin. Çıkış veya son görüntü yolu değiştiğinde ayarları kaydedip oyunu yeniden başlatın. Menüde seçim yapmak çalışmakta olan sağlayıcıyı değiştirmez.

- Windows 11 ve RX 9000 denetimi uygulanır. DX12 oyunlarında yükseltici girişi kullanılabilir. Yükseltmesiz NR açıkken DX12, DX11 ve pencereli DX9 için Yükseltici veya Yok girişi seçilebilir. DX11 ve DX9 seçiminde DX12 sunum yolu yeniden başlatmada kurulur. DX9 kart bilgisi eksikse seçim geçicidir. Çalışma anında ekran kartı ayrıca doğrulanır. Yerel Vulkan ve OpenGL için AMD seçimi açılmaz.
- AMD sağlayıcısı bağlandığında kendi ayarları görünür. Oyun yükselticisi ya da son görüntüden üretilecek hareket ve derinlik bilgisi beklenirken de düzenlenebilir. Oyun yükselticisi etkinleşirse ayrı bir optik akış bekleme uyarısı verilmez. Son görüntü yolunda hareket tahmin edilir, derinlik sentetiktir.
- Dinamik DFG veya sabit 2×–6×, VRR kapalı / otomatik / elle ve dinamik modda hedef FPS otomatik / elle seçenekleri sunulur. Elle girilen VRR sınırı ve DFG hedefi 40–600 aralığına alınır. Düzenleme yapılmadığında sağlayıcıya ayar gönderilmez. Değişiklikler sağlayıcının kendi kayıt yolunu kullanır. XeFG'nin çarpan, zamanlama ve kuyruk ayarları yeniden yazılmaz.
- Seçilen mod ile sağlayıcının son gönderim bilgisi ayrıdır. 1× yalnız özgün kareyi belirtir. Gönderim çarpanı monitörde gösterilen FPS veya gecikme ölçümü değildir. Sağlayıcı hazır olmadığı, üretim kapalı veya duraklatılmış olduğu ya da girdinin beklendiği durumlarda gönderim çarpanı gösterilmez. XeFG'ye dönüş ile üretimin tümüyle kapalı olması ayrı bildirilir.

## Yerel denetimler

[Menü testi](../../tests/lemmylevni2/menu221.py) menüdeki gerçek C++ seçim, düzenleme ve durum kodunu geçici bir programda derler. ImGui, oturum ve sağlayıcı işlev çağrıları test çiftleridir. Ayar kodlamasını sağlayıcının [gerçek başlığı](../../tools/amd-mfg/mfg_controls221.h) ile karşılaştırır.

| Denetim | Sonuç |
| --- | --- |
| menu221.py | 4.608 seçim kombinasyonu, 40.392 ayar değişikliği, 256 hazır olma durumu geçti. Eksik ve reddeden işlevler, bağ kopması, geçersiz veri, alt ve üst sınır, tek özgün kare ve XeFG'ye dönüş de geçti. |
| menu_pages.py | 16.384 mip genişliği ve sınır örneği, 96 sayfa kombinasyonu ve 15.876 sürücü listesi / dizin kombinasyonu geçti. |
| menu_tr210.py | 1.767 ana ve 198 ek Türkçe metin, 256 dil geçişi ve 165 RenoDX etiketi / yardımı geçti. |
| amd22.py | 1.048.576 politika kombinasyonu, dört DX11 köprüsü, sağlayıcı kimliği ve 17 FFX çağrısı geçti. |
| tools/i18n/i18n.py check | Çeviri anahtarı ve biçim denetimi geçti. |

Yerel Linux çalıştırmasında AddressSanitizer ve UndefinedBehaviorSanitizer kullanıldı. Ortamda LeakSanitizer için izleme kısıtı bulunduğundan bu koşuda ASAN_OPTIONS=detect_leaks=0 ayarlandı. Testler Windows oyununda gerçek ImGui çizimini, fiziksel GPU'yu, VRR davranışını, kaliteyi veya gecikmeyi ölçmez.
