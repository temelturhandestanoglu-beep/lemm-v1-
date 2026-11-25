# Lemmylevni 2.3.8.1 kare üretimi uyumluluğu

FG ve NR ayrı seçimlerdir. Mochizuki ve Daniel arasındaki NR motoru
geçişi, gerekli çalışma zamanı ve model hazırsa mevcut oyun oturumunda
uygulanır. Menüde geçişin tamamlanma durumunu izleyin; **Ayarları Kaydet**
tercihi sonraki açılışa saklar.

| Yol | Gereken çalışma yolu |
| --- | --- |
| XeFG / MFG | Uyumlu D3D12 yolu, Intel bileşenleri ve MFG Unlocker 1.7.2 |
| DLSS-G uyumluluğu | Streamline uyumluluk yolu ve paketlenmiş NVIDIA bileşenleri |
| FSR FG | Uyumlu swapchain ve kullanılabilir FSR sağlayıcısı |
| Daniel FG | Doğrulanmış `[fg]` modeli ve uyumlu host. Daniel NR ile birlikte 0.10.0-pre.1 ve iki kaydı içeren ortak veri klasörü |
| 32 bit D3D9, DXGI, OpenGL | Oyun içinde x86 vekil ve ayrı x64 yardımcı süreç |

KUR temiz kurulumda NVIDIA FG 310.9.16.0 dosyasını özel `[fg]` kaydına bağlar. Mevcut geçerli FG modeli önceliklidir. Daniel NR kullanırken XeFG seçebilirsiniz. Bu seçimde kare üretimini XeFG üstlenir. Daniel FG'ye geçiş menüden kaydedilir ve oyun yeniden başlatılır.

ANR B20 ve F5 hareket kılavuzu korunur. XeFG'nin eski oyun yolu aynı
kareye ve aygıta ait geçerli kılavuz ister. Kılavuz yoksa veya kimlik
uyuşmuyorsa yol güvenli biçimde kapanır. Geçerli düşük güven ve sahne kesimi
durumları geçmişi sıfırlar. Sonraki uygun karede kılavuz yeniden
değerlendirilir. Kayıt, reddedilme nedenini incelerken kareyi ve kaynağı
ilişkilendirmeye yardım eder.

Oyunun API'si, bağımlılıkları ve ayarları kullanılabilir sağlayıcıları
belirler. SDK sayaçları sağlayıcının işlediği olayları gösterir.
Monitöre ulaşan kareler için ayrı fiziksel sunum ölçümü gerekir.
