# Lemmylevni 2.3.8.1 doğrulama sınırları

Fiziksel RX 9070 XT üzerinde oyun içi FPS, kare zamanı, gecikme, Fast
Passes görüntü kalitesi ve monitör sunumu bu sürümün otomatik doğrulama
kapsamının dışındadır. Gerçek oyun gözlemi olmadan belirli bir FPS
kazancı ya da takılma giderildi sonucu çıkarılamaz.

KUR testleri gerçek PowerShell ile geçici oyun dizinlerinde dosyaları, önceki sürüm yedeklerini, model indeksini ve hata sonrası geri yüklemeyi doğrular. Özgün Windows kurucusunun ve Manager'ın Windows'ta çalışması, hostun gerçek model ağırlıklarını ilk kullanımda çıkarması ve fiziksel GPU'da çıkarım yapması bu kapsama girmez. Açık `DataPath` eksik bir model kaydı içeriyorsa ilgili işlev kullanılamaz. Açıkça seçilen 0.9.0-pre3 hostu yalnız Daniel FG'yi destekler.

Daniel hızlı geçişler, tek ağ geçişi isteğinden sonra ek GPU işiyle yaklaşık
görüntü üretir. Gerçek çoklu ağ geçişleriyle aynı görünüm veya hız garanti
edilmez. Yükseltme öncesi yol açık sRGB aktarım kanıtı ister. Etiketsiz
UNORM ve kayan noktalı kaynaklarda filtre atlanır. Present yolu doğrulanmış
swapchain SDR bilgisi ister. HDR, geçersiz kare ilişkisi veya hazırlık sorunu
da filtreyi engeller. Filtre atlanırsa varsa doğrulanmış Daniel çıktısı
kullanılır ve Fast açık, kuvvet 1,00 üzerinde kaldığı sürece tek geçiş
isteği sürer. Fast'i kapatmak veya kuvveti 1,00'a çekmek kayıtlı normal
geçiş tercihini geri getirir.

Daniel'ın özel INI dosyasına yazılan model, kalite ve geçiş isteği dosya
yayınını gösterir. Hostun yeniden okuma zamanı oturumun uygun girişlerine
bağlıdır. Yeni pipeline hazırlığı sırasında NR geçici olarak durabilir.
Gerçek ağı, geçiş sayısını veya GPU süresini ölçmek için ayrıca çalışan
host gözlemi gerekir.

Eski oyunların FSR final-image yolu gerçek sahne derinliği ve görüntüden
tahmin edilen hareketi kullanır. Derinlik yoksa FSR dispatch yapılmaz.
Hareket tahmini HUD'u da içeren son görüntüye dayanır ve oyunun motor
vektörlerinden farklıdır. Bu yöntem D3D11→D3D12 ve o köprüye ulaşan 32 bit
kareleri kapsar. Doğrudan 64 bit D3D9, native D3D12 ve Vulkan'ın kendi
sağlayıcı yolları vardır.

XeFG kılavuz tanılaması kaynak ve kare durumunu görünür kılar. Fiziksel
oyunda gözlenen kılavuz kesintisinin kök nedeni bu kayıtlardan otomatik
olarak belirlenmiş sayılmaz. Güvenli kapanma/yakalama davranışı için
`FG-UYUMLULUK.md` dosyasına bakın.

Daniel MFG ile gecikme azaltımında sağlayıcının koşulları ayrıca geçerlidir.
Intel'in XeLL 1.3 rehberi, Intel dışı GPU'da gecikme azaltımı için etkin
XeSS-FG interpolasyonu ister. Daniel NR ile XeFG kullanılması ile Daniel'ın
kendi MFG çıkışı farklı yollardır. Başarılı bir XeLL bağlamı veya ayar
çağrısı tek başına gecikme kazancını göstermez.

Mevcut otomatik koruma, XeFG pacing'i yokken sabit x3 ve üzerindeki MFG'de
XeLL/LatencyFlex'i; dinamik MFG'de Anti-Lag 2'yi de kapatabilir. Önceden
zorla açılmış durum bu otomatik korumadan muaftır. Sabit çarpanlı DLSSG
yolunda Anti-Lag 2'nin gerçek/üretilmiş kare etiketi sunum sırasından
tahmin edilir. Atlanan veya eksik sunum gruplarında doğru kare türü kanıtı
yoktur; bu sürüm bu açık sınırlamayı giderilmiş saymaz. Fiziksel gecikme
ölçümü yapılmadı.

Kaynak: [Intel XeLL cross-vendor support](https://github.com/intel/xess/blob/main/doc/xell_developer_guide_english.md#cross-vendor-support).
