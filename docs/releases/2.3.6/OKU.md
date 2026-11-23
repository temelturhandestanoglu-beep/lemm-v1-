# Lemmylevni 2.3.6 final

Bu tam kurulum, 2.3.1 finalin devamıdır. Mochizuki ve Daniel NR motor seçimi, F5 hareket kılavuzu, mevcut kare üretimi sağlayıcıları ve 32/64 bit oyun köprülerini içerir. Daniel NR kullanımı için kullanıcıya ait uygun NeuralHub NR modeli gerekir.

## Kurulum ve yükseltme

1. Oyunu kapatın ve arşivin tamamını oyun klasöründen ayrı bir klasöre açın.
2. `KUR.bat` çalıştırıp oyunun gerçek çalıştırılabilir dosyasını seçin. Mevcut 2.3.1 kurulumunu yükseltmek için aynı oyunu seçin. Kurucu mimariye ve API yoluna uygun dosyaları yerleştirir.
3. Oyunu açıp menü başlığında **Lemmylevni 2.3.6 final** gördüğünüzü kontrol edin. Mevcut ayarlar, kullanıcı modelleri ve Daniel verileri kurulumun korunan dosyalarıdır.
4. **Neural Rendering** sayfasında motor dosyalarını kontrol edin. Daniel NR kullanacaksanız önce `DANIEL-KURULUM.md` adımlarını uygulayın. Seçimi kaydedip oyunu yeniden başlatın. Açılıştan sonraki durum satırı etkin motoru ve eksik bileşeni gösterir.

Aynı kurulum aracı onarım yapar. `GERI-AL.bat` önceki kuruluma döner. `KALDIR.bat` modun yönettiği dosyaları kaldırır. Kullanıcıya ait özel modeller ve kişisel ayarlar korunur.

## Görüntü ve kare üretimi

Mochizuki'nin model, kalite, çözünürlük, Fast ve Interleaved seçenekleri kendi motorunda kullanılmaya devam eder. Daniel NR'nin kalite, geçiş, yapı ve ton ayarları ayrı kaydedilir. Her iki motorda da geçerli görüntü yoluna göre ortak görüntü korumaları sunulur. Kare üretimini ayrıca seçebilirsiniz. ANR B20, MFG Unlocker 1.7.2 (x64 DLL 1.7.2.19) ve Intel XeSS/XeFG/XeLL bileşenleri 2.3.1 tabanındaki kimliklerini korur. 32 bit oyunlarda sağlayıcı ayrı x64 yardımcıda çalışır.

`2.3.6-YENILIKLER.md` değişiklikleri, `FG-UYUMLULUK.md` oyun ve API yollarını, `OLCUM.md` test sonuçlarını, `KNOWN-LIMITATIONS.md` fiziksel doğrulama ve sağlayıcı sınırlarını açıklar. Kaynak kökeni `SOURCE-RECOVERY.md`, tam teslimin kaynak kimliği `SOURCE_REVISION.txt` içindedir.
