# 2.3.8.2 için kullanıcı kayıtlarından doğrulanan bulgular

Bu kayıt, 25 Kasım 2026'da sağlanan OptiScaler, RTXMFG ve NR dosyalarını ayırır. Dosya adındaki zaman damgası tek başına ayrı oyun oturumunun veya daha yeni içeriğin kanıtı değildir. Girdi dosyalarının SHA-256 listesi yanındaki `2026-11-25-log-inputs.json` dosyasındadır.

## F5 açılışındaki kaynak kaybı

`OptiScaler(20261125-175712).log` içindeki şu sıra, native final-image geçici kılavuz yokluğunu tam FG kapatma ve yeniden oluşturmayla birleştirdiğini gösterir:

| Kayıt zamanı | Gözlem |
| --- | --- |
| 20:56:03.936412 | F5 hazırlanırken kılavuz hazır değil. |
| 20:56:03.936500–03.936504 | Streamline kaynakları bırakıyor; önceki FG özelliği serbest bırakılıyor. |
| 20:56:04.187274 | Yeni FG özelliği oluşturma çağrısı başlıyor. |
| 20:56:04.874136 | Yeni özellik oluşturuldu. Başlangıç/bitiş kayıtları arası 686,862 ms. |
| 20:56:04.875121 | Geçişte Reflex kimliği uyuşmazlığı raporlanıyor. |

Bu zaman farkı bir GPU çekirdek süresi veya toplam oyun takılması ölçümü değildir. Kod incelemesi ve üretim gövdeli regresyonla eşleşen bulgu, kısa kılavuz hazırlığının tam kaynak bırakmaya yol açmasıdır. Yeni native hold yolu, doğrulanmış interpolation-Off durumunda mevcut kaynakları iki saniyelik mevcut bekleme süresi içinde korur. Kabul edilen güncel kılavuzlar ve sabitler gelmeden On yapılmaz. Süre dolması, başarısız Off, resize ve sahip değişimi ayrı denetlenir.

Sonraki sürekli F5 FPS kaybının tamamının bu tek oluşturma olayından kaynaklandığı gösterilemedi. F5 kalite eşikleri veya gerçek çalışma yükü azaltılarak sonuç oluşturulmadı.

## Daniel NR ve Daniel MFG ayrımı

Aynı yeni OptiScaler kaydı `FrameGen.FGNvngxReplacement: Apex Neural Rendering FG` ile açılıyor; yüklenen FG yolu da ANR. Daniel host kimliği ve NR başlangıç kayıtları mevcut. Bu oturum, Daniel MFG'nin native Init/Create/Evaluate zincirini başlattığının kanıtı değil. ANR başarıları veya genel RTXMFG durum dosyasındaki sıfır sayaçlar Daniel MFG'nin neden başlamadığını açıklamaz.

Daniel MFG'nin somut başarısızlık aşaması sağlanan bu oturumdan belirlenemedi. Bu sürümde başlangıç/gönderim kapıları gevşetilmedi. NR/FG istekleri, model yuvaları, DLL yükleme, HostStart, capability sorgusu, ilk Create/Evaluate çağrıları ve yerel GPU sıralama reddi ayrı, sınırlı günlüklerle görünür hale getirildi. İnceleme ayrıca yükleme hata kodunun logger çalışmadan alınması gerektiğini gösterdi; regresyonla düzeltildi.

## Yanıltıcı kayıtların düzeltilmesi

- XeFG SDK `WARNING_TOO_FEW_FRAMES` değeri bir uyarıdır; negatif SDK hatası veya hiç FG çalışmadığı anlamına çevrilmez.
- Eski native final-image mesajı ANR çalışırken de `XeFG` adını yazıyordu. Yeni mesaj gerçek seçili sağlayıcıyı belirtir.
- `guides.reset` ile FG sağlayıcısına gönderilen reset isteği aynı sayaç değildir. Yeni kayıt bunları ayrı sayar.
- Wrapper Present çağrısı, SDK grup çıktısı ve monitöre ulaşan kare sayısı aynı ölçüm değildir. Native sayaç mesajı artık ekran/FPS üretimi sonucu çıkarmıyor.
- F5 güvenlik tanısı, gözlemin kaynak/kare eşleşmesini, tamamlanmış örneğin yaşını, reddetme nedenlerini ve mevcut sayaçlarını gösterir. CPU gözlem eşleşmesi, GPU örneğinin güncel olduğu anlamına çevrilmez. Günlük bütçesi sınırlıdır.
- `mochizuki_nr(20261125-175719).log`, önceki `mochizuki_nr(20261125-174746).log` ile aynıdır. `RTXMFG-…previous2(5).log` da önceki `(7).log` ile aynıdır. Bu kopyalar bağımsız yeni ölçüm sayılmaz.

## Kabul sınırı

Bu dosyalar fiziksel bir 2.3.8.2 oturumundan gelmedi. Yeni kaynağın CPU/build/kurucu sonuçları kendi sürüm kimliğiyle ayrıca üretilir. F5'in sürekli oyun FPS'i, Daniel MFG etkinleşmesi, görüntü kalitesi ve Anti-Lag 2'nin fiziksel gecikme kazancı bu log incelemesinden başarılı ilan edilmez.
