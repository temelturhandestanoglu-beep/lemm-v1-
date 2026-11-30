# Lemmylevni 1.1.3 — sıralı yama kurtarma kaydı

Bu dal yalnız yama dosyalarını saklar. Ürün geliştirme dalı `work/lemmylevni-1.1.3` ve ürünün Git geçmişi yerine geçmez.

## Kesin uygulama tabanı

- Kaynak commit: `13618158c033429e921c77a0c854d4480dc97499`
- Kaynak tree: `cf584044f5ad3ef16dec8ff52d8df3239967a99b`
- GitHub release asset: `810202138`
- Kaynak ZIP: `Lemmylevni-1.1.2-Tam-Kaynak.zip`
- Kaynak ZIP SHA-256: `55f5ac8e07412828261726a72ff0319c7b02ab5baf5e22f4afa3ae6e4054660c`

GitHub API bu ürün commit'i için “No commit found” döndürüyor. Bu nedenle dosya saklama dalı, doğrulanmış 1.1.2 kaynak checkpoint commit'i `6104cdc10879020f6abc1a6b1c07d781a05e9cde` üzerinden açıldı. Bu saklama commit'i yama uygulama tabanı değildir. Bütün yamalar yukarıdaki kesin ürün tabanının ardışık değişiklikleridir.

## Ortam sıfırlanırsa

1. Release asset 810202138 dosyasını indir; ZIP SHA-256'sını doğrula.
2. ZIP içindeki `Lemmylevni-1.1.2-Tam-Gecmis.bundle` ile boş bir Git deposunda mevcut tabanı geri kur:
   ```sh
   git init
   git fetch /tam/yol/Lemmylevni-1.1.2-Tam-Gecmis.bundle HEAD:refs/heads/v112
   git switch -c work/lemmylevni-1.1.3 v112
   git rev-parse HEAD 'HEAD^{tree}'
   ```
3. İki kimlik yukarıdaki commit/tree ile eşleşmeden ilerleme.
4. Bu dizindeki yama dosyalarını ve `SHA256SUMS` listesini indir; `sha256sum -c SHA256SUMS` çalıştır.
5. `series` dosyasındaki sırayla `git am` uygula. Her yamaya ait JSON kaydı beklenen sonuç tree'sini ve test durumunu içerir. `git am` yeni committer zamanı nedeniyle farklı commit SHA üretebilir; içerik tree'si eşleşmelidir.
6. Son doğrulanmış maddeden devam et. Başarısız/geri alınmış maddeyi tamamlanmış düzeltme sayma.

Yeni bundle veya ikili taşıyıcı oluşturulmaz; bu dizine yalnız metin yamaları, hashler ve kurtarma/test kayıtları eklenir. Windows hedef derleme, CPU testleri, Windows çalıştırma ve fiziksel GPU/oyun testi ayrı raporlanır.
