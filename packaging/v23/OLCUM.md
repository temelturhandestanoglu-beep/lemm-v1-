# Lemmylevni 2.3 — ölçüm ve kanıt okuma

Paket sürümü, test komutu ve test edilen kaynak aynı kayıtta bulunmalıdır.
`evidence/2.3.0/source-manifest.json` ile altı sahipli bileşenin build raporları
aynı commit ve dosya özetlerine bağlanır. CPU raporundaki her adımın çalıştırılan
betiği ve log'u ayrıca hash ile korunur.

## Karşılaştırma düzeni

Oyunun sürümünü, API'sini, çözünürlüğünü, HDR durumunu, sahnesini, sürücü ve
donanımı kaydet. NR modeli/ölçeği, F5 kalitesi ve FG çarpanını karşılaştırma
boyunca sabit tut. Isınma, shader derleme ve model kurulum aralıklarını ölçülen
kararlı aralıktan ayrı yaz. Aynı kayıt üzerinde kapalı/açık yolları sırayla
ölç; oynanış farklılığını optimizasyon kazancı sayma.

## Ayrı raporlanacak sonuçlar

| Kanıt | Gösterdiği şey |
| --- | --- |
| Kaynak/build manifesti | Hangi kaynak dosyalarının hangi ikiliye dönüştüğü |
| CPU davranış testleri | Kontrollü API sınırlarında gerçek karar ve sahiplik gövdeleri |
| Shader derleme/bytecode kapısı | Match ve Smooth girişlerinin yeniden derlendiği ve ikiliye bağlandığı |
| Yazılımsal GPU/WARP readback | Test edilen API akışının ve çıktının yazılımsal cihazdaki sonucu |
| Kurucu matrisi | Gerçek dosyalarda kurulum/yükseltme/onarım/geri alma/kaldırma işlemleri |
| Fiziksel GPU/oyun ölçümü | Belirtilen cihaz, sürücü, oyun ve sahnenin ölçülen davranışı |

Bir satır diğerinin yerine geçmez. Örneğin CPU'da modellenen fence tamamlanması
yerel GPU kuyruğunun tamamlandığını, Present çağrısının başarı dönüşü de görüntünün
ekranda gösterildiğini tek başına kanıtlamaz.

2.3 kapsamındaki MFG 1.7.2 doğrulaması resmi ZIP/DLL özetini, export sözleşmesini
ve kurucu dosya yolunu kapsar. Agility eksik-DLL koruması, NR retry göstergesi ve
native derinlik sahipliği davranış testleriyle ayrı değerlendirilir. F5 maliyet
değişiklikleri için aynı girdide çıktı eşitliği ile GPU süresi ayrı sonuçlardır.
Seçilen kuyruk, zamanlama ve Vulkan değişiklikleri kendi test kanıtı tamamlanana
kadar doğrulanmış oyun davranışı sayılmaz.

Uzun oturumda VRAM kullanımını ve bütçesini, model/extent değişimlerini, başarısız
ayırma nedenlerini ve retry zamanlarını birlikte kaydet. Derinlik açık/kapalı,
resize, HDR ve sağlayıcı değişimlerini tekrar et; her geçişten sonra eski
çıktıların kullanılmadığını ve tüketicideki kaynakların erken bırakılmadığını
incele. Güvenlik testinde başarı, FPS artışı iddiası değildir.

Teslimle birlikte gerçek ölçüm yapılmamış bir alan için sayısal kazanç yazılmaz.
Fiziksel RX 9070 XT ve kullanıcının özel Daniel modeliyle oyun kabulü ayrıca
ölçülmelidir; sürüm etiketi veya yazılımsal GPU sonucu bu kabulü sağlamaz.
Güncel test kapsamı ve açık fiziksel kabul `KNOWN-LIMITATIONS.md` dosyasında
belirtilir; tam komut ve log için ilgili kanıt raporu esas alınır.

