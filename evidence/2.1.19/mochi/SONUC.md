# Lemmylevni 2.1.19 · Mochizuki aktarım kaydı

## Kapsam

V0.1.2-alpha etiketindeki MIT kaynak ağacı, eski ve yeni kimlikler, 470 yolun
dökümü ve seçim nedenleri [UPSTREAM.md](../../../third_party/mochizuki/UPSTREAM.md)
içinde. Yalnız iki yeni RX 9000 ağının gerektirdiği kaynaklar taşındı.
Kullanıcının kurulu standart modeli ile üst kaynaktaki fark ilk kullanımda
birleştiriliyor. Standart Small varsayılan. Eksik veya yanlış dosya, desteklenmeyen
kart veya ACO'nun kapalı olması, aynı ailenin standart ağına döndürüyor.

Eski katman seçimleri INI'de korunuyor. Menüde iki OPTIMIZED ağının her biri
tek seçenek. Eski paket dosyaları kurulumun kopya dizinini korumak üzere yerinde,
yeni ağlar izole dizinlerde. Eklenen her dosya [açık listede](../../../tools/rdna4_219.tsv).
Yayımlanan 863 yeniden oluşturma kaydının özeti değişmedi. Arşive yeni model,
NVIDIA dosyası, .nrb veya yarım önbellek dosyası eklenmiyor.

## Yerel ölçüm ve olumsuz örnekler

| Denetim | İlk sorun veya denetim örneği | Son durum |
|---|---|---|
| Grafik ve PAL | Silver'da yönlendirilmiş iki çekirdek 84 yerine 80 bayt kullanıyordu. Small için 2048 baytlık ek tablo reddediliyordu. | Gerçek PAL okuyucusu 88 kaydı ve 12 tabloyu doğruladı. Uzunluk ve içerik kontrolü var. |
| Ağ planı | Yeni Silver yükseklik kuralı bütün ağlara uygulanmamalı. | İki standart planın 16 çözünürlükte eski motorla, iki hızlı planın yeni kaynakla tüm satırları aynı. |
| Gölgelendirici ve kayıt | Bir baytlık bozulma, eksik, çift, fazladan ve farklı harfli yollar | Small 52/52, Silver 70/70. 88 ayrı ACO kaydı. 122 SPIR-V Vulkan 1.3 denetiminden geçti. Olumsuz örnekler reddedildi. |
| Standart ve görüntü | Yayımlanan tam paketteki baytlarla karşılaştırma | 79 Windows ve 83 ACO SPIR-V aynı. 44 RenoDX programından 38'i aynı. İki değişen siyah ayarı programı ile dört ek program devralınan b6de8325 sürümüne ait. Dört sabit geçiş programının tamamı yayımlanan özetle aynı. |
| Ağırlık | Bozuk önbellek, yanlış özet, yarıda kesilen yazma | 2.1.18'in iki gerçek modeliyle üretim ve yeniden açma geçti. İlk yazmanın son baytını kaybetme deneyi ek bir diskten geri okuma gerektirdi. Doğrulanamayan hiçbir dosya seçilmedi. |
| Ayarlar | Dosya eksik, RX 7000, ACO kapalı | 320 menü ve INI birleşimi geçti. Seçim yapılmadan yazma yok. Eski seviye adları ve sayıları okundu. |
| Ağ değişimi | İlk bırakmada iki canlı tampona karşılık üç boyut kaydı kaldı. | Boyut kaydı kilit altında siliniyor. Temsili oturumda 100 geçiş ve ayrıca gerçek Vulkan tamponlarıyla 100 değişim geçti. |
| Bellek | Yazılımsal Vulkan, ölçüm yükü paket dosyaları | Her dönüşte canlı test tamponu 20.460.016 veya 25.001.832 bayt. Sonda 0 tahsis, 0 boyut kaydı, 0 doğrulama iletisi. Bunlar oyun VRAM değerleri değildir. |
| Diğer | Korunan dosyalar ve standart sınamalar | run.py 36/36, smooth_lock 142/142, baseline217 108/108, model211, model213, cache212, memory213, stage217, fast_controls217, fast_warm217, Türkçe, menü ve sayfa denetimleri geçti. |

