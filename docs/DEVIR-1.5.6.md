# Lemmylevni 1.5.6 — devam notu

Kullanıcının son tercihi düzeltme yaması yerine tam 1.5.6 ana paketi ve ayrı kaynak ZIP'idir. Temel, daha önce teslim edilen 1.5.5 ZIP'tir: `52b66dfe7cfda842ae2383a69940443547d282f40fbc0cd701401ede55cc8315`. Güncel kaynak kimliği teslimatın `SOURCE_REVISION.txt`, `BUILD-INFO.json` ve test raporunda bulunur; eski GitHub 1.5.5 commit'i yeni sürümün kimliği değildir.

## Gerçek geri bildirim ve düzeltmeler

BO2 / RX 9070 XT: düşük FPS, OptiScaler girişinden ANR'nin başlamaması, Interleaved etkinliğinin anlaşılmaması, ANR–XeMFG seçiminin yeniden başlatma gerektirmesi.

- Mevcut Streamline NGX keşif yolu için gereken resmi `nvngx_dlss.dll` taşıyıcısı pakette yoktu. Aynı sabit hash'li Streamline 2.14.16 arşivinden eklendi. Streamline tekrar ve iç içe başlatmaya karşı korunuyor. Bu, ANR'nin fiziksel GPU'da çalıştığının kanıtı değildir.
- NR'ye sentetik sabit depth artık gerçek oyun depth'i gibi iletilmiyor. FG nesnesi bulunmayan D3D11→D3D12 köprü yolunda gerçek depth yakalanıp doğru tüketici kuyruğuyla aktarılıyor.
- Interleaved durumuna gerçek Stage gönderim bilgisi, geçiş sayısı, motion/depth/reset, kare ve zaman eklendi. Info boyutu 856; eski 616/624/728/840 önekleri okunmaya devam ediyor. Yeni kayıtlar yeni replay/compare araçlarıyla açılmalı.
- Mevcut karenin tamamlanmasını bekleme süresi ayrıca ölçülüyor. Ek bekleme, model/kalite düşürme veya ölçülmüş FPS kazancı yok.
- x86 yardımcı host yolunda seçimin gerçek sağlayıcıya uygulanması eklendi. Oyun/host PID, IPC ve dış D3D11 wrapper normal geçişte korunuyor. Diğer native yollar için evrensel canlı geçiş uygulanmış değildir.

## Canlı geçişin hata sınırı

Menü isteği güvenli kare sınırında tüketilir. Eski sağlayıcı durdurulur; kopya ve sağlayıcı kuyrukları beklenir. Bir aday denemesi, eski sağlayıcıya dönüş ve düz D3D12 sunumu sınırlandırılmıştır. SDK temizlenemiyorsa mevcut ayrı D3D11 penceresiyle native sunuma dönüş denenir; FG/D3D12 NR kapalı kalır ve yeni canlı geçişler engellenir. Gerçek işletim sistemi pencere/cihaz kaybı yine yeniden başlatma gerektirebilir. Sahte başarılı Present veya sahte GPU üretim sayacı yoktur.

Yeni optional core export: `OptiScalerHostPresentBoundary(IUnknown*, uint64_t)`. Yardımcı EXE yeniden derlenir; x86 proxy ve IPC wire sürümü değiştirilmez. XeMFG ile ANR ayrı, alternatif çıkışlardır.

## Doğrulamanın kapsamı

Önceki düzeltme kaynağı `904bec41b48a541fc9825db8d7cbc991d8adcb8f` üzerinde 81/81 yazılım kontrol adımı geçti. CPU testleri, gerçek üretim fonksiyonları ve test doubles, yazılımsal Vulkan üzerinde sabit ağ cevabıyla Stage, Türkçe ImGui çizimi ve PowerShell işlemleri kullanıldı. Bu sonuçlar tek başına yeni 1.5.6 paketinin kurulum kanıtı değildir; son kaynak ve son paket için ayrıca kaydedilen sonuçlar esas alınır.

Windows hedefi için derleme, Windows'ta DLL yükleme veya oyun çalıştırma anlamına gelmez. Bu ortamda yeni sürüm için gerçek Windows/ANR/GPU/BO2 çalıştırması, uzun oturum, FPS ve görüntü/HUD/ten kabulü yapılmadı. Kaynaktaki Windows CI ve bootstrap betiklerinin varlığı yürütüldükleri anlamına gelmez. GitHub'a yazma girişimi otomatik yetkilendirme incelemesinde reddedildi; yeni bir yükleme yapılmış sayılmamalıdır.

## Devam edecek doğrulama

1. RX 9070 XT'de OptiScaler→ANR açılışı; NGX 126 ve tekrar slInit kaydı olmaması, gerçek üretilen kare sayacı.
2. Aynı oturumda XeMFG→ANR→XeMFG; PID/IPC, çözünürlük değişimi, kapatma/açma ve başarısız başlatma davranışı.
3. Aynı sahnede NR kapalı/açık ve Interleaved karşılaştırması; yeni completionWaitUs ve gerçek gönderim sayaçlarıyla düşük FPS nedenini ayırma.
4. Eski/yeni oyun NR/XeMFG, mevcut eski oyun FSR ve native FSR 3/3.1/4 girişleri için fiziksel regresyon kabulü.

Mevcut model, kalite varsayılanları ve kullanıcı INI'leri korunmalıdır. Evrensel eski oyun render adaptörleri, native Vulkan FSR FG girişi veya bütün oyunlarda sıfır hata bu sürümde tamamlanmış kabul edilmez.
