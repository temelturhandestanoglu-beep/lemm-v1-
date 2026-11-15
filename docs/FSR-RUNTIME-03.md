# Lemmylevni — FSR runtime devam kaydı 03

## Sonuç

FSR 4.1.2 için gerçek SDK bağlamı oluşturucu ve Windows runtime sahibi eklendi.
Bu kodun henüz oyun renderer çağıranı yoktur. Arşiv bir kurulum yaması değildir.

`sdk_context141.cpp` gerçek SDK `GetVersions`, `CreateContext`,
`GetProviderVersion` ve `DestroyContext` işlevlerini kullanır. Listelenen gerçek
provider ID seçilir; yalnız tam `FSR 4.1.2` / `FSR 4.1.2 *` adı kabul edilir.
Create sonrasında kimlik ve ad tekrar doğrulanır. SDK'nın ömür sözleşmesine
uygun olarak create/backend/version descriptor zinciri context yok edilene
kadar sabit adreste korunur. Başarısız destroy tekrar denenmez.

`runtime_binding141.cpp`, mevcut OptiScaler FFX yükleyicisinin SR DLL'sine
referans ekler ve Detours trampoline işlevlerini alır. Export yeniden çağrılıp
kendi hook'una dönülmez. Mevcut SR/FG context yönlendirme haritası değiştirilmez.
Eski ve SDK 2.4.0 başlıkları ayrı derleme birimlerinde kalır; temel descriptor
boyutları bağlama sırasında karşılaştırılır. Boyut denetimi tam ABI kanıtı
değildir; sabitlenmiş SDK başlıkları ve doğru runtime sözleşmesi gereklidir.

`runtime_dx12_141.cpp` gerçek cihazın kanonik COM kimliğini ve Direct kuyruk
eşleşmesini doğrular. DLL, device, queue ve kapanış fence'i sahiplik altında
tutulur. Aynı context'te bekleyen kayıt varken yeni kayıt ve Close reddedilir.
Başarılı `ffxDispatch`, başarılı GPU çalışması olarak yorumlanmaz.

## Renderer entegratörünün yapacağı çağrılar

1. FFX yükleyicisinin mevcut başlatma sınırında `RuntimeDx12_141::Open`.
   Çağrılar native hook yükleme/detach işlemleriyle yarışmamalıdır.
2. Gerçek scene/depth/object motion/jitter/HUD, geçerli legacy izni, gerçek
   kaynak durumları ve üretici fence bağımlılıkları sağlandıktan sonra `Record`.
3. Kaydedilen liste gerçekten gönderildiğinde veya bir daha gönderilmeyecek
   şekilde iptal edildiğinde `FinishRecording`. Sunum başarısı yalnız gerçek
   Present sonucundan alınır. Hatalı/yarım SDK kaydı gönderilmez.
4. `Controller::commit`, gerçek gönderim ve sunum sonucuyla makbuzu tüketir.
   Kaynaklar GPU işi bitene kadar renderer tarafından tutulur; runtime sahibi
   giriş/çıkış texture'larını veya producer fence'lerini kendi başına tutmaz.
5. Artık o context'in kaydedilmiş hiçbir listesi daha sonra gönderilemeyeceğinde
   `Close`. İlk çağrı kendi kuyruğuna fence signal bırakır; tamamlanmadıysa
   false döner. Sahip tutulup sonraki tur tekrar çağrılır. true sonrası bırakılır.

Her metodun sahibi kullanım süresince canlı tutulmalıdır. `FinishRecording`
bir güvenlik sınırı veya GPU kanıt üreticisi değildir; gerçek adaptörün yaşam
döngüsü bildirimi olarak kabul edilir. Son sahibi erken bırakmak, kuyruğun
tamamlanamaması veya destroy hatası durumunda context/DLL/COM kaynakları süreç
sonuna kadar bilerek tutulur. `QuarantinedOwners()` bu olayları sayar. Normal
kapanışta Close başarıya ulaşana kadar sahip saklanmalıdır. Bu politika hatalı
entegrasyonda kaynak tüketimini artırabilir; serbest bırakılmış GPU belleğine
erişim riskini önlemek içindir.

Open/Close/destruction DllMain veya loader lock altında çağrılmaz. Mevcut sınıf
SDK/COM çağrılarında yerel mutex tutar: SDK/global debug veya D3D12 info-queue
callback'leri aynı runtime sahibine yeniden girmemelidir. Renderer bağlanmadan
önce callback konfigürasyonu doğrulanmalı; yeniden giriş gerekiyorsa mutex
dışında busy-state rezervasyonu eklenmelidir. Bu sınır bağımsız incelemede
küçük, ertelenmiş bir sağlamlaştırma olarak kaydedildi.

## Doğrulama ve sınır

- Context factory: 11 test grubu, normal ve ASan/UBSan; gerçek üretim kodu ve
  sabitlenmiş AMD başlıkları, SDK işlev sınırında casus fonksiyonlar.
- Kayıt katmanı: 17 grup; önceki policy/native guard/adaptör 93 C++ kontrolü.
- Önceki hareket referansı 27 Python testi. Sanitizer leak denetimi kapalı.
- Native owner'ın COM/Signal/device removal/yeniden giriş davranışı fiziksel
  Windows/GPU üzerinde yürütülmedi. Derleme/link bunun yerine geçmez.
- Son derleme kimliği, dosya karması ve 274 birimlik tam link sonucu
  `DOGRULAMA.json` ve `Kanitlar/Windows` içindedir.

Bağımsız inceleme: doğrulanmış kritik/önemli bulgu yok; yalnız geliştirme kaydı
olarak uygun. Fiziksel oyun/performans onayı yok. Kaynakları aynı olan Mochi,
XeMFG, MFG Unlocker, XeFGFlipQueue=off ve manuel ton yaması korunur.

Phantom Blade için verilen 1.4.1 logunda fault adresi/yığın yoktu; kullanıcı
incelemeyi erteledi. Oyuna yönelik düzeltme üretilmedi ve FSR'ye eklenmedi.

## Açık iş

Gerçek renderer adaptörü düşük iç render, nesne hareket vektörleri, render
sırasında jitter, projection/depth ve HUD ayrımını sağlamalı. Ardından üretici
kuyruğu bağımlılıkları, input/output texture ömrü, bariyerler, gerçek komut
gönderimi/sunum sonucu ve başarısız kare temizliği bağlanmalı. Mevcut final-image
gözlem yolu bu verileri varmış gibi üretmez. Yeni FSR FG bu turda eklenmedi.
