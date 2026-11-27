# 1.1 R2 düzeltme planı

**İstek:** Eski Small Experimental ve eski INT4 Mixed seçeneklerini kaldır; modun yüklenmesini hızlandır; gönderilen Space Marine çökmesini inceleyip nedenine yönelik düzeltme yap. Resmî Mochi 0.1.0 özellikleri ve çalışan diğer sağlayıcılar korunur.

**Başlangıç:** `ae499825672de77e17d31c022c0082edf8725b74`. Çalışma dalı `work/mochi-1.1-r2-20261127`. Önceki teslim arşivleri değiştirilmeyecek.

## Kanıt ve sınırlar

- 200500 logu bu kaynak kimliğini bildiriyor. Ağ hazırlığı 52,75 saniye; pipeline hazırlığı 51,48 saniye. Model hazır olmadan `temporal_post_fp32h16_grade_accel.spv` için şablon yok uyarısı ve AMD Vulkan sürücüsünde READ0 erişim ihlali oluşuyor.
- Dökümün modül, adres ve bağlamı yerel olarak incelendi. Kesin kaynak yeniden derlemesinin .text/.pdata/.rdata bölümleri dağıtılan DLL ile aynı; stack şablonsuz pipeline capture çağrısına eşlendi. Sürücüdeki hata adresi tek başına sürücü kusurunu kanıtlamaz.
- 201552 logunda ağ hazırlığı 1,40 saniye, pipeline hazırlığı 0,18 saniye; aynı accelerated shader sonrasında kayıt bitiyor. Bu, önceki paketin network cache'inin çalıştığına ilişkin ölçümdür; R2 kazancı değildir.
- Fiziksel GPU/oyun çalıştırması olmayan testler bu kapsamda açıkça etiketlenecek. Cache işi sayıları, oyun açılış hızına ilişkin ölçüm gibi sunulmayacak.

## İşler

- [x] Eski seçeneklerin menü/ABI/ayar/varlık/çekirdek yollarını kapat. Experimental → resmî Small FP8, eski INT4 Mixed → resmî Silver; göç aynı ayar yayımlama işlemi içinde ve tekrarlanabilir olmalı. Geçerli resmî model/katman seçimi korunmalı. Schema110 dosyaları da kapsanmalı.
- [x] Eski modellere özel payload/üretim araçlarını ve dört eski model kopyasının hazırlanmasını kaldır. Resmî yedi ağırlık ve gerekli özel F5/kompozisyon shaderları korunmalı. Kurucu yeni model gereksinimlerini kullanmalı; başka sağlayıcıların verisi değişmemeli. Kurulu dosya temizliği yalnız iki kaldırılmış model ve onlara özel bilinen shader/record baytlarıyla sınırlı; eski standart base alias'ları korunur.
- [x] Aynı üretim fonksiyonlarında RED/GREEN ile şablonsuz ACO cache tekrarını düzelt. Anahtar record, gerçek taşıyıcı SPIR-V, cihaz/sürücü, push aralığı, çalışma grubu ve derleme kimliğini içermeli. Bozuk/eski cache tekrar üretilebilir olmalı; GPU tamamlanma ve dosya doğrulama kuralları korunmalı.
- [x] Çöken pipeline çağrısını kesin ikiliye eşleştir. Eksik hızlandırılmış grade taşıyıcısına ilişkin düzeltme yalnız descriptor/push/çalışma grubu sözleşmesi doğrulanırsa uygulanmalı; gerçek ACO hesaplaması ve kullanıcı özellikleri korunmalı.
- [ ] Etkilenen üretim davranışlarını ve bütün CPU akışını çalıştır. Üç DLL'yi temiz kaynaktan derle. Değişen paket üzerinde kurulum/yükseltme/onarım/geri alma ve etkin Mochi yaşam döngüsünü doğrula. Başarısız denemeleri başarılı kanıta katma.
- [ ] Bağımsız kod/teslim incelemesi, kaynak kurtarma kaydı, hash doğrulanmış tam R2 paketi ve ölçüm sınırlarını içeren raporla teslim et.

## İnceleme odakları

1. Schema110 erken dönüşü eski model göçünü atlamamalı.
2. Eski host INT4 bayrağı kaldırılan modeli yeniden etkinleştirmemeli; resmî optimized INT4 iç ağırlıkları kalmalı.
3. `legacy104/shaders/runtime` içindeki kullanılan özel shaderlar eski model verisiyle birlikte silinmemeli.
4. Cache anahtarı sürücü/taşıyıcı veya logical-device binary global key değişiminde yanlış ikiliyi kullanmamalı; dosya üretimi atomik kalmalı. Bağımsız incelemenin ürettiği push_base=1/3 çakışması regresyon testine alınmalı.
5. Eski kuruluma yükseltme kullanıcı dosyalarını ve geri dönüş yeteneğini korumalı.

**Uygulama kararı:** Kullanıcının açık uygulama isteğiyle devam edilir; kaynak alanları ajanlar arasında ayrılır, bütün değişiklikler tek incelemeden sonra dondurulur. Eski model hazırlığını kaldırmak dışında kurucu işlem mimarisi değiştirilmez.
