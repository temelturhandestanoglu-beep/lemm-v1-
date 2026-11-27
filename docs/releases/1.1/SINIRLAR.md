# 1.1 Base R2 — doğrulanan kapsam ve açık koşullar

## Oyun ve donanım sonucu

Bu paketin hazırlanması sırasında gerçek Windows, fiziksel AMD GPU ve oyun çalıştırılmadı. Derleme, CPU davranış testleri, hata enjeksiyonları, yazılımsal Vulkan ile çalışabilen kontroller ve gerçek kurucu işlemleri ayrı kanıtlardır. Bunlar gerçek sürücü kabulünün yerine geçmez. `stable_release_accepted`, `windows_gpu_verified` ve ölçülmemiş performans alanları bu yüzden `false` kalır.

## Kaynak yolları

Mochi 0.1.0 resmî yolu ile Lemmylevni uyumluluk yolu aynı anda yeni GPU işi kabul etmez. Yol veya ayar değişirken eski işin tamamlanması beklenir. Tamamlanması ispatlanamayan kaynak serbest bırakılmaz; geçiş bekleyebilir veya açık bir hata gösterebilir. Sadece kare sayısı ya da geçen süre, GPU tamamlanması sayılmaz.

Native çekirdek, etkin çalışma dönemi boyunca host tarafından doğrulanmış tek bir ayar kopyasını okur. Dosya düzenlemesi ve model kısayolu yeni dönemi talep eder; önceki GPU işi devam ederken yeni model araya alınmaz. Doğrulanmış model ve shader dosyaları o dönem boyunca değiştirmeye karşı açık tutulur.

Resmî katman, Frame Reuse ve Passthrough ayarlarının çalışma yolu açıkça belirtilir. Uyumluluk yoluna özel Neural Detail tercihi korunur; desteklemediği resmî yolda uygulanmış gibi gösterilmez. Eski Experimental ve INT4 Mixed seçenekleri R2'de kaldırılmıştır; aynı ailedeki resmî modele yapılan göç ayrı bir davranış değişikliğidir.

## Resmî işlevlerin kendi koşulları

- Frame Reuse, resmî kaynağın desteklediği Present yolunda, geçerli hareket verisi ve eşlenmiş gecikmeli girdilerle çalışır. Interleaved ile birlikte kullanılamaz. Kaynağın desteklemediği ReShade yolu bu pakette destekleniyor diye sunulmaz.
- D3D12, D3D11 ve Vulkan yolları oyunun sunduğu kaynaklara, kaynak durumlarına ve sürücü yeteneklerine bağlıdır. Eksik girdiler sessizce uydurulmaz.
- Bazı resmî ayarlar oyun yeniden başlatılmasını gerektirir. Arayüzdeki bu gereksinim kaldırılmamıştır.
- Resmî optimize INT4 düzeyleri korunur. Eksik, bozuk veya yanlış hash taşıyan seçili ağırlık kullanılmaz.
- F5'in önceki kararsız yolları korunmuştur. Resmî ekran görüntüsü F5'i devralmaz.

## Tanılama sınırı

İlk 1.1 paketinin RX 9070 XT / AMD 26.11.2 kaydı, eksik h16 grade-accel taşıyıcısı sonrasında `vkCreateComputePipelines` capture çağrısında erişim ihlalini gösterir. R2 aynı hesaplama için mevcut taşıyıcıya yönelir. CPU API testleri ve gerçek shader/ACO dosyalarının arayüz-splice testleri bu değişikliğin kapsamını doğrular; gerçek AMD sürücüsündeki oyun çalıştırmasının yerine geçmez. İlk kayıtta ağ pipeline hazırlığı 51,48 saniye, ikinci kayıtta 0,18 saniyedir: mevcut ağ önbelleği çalışmaktadır. R2'nin hız etkisi bu iki eski sürüm ölçümünden hesaplanmaz.

Ürün arayüzündeki aşama süresi, tamamlanma, model kimliği, Fast ve önişleme tanılaması ürün davranışı olarak değerlendirilir. Eski çekirdeğin özel araştırma amaçlı `MZ_STAGE_DUMP`, `MZ_SEQ` ve `NR_RDNA3_SYNC` iç izleme yollarının varlığı, kullanılmayan shader başlıklarını pakete koyarak taklit edilmez; bunlar 0.1.0 ürün entegrasyonunun çalışır özellik listesine dahil edilmez.

Her testin hangi yürütme ortamını kapsadığı ve neyi çalıştırmadığı, kendi sonuç dosyasında belirtilir. Bir menünün veya kaynak dosyasının bulunması tek başına özellik kabulü değildir.
