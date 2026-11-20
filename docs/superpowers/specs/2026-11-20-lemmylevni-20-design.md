# Lemmylevni 2.0 tasarımı

Tarih: 20 Kasım 2026. Hedef ortam: Windows 11 / AMD RX 9070 XT; mevcut x64 yolları ve x86 oyun → x64 yardımcı süreç köprüleri.

## Amaç ve kaynak kimliği

Kullanıcı, var olan özel modun bütün işlevlerini koruyan, güncel uyumlu bağımlılıkları birleştiren, tek kurulum ve geri alma paketi istiyor. Daniel bileşeni güncellenmeyecek; kullanıcının sağladığı NeuralHub v0.10.0-pre.1 kimliği ve önceki v0.9.0-pre3 uyumluluğu korunacak.

Doğrulanmış kaynak başlangıcı D6 + S1–S11 hattıdır: a5080d108594648d4795e40a1ba46a4b03848aec. Bu hat, geçmişte kaybolan özgün 1.6.5 kaynaklarının geri kazanımı değildir. Tam kurulum tabanı, Library'den edinilen Lemmylevni-1.6.4-D1-preview-Ana-Paket.zip'tir: 296321588 bayt, SHA256 f05585af1c4cb738e9bd07759c41693f2bbecce4a0672bf7b072ac024ade4691. Kurulum tabanının çalıştırılabilir altı özel bileşeni son kaynak commit'inden yeniden derlenecek.

Kullanıcı rutin kararlar için soru istemedi ve doğrudan tüm geliştirmeyi yetkilendirdi. Bu tasarımın teknik seçimleri uygulayıcı kararıdır; kullanıcı onayladı diye kaydedilmez.

## Seçilen yaklaşım

Özel C++ çekirdeği, Türkçe ImGui arayüzü ve PowerShell işlem tabanlı kurucuyu koru. Kanıtlanan upstream değişikliklerini kaynak düzeyinde birleştir; ABI'si uyumlu kapalı sağlayıcıları bütün dosya kümeleri ve lisanslarıyla güncelle. Stok OptiScaler DLL'i yerel çekirdeğin yerine konmaz; upstream 0.9 bakım dalı, yerel 10.0 geliştirme tabanının güncellemesi değildir.

Alternatif olarak her üçüncü taraf DLL'i topluca değiştirmek kaynak sözleşmesini ve eski oyun köprülerini kaybettirebilir. Yalnız bir hotfix dağıtmak ise kullanıcının tek kurulum isteğini karşılamaz. Seçilen tam paket, kaynak değişikliklerinin ve dağıtım dosyalarının kimliklerini ayrı doğrular.

## Ürün gereksinimleri

- Sürüm kimliği 2.0.0; Lemmylevni 2.0 adı. Donanım kabulü tamamlanana kadar paket kanalı candidate; kararlı veya oyunlarda kusursuz diye sunulmaz.
- NR, ANR, XeFG/MFG Unlocker, Daniel MFG, Streamline girişi → AMD XeFG, F5 kalite akışı, x86 taşıma ve Türkçe arayüz korunur.
- Mevcut kullanıcı ayarları, kalite/ölçek tercihleri, model verileri, Daniel host/model/store dosyaları kurulum/yükseltme/geri alma/kaldırmada korunur.
- Daniel özel host/model dosyaları dağıtıma katılmaz. Bilinen host 15724544 bayt, SHA256 2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89, ABI 1 / 80 bayt.
- Yeni model varsayılanı veya kalite kısıtlaması getirilmez. Desteklenmeyen API'ler için yeni destek iddiası kurulmaz.
- Genel güncelleme talebi yeni rastgele eklenti veya web uygulaması yaratmayı gerektirmez. Replit'te bağlı Lemmylevni uygulaması ve MagicPath'te mevcut mod tasarımı bulunmadı; Windows kaynak ve kurucu mevcut ortamda geliştirilir.

## Eşzamanlılık ve yaşam döngüsü

