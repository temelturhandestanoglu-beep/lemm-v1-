# Lemmylevni 1.1 Base R4 kaynak kurtarma

Bu kayıt, R4 kaynak commit’ini R3 temelinden geri kurar. Kaynak farkı dört commit içerir. Tam kurulum paketi, derleme çıktısı veya model ağırlığı içermez.

| Kimlik | Değer |
| --- | --- |
| R3 kaynak temeli | `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849` |
| R4 kaynak commit’i | `2db4dac248ff9604afdd8bc24ffa7d69fbff904f` |
| R4 Git ağacı | `97a1541d529fe034102cf9b3eef0ff39fdfe2cbf` |
| Canonical kaynak manifesti SHA-256 | `d5c4259995553aee7afdc69eab2b35625af3972a263e070d44fd6c2fb49462d4` |
| Kaynak dosyaları ve ulaşılabilir commit’ler | 11.730 dosya, 368 commit |
| Artımlı Git bundle SHA-256 | `b1674227100ef89da4d75c9c3d84a2e2d9bdfcbc2e7cdd1e193c9db891d94626` |
| `CHECKPOINT-R4.json` SHA-256 | `b273bd30b1ddc8cd2342766ae7d0a6af656563519f9525dd91159ea5a94b5c41` |

## İşlem

1. [Sabit R3 kurtarma kaydını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/102c757d5acfffc58c4d289bf68b0117d24a4346/development/audit-r3-20261128/recovery) kullanarak eksiksiz R3 Git geçmişini ve `b0d0fde` checkout’unu geri kurun. R3 indirme paketi yerine R3 kaynak kurtarma girdilerini kullanın.
2. R4 teslim kaydındaki sabit GitHub checkpoint commit’inden `CHECKPOINT-R4.json`, `RESTORE-R4.py` ve `parts/` altındaki bütün Base64 dosyalarını aynı yeni klasöre kopyalayın. Dizin yapısını ve her dosya adını koruyun. `CHECKPOINT-R4.json` SHA-256 değerini tabloda verilen değerle karşılaştırın. Betik ve parçaların SHA-256 değerleri bu dosyada bulunur.
3. Linux/POSIX ortamında Python 3.12 ve Git ile aşağıdaki komutu çalıştırın. `--repo` için değişikliklerin uygulanacağı, temiz ve tam geçmişli R3 çalışma kopyasını seçin. `--checkpoint` ile `--receipt`, bu çalışma kopyasının dışında olmalıdır.

```bash
python3 -B ./r4-checkpoint/RESTORE-R4.py \
  --repo ./r3-working-copy \
  --checkpoint ./r4-checkpoint \
  --receipt ./r4-source-replay.json
```

Betik parça, arşiv ve Git bundle kimliklerini denetler. Yalnızca bir R3 önkoşuluna ve beklenen R4 uca sahip artımlı paket kabul edilir. Doğrulama sonrasında R4 commit’i detached HEAD olarak açılır. Betik dört commit’i, Git ağacını, kaynak dosyalarının Git blob ve SHA-256 kimliklerini, yürütülebilir dosya kiplerini ve `git fsck --full --strict --no-reflogs` sonucunu doğrular. Son kayıt `passed`, `source_recovery_passed` ve `strict_fsck_passed` alanlarını içerir.

`SOURCE-R4-REPLAY.json` kaynak kurtarma denemesinin kaydıdır. `FINAL-SOURCE-REVIEW.json` kaynak dondurulmadan önce yapılan bağımsız incelemeyi kaydeder. Derleme, kurulum, oyun ya da fiziksel GPU kabulü ayrı kanıt gerektirir.
