# 2.3.8 paket ağacının bağımsız incelemesi

**Sonuç — Standart ara paket ve NR içeren teslim ağacı, `3072792de3f665ee20d0474baef4022a019e1c75` için doğrulandı.** Her gerçek dosyanın boyutu ve SHA-256 değeri yeniden okundu. İki paket de aynı `850d78269647b3399c5e6f15df2bcd1a1e8d475c94928c0c17d5c547ee950ad3` kaynak manifestine bağlı.

| Ağaç | Dosya sayısı | Açılmış dosya içeriği | Envanter SHA-256 |
|---|---:|---:|---|
| NR dahil | 1.957 | 859.539.847 bayt | `a88d2950e39231844e383447f907aa8e1b8c30f036ed8a811d62263c386799a3` |
| Standart | 2.331 | 632.574.440 bayt | `5c9ade679d35ff95825f836c5ab0a82cc7cde304438b5a1dc43f41e9aed58090` |

- Yedi derleme çıktısı beklenen konumlarında iki pakette de aynı baytları taşıyor. Çekirdek ve Mochizuki DLL’i, x64 köprü hostu, üç x86 vekili ve Daniel taşıyıcısı bağımsız derleme incelemesindeki SHA-256 değerleriyle eşleşti.
- 381 yinelenen INT4 dosyası yalnız NR teslim ağacından çıkarıldı. Standart ara pakette iki kopya bulunuyor. Korunan `normal/dlssnr-amd/int4/` dosyalarının her biri önceki dosya özeti ve doğru çalışma zamanı hedefiyle eşleşti. Açılmış kopya tasarrufu 39.680.220 bayt. Gerçek paketteki PowerShell çağrısı doğru dönüştürücüyü ve ortak veri dizinini kullandı. Windows’ta yerel model üretimi bu denemede yapılmadı.
- Önceki 2.3.7 NR ZIP’inin etkin kurulum tablosundaki **1.182 kaynak/hedef çifti** yeni sürümde korundu. Bu tablodaki üç içerik özeti değişti: Mochizuki DLL’i, Daniel taşıyıcısı ve taşıyıcının SHA-256 yan dosyası. Yedi derleme çıktısının diğerleri kurucu bileşenleri üzerinden de taşınıyor. 11 bileşen kimliği, model takma adları ve model seçimi ilkeleri korundu. MFG, XeFG, XeLL, model, gözlemci, OpenRR, ANR ve Streamline katalog girdileri bütünüyle aynı. Önceki paketten kaldırılan dosyalar 381 yinelenen veri dosyası, sürüme özel iki belge ve yerini yeni sürüm kanıtlarının aldığı günlüklerle sınırlı. Bu karşılaştırma kullanıcıya ait yüklü ayarların geri yüklenmesini ölçmez.
- Resmî RTX Remix 1.6.1 arşivi ve CRC listesi sabit özetlerle eşleşti. Arşiv üyesi, paket dosyası ve beklenen SHA-256 olan üçlü karşılaştırma NVIDIA model kaynağı ve iki lisans için geçti. Model kaynağı otomatik kuruluma girmiyor. Standart ara pakete göre NR ağacı yedi dosya ekliyor; tek çıkarım ailesi INT4 kopyaları.
- Aynı iki paket kimliğine bağlı beş kurucu hata denemesinin tamamı geçti ve girdiler sabit kaldı. Ayrı ACO grubunun kaydı 28 başarılı vaka içeriyor. Tam kurucu matrisi, yaşam döngüleri ve nihai ZIP bütünlüğü ayrı kabul kapsamındadır. Fiziksel GPU veya canlı oyun sonucu bulunmuyor.

Dosya yolları, yedi ikili, model/lisans özetleri, bileşenler ve makbuz özetleri `3072792-package-tree-review.json` dosyasında yer alır.
