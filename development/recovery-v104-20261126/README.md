# Lemmylevni 1.04 rc1 kaynak kurtarma

Ürün: `5910e7798627cae0ad60171974ad2b47a433f48d`; ağaç: `a781526ceda673b36847c7069b70dea0b11b3b88`.
Kanonik kaynak SHA-256: `c7c8c0a68b82c4913609911ee608c2bce74e001dad013ca4dc8e4e97639e8008`.
Taban: teslim edilmiş 1.03 — `82267b8a0402b99c930b62a4b70336cfeccb5040`.

Bu klasör tam geçmişli 1.03 kaynağına uygulanan hash denetimli Git delta'sını içerir. Önceki kaynak ve teslim ağacı parent `31ed1f6aacc3de7a4d51da5277e48cec6b79d717` altında korunur; 1.03 kurtarma kaydı `development/recovery-v103-20261126` içindedir.

1. Önceki doğrulanmış 1.03 kaynağını temiz, bağımsız bir Git deposuna geri yükleyin.
2. Bu klasörün `source.json`, `common.py`, `apply_delta.py` ve bütün `parts/` üyelerini alın.
3. `python3 -B apply_delta.py --repo /temiz/1.03 --receipt /ayri/kurtarma.json` çalıştırın.
4. Yardımcı önce taban kaynak kimliğini, fragment boyut/hash'lerini, bundle bütünlüğünü ve ilan edilmiş tek HEAD'i denetler. Sonra hedefin tüm dosya hash'lerini, Git ağacını, tam commit geçmişini ve strict fsck sonucunu doğrular.

Hedef zaten tam ve temizse tekrar uygulama idempotenttir. Yanlış taban, kirli kaynak, bozuk fragment, farklı HEAD, değiştirilmiş kaynak ve mevcut çıktı makbuzu reddedilir. Komut kaynak ağacını değiştirdiği için yalnız ayrılmış temiz kurtarma deposunda çalıştırılır. `test_recovery_guards.py` bu kontrollerin yerel testidir.

`source.json` derleme girişlerini sabitler; kaynağın kurtarılması derleme veya oyun kabulünün çalıştırılması değildir. Fiziksel kabul sonucu bu kayıttan çıkarılmaz. Kaynak delta'sı GitHub'dadır; doğrulama ZIP'i yalnız kimlikleri ve yürütme makbuzlarını içerir.
