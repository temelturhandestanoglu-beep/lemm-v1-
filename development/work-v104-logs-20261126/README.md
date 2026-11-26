# Lemmylevni 1.04 — teslim edilmemiş hata düzeltmeleri

**Yeni ürün teslimi değildir. Kullanıcının talimatıyla sürüm çıkarılması engellidir.**
Son teslim edilmiş sürüm 1.03 rc1 olarak kalır. Bu kayıt yalnız geliştirme kaynağını korur.

Hedef commit: `22987b6ece6f3682afacdbfeeead997368ae122e`; ağaç: `183bf44892d0bde44946642d50fc2b77b9e109f6`.
Kanonik kaynak SHA-256: `a89bba82fc6cd8a1bddcb953c0b7310d880f8c92208ebc2dff22de1320825d57`.
Taban: `5910e7798627cae0ad60171974ad2b47a433f48d`; önceki doğrulanmış kaynak kurtarma klasörü `development/recovery-v104-20261126`.

`RELEASE-BLOCK.json` açık sorunları ve teslim engelini içerir. Yerel test başarısı, gönderilen Windows günlüklerindeki bütün hataların fiziksel olarak giderildiği anlamına gelmez.

## Kaynağı geri yükleme

1. Önceki tam geçmişli `5910e7798627cae0ad60171974ad2b47a433f48d` kaynağını temiz ve bağımsız bir depoya geri yükleyin.
2. Bu klasörün `source.json`, `common.py`, `apply_delta.py` ve bütün `parts/` üyelerini alın.
3. `python3 -B apply_delta.py --repo /temiz/calisma --receipt /ayri/kurtarma.json` çalıştırın.
4. Yardımcı taban/hedef kimliklerini, parçaların boyut ve SHA-256 değerlerini, ilan edilen tek HEAD'i, bütün kaynak dosyalarını, tam geçmişi ve strict fsck sonucunu doğrular.

Yanlış veya kirli taban, bozuk parça, farklı HEAD ve mevcut çıktı makbuzu reddedilir. Kaynak zaten tam ve temiz hedefteyse tekrar uygulama idempotenttir. Kaynak koruma işlemi kurulum veya oyun testi değildir; aday teslim onayı üretmez.
