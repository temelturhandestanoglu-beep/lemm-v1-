# Daniel DLSS MFG 1.6.4 uygulama planı

## Amaç ve sınır

Kullanıcının istediği üçüncü iç motoru, mevcut XeMFG/ANR ve Mochi NR davranışını koruyarak eklemek. Kaynak tabanı `922eb4195c428b0f03b4619c218d3761c8278647`; tasarım `docs/superpowers/specs/2026-11-16-daniel-dlss-mfg164-design.md`.

Gerçek host: SHA-256 `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`. Eşleşen stub ile doğrulanan 80 bayt HostStart ABI 1, public core NGX adapterından önce kullanılır. İlk yalnız-public-Init varsayımı gerçek hostun kayıt kapısını aşmadığından değiştirilmiştir. Her görev CPU, Windows hedef derlemesi, Windows yürütümü, GPU veya oyun kanıtı olarak doğru sınıfıyla kaydedilir. Önceki 6/6 derleme ve 35/35 grup bu değişikliğin testi sayılmaz.

## Görev 1 — Host kimliği ve güncel sözleşme kaydı

- [x] Gerçek hostun manifest boyut/hash eşleşmesini doğrula.
- [x] Export grubunu ve ownership tanılama metnini standart PE/metin incelemesiyle kaydet.
- [x] Tasarımda eski host-eksik engelini kaldır; FG-only ve gerçek Windows kabulünü ayrı tut.
- [x] Yeni kanıtları kaynak kaydına al; Notion'a son durumu geçmişi koruyarak ekle.

## Görev 2 — Ayrı NGX çağrı köprüsü

İlk parça OS/menüden bağımsız bir public NGX köprüsüdür. Gerçek ürün seçimi bu parçanın yalnız CPU testini geçtiği gerekçesiyle etkin sayılmaz.

- [x] Önce davranış testi: host-owned capability sorgusu; foreign Populate kullanılmaması; caller tablosunun Destroy'a verilmemesi.
- [x] `DanielNgxBridge` içinde public core fonksiyon tablosu ve Init/capability durumu; sadece FG capability alanlarını yayınlama.
- [x] Scratch/Create/Evaluate caller parametre nesnesini aynen iletsin; SR/NR/RR Create kimliği reddedilsin. Bilinmeyen key/type dönüşümü ve otomatik çağrı tekrarı olmasın.
- [x] GetCurrentSettings native handle çağrısı için ayrı method. Wrapper registry çözümü Görev 4'tedir; fake callback testi Daniel ABI doğrulaması sayılmaz.
- [x] Hata/eksik export/null handle/kapasite yok/geçersiz kapasite yolları; Init başarısızken feature çağrısı olmaması.
- [x] Önce kırmızı testi gözle; sonra üretim gövdesini ekle, anlamlı CPU testleri ve mevcut ilgili regresyonu çalıştır. 18/18 yeni test ASan/UBSan, 89/89 mevcut Custom test geçti; sahte DLL/GPU sınırı kaydedildi.

## Görev 3 — Gerçek Windows tanılama aracı

Bu görev tarihsel ön kontroldür; kullanıcı daha sonra ayrı araç istemediğini belirtti. Güncel ürün yolu aşağıdaki entegre Task 4'tür. Araç ana paket gereksinimi veya entegrasyon teslimi olarak sunulmaz.

- [x] Aynı public core typedefleriyle bağımsız Windows x64 araç derle. Runtime tam dosya yolundan alınır; oyun DLL/INI'sine kurulum yapan kod yoktur.
- [x] Gerçek D3D12 device, NGX Init ve host-owned parametre gözlemi için yürütülebilir kod hazırlandı. Fiziksel AMD seçimi host yüklenmeden önce yapılır; en yüksek ayrılmış video belleği tercih edilir. Bu kod burada Windows'ta çalıştırılmadı.
- [x] Private bootstrap veya sahte device/command list kullanılmaz. Init başarısızsa sonraki bağımlı parametre çağrısı yapılmaz.
- [x] Araç konfigürasyonun gerçekte okunmasını bilinmiyor bırakır; FG Create/Evaluate/Present çağrılmaz ve sonuçta açıkça işaretlenir.
- [x] Wibo AMD64 başlatma hatası ham kanıtıyla korundu; başarı sayılmadı.
- [x] Wrapper host ve kendi EXE hash'ini yeniden doğrular; ayrı çalışma dizini, eşzamanlı/boyutu sınırlı stdout/stderr ve timeout/crash ayrımı vardır. Mevcut oyun/global INI veya registry yazılmaz; hostun kendi yan etkileri doğrulanmış sayılmaz.
- [x] Rapor ZIP'i altı dosyalık açık liste kullanır; DLL/model/INI/dump veya bütün çalışma dizini arşivlenmez. Otomatik ağ gönderimi yoktur.
- [x] Wrapper ve gerçek probe formatter/protokol sınırı 31/31 taşınabilir testten geçti. Bunlar Linux PowerShell ve sahte child process testleridir; Windows host sonucu değildir.
- [ ] Hazırlanan aracı gerçek Windows/RX 9070 XT'de çalıştır ve raporu incele. Bu ortamda bu aşama uygulanamadı.

## Görev 4 — Ürüne bağlama ve FG-only kabulü

