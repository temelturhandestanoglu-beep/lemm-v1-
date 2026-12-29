# Oyun ayarı danışmanı · 2.1.23 araştırması

**Karar** · CPU ve menü deneyi geçti. Oyunda daha iyi görüntü veya FPS veren bir ayar henüz ölçülmedi. Mevcut seçim ilk adaydır. Silver Optimized Quality + Sade 2.00 kişisel karşılaştırma referansıdır. Sade 3.00 yalnız ayrı bir deneme olarak seçilir.

[Deney sonuçları, başarısız denemeler ve açık işler](DENEY.md) · [Karar kodu](../../../OptiScaler/menu/GameAdvice.h) · [Panel](../../../OptiScaler/menu/GameAdvicePanel.h) · [Tek komutla test](../../../tests/lemmylevni2/advice_check.py)

## Kullanım

1. **Insert → Etkin ayarlar → Oyuna göre öneri (önizleme)** bölümünü açın. Başlangıçta kapalıdır. Açmak ve sayfa değiştirmek tercih yazmaz. Temel görünümde **Karar verileri** bölümünü açarak ayrıntıları görebilirsiniz.
2. Mevcut NR isteğini, etkin ağı ve koruma nedenini okuyun. **A'yı ölç** etkinse seçip menüyü kapatın. İlk doğrulanmış NR çıktısından sonra 3 saniye hazırlık ve 90 saniye ölçüm yapılır. Yükleme ekranlarından kaçının. Erken menü açılışı ölçümü geçersiz kılar. İptal için mevcut **Ölçüm** menüsü kullanılır.
3. **Öneriyi incele** veya **Düzenle veya kilitle** altında geçiş, Sade gücü, profil ve profil gücünden birini seçin. Kilit aynı alanın önerilmesini ve uygulanmasını engeller. Ağ her iki kolda sabittir. Başka bir ağa geçmek için danışmanın dışındaki mevcut NR menüsü kullanılır. Güç ve geçişin birlikte değişmesi gerekiyorsa danışman geçişi reddeder.
4. **Onayla ve B'yi dene** yalnız gösterilen alanı oturumluk değiştirir. Önerinin dayandığı A ölçümü bu arada eskirse taslak iptal edilir. Elle seçilen denemeler için görüntü yolunun doğrulanması gerekir. A ölçümü olmadan maliyet kıyası yapılamaz. **A'ya dön** ve **B'yi dene** ile aynı sahneyi tekrarlayın. B ölçümü de ayrı bir ısınma ve 90 saniyelik koşu gerektirir. Aynı sahneyi ve kamerayı yeniden kurmak oyuncunun denetimindedir. Menü koşulları doğrular, sahne anlamını veya eşit kare dizisini doğrulayamaz. Eşlenmiş A/B'de kişisel tercihinizi belirtebilirsiniz. Karar FPS veya estetik puanı üretmez.
5. **Geri al / A/B bitir** deneme alanını önceki durumuna döndürür. Sonradan elle değiştirilmiş alan korunur. **Oturumda B'yi tut** geri alma işlemini sonlandırır ve geçici seçimi bu oturumda bırakır. Sonra başka bir alanı tek başına deneyebilirsiniz.
6. **Oyun tercihi → Bu oyuna kaydet** etkin, doğrulanmış görünümü ve kilitleri yerel danışman kaydına yazar. Bir sonraki açılışta otomatik uygulama yoktur. **Kaydı oku** ile görüntüleyin, istediğiniz değeri seçip yeniden onaylayın. **Kilitleri al** kilitleri açıkça geri çağırır. **Bu oyunu unut** yalnız o anahtarın danışman kaydını kaldırır. Bilinmeyen kimlikle dosya işlemi yapılmaz.

## Gözlem ve karar sözleşmesi