Üretilen ağırlıkların SHA-256 değerleri üst kaynakla birebir aynı.

- Small `d0e0a91cb3b399dbc006805b4a17ec63141d27f71922a031383c9909216d2829`
- Silver `b9825303819d493e6ee007675ddef382f0326952570595a1b9b56084e0b3b649`

## Ölçümün sınırı

Yazılımsal aygıtta FP8 ve VK_KHR_pipeline_binary yok. Yeni ağların gerçek RX 9070 XT
çıkarımı, oyun içinde 100 geçiş, PSNR, ortalama renk kayması, siyah seviyesi,
harekette titreme, FPS ve süre farkını ölçemedim. Önceki hızlı ağlar için eldeki
42–48 dB aralığı yeniler için öngörü sağlamaz. Yerel Linux ortamında LeakSanitizer
çalışan süreci izleyemedi. Yerelde adres ve tanımsız davranış denetimleri, açık
tahsis sayaçları ve Vulkan doğrulaması kullanıldı. CI'da sızıntı denetimi korunuyor.
Önceki test paketinin kayıt ve özet bilgileri UPSTREAM.md sonunda.

## Sade ile doğrulama

**Sade + CC_SMALL_FP8_OPTIMIZED ve CC_SILVER_AARDWOLD_OPTIMIZED görüntüsünü ölçemedim.**
Mesa 26.0.8 yazılım aygıtı 32 şeritli işlemleri destekliyor. VK_EXT_shader_float8
ve VK_KHR_pipeline_binary desteği yok. İki hızlı ağın aynı modelde Gerçek 2 karşılığı,
üç sınırı, renk, ince ayrıntı, hareketli sahne ve ağ değişiminde siyah kare sonucu
bu yüzden bilinmiyor. Hızlı ağlarla kumaş ve duvar deneyleri de yapılamadı.
Yalnız yeni ağırlıkları FP16 çekirdeklerine takmak geçerli bir karşılaştırma olmaz.
Örneğin Small'da 255 girdinin 41'i değişti. C32 hesaplarında çıkış matrisi
değer projeksiyonuna katıldı. Etkinleştirme işlevleri ve son dikkat katmanının
hesabı da değişti. Bu üç işlemi standart programlar farklı yapıyor.

[İşlemci testi](../../../tests/lemmylevni2/rdna4_modes219.py) iki yeni ağ seçimi arasında
Sade, Ekstrapolasyon, Gerçek 2 ve Gerçek 3 için yüzer kez geçiş yaptı. 400 değişim
ve 800 temsili karede ilk kare geçmişi reddetti, ikinci kare yeni geçmişi aldı.
Sade kararında `Fast 2 display rule: Sade` görüldü, `fallback` görülmedi.
Menü eşlemesi, ağ numarası, geçmişi silme ve kip seçimine bilerek eklenen sekiz
hata yakalandı. Başarılı aygıt ve program yüklemesi burada temsilîdir.
Windows SDK'nın `small` makrosunun tanımlı olduğu derleme denemesi ilkinde
başarısız oldu. Değişken adı düzeltildi. Makro varken 320 ayar deneyi ve iki
ağırlık üretimi de geçti.

Standart Silver ile ilk denetim [iz raporunda](../hayalet/SONUC.md).
Standart Small ayrı çalıştırılır. Her Sade görüntüsü yalnız aynı ağın,
aynı girişle ayrı hesapladığı Gerçek 2 sonucu ile karşılaştırılır. Standart Sade
ve hızlı ağ seçimi birbirinden bağımsızdır. Kılavuzda ölçülemeyen durum belirtildi.
