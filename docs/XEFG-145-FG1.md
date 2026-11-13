# 1.4.5 FG1 — Upscaler ters derinlik düzeltmesi

## Bulgular

Kullanıcının OptiScaler(20261110-223405).log kaydı 1.4.5 / 7cdd39bd0f5f
çekirdeğini, Upscaler → XeFG yolunu ve DepthInverted=true girdisini gösteriyor.
XeFG bağlamı, XeLL ve MFGUnlocker.asi yükleniyor; SetEnabled başarılı.
Bu kayıt gerçek üretilen/sunulan kare sayısını yazmıyor.

GetCameraValues, DLSS girişinde FSR kamera parametreleri bulunmadığında
0.1/100000 varsayılanlarını alıp ters derinlik için yer değiştiriyor.
IFGFeature::SetCameraValues bu çifti olduğu gibi saklıyor. XeFG'nin yeni
BuildLhProjection doğrulayıcısı ise fiziksel yakın < uzak istiyor ve tersliği
ayrı bayraktan uyguluyor. 100000/0.1 girdisi reddedilince Dispatch, kare
sabitlerini ve PresentId'yi SDK'ye iletemeden çıkıyor; sunum yolu FG'yi bastırıyor.

Bu veri akışı gerçek kaynak gövdeleriyle CPU üzerinde yeniden üretildi.
Hatalı sürüm: FAIL NGX reversed-depth reaches XeFG projection.
Bu, logdaki başlıca giriş yolu için somut bir kod kusurudur; GPU üzerinde
başka engel kalmadığının kanıtı değildir.

## Değişiklik

Yalnız FGInput::Upscaler sınırında ters sıralı yakın/uzak değerleri fiziksel
mesafe sırasına çevrilir. Gerçek FG girişlerinin doğrulaması, derinlik yönü,
kaynak ömrü, kabul ve sunum denetimleri korunur. NaN, sıfır, negatif,
eşit ve geçersiz sonsuz mesafeler hâlâ reddedilir.

Geçersiz projeksiyon ilk üç kez açıklamasıyla yazılır. Mevcut sunum sonrası
SDK sorgusunun sonucu iki saniyelik sınırlamayla loga eklenir; yeni SDK/GPU
sorgusu yoktur. Hazırlık, gözlem eşleşmesi, sunum HRESULT, sorgu sonucu,
SDK etkinliği, FG sonucu ve SDK kare sayısı ayrı gösterilir. Başarısız
sorguda bilinmeyen alanlar -1'dir. SDK kuyruk sayısı fiziksel ekran ölçümü değildir.

## Doğrulama ve sınırlar

tests/xefg_upscaler_projection_145.py gerçek kamera üreticisi, setter ve
projeksiyon gövdesini çalıştırır. 15 durum: NGX ters/düz derinlik, yön
geçersiz kılma, FSR parametreleri, yerel FG girdilerinin değişmemesi ve
geçersiz değerlerin reddi. Fast-math ve ASan/UBSan çalıştırılır.
Ek mevcut XeFG kabul, dinamik MFG, telemetri ve NR yeniden giriş testleri
ayrıca çalıştırılır. Windows hedefi derlenir; fiziksel oyun/GPU yürütülmez.

242 adet Hudless resource is nullptr uyarısı karşılaştırma görünümündendir;
o dal FG'yi durdurmaz. Tek başına FG arızası olarak değerlendirilmez.
Yeni AMD bridge oturumunda eski deadlock hatası yoktur; 1208 owned destinations
unavailable kaydı ayrıca kalır. FG1 bu NR kaynak havuzu sorununa çözüm iddia etmez.

FSR 4.1.2'nin destekli oyundaki mevcut FFX yolu ile eski oyunlara planlanan
FSR renderer entegrasyonu ayrıdır. FG1 yeni eski-oyun FSR özelliği eklemez.

## Kullanıcı doğrulaması

Oyunu kapatıp yamayı ayrı klasöre çıkarın; YAMAYI-KUR.bat ile asıl oyun EXE'sini
seçin. 1.4.5 ve belirtilen 1.4.1 çekirdekleri hash ile doğrulanır. INI ayarları
korunur. ONCEKI-ISLEME-DON.bat son işlemi geri alır.
Oyunu yeniden açın, kayıt içinde 20–30 saniye oynayın. OptiScaler.log içinde
yeni kaynak kimliği ve XeFG tanı satırları bulunmalıdır. 2× için ısınma
sonrasında başarılı sorgu, SDK etkin=1, SDK sonuç=0 ve SDK kare=2 beklenir;
anlık geçişte 1 kare tek başına kalıcı arıza değildir. Görüntü/akış sonucu
ve bu log birlikte değerlendirilmelidir.
