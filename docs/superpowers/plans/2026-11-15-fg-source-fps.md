# ANR / XeMFG kaynak FPS düzeltmesi — uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps are tracked below; keep independent edits in their assigned files.

**Goal:** Doğrulanmış gereksiz beklemeyi ve ANR geçici kılavuz kaybındaki yeniden başlatma maliyetini düzeltmek; mevcut görüntü korumalarını koruyarak iki FG yolunun gerçek maliyetini ölçülebilir kılmak.

**Architecture:** Aynı 1.6.0 tabanından dar CPU/yaşam döngüsü düzeltmeleri. XeLL'nin atlanan uyku kaydı kare başlangıç fallback'i ile tutarlı olur. ANR geçici veri kaybında interpolasyonu kapatır, kaynaklarını sınırlı süre tutar ve yalnız güncel kare verisi başarıyla kabul edildiğinde devam eder. Mevcut GPU timestamp altyapısı F5 ve NR sürelerini CPU kayıt sürelerinden ayırır.

**Tech Stack:** C++20, D3D11/D3D12, Streamline, XeLL/XeFG, HLSL, Python regresyon testleri, Windows hedef çapraz derleyici.

**Spec:** Kullanıcının 15 Kasım 2026 tarihli devam talebi; paylaşılan sohbet `6af8e42e-aae0-83eb-be10-9c4d6d7f4013`. ANR ve XeMFG birlikte ele alınacak, NR ve görüntü kazanımları korunacak. Taban `97eb6b78cc574204874f2310f0e4f7d8e6e2e11f`.

## Global Constraints

- Yeni ana sürüm çıkarmak için oyun başarısı varsayılmaz; teslim dar düzeltme adayının gerçek kimliğiyle yapılır.
- Fiziksel RX 9070 XT ve oyun ortamı burada yok; CPU/SwiftShader/çapraz derleme sonuçları oyun FPS doğrulaması değildir.
- XeFGFlipQueue, V-Sync, NR modeli, F5 seçenekleri ve çarpan kullanıcı ayarları sessizce değiştirilmez.
- Confidence eşikleri körlemesine gevşetilmez; sahne kesilmesi, geçersiz/kayıp veri ve kaynak/epoch korumaları korunur.
- Önceki `test-source`/`fgbridge` yarım çalışmaları değiştirilmeden korunur. Görüntü ölçümlerini kötüleştiren FG sıfır-hareket maskesi aktarılmaz.
- DLL tam yeni kaynak ağacından derlenir; eski `hostfix` veya VFS kaynak dosyalarının fark edilmeden bağlanması engellenir. Commit, build banner ve SHA-256 teslimde bulunur.
- Kullanıcı arayüzü/kurucu metni Türkçe; mevcut dosya/INI yedeklenir; eski DLL geri alınabilir.

## Review Focus

- Hedef dışı yerel DX12, gerçek düşük gecikme API'si, açık FPS limiti ve kapalı FG yolları mevcut uyku davranışını korumalı.
- ANR veri kaybı sırasında eski kareyle interpolasyon yapmamalı; etiket/constant/SDK hatasında kapalı kalmalı.
- Uzun veri kaybı, explicit off, provider değişimi, kapanış ve fence başarısızlığında kaynaklar kullanımdayken serbest bırakılmamalı.
- Tanılama GPU kuyruğunu bekletmemeli; eski/source değişmiş örnekler gerçek maliyet gibi yayınlanmamalı.
- Kaynak ağacı, test edilen dosyalar, derleyici girdileri ve teslim DLL'si aynı revizyonu temsil etmeli.

## Kanıt ve karar kaydı

