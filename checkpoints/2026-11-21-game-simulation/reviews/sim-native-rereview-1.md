# WARP simülasyonu, birinci düzeltme incelemesi

**Karar:** P1 giderildi. P2 giderildi. Bu iki bulgu açısından Windows CI çalıştırması başlatılabilir. İncelenen altı dosyalık düzeltme yeni bir engel göstermedi.

**İncelenen değişiklik:** `f2628f3..45346c4a2d3743d6cc35221a15f504d536c222c1`. Entegre commit `4d73d96`. İnceleme önceki zamanlama ve tampon ilerlemesi bulguları ile düzeltmenin etkilediği kodla sınırlı tutuldu.

| Bulgu | Kaynak ve kontrol sonucu |
|---|---|
| P1 · Sürdürülen çalışma ve zaman tutarlılığı | Doğrulayıcı ilk ve son tamamlanmış grubun mikro-saniye bitişlerini kullanıyor. Grup olaylarını başlangıç ve bitişin milisaniye aralığına yerleştiriyor, seri sunum sürelerini grup iş süresiyle karşılaştırıyor ve grupların mikro-saniye düzeyinde örtüşmesini reddediyor. Gruplar arasındaki tek boşluk 1 saniyeyi aşamıyor. 50 ms hedefi üstündeki pozitif bekleme fazlaları ayrı toplanıyor. Bu yaklaşım GPU işinde geçen süreyi boş beklemeden ayırıyor. Yeniden hash’lenen kontrollerde 50 saniyelik boşluk, oturumun %10’una yayılan fazla bekleme, imkânsız sunum süresi, grup dışı olay ve 1 µs örtüşme kendi denetimleri tarafından reddedildi. |
| P2 · Sunulan tamponun ilerlemesi | Yerel çağrı iki gerçek DXGI indeks sorgusuyla çevreleniyor. Doğrulayıcı iki tamponlu fixture’ın bayraksız S_OK sonucunda indeksin dönmesini, sunuma giren indeksin geri okuma indeksiyle, sonraki görüntünün de önceki çağrının çıkış indeksiyle eşleşmesini istiyor. Kontrol swapchain başına tutuluyor. Resize geçmişi sıfırlıyor, TEST için koşulsuz dönüş aranmıyor, kilit reddinde iki indeks de −1. Yeniden hash’lenen sabit indeks ve ardıl indeks kopması ayrı ayrı reddedildi. |

50 ms hedefli pozitif kontrol 6.001 grup ve 24.002 görüntüyle, grup başına 10 saniye süren ve ara vermeyen pozitif kontrol 31 grup ve 122 görüntüyle geçti. Her ikisinde de ilk ve son tamamlanma arası 300 saniye. Kaynak düzeltmesi, yeni süreç-yerel yüksek çözünürlüklü bekleme zamanlayıcısı, kontrol kodu ve dokuz izin sonuçları karşılaştırıldı. Entegrasyon kaydı dokuz test için çıkış 0 ve 3,376 saniye bildiriyor. Bu incelemede testler ve derleme tekrarlanmadı.

Bu onay CI'a giriş içindir. Dokuz iz sentetik doğrulayıcı kanıtıdır. Windows WARP koşusu, gerçek Present ve piksel sonuçları, debug kuyruğu ile beş dakikalık gerçek oturum henüz yürütülmedi. Fiziksel ekranda görüntülenme kabulü açık kalıyor.
