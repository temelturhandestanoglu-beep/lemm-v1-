# Lemmylevni 1.5.5 — geliştirme devri

Taban: doğrulanmış 1.5.1 kaynak arşivi (21c72d6cc88aca85c2052acd2d56c6a1d1c75672).
Güncel kaynak kimliği arşivde SOURCE_REVISION.txt, pakette BUILD-INFO.json içindedir.
Derlenmiş çekirdek, kaynak kimliği ve test raporu eşleşmeden paketleyici çalışmaz.
Dağıtım tek giriş noktası: .github/workflows/release-155.yml.

## Korunması gereken yollar

| Girdi | Çıktı | Durum |
|---|---|---|
| OptiScaler FG | Custom ANR | Menü, ayar saklama, router ve sağlayıcı yaşam döngüsü regresyonları |
| Oyunun yerel FSR 3.0 FG arayüzü | Custom ANR | Ayrı gerçek adapter testi; eski/yeni oturum sahipliği, callback temizliği ve çözünürlük değişimi |
| Oyunun yerel FSR 3.1 FG ortak API'si, DirectX 12 | Custom ANR | Ayrı seçim/router ve gerçek adapter reset/çözünürlük değişimi testleri |
| FSR 4 FG ortak API, DirectX 12 | Custom ANR | Resmî 4.0.2 headerlarıyla version zinciri, PrepareV2, kamera/depth/motion/reset ve dünya ölçeği testi |
| Oyunun DLSS FG arayüzü | Custom ANR | Mevcut yol korunur, seçim ve yönlendirme testi |
| Desteklenen mevcut girdiler | XeMFG | Mevcut çıkış korunur |

Bu tablo fiziksel oyun doğrulaması değildir. Native FSR FG desteği bulunmayan bir
oyuna render verisi adaptörü eklenmiş olduğu anlamına gelmez. Eski oyunlarda gerçek
FSR yükseltme, ayrı render adaptörü çalışmasıdır.

## Uygulanan değişiklikler

- Custom sağlayıcı uygunluğu gerçek loader export durumuna dayanır; ANR menüde
  seçildikten sonra genel uygunluk kontrolü tarafından kapatılmaz.
- NGX handle kaydı Evaluate/Release yarışında nesne ömrünü korur. Başarısız/null
  oluşturma yayınlanmaz; başarılı Release sonrası eski handle reddedilir.
- Güncel Interleaved depth, state ve ters-Z aktarılır. Uyuşmayan grid, eksik motion,
  okunamayan depth ve foveated uyumsuzlukta mevcut depthless yol sürer.
- Depth-stencil kaynaklar altbölge CopyTextureRegion yoluna doğrudan verilmez;
  okunabilen kaynak R32F'ye dönüştürülür. Dönüşüm kaynakları sekiz batch ile sınırlıdır;
  tekrar kullanım gerçek kuyruk fence'i ve başarılı reset kanıtını gerektirir.
- Doğrulanmış kuyruk son kullanımına kadar referans tutulur. STALL okuyucusu
  Present snapshot'ını kullanır. NR nedenleri aynı yerel frame numarasıyla
  amd_nr_frames.log'a sınırlı tampon/asenkron yazıcı üzerinden kaydedilir.
- Runtime'ın zaten yaptığı başarılı Vulkan fence beklemesi tamamlanan çıkarım
  kimliğini yayımlar. Yerel kare ile eşleşen sonuç için completed_result_age_frames
  hesaplanır. Bu, ekranda gösterilen karenin yaşı değildir; displayed=unknown kalır.
  Eski ABI, eşleşmeyen oturum ve silinmiş eşleşmede yaş unknown olarak tutulur.
  Sağlıklı akışın log bütçesini doldurması ilk hata/iyileşme geçişini gizlemez;
  tampon ve kategori bütçeleri sınırlıdır, düşürülen kayıt sayısı belirtilir.
- Engine depth güncelliği ve bilinmeyen kaynak state'i unknown kalır;
  CPU gözlem yaşı GPU çalışma süresi olarak adlandırılmaz.
- ANR V.B15, Streamline2.14.16 üretim dosyaları ve Microsoft VC++14.52.37029.0
  kurucusu SHA256 ile sabitlenir; tek kurulum x64 ve x86→x64 host yollarına taşır.
  NVIDIA native bootstrap DLL'i yalnız özel streamline klasöründedir.
- NR referans ölçüm aracı aynı kayıt/model/ayar kimliğinde AB/BA tekrarları,
  sayısal RGB/alfa farkı ve CPU submit+GPU wait süre yüzdelikleri üretir.
  Eski model varsayılanı, motor ve ağırlıklar değiştirilmedi.

## Kanıt ve sınırlar

packaging/v155/run-tests.py bağımsız CLI testlerini doğru giriş noktalarından
çalıştırır. Depoda unittest discover ile içe aktarılmaması gereken CLI dosyaları
vardır. Nihai sonuçlar teslim edilen release-tests.json ve installer raporlarındadır;
evidence altındaki önceki RED/mutasyon kayıtları nihai başarı raporu değildir.

OptiScaler çekirdeği, Mochizuki runtime ve NR-TEKRAR aynı kaynak commit'inden
yeniden derlenir. Model ağırlıkları ve değiştirilmemiş ağ shaderları doğrulanmış
1.5.1 girdisinden korunur. Info ABI 840 byte'a uzatılmıştır; 616/624/728 byte
eski çağıran/kayıtlar korunur. Yeni alanlar mevcut 728 byte öneki değiştirmez.
Kaynak ZIP'i SOURCE_REVISION.txt ve iki tüketiciye uygun SHA manifesti içerir.

RX9070XT üzerinde oyun, gerçek GPU kaynak ömrü, görüntü kalitesi, FPS kazanımı ve
uzun oturum doğrulaması henüz yoktur. CPU senaryoları bu kanıtın yerine geçmez.
Kullanıcının ilk denemesinde ayrı ayrı OptiScaler→ANR ve yerel FSR→ANR;
aç/kapat/tekrar aç, çözünürlük değişimi ve hasar efektinde NR devamlılığı izlenmelidir.
Model dosyaları bu pakete eklenmemiştir; mevcut NR model kaynağı korunur.

Sonraki çalışma: ekranda kullanılan sonuç kimliği ve engine freshness metadata,
NR-TEKRAR ile eski model performans ve HUD/ten karşılaştırması, ardından
oyuna özgü eski oyun FSR render adaptörleri. Ölçülmeyen kazanımı varsaymayın.
Yerel Vulkan FSR FG → ANR adapteri bu değişiklikte eklenmedi. DirectX 12 ortak
FSR 3.1/4 yolu ile Vulkan desteğini birbirine eşitlemeyin.