Kaynak entegrasyonu ve CPU sınamaları, gerçek Windows kabulünden ayrı ilerler. Kullanıcının talebiyle review edilebilir entegre aday hazırlanır; gerçek stage/hook/GPU/Present gözlemi olmadan kararlı sürüm kabul edilmez.

- [x] Ayrı Daniel provider; explicit `neuralhub_host.dll`, tam host/model karması, private Store + mevcut Data/index.ini doğrulaması.
- [x] Keşifte DLL çalıştırma yok; sadece seçili Daniel worker'da başlar. Eksik Daniel için başka motor denenmez; yanlış cache kimliği reddedilir.
- [x] Enum 6 ve XeMFG → ANR → Daniel sırası, restart kuralı, istenen/etkin seçim ayrımı ve bekleyen host geçişinde tercihin korunması.
- [x] Host-owned capability tablosunu sadece host bırakır; caller FG alanları yerel Set ile yazılır, SR/NR/RR alanları korunur.
- [x] GetCurrentSettings wrapper→native çözümü ve eşzamanlı Release CPU testleri.
- [x] Ayrı Daniel tanılama kimliği; bilinmeyen output/eval sayıları uydurulmaz, ANR ölçümleri Daniel sayılmaz.
- [x] Mevcut D3D12 tabanlı DLSSG/legacy host girişleri bağlandı. Desteksiz Vulkan Create/Create1/scratch yolları native başka motora düşmeden reddedilir.
- [x] GetProcAddress yönlendirme readiness, exact-host caller bypass, tek menü için tuş filtresi ve kalıcı DLL/hook ömrü.
- [x] Geciken bootstrap sonrası bekleyen Init'in sahipliğini ve capability hatasından sonra device ömrünü bağımsız inceleme ile kapat. Bekleyen istek metin/path ömrüne sahiptir; opaque InternalData gecikmeli saklanmaz; device COM referansı capability hatasında da korunur.
- [x] Dört public Init exportunda zaten başlatılmış NGX yolundan Daniel yeniden denemesini ve public Shutdown admission sonucunu koru. Yanlış device/busy/hata, ortak SR/global temizliği başlatmaz; typed başarılı kapanış provider'ı yalnız bir kez kapatır. Gerçek export gövdeleri 28 + 15 ASan/UBSan senaryosuyla bağımsız doğrulandı.
- [x] Genel provider/input/output ve Save Settings yollarında restart tercihini koru; ANR hızlı düğmesini yalnız paketlenen sağlayıcı adına bağla. OptiScaler, ortak FSR FG ve FSR 3.0 → Daniel kimlikleri gerçek menü/INI/boot gövdelerinde sınandı.
- [ ] Gerçek Windows'ta ilk Present queue eşleşmesi, compute hazır oluşu ve FG-only hook birlikte çalışmasını gözle.
- [ ] OpenGL/Vulkan x64 final-image ve D3D10 x64 için eksik Daniel presenter yollarını uygula; native Vulkan feature export grubu hostta yok. Menü engelini kaldırmak destek değildir.

## Görev 5 — Derleme, gerçek oyun ve teslim

- [ ] Son temiz kaynak kimliğiyle gerekli altı bileşeni yeniden derle.
- [ ] İlgili regresyonlar, kurulum/yükseltme/geri alma/kaldırma ve kullanıcı runtime dosyası sahipliğini doğrula.
- [ ] NR kapalı/açık ve FG kapalı/açık karşılaştırmasında gerçek sağlayıcı, kaynak FPS ve sunum kanıtı topla.
- [ ] Uygulanmış API yollarını ayrı raporla; çalıştırılmayanı geçti sayma.
- [ ] Dağıtım izni doğrulanmamış Daniel/NVIDIA ikililerini ana ZIP'e gömme; kullanıcı kurulumundan yerel başvuru/içe aktarma kullan.
- [ ] Yalnız gerçek son duruma uygun paket/kanıt/SHA-256 üret. Hazır olmayan eski 1.6.4 adayını Daniel tamamlanmış gibi teslim etme.

## Mevcut durum

Ürün entegrasyonu `D1-preview` kaynağındadır. Yeni gerçek üretim gövdeleriyle portable bootstrap/input/menu/session/provider/export akışları sınanır; sınırdaki Win32/host/GPU nesneleri sahtedir. Cross compiler gerçek Windows başlıklarıyla kaynakları derler; bu, Windows'ta yürütme değildir. Gereken altı bileşen ve genişletilmiş regresyon/kurucu kapıları son temiz kaynak kimliğine bağlanır.

Kaynak incelemesinde bulunan sessiz Vulkan fallback, routing-hook kurulumu, stale capability sonucu, dört NGX Init exportunun erken dönüşü, public Shutdown admission ve menü tercih kaybı için kırmızı/yeşil testler eklendi. Device sahipliği ve gecikmeli Init tamamlaması ayrıca sınandı. Bağımsız son kaynak incelemesinde açık doğrulanmış P0/P1/P2 kalmadı; bu sonuç Windows/GPU kabulü değildir. İlk Present queue eşleşmesi ve fiziksel çıktı hâlâ runtime kabul koşuludur. `stable_release_accepted=false`; G0/G2/G3/G4'ün gerçek oyun koşulları kapatılmadan “her şeyle uyumlu kararlı sürüm” denmez. Son temiz derleme, geniş regresyon ve kurucu sonuçları kaynak dondurulduktan sonra ayrı sürüm kanıtına yazılır.
