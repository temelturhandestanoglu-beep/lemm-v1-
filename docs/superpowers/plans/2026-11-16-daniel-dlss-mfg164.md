# Daniel DLSS MFG 1.6.4 uygulama planı

## Amaç ve sınır

Kullanıcının istediği üçüncü iç motoru, mevcut XeMFG/ANR ve Mochi NR davranışını koruyarak eklemek. Kaynak tabanı `922eb4195c428b0f03b4619c218d3761c8278647`; tasarım `docs/superpowers/specs/2026-11-16-daniel-dlss-mfg164-design.md`.

Gerçek host: SHA-256 `5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`. Public core NGX adaydır; private HostStart çağrılmayacak. Tamamlanan her görev, CPU, Windows başlangıcı, GPU veya oyun kanıtı olarak doğru sınıfıyla kaydedilir. Önceki 6/6 derleme ve 35/35 grup bu değişikliğin testi sayılmaz.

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

Görev 3 yalnız Windows loader/device/Init/capability alt kontrolüdür. İlk Present'i çalıştırmadığı için gecikmeli compute başlangıcı, stage/hook kurulumu veya tam G0 kabulü bu araçtan çıkarılmaz. Ürüne bağlama için bu sonuca ek olarak gerçek stage/hook gözlemi ve FG-only çalışma sınırı gerekir. Bu sonraki koşullar yeterince doğrulandığında:

- [ ] Ayrı Daniel provider; explicit `neuralhub_host.dll` seçimi, model DLL'iyle isim çakışması yok.
- [ ] Dosya keşfi sırasında DLL çalıştırma yok; yalnız seçili Daniel yüklenir. Eksik Daniel başka motorun başarısı olarak gösterilmez.
- [ ] Sabit Daniel kimliği ve XeMFG → ANR → Daniel görünür sırası; restart/lifetime kuralı korunur. Ayrı enum gerekirse mevcut enum değerleri korunur, genel Custom taraması Daniel hostunu yüklemez.
- [ ] Hosttan yalnız FG capabilities yayınlanır; mevcut SR/NR/RR alanları değişmez. Açık FG-only ayarlar ve gerçekten okunan config/stage logu doğrulanır.
- [ ] GetCurrentSettings wrapper→native çözümü Release yarışlarıyla sınanır.
- [ ] Daniel ayrı tanılama kimliği kazanır; ANR ölçümleri yeniden adlandırılarak Daniel sayılmaz.
- [ ] Mevcut DX12 ve DX9/DX11/x86 host girişleri bağlanır. OpenGL/Vulkan/D3D10 eksik presenter yolları tasarım matrisine göre ayrıca uygulanır; menü engelini kaldırmak destek sayılmaz.

## Görev 5 — Derleme, gerçek oyun ve teslim

- [ ] Son temiz kaynak kimliğiyle gerekli altı bileşeni yeniden derle.
- [ ] İlgili regresyonlar, kurulum/yükseltme/geri alma/kaldırma ve kullanıcı runtime dosyası sahipliğini doğrula.
- [ ] NR kapalı/açık ve FG kapalı/açık karşılaştırmasında gerçek sağlayıcı, kaynak FPS ve sunum kanıtı topla.
- [ ] Uygulanmış API yollarını ayrı raporla; çalıştırılmayanı geçti sayma.
- [ ] Dağıtım izni doğrulanmamış Daniel/NVIDIA ikililerini ana ZIP'e gömme; kullanıcı kurulumundan yerel başvuru/içe aktarma kullan.
- [ ] Yalnız gerçek son duruma uygun paket/kanıt/SHA-256 üret. Hazır olmayan eski 1.6.4 adayını Daniel tamamlanmış gibi teslim etme.

## Mevcut durum

Kaynakta yeni, henüz ürün seçimine bağlı olmayan NGX köprüsü ve bağımsız tanılama aracı vardır. Mevcut FG sağlayıcıları, F5 shaderları ve Mochi çalışma yolu değiştirilmedi. Köprü 18 CPU testini, mevcut Custom yolu 89 regresyonu ve wrapper 31 taşınabilir testi geçti. Köprü Windows hedefiyle de derlendi; probe EXE x64 olarak derlendi. İlk Wibo denemesi program girişinden önce AMD64 mimari engeline takıldı; host DLL ve NGX çağrısı burada çalıştırılmadı. Tam release runner, değişen tracked source kimliği nedeniyle testleri başlatmadan durdu; bu gate aşılmadı ve tam regresyon sonucu üretilmedi.

Görev 4/5 tamamlanmış değildir. Hazırlanan teslim yalnız bağımsız ön kontrol aracıdır; Daniel entegre edilmiş 1.6.4 ana paket değildir. G0/G2/G3/G4/G5 açık kalır. Bağımsız source review, köprüde ve probe'un son sürümünde açık P0/P1/P2 bulgu raporlamadı; gerçek GPU kabulünün yerine geçmez.
