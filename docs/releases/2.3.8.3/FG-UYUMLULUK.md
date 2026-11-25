# 2.3.8.3 NR ve FG seçimi

NR ve FG ayrı seçimlerdir. **Neural Rendering → Daniel** NR motorunu
seçer. FG menüsündeki **Daniel DLSS MFG** sonraki oyun açılışının kare
üretimi tercihini seçer. Biri diğerini kendiliğinden açmaz.

| Sağlayıcı | Çalışma koşulu |
| --- | --- |
| XeFG / MFG | Uyumlu D3D12 yolu, Intel bileşenleri, MFG Unlocker ve geçerli kare kılavuzları |
| ANR | Uyumlu DLSSG giriş/çıkış ve mevcut ANR sağlayıcısı |
| FSR FG | Uyumlu swapchain, giriş kaynakları ve FSR sağlayıcısı |
| Daniel MFG | Desteklenen DirectX yolunda doğrulanmış host ve `[fg]` modeli; seçimden sonra yeniden açılış |
| Daniel NR | Uyumlu 0.10.0-pre.1 host ve `[nr]` modeli; ayrı canlı NR geçişi |
| 32 bit oyun | x86 vekil ve ayrı x64 yardımcı sürecin aynı modele/runtime'a erişimi |

Vulkan/OpenGL son görüntü yolu için desteklenmeyen Daniel MFG seçimi
açılmaz. Desteklenen DirectX yolunda eksik dosya, sonraki açılış tercihini
saklamayı engellemez; hazır olma bilgisi ayrı gösterilir.

F5'te düşük güven ve sahne kesimi korumaları korunur. Sadece önceki SDK
sıfırlaması kabul edilmiş ve kaynak/kare zinciri kesilmemişse temiz
toparlanma karesi ikinci kez sıfırlanmaz. Native ANR/Daniel kaynak ömrü,
başarılı kapatma, yeniden etiketleme ve fence koşulları değişmez.

SDK sayaçları işlenen ve sunum kuyruğuna kabul edilen kareleri gösterir.
Monitörde gösterilen kare sayısı ve gecikme ayrı fiziksel ölçüm ister.
