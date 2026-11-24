# Alpha11 seçilmiş kararlılık düzeltmeleri

Mustafa'nın ekleme isteği, son 2.3.6 kaynağı
`95356098ea943304d35ffa440c8f32922788dfd9` üzerinde uygulanır.

## Yaklaşım

Tüm upstream paketi özel NR/FG/F5 yollarını değiştirebilir; yalnız raporlamak
ekleme isteğini karşılamaz. Asistanın teknik tercihi, eksikliği doğrulanan iki
düzeltmeyi ayrı davranış testleriyle uyarlamaktır. Önceki devam yetkisi geçerlidir.

1. Sahip olunan FG allocator/list proxy'sini native nesneyle değiştirirken
   native AddRef → owned proxy Release → assignment. Ödünç factory/queue girdileri
   ve CheckForRealObject sözleşmesi değişmez.
2. FG-owned Vulkan görüntü listesi dış dolum çağrısında fazla kapasiteyi başarılı
   gerçek sayı sorgusuna sınırla. CreateSwapchain minImageCount değişmez.

Model/çözünürlük/kalite/keskinlik varsayılanı ve Daniel NR native komut-listesi
ve kuyruk keşfi korunur. Yeni runtime/model/OpenRR eklenmez. Kullanıcıya test/log
görevi yok. Yeni kullanıcı paketi/release yok; mühürlü ZIP'ler değişmez. CPU ve
derleme kanıtı fiziksel GPU/oyun/FPS veya F5 sorununun kapandığı anlamına gelmez.

## Kaynaklar ve kabul

- https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.1.0-alpha11
- https://github.com/optiscaler/OptiScaler/commit/6b4933f940d9a3330fcd6b9d208c6563f1e0e2f9
- https://github.com/optiscaler/OptiScaler/commit/eead1e72dfe9213545275a1b84caeaa0bfb2d114

Eski kod beklenen test hatalarını üretmeli, düzeltilmiş kod aynı kontrolleri
geçmeli. COM'da 16 owned oluşturma noktası, tek native referans, same-object ve
QI hataları; Vulkan'da küçük/eşit/büyük dizi, sorgu/hata/yönlendirme ve sentinel
sınırları kapsanır. Mevcut CPU workflow, temiz Windows hedefli çekirdek derlemesi
ve bağımsız inceleme yapılır; kaynak ve kanıt özel depoda saklanır.
