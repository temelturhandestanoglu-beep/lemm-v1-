# Bağımsız bağlam katmanı incelemesi

İncelenen aralık: 972d0ac..fca79ba. Bağımsız reviewer, salt okunur inceleme.
Sonuç: geliştirme checkpoint'i için uygun; doğrulanmış Critical/Important bulgu yok.
Üretim/oyun veya fiziksel GPU onayı değildir.

Kontrol edilenler: GetVersions kapasitesi ve tam sürüm; provider kimliği;
kalıcı descriptor zinciri; başarısız destroy sonrasında tekrar denemeden sahipliği
tutma; kanonik COM cihaz eşleşmesi; pending kayıt sırasında Close reddi; retained
kuyruk üzerindeki gerçek fence ile kapanış; mevcut DLL trampoline'lerinin ömrü;
final-image/native/XeMFG/manual ton yolunun kendiliğinden değişmemesi.

Bağımsız komut: python3 tools/test-fsr-sdk141.py --context
--out /tmp/fsr-context-review-evidence; sonuç 11 geçti, 0 başarısız.

Küçük bulgular ve kararlar:
1. SDK/COM çağrıları mutex altında: callback aynı owner'a dönerse deadlock.
   Mevcut böyle bir callback yok. Yeniden giriş yasağı ve ertelenmiş busy-state
   sağlamlaştırması FSR-RUNTIME-03.md'ye kaydedildi. Oyun adaptörü açılmadan
   callback konfigürasyonu doğrulanacak. Kodda giderildiği iddia edilmiyor.
2. Native owner pending/Signal/device removal/reentry çalıştırma testleri yok.
   Bu fiziksel Windows/GPU kapsamı açık; CPU ve link kanıtından ayrı raporlandı.
3. Eski devam belgesi context'i uygulanmamış gösteriyordu. Teslim dokümanı
   mevcut uygulama ve açık renderer/gönderim işlerini ayıracak şekilde güncellendi.
