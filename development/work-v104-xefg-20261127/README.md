# Lemmylevni 1.04 — teslim edilmemiş hata düzeltmeleri

**Yeni ürün teslimi değildir. Kullanıcının talimatıyla sürüm çıkarılması engellidir.**
Son teslim edilmiş sürüm 1.03 rc1 olarak kalır. Bu kayıt yalnız geliştirme kaynağını korur.

Hedef commit: `1eb4c77e1252eed6b360142b54aef11b9c1fcfca`; ağaç: `929ad8349d881c68171b9fcf90c390f7f2ee8f60`.
Kanonik kaynak SHA-256: `38c46746fd93dd2d7fdce67ef3f53194da19f86fa62dae389ac24211d197ca9c`.
Taban: `22987b6ece6f3682afacdbfeeead997368ae122e`; önceki doğrulanmış kaynak kurtarma klasörü `development/work-v104-logs-20261126`.

`RELEASE-BLOCK.json` açık sorunları ve teslim engelini içerir. Yerel test başarısı, gönderilen Windows günlüklerindeki bütün hataların fiziksel olarak giderildiği anlamına gelmez.

## Kaynağı geri yükleme

1. Önceki tam geçmişli `22987b6ece6f3682afacdbfeeead997368ae122e` kaynağını temiz ve bağımsız bir depoya geri yükleyin.
2. Bu klasörün `source.json`, `common.py`, `apply_delta.py` ve bütün `parts/` üyelerini alın.
3. `python3 -B apply_delta.py --repo /temiz/calisma --receipt /ayri/kurtarma.json` çalıştırın.
4. Yardımcı taban/hedef kimliklerini, parçaların boyut ve SHA-256 değerlerini, ilan edilen tek HEAD'i, bütün kaynak dosyalarını, tam geçmişi ve strict fsck sonucunu doğrular.

Yanlış veya kirli taban, bozuk parça, farklı HEAD ve mevcut çıktı makbuzu reddedilir. Kaynak zaten tam ve temiz hedefteyse tekrar uygulama idempotenttir. Kaynak koruma işlemi kurulum veya oyun testi değildir; aday teslim onayı üretmez.