- En yeni kullanıcı XeFG kaydında 1522 sunumun 498'i yalnız bir kare; bazı temiz pencerelerde 72 kaynak/288 SDK-kuyruk karesi / 2 saniye. SDK kuyruğu fiziksel ekran FPS'si değildir.
- `F5-HOST-ACK` atlamasına rağmen `latency_pacing` uyku bildiriyor. Kodda `sleep_last_id` güncellenmiyor; SIMULATION_START fallback'i 1200 karede 1190 ek SDK sleep üretiyor.
- ANR eski gerçek kaydında InvalidMotion/LowConfidence geçişleri var; yeni ANR düzeltmesi donanımda denenmedi.
- Ruling: `fgbridge` sıfır vektör maskesi aktarılmayacak — sentetik holdout görüntülerini kötüleştiriyor — bunun bedeli bütün confidence kaynaklı ara kare kayıplarının bu adayda çözüldüğünün iddia edilememesi.
- Ruling: Burada genel FPS başarısı yalnız yazılım testinden çıkarılmayacak — fiziksel kaynak/ekran ölçümü yok — kalan performans belirsizliği açıkça yazılacak.
- Yeni kullanıcı kanıtı: F5 açıkken son güncellemelerle 120 FPS'den 60–70 FPS'ye düşüş. Öncelik, yalnız ek beklemeler değil, önceki akıcı sürümle değişen ortak FG geçmişi kararını düzeltmek.
- Yeni kök neden adayı: 1.5.6'dan sonra düşük güven uyarısı `SetReset` girişine bağlandı. Gate'in düşük güven + iki temiz karelik toparlanma davranışı bir yumuşak uyarıyı üç reset karesine genişletiyor. Üretim koduyla sayısal tekrar oynatma yapılacak; kaynak FPS ve üretilen çıktı hızı ayrı tutulacak.

## Task 1: Host uyku kaydını düzelt

**Files:** `OptiScaler/low_latency/input/input_common.cpp`, `OptiScaler/low_latency/low_latency_tech/ll_xell.h`, `tests/test_bridge_xell_sleep.py`.

**Interfaces:** `XeLL::SkipBridgeSleep(uint32_t frameId)` yalnız mevcut dar pipelined host bypass koşulunda çağrılır; SDK'ya uyku isteği göndermeden o kareyi marker fallback'i için işlenmiş sayar.

- [x] Üretim `sleep` ve `set_marker` koduyla 1200 kare testi yaz; hedef hostta sıfır SDK sleep beklediğinde RED gözle.
- [x] Aynı testte bütün markerların korunduğunu ve hedef dışı yolların normal uyuduğunu doğrula.
- [x] Host bypass koşullarını ve kare kaydını birlikte uygula; sonraki normal explicit/fallback uykusunun geri geldiğini test et.
- [x] Testi GREEN çalıştır; loglar sadece testin doğruladığını söylesin.

## Task 2: ANR geçici kılavuz kaybını kaynak çalkalanması olmadan yönet

**Files:** `OptiScaler/framegen/dlssg/DLSSG_Common.{h,cpp}`, `OptiScaler/framegen/dlssg/DLSSG_Dx12.{h,cpp}`, `OptiScaler/with_dx12/dx11_with_dx12_sc.cpp`, `tests/test_anr_guide_hold.py`.

**Interfaces:** `PauseForMissingHostGuides()` bridge'e özel; `DisableInterpolation(bool retainResources)` SDK sonucu döndürür; `TrySetOptions(bool)` başarılı güncel kareye tekrar açılmayı bağlar. En fazla 2000 ms sıcak tutma, başarısız emeklilikte 250 ms yeniden deneme ve mevcut queue-fence sözleşmesi.

- [x] Mevcut Deactivate/on yeniden kurma davranışını gösteren üretim-kodlu RED testi kur.
- [x] Güncel depth/motion/constant/tag kabul edilmeden yeniden açılmayacak şekilde yaşam döngüsünü tamamla.
- [x] Kısa kayıp, uzun kayıp, SDK off/on/free hataları, fence timeout, explicit off, provider switch, tick wrap için GREEN doğrula.
- [x] Mevcut frame-admission, cold-start, canlı geçiş ve NR testlerini çalıştır.

## Task 3: Maliyet ve paket kimliğini açık doğrula

**Files:** `OptiScaler/dlssnr/amd/PresentExperimental.h`, mevcut telemetry testleri ve paketleme/rapor dosyaları.

