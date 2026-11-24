# Lemmylevni 2.3.8 kare üretimi uyumluluğu

FG ve NR ayrı seçimlerdir. Mochizuki ve Daniel arasında geçmek için
NR motoru tercihini kaydedip oyunu yeniden başlatın.

| Yol | Gereken çalışma yolu |
| --- | --- |
| XeFG / MFG | Uyumlu D3D12 yolu, Intel bileşenleri ve MFG Unlocker 1.7.2 |
| DLSS-G uyumluluğu | Streamline uyumluluk yolu ve paketlenmiş NVIDIA bileşenleri |
| FSR FG | Uyumlu swapchain ve kullanılabilir FSR sağlayıcısı |
| Daniel FG | NeuralHub FG kaydı, Daniel NR ile birlikte kullanıldığında ortak veri klasörü |
| 32 bit D3D9, DXGI, OpenGL | Oyun içinde x86 vekil ve ayrı x64 yardımcı süreç |

ANR B20 ve F5 hareket kılavuzu korunur. XeFG'nin eski oyun yolu aynı
kareye ve aygıta ait geçerli kılavuz ister. Kılavuz yoksa veya kimlik
uyuşmuyorsa yol güvenli biçimde kapanır. Geçerli düşük güven ve sahne kesimi
durumları geçmişi sıfırlar. Sonraki uygun karede kılavuz yeniden
değerlendirilir. Kayıt, reddedilme nedenini incelerken kareyi ve kaynağı
ilişkilendirmeye yardım eder.

Oyunun API'si, bağımlılıkları ve ayarları kullanılabilir sağlayıcıları
belirler. SDK sayaçları sağlayıcının işlediği olayları gösterir.
Monitöre ulaşan kareler için ayrı fiziksel sunum ölçümü gerekir.
