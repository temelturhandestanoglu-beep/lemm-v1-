# Lemmylevni 1.04 rc1 kaynak kurtarma

Ürün: `42c8426e67d284563d34caf5f509704d78780c00`; ağaç: `afbb2bd91ab3b7a674b8061ab4f257efdc7f7bfb`.
Kanonik kaynak SHA-256: `e0b98526e6895ad487796b1027d17a5924ce0fdc5f9efa2ff3313a87fbcd31fa`.
Taban: teslim edilmiş 1.03 — `82267b8a0402b99c930b62a4b70336cfeccb5040`.

Bu klasör tam geçmişli 1.03 kaynağına uygulanan hash denetimli Git delta'sını içerir. Önceki kaynak ve teslim ağacı parent `31ed1f6aacc3de7a4d51da5277e48cec6b79d717` altında korunur; 1.03 kurtarma kaydı `development/recovery-v103-20261126` içindedir.

1. Önceki doğrulanmış 1.03 kaynağını temiz, bağımsız bir Git deposuna geri yükleyin.
2. Bu klasörün `source.json`, `common.py`, `apply_delta.py` ve bütün `parts/` üyelerini alın.
3. `python3 -B apply_delta.py --repo /temiz/1.03 --receipt /ayri/kurtarma.json` çalıştırın.
4. Yardımcı önce taban kaynak kimliğini, fragment boyut/hash'lerini, bundle bütünlüğünü ve ilan edilmiş tek HEAD'i denetler. Sonra hedefin tüm dosya hash'lerini, Git ağacını, tam commit geçmişini ve strict fsck sonucunu doğrular.

Hedef zaten tam ve temizse tekrar uygulama idempotenttir. Yanlış taban, kirli kaynak, bozuk fragment, farklı HEAD, değiştirilmiş kaynak ve mevcut çıktı makbuzu reddedilir. Komut kaynak ağacını değiştirdiği için yalnız ayrılmış temiz kurtarma deposunda çalıştırılır. `test_recovery_guards.py` bu kontrollerin yerel testidir.

`source.json` derleme girişlerini sabitler; kaynağın kurtarılması derleme veya oyun kabulünün çalıştırılması değildir. Fiziksel kabul sonucu bu kayıttan çıkarılmaz. Kaynak delta'sı GitHub'dadır; doğrulama ZIP'i yalnız kimlikleri ve yürütme makbuzlarını içerir.