- [x] Mevcut GPU timer'ın ne ölçtüğünü ve default kapalı olmasının kayıt boşluğunu incele; minimal, nonblocking örneklemeyi uygula veya mevcut seçenek üzerinden etkinleştir.
- [x] Flow ve NR ölçümleri fence tamamlanmadan okunmamalı; eksik/yanlış epoch örneği sayı gibi yazılmamalı. Mevcut güvenlik testlerini çalıştır.
- [ ] İlgili testleri genel regresyon koşucusuna ekle; beklenen tüm testleri tek revizyonda çalıştır.
- [ ] Değişiklikleri commit et, Windows hedef DLL'yi temiz kaynakla derle, banner/resource/SHA-256 kontrol et.
- [ ] Tüm dal için bağımsız inceleme yap; önemli bulguları düzelt ve gerekli kapsamı yeniden doğrula.
- [ ] Yedekleyen Türkçe kurulumu doğrula; dar DLL/ZIP, tam kaynak farkı ve dürüst sonuç raporunu teslim et; Notion'a gerçek devam kaydını yaz.

## Task 4: F5 yumuşak güven uyarısının FG geçmişini tekrar tekrar sıfırlamasını düzelt

**Goal:** Son kullanıcı yönlendirmesi olan 120 → 60–70 gerilemesinin ortak karar yolunu hedefle. F5 hareket vektörlerini, NR görüntüsünü ve modelini değiştirmeden, yumuşak güven metriğini gerçek süreksizlikten ayır.

- [x] Eski ve yeni kararları gerçek `LegacyGuideSafety::Gate`, üretim export/bridge ifadeleri ve `FinalImageHistory` ile tekrar oynat; düşen ara kare sayısını kanıtla.
- [x] Düşük güven/metrik dalgalanması ile sahne kesilmesi, kaynak/epoch değişimi, eksik/geçersiz vektör, eski/future örnek ve kanıtlanmamış GPU tamamlanmasını ayıran dar sözleşme seç.
- [x] Önce RED; sonra iki FG yolunda yumuşak dalgalanma, bütün sert korumalar, tekrar deneme ve kaynak değişimi için GREEN.
- [ ] Eski güvenlik testlerinin amaçlarını koruyarak yeni açık sözleşmeye güncelle; bağımsız inceleme ve tek revizyonda tam koşucu + DLL derlemesini tamamla.

**Ruling:** Confidence eşikleri veya vektörler körlemesine değiştirilmez. Önceki sürümün yumuşak uyarıyı telemetri olarak kullanması, geçersiz kaynakla interpolasyon yetkisi değildir. Sert süreksizlik korumaları zorunludur; fiziksel oyun FPS sonucu CPU tekrar oynatmasından çıkarılamaz.

## Uygulanan düzeltmenin sınırı

- F5 tekrar oynatması: eski 05abee7 ve yeni 97eb6b7 aynı geçerli hareket dizisini aldı. Her beş karede bir yumuşak güven uyarısı, eski sürümde 0/600, yeni sürümde iki sağlayıcıda da 360/600 reset üretti. Sabit 30 kaynak FPS ×4 varsayımında 120 → 66 sonucu çıkar; bu hesap fiziksel FPS ölçümü değildir.
- Yeni bağımsız süreklilik kararı yalnız BridgeHost yolunda tüketiliyor. Üç ardışık sonlu/geçerli örnekle geçmiş oturuyor; yumuşak güven dalgalanması bu sayacı kırmıyor. Eski quality gate, NR ve hareket vektörleri aynı. >=%98 reddedilme ve tüm sert veri/süreksizlik hataları resetlemeyi koruyor.
- İnceleme bulguları kapandı: XeLL etkin legacy interval deposu kullanılıyor; ANR SDK-off doğrulanamazsa dış bridge ve son provider Present/Present1 sınırı sunumu engelliyor.
- Kurucu gerçek PowerShell altında 15 grupta doğrulandı; byte-exact geri alma, ikinci dosya IO hatasında rollback, encoding ve kullanıcı dosyası değişikliği korumaları dahil. Gerçek yeni DLL ile son paket doğrulaması henüz yapılacak.
