# Lemmylevni 1.5.5 — geliştirme devri

Taban: doğrulanmış 1.5.1 kaynak arşivi (21c72d6cc88aca85c2052acd2d56c6a1d1c75672).
Güncel kaynak kimliği arşivde SOURCE_REVISION.txt, pakette BUILD-INFO.json içindedir.
Derlenmiş çekirdek, kaynak kimliği ve test raporu eşleşmeden paketleyici çalışmaz.
Dağıtım tek giriş noktası: .github/workflows/release-155.yml.

## Korunması gereken yollar

| Girdi | Çıktı | Durum |
|---|---|---|
| OptiScaler FG | Custom ANR | Menü, ayar saklama, router ve sağlayıcı yaşam döngüsü regresyonları |
| Oyunun yerel FSR 3.1/3.0 FG arayüzü | Custom ANR | Ayrı seçim/router testi; FSR3.1 gerçek adapter reset ve çözünürlük değişimi testi |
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
- Bilinmeyen GPU sonuç yaşı, engine depth güncelliği ve kaynak state'i unknown
  kalır; CPU gözlem yaşı GPU tamamlanma süresi olarak adlandırılmaz.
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

Mochizuki runtime kaynakları değişmediği için 1.5.1'in doğrulanmış DLL'i korunur:
2ceaa86f96a7bd07a589e2a968a1d1f515cf4c36,
SHA256 cb1bd6884cd57082862423dcf9384d7c7533183901714fa32b0ef2a28e27d991.
Yeni kaynak commit'inden yeniden derlenen bileşen OptiScaler çekirdeğidir.

RX9070XT üzerinde oyun, gerçek GPU kaynak ömrü, görüntü kalitesi, FPS kazanımı ve
uzun oturum doğrulaması henüz yoktur. CPU senaryoları bu kanıtın yerine geçmez.
Kullanıcının ilk denemesinde ayrı ayrı OptiScaler→ANR ve yerel FSR→ANR;
aç/kapat/tekrar aç, çözünürlük değişimi ve hasar efektinde NR devamlılığı izlenmelidir.
Model dosyaları bu pakete eklenmemiştir; mevcut NR model kaynağı korunur.

Sonraki çalışma: gerçek aynı-kare GPU sonuç kimliği/freshness metadata,
NR-TEKRAR ile eski model performans ve HUD/ten karşılaştırması, ardından
oyuna özgü eski oyun FSR render adaptörleri. Ölçülmeyen kazanımı varsaymayın.