| Bilgi | Kaynak ve kullanım sınırı |
|---|---|
| Oyun | `dllmain.cpp` → `Util::GetExeInfo` mevcut adı ve sürümü okur. `ApplyGameConfigs` başlangıçta değer yazabildiği için panel tekrar çağırmaz. `GameAdviceLive.h` içindeki `Probe` süreç yolunu yalnız yerel kimlik için kullanır. |
| x86 | `tools/dx9-x86/bridge.h` ve `host.cpp` sözleşmesindeki kanal öneki, PID argümanı ve kök pencere sahibi eşleşmelidir. DX9, DXGI ve GL köprüleri ayrıdır. DXGI köprüsü DX10/11 ayrımını kanıtlamaz. Ortak hostun adı ve sürümü oyunun yerine kaydedilmez. |
| Görüntü | `AmdBridge.cpp::Run` ile `PresentExperimental.h::Frame` gerçek NR noktasını ve kılavuzlarını yayımlar. `MenuFeature` etkin render ve çıkış boyutlarını, yükselticiyi ve dinamik çözünürlüğü taşır. Present'te son görüntünün boyutu bilinir, oyunun iç render ölçüsü açık kalır. Merkez ağırlıklı giriş, uyuşmayan alan veya kırpma karşılaştırmayı durdurur. |
| Derinlik ve hareket | SR yolunda bağımsız derinlik, yön, ölçek ve boyut denetimlerinden geçen motor hareketi gerekir. Present'te gerçek derinlik kopyası yoksa 0,5 yapay derinlik ile F5 veya diğer optik akış ayrıca gösterilir. Jitter, reddedilmiş hareket biçimi, kapalı geçmiş veya bilinmeyen yön çekimserlik nedenidir. Piksel güveni ve ileri-geri tutarlılık ölçülmedi. |
| Renk | SR giriş beyanı ve özellik bilgisi eşleşmelidir. Çıkışta PQ/HLG, doğrusal sinyal ve tam aralık RGB Rec.709 ayrı değerlendirilir. RGB10 tek başına yeterli değildir. Doğrulanmış x86 köprüsünün 8 bit varsayılanı yalnız yardımcı sürecin tamponunu tanımlar. Belirsiz çıktı ve doğrusal sinyal değişikliği engeller. Renk dönüşümü yapılmaz. |
| Model ve donanım | `MochizukiBackend::RefreshRuntimeStatus` modelin bildirdiği seviye, mimari, boyut, geçiş, reddedilen hareket ve NR GPU medyan/P95 değerlerini paylaşır. `MochizukiNrRuntime.cpp` içinde `infoOptimized = 1 + layers` ve 2.1.22 yolu `layers = 0` kullanır. Quality için etkin değer 1, FP8 yolu, ACO ve Silver isteği gerekir. Sade için etkin geçiş 7 olmalıdır. Gösterilen güç kullanıcı seçimi olarak okunur. Birincil kartın ayrılmış belleği boş VRAM'i göstermez. |
| Güncellik | `Status222::Result` ve `GameAdvice::Series` aynı nesil ve akışta üç farklı, gönderilmiş, güncel ve kaynak kimliği eşit girdi bekler. Kare ve ağ bilgisi bir saniyeden genç olmalıdır. Gecikme, geçiş, hatalı gönderim, kesme, geriye giden zaman veya sayaç seriyi bozar. Gönderim GPU tamamlanması sayılmaz. |
| Maliyet | `Benchmark222::Meter` gerçek giriş aralıklarını sayar. `Comparison` ayrı ölçüm numarası, yapılandırma, nesil, akış, boyut ve yol eşleşmesi arar. Geçerli en az 100 aralık, bire bir NR kaynakları ve kesintisiz koşu gerekir. Yardımcı süreç, eksik veya gecikmeli çıktı kabul edilmez. Üretilen kareler ortalamaya girmez. P99 ölçüm işçisinden gelir. |
| Geçerlilik | Çözünürlük, model boyutu, API, sunum, renk, aygıt, pencere, odak veya temel görüntü tercihi değişirse taslak ve kıyas yeniden değerlendirilir. Kilitler oyun kimliğine bağlıdır. Ölçümün kendi bitişinden itibaren 180 saniyelik sınır deneysel bir seçimdir. 50 ms üstü aralık, mevcut sayacın takılma işaretidir. Böyle bir A koşusunda yeni aday sunulmaz. Bu eşikler fiziksel pilotta ayarlanmadı. |

## Tercih güvenliği

`GameAdviceTrial.h` bir değişiklik için gerçek `CustomOptional` nesnesini kopyalar. Onaydan sonra `set_volatile_value` kullanır. Uygulama ve geri alma, eksik anahtar, açıkça seçilmiş varsayılan ve oturum değişikliğini ayrı tutar. Geçiş ve Sade gücü birlikte uygulanmaz. Sade ve Ekstrapolasyon'un kalıcı güç bellekleri ile eski yöntem anahtarına yazılmaz.

`GameAdviceProfile.h` kaydı `%LOCALAPPDATA%/Lemmylevni/GameAdvice` altında tutar. Anahtar tam süreç yolu, varsa yerel oyun sürümü, kaynak ve sunum API'sinden türetilir. Sürüm bilgisi olmayan yapımlarda aynı yoldaki güncelleme ayrılamayabilir. Yeniden okuma ve onay bu nedenle de gereklidir. Dosyada yol, oyun adı, ekran görüntüsü veya performans geçmişi yoktur. `LGA1` biçimi geçişi, Sade gücünü, profili, profil gücünü, kilitleri, sürümü ve bozulma denetimini içerir. İndeks ve sağlama değeri kimlik doğrulama sağlamaz. Dosya işi modülü tutan arka plan çalışanında yürür. Kilit, önceki sürüm denetimi ve aynı dizinde geçici dosya üzerinden değiştirme kullanılır.

Hale ve NR iz araştırmaları bağımsızdır. Danışman #503, titreşim, hale, renk eşleme, FG, gecikme, sınır, VSync, HDR, sürücü ve oyun çözünürlüğü ayarlarını değiştirmez.
