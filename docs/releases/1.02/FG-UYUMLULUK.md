# 1.02 NR ve FG seçimi

| Sağlayıcı/yol | Çalışma koşulu |
| --- | --- |
| XeFG | Uyumlu D3D12 yolu, Intel bileşenleri, geçerli ve aynı kareye ait hareket/derinlik/sabit kaydı |
| ANR | Uyumlu DLSSG giriş/çıkış ve etkin ANR sağlayıcısı |
| FSR FG | Sağlayıcının desteklediği swapchain, biçim ve geçerli giriş kaynakları |
| Daniel MFG | Desteklenen DirectX yolu, doğrulanmış host, geçerli FG model indeksi ve uygun başlangıç tercihi |
| Daniel NR | Uyumlu 0.10.0-pre.1 host, NR modeli ve geçerli komut listesi/kuyruk |
| x86 oyun | x86 vekili ve ayrı x64 yardımcı süreç, uyumlu kaynak paylaşımı ve model/runtime erişimi |

FG sağlayıcısını değiştirdikten sonra oyunu yeniden açın. NR motorunu değiştirmek bağımsızdır. Model ve çalışma zamanı hazır olduğunda canlı NR geçişi yapılabilir.

Son görüntü hareketi için yeni ayarlarda FidelityFX kullanılır. F5 düşük güven, kesim, tamamlanmamış veya eski kılavuz durumlarını ayrı izler. Gerçek oyun görüntüsündeki kalite ve performans oyun, sahne, GPU ve sürücüye bağlıdır.
