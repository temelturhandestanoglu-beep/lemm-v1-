# Mochi model seçimi için dal incelemesi

**Karar — aynı revizyonun CPU, altı Windows derlemesi ve gerçek paket kurucu doğrulamalarına geçilebilir.** İncelenen değişikliklerde bu kontrollerden önce giderilmesi gereken açık bir bulgu yok. Bu kararın kapsamı kaynak incelemesi ve kayıtlı odaklı testlerdir.

Taban `59b2160d596caa6050e85a92b13043108a278688`, incelenen sürüm `56dbca1a27116e3be0d56e6f946ab4a856028c3f`. İnceleme girdileri onaylı plan, `whole-branch-review.diff`, iki görev raporu, ilk incelemeler ve iki düzeltmenin kayıtlarıydı.

## Bulgular

Açık P1, P2 veya P3 bulgusu yok. Önceki iki bulgunun düzeltmeleri son ağaçta birlikte mevcut.

- Prepare keşif ve kurtarma sonrasında, son kez de kopyalanan dizine karşı model gereksinimini hesaplıyor. L11 iki INI ve model dizini için staged veya kurulu kökü ayrı çözüyor. x86 yoluna runtime öneki ekleniyor. Her ikisi de aynı PowerShell kararını kullanıyor. Hazır sonucu, modelin keşfedilmesine ek olarak doğrulanmış ürün pinine bağlı.
- C++ seçici çalışma zamanının Network ayrıştırıcısını, Effective kararını ve eski ad öncelikli yol çözümlemesini kullanıyor. İki host bayrağı menüden etkin değerleriyle geliyor. Seçilen dosyanın kimliği, runtime DLL ve gerekli shader denetimleri korunmuş. Elle doğrulama sonrası bir saniyelik yoklama dizinin sembolik bağa dönüşmesi dahil yol ve tercih değişimlerinde eski sonucu kaldırıyor.
- CPU iş akışı yeni Prepare/Refresh koşucusunu çağırıyor ve çıktısını arşiv kapsamına alıyor. v20 paket doğrulaması alias yamasının çıktısını seçim yamasının girdisiyle, son iki hedefi ve ortak yardımcı dosyayı paket kimlikleriyle eşleştiriyor. Üç yeni fixture'ın SHA-256 değerleri yerel 1.6.4 paketindeki karşılıklarıyla tek tek eşleşti.
- Kayıtlı son sonuçlar 40 Prepare ve 30 Refresh vakası, 16 alias vakası ve 11 builder testi için başarılı. C++ tarafında host için 15 vaka, seçici için 14 adlandırılmış seçim vakası ve iki yönlü dizin bağlantısı geçişinin RED/GREEN kayıtları mevcut. İncelemede aynı testler yeniden koşturulmadı.

## Değişiklik istenmeyen davranışlar

- Doğrulanmış bir dosyanın içeriği aynı yolda değiştiğinde kullanıcı menüden yeniden doğrulayabilir. Bu dalın önbellek görevi model tercihi ve yol erişilebilirliğiyle sınırlı. İçerik bütünlüğü için her yoklamada model hash'i hesaplamak bu görevin dışında.
- Runtime'ın RE Engine için kullandığı DLL ve oyun verilerinin ayrıldığı eski yerleşimde seçicinin mühürlü dosya denetimi önceden de DLL köküne bağlıydı. Bu dalın desteklediği paket ve x86 yerleşimlerinde yeni bir sapma saptanmadı.
- Zorunlu INT4 kapalıyken doğrulanmış Classic'ten isteğe bağlı INT4 hazırlama davranışı korunuyor. Bu hazırlığın başarısızlığı Classic'in tek başına yeterli olduğu seçimi geçersiz kılmıyor.

İnceleme kapanışında bu revizyon için tam CPU, altı Windows derlemesi ve gerçek paket kurucu kapıları bekliyordu. Kapalı model yükleme, tam oyun başlangıcı, GPU çalışması ve sürüm kabulü için sonuç verilmedi.
