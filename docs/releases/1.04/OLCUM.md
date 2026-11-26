# Doğrulama kapsamı

TEST-SONUCLARI.json, bu kaynak commit'inden gerçekten çalıştırılmış bütün güncel workflow adımlarını içerir. BUILD-INFO.json ve evidence/1.04/source-manifest.json kaynak ve yedi üretim rolünün byte kimliğini bağlar. Teslim doğrulama ZIP'i kurucu matrisi, x64/x86 yükseltme-geri alma-tekrar uygulama ve ayar koruma sonuçlarını taşır.

CPU testlerinde üretim fonksiyonları kontrollü Win32/D3D12/vendor test sınırlarıyla çalışır. Yazılımsal Vulkan shader testleri gerçek compute dispatch/readback yapar, fiziksel RX test değildir. Windows PE'leri pinned clang-cl/lld ve Microsoft başlık/kütüphaneleriyle derlenir; Linux'ta ürünün gerçek oyun çalışması yapılmaz.

Fiziksel kabul matrisi üç sürüm (1.0,1.03,1.04), üç oyun, iki DRED modu ve G01–G13 senaryolarından oluşur. Çalıştırılmayan hücre NOT_RUN, ölçülmeyen gate UNMEASURED olarak kalır. K01–K14 tamamlanmadan NO_GO kaldırılmaz.

İstenen/SDK tarafından hazırlanmış/GPU'da tamamlanmış/ekranda gösterilmiş kare sayıları ayrı tutulur. Eksik ETW join, unknown frame type veya NA displayed time için sayı üretilmez. Düşük güven, zaman aşımı ve eksik kaynak tek-kare oranının paydasından çıkarılmaz; yalnız açık sahne kesmesi ve kullanıcı bypass'ı ayrı sayılır.
