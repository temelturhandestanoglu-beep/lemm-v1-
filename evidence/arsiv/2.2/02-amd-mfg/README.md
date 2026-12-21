# Lemmylevni 2.2.1 · Son denetimler

20 Aralık 2026 · Eski kurulum yayından kaldırıldı. [Güncel 2.1.17 ana paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon) · [Kurulum kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/lemmylevni/OKU.md) · [Kaynak ve teknik incelemeler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1)

**AMD MFG deneyseldir.** Uyumlu RX 9000 ve Windows 11 gerekir. Aşağıdaki deneyler işlemci, yazılımsal grafik aygıtı, Windows derlemesi ve paket üzerindedir. Bu sürümde fiziksel RX 9070 XT ile oyunda görüntü, kare hızı, giriş gecikmesi, VRAM ve uzun oturum kararlılığı ölçülmedi.

## Sekiz değişiklik

| Konu | 2.2.1 davranışı |
|---|---|
| [1. OptiScaler denetimleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/menu.md) | Insert → FG altında sabit 2×–6×, dinamik DFG, VRR ve hedef FPS. Sağlayıcı etkin olduğunda çarpan canlı değişir. İstenen modla son gönderilen grup ayrı gösterilir. |
| [2. Tek menü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/provider.md) | NoExcuse-FG v1.5.5.1 tabanlı özel sağlayıcının Home menüsü, bağımsız kısayolları ve ayrı TargetBaseFps sınırlayıcısı kaldırıldı. AMD bileşenleri paketin kendi klasöründe kalır. |
| [3. Yükselticisiz oyun](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/guides.md) | Son görüntüden hareket bilgisi çıkarılır. Oyunun derinlik verisi yoksa 0,5 düzlemi kullanılır. NR kapalıyken de hareket hesaplanabilir. Bu tahmin özellikle örtülme, altyazı ve hızlı dönüşlerde hata yapabilir. |
| [4. Eski oyunlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/installer.md) | DX11 ve 32 bit D3D9, D3D10/11, OpenGL için DX12 sunum köprüsü. [64 bit D3D9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/dx9.md) için d3d9.dll, pencereli veya kenarlıksız mod. Özel tam ekran ve FLIPEX bu yolu desteklemez. |
| 5. Ortak görüntü işleme | FidelityFX veya seçilen F5 hareketi, mevcut NR görüntüsü, boyut ve sahne sıfırlamaları paylaşılır. XeFG'ye özel HUD çağrıları ve zamanlama AMD’ye taşınmaz. |
| [6. AMD zamanlaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/dispatch.md) | Gerçek kaynak kare süresi ve geçerli tek bir hareket/derinlik çifti kullanılır. Tamamlanmayan GPU işinin alanı yeniden kullanılmaz. Erken tüketilmiş gerçek kare kuyruğa tekrar eklenmez. |
| [7. Geri dönüş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f17dd898831cc2cecc59f5cb239c76c3a0a3420b/evidence/2.2.1/vulkan.md) | Eski oyun girişinde sağlayıcı ön denetimi geçmezse zincir kurulmadan XeFG denenir. Çalışan zincirde canlı sağlayıcı değişimi yapılmaz. Başlatma sonrasındaki hatalarda yalnız oyun kareleri görülebilir. Doğrudan 64 bit Vulkan ve OpenGL için XeFG kullanılır. Modern DX12 yükseltici profilinde standart FSR FG devreye girebilir. |
| 8. Mevcut ayarlar | XeFG gecikmesi, çarpan, VSync ve Black Flag Hızlı 2 Geçiş 2,00 ayarı korunur. AMD profili seçilince eski ForceXeLL zorlaması yalnız o oturumda etkisiz kalır. XeFG seçimi kayıtlı tercihleri korur. |

Eski profilde NrBackend=off veya none seçiliyse AMD hareketi NR motorunu başlatmadan hesaplayabilir. XeFG’ye geri dönüldüğünde hareket için NrBackend=mochizuki gerekir. NR işlemi kapalı kalabilir. Yüksek çarpan ek görüntü belleği gerektirir. Elle hedef seçilen DFG, VRR kapalı olsa bile sınır uygulayabilir.

## Son testler

