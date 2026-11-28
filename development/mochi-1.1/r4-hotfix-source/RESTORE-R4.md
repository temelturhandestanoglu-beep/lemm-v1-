# Lemmylevni 1.1 Base R4 hotfix kaynak kurtarma

Bu kayıt, R4 hotfix kaynak commit’ini R3 temelinden geri kurar. Kaynak farkı önceki dört R4 commit’ini ve bir hotfix commit’ini içerir. Derleme çıktıları, kurulum paketi ve model ağırlıkları ayrı teslim edilir.

| Kimlik | Değer |
| --- | --- |
| R3 kaynak temeli | `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849` |
| R4 hotfix kaynak commit’i | `257ba6b7946b1d23c61d966cf9cc860a74802e07` |
| R4 hotfix Git ağacı | `0c8292cfc7bdc2c5e10bcd38a3e6da9069dd90a4` |
| Kaynak manifesti SHA-256 | `041827720a0cd493dfec97f8fa1dc02bc17a8216031b2ebfc78176dd910ce071` |
| Kaynak dosyaları ve ulaşılabilir commit’ler | 11736 dosya, 369 commit |
| Artımlı Git bundle SHA-256 | `aa14da5532c88aa58df3349b7d98a8a6803adf61abe149cc03f63f703ffe6a44` |
| `CHECKPOINT-R4.json` SHA-256 | `c3e5210254b0d80d338817d1ed7cab99c866c1b2705c9652c242782f579c4efb` |

## İşlem

1. [Sabit R3 kurtarma kaydını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/102c757d5acfffc58c4d289bf68b0117d24a4346/development/audit-r3-20261128/recovery) kullanarak eksiksiz R3 Git geçmişini ve `b0d0fde` checkout’unu geri kurun.
2. R4 hotfix teslim kaydındaki sabit GitHub checkpoint commit’inden `CHECKPOINT-R4.json`, `RESTORE-R4.py` ve `parts/` altındaki bütün Base64 parçalarını alın. Adları ve dizin yapısını koruyun. `CHECKPOINT-R4.json` dosyasını tablodaki SHA-256 ile karşılaştırın. Betiğin ve parçaların SHA-256 değerleri bu dosyada yer alır.
3. Linux/POSIX ortamında Python 3.12 ve Git ile aşağıdaki komutu çalıştırın. `--repo` için temiz ve tam geçmişli, ayrı bir R3 çalışma kopyası seçin. `--checkpoint` ve yeni `--receipt` yolu bu kopyanın dışında olmalıdır.

```bash
python3 -B ./r4-hotfix-source/RESTORE-R4.py \
  --repo ./r3-working-copy \
  --checkpoint ./r4-hotfix-source \
  --receipt ./r4-hotfix-source-replay.json
```

Betik, parça ve arşiv kimliklerini denetler. Beklenen tek R3 önkoşulu ve hotfix ucu ile geçmiş zincirini doğrular. Ardından hotfix commit’ini detached HEAD olarak açar. Tüm kaynak dosyalarının Git blob ve SHA-256 kimlikleriyle çalıştırma kiplerini ve `git fsck --full --strict --no-reflogs` sonucunu kontrol eder.

`SOURCE-R4-REPLAY.json` kaynak kurtarma denemesinin kaydını, `FINAL-SOURCE-REVIEW.json` ise bağımsız kaynak incelemesini içerir. Windows, oyun ve fiziksel GPU kabulü ayrı kanıt gerektirir.
