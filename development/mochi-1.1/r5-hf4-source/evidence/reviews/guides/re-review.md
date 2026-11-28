# Task 1 — sınırlı yeniden inceleme

**Karar: Hazır. Critical 0, Important 0, Minor 0.** Önceki iki Important ve bir Minor kapandı. Satırlar guide-input-final/OptiScaler/dlssnr/amd/PresentExperimental.h dosyasına aittir.

1. Native-layout özgün dokular için Render, son durumu geri yükleyen post listesinin tamamlanmasını kontrol ediyor (2912). FinishExport liste, fence, post serial ve eşleşen özgün çift üzerinden aynı koşulu bağımsız doğruluyor (2739–2777). Ayrı snapshot için özgün motion/depth ile çapraz adres çakışması ve cihaz kaybı reddediliyor. Sağlıklı cihazda pending post, bağımsız snapshot'ı engellemiyor.
2. PostUpscale önceki kaydı temizliyor (389), kayıt sırasında kullanılan özgün çiftin veya gerçekten seçilen full-resolution çıkışların adreslerini, kare damgasını ve gerçek submit bilgilerini saklıyor (440–450). Kanıt Execute ve başarılı Signal'dan sonra yayımlanıyor (453–458). FinishExport kayıtlı kimlikleri, kuyruğu, listeyi, fence'i ve serial'i doğruluyor. Teslimin her iki adresi kayıtlı kaynaklarla karşılaştırılıyor (2744–2785). Önceki yabancı motion/depth kabulü kapandı.
3. ResetSize, canlı SDK lease ile veya ana/post işi doğrulanmadan referansları temizlemiyor. İki koşul sağlanınca kaydedilmiş iki COM referansı ve post kanıtı bırakılıyor (820–828). LastGuides yalnızca gerçekten dışa aktarılan çifti döndürüyor (3779–3780). Çağıranın önceden tuttuğu COM referansları korunuyor.

Manifestteki on dosyanın dondurulmuş içeriği bağımsız hesaplanan SHA-256 ile doğrulandı. reviewed-sha256-final.json bu içeriklere aittir. Canlı PresentExperimental.h inceleme sırasında yalnız teşhis kapsamı/etiketleri bakımından ilerlemişti (SHA-256 f23112f42905e5a6a30ce67085c33d2ff0d0f1741dec4e52eead4408b04da9c2). Kalan dokuz dosya birebir eşleşti. Üç düzeltmenin davranışı karşılaştırılan farkta değişmedi.

Hedefli fixture'lar ve mevcut post-final kanıtları incelendi. Bu turda yeni test, fiziksel GPU veya oyun çalıştırılmadı. Karar yalnız istenen üç bulguyu kapsar.