DO_NOT_WAIT Present/Present1 çağrıları, isteğe bağlı dış mutex ayarı kapalı olsa da içerideki gerçek FG durum kilidinde beklememeli. Yabancı iş parçacığı veya aynı iş parçacığı yeniden girişi DXGI_ERROR_WAS_STILL_DRAWING ile döner; kabul edilmemiş kareler zamanlamayı, kılavuzları ve SDK durumunu tüketmez. XeFG serbest kilit halinde mevcut bastırma ve native çağrı davranışını korur.

DX11/DX12 NGX source-feature release ve D3D12 Daniel shutdown, FG kaynak emekliliği reddedildiğinde başarı bildirmez ve kaynak bağlamı/parametreleri/girdileri silmez. Daniel shutdown önce cihaz ve canlı native handle durumunu değiştirmeden doğrular, sonra yerel emekliliği ister, sonra host shutdown'ı yeniden doğrular. Ön kontrol rezervasyon değildir. Geç host reddinde FG kapalı kalabilir; kaynak bağlamları korunur. Wrapper native handle release yolu, Off setter içindeki senkron release'in kendi kilidiyle reddedilmemesi için source retirement yolundan ayrıdır. Non-Daniel genel shutdown sırası korunur; bu yol için yeni genel kaynak-ömrü garantisi verilmez.

Streamline set-options eOk, seçenek kabulüdür; bir sonraki Present'te uygulanma ve GPU'nun girdileri bitirmesi farklı olaylardır. CPU sahte sağlayıcı testleri gerçek GPU emekliliğinin kanıtı olarak sunulmaz. Gerçek sağlayıcı/swapchain/kuyruk kabulü açık donanım testidir.

## Güncelleme sözleşmesi

Resmi upstream denetimi her bileşen için URL, etiket, commit, arşiv boyutu/SHA256, dosya kümesi, ABI ve lisans sonucunu kaydeder. ANR B20'nin bütün ek dosyaları birlikte taşınır. MFG Unlocker en son resmi sürüme geçer. Intel SDK zaten resmi v3.0.2 ile eşleşiyorsa bit düzeyinde doğrulanarak korunur. Mochizuki resmi GitLab v0.0.9 değişiklikleri özel lmxxf arayüzüne uygulanabilir parçalarla birleştirilir; başka arayüzlü asi dosyası yeniden adlandırılmaz. OptiScaler güncel v10 dalından yerel yamalarla uyumlu düzeltmeler seçilir ve uygulanmayan farklılıklar gerekçelendirilir.

## Dağıtım ve doğrulama

Altı temiz hedef: x64 OptiScaler.dll, x64 MochizukiNrRuntime.dll, x64 OptiScalerDx9Host.exe; x86 dxgi.dll, d3d9.dll, opengl32.dll. Her hedef aynı kayıtlı kaynak commit'ine bağlıdır. PE mimarisi, export ABI, importlar ve gömülü F5 shader kimliği kontrol edilir.

Tam paket kurucusu pinli temel arşivi/manifesti, yeni bağımlılık kilitlerini, son build ve test kanıtlarını zorunlu tutar. Hedef oyun dosyalarına yazmadan önce tüm kritik dosyaların bütünlüğünü doğrular. Kayıt, geri alma, onarım ve kaldırma gerçek PowerShell işlemleriyle, çalıştırılmayan sentetik x86/x64 oyun PE'lerinde denenir.

CPU testleri; gerçek üretim gövdeleri ve kontrollü sınır sağlayıcıları kullanır. Testin kapsamadığı native donanım davranışı ayrı kalır. Linux ortamında LeakSanitizer ptrace nedeniyle çalışmazsa bu açık kaydedilir; ASan/UBSan korunur.

Kaynaklar tek başına geri kurulabilen git bundle + restore doğrulamasıyla saklanır. Kurulum paketi, test kanıtları ve Türkçe rapor kalıcı teslim edilir. GitHub özel depoya önceki 23 dosya aktarımı otomatik incelemede reddedilmiştir; aynı işlemi farklı araçla aşmak yoktur. Son kullanıcı talebinin izin verdiği resmi depo okumaları sürer; yayımlama/özel kaynak yazımı ancak izin kapsamı ve otomatik inceleme elverirse yapılır.