| Deney | Sonuç |
|---|---|
| Değişiklik koruması | 2.2’ye göre 17 kaynak dosyası veya klasör ağacı aynı. İncelenen farklar geri alındığında 142 zamanlama ve kaynak kaydı doğrulandı. |
| Profil ve arayüz | 120 ForceXeLL profili, 4.608 menü seçimi, 40.392 ayar düzenlemesi, 200 bin eşzamanlı güncelleme geçti. Türkçe bölge ayarında yinelenen bölümler ve küçük harfli anahtarlar da sınandı. |
| Karma işlemci deneyi | Aynı kodda üç tur. Her turda 1 milyon kare, 309.056 geçerli çağrı, 10.085 geçersiz giriş, 4.710 kapatma ve 1.646 yapay çağrı hatası. Her turun son 100 karesi kararlıydı. |
| Kaynak güvenliği | 32.768 açma ve boyut değiştirme döngüsünde 2.097.152 kontrol. 140 bin kare grubunda 12 hata türü. 400 bin eşzamanlı veya ertelenmiş sunum adımı. Kuyruk testinde 16 milyon rastgele işlem ve 32 bin boyut değişimi. |
| Vulkan | 1.344 profilde eski seçim kodu üç çift sağlayıcı seçimine yol açtı. Düzeltilmiş sürümde sıfır. |
| NR | 16 milyon rastgele bellek ve boyut geçişi. Hızlı 2,00, gerçek iki geçiş ve 256 sahne kesimli hızlı modun her biri 65.536 kareyle sınandı. Bu deneyler işlem sırasını ve çağrı sayılarını ölçer. |
| Yazılımsal görüntü | WARP ile 1440p ve 4K, renk, hareket, HUD ve hata sonrası toparlanma geçti. Eski görüntü koruma karşılaştırmasında beş boyutta 689 karenin çıktı, HUD maskesi ve geçmiş verileri referansla eşleşti. Yazılımsal Vulkan ve RenoDX kontrolleri de geçti. |
| Windows | 64 bit OptiScaler ve 32 bit köprü derlendi. Özel AMD sağlayıcısı geçerli, eksik ve hatalı bileşenlerle sınandı. Windows PowerShell 5.1 kurulumunda 2.2 üstüne güncelleme, onarım, geri alma ve kaldırma geçti. 56 bozuk paket reddedildi. |
| Paket | 1.609 arşiv girdisi ve kurulum sırasında oluşturulan 863 kopya ile 2.472 dosya. 2.2’ye göre 16 değişiklik, 0 eksik, 0 ek. İki model dâhil 2.088 NR dosyası, XeFG, XeLL ve standart AMD FG dosyaları aynı. 20 Windows dosyası için mimari ve dışa aktarılan işlevler kontrol edildi. OptiScaler’ın 1.354 işlevi korundu. |

**Ayrı biçim denetimi** [2.2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50653627800) ve [2.2.1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50663214203) için aynı 62 dosyada aynı sayıda biçim uyarısıyla başarısız oldu. Değişen C++ satırları clang-format 22 ile temiz. Bu sürüm için eski kodun topluca yeniden biçimlendirilmesi yapılmadı. MSVC günlüklerinde karşılaştırılan 10 farklı derleyici ve bağlayıcı uyarısı önceki sürümde de vardı.

## Sürüm doğrulaması

- [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f17dd898831cc2cecc59f5cb239c76c3a0a3420b) `f17dd898831cc2cecc59f5cb239c76c3a0a3420b`. Etiket `lemmylevni-2.2.1`, sabit dal `kaynak/2.2.1`, geliştirme dalı `work/lemmylevni-2.2.1`.
- [Ürün testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50663214217) ve [yayın doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50668150632). Mochizuki oyun bileşeni Windows derleme adımına dahildir.
- **Lemmylevni-2.2.1-Tam-Kurulum.zip** · 438.419.613 bayt
- ZIP SHA-256 `1b9a3489ca364ed5ffb159fdbcce4b1408589d22c290e1286d5e64a439ef27ef`
- Arşiv içi SHA256SUMS.txt SHA-256 `47c3bbd08796d176d25ec422790b8cbbcbf7ce4bed22ef52fb399a30fbc2aa2d`

Yayındaki arşiv yeniden indirildi. Sunucudaki özet, dosya boyutu, her girdinin CRC ve SHA-256 değeri denetlendi. Bağımsız hazırlanan kurulumla yayımlanan arşivin dosya adları ve açılmış içerikleri eşleşti.
