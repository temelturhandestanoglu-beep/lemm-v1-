# Lemmylevni 2.3.1 kaynak kurtarma

## Doğrulanmış kimlikler

| Alan | Değer |
|---|---|
| 2.3.1 kaynak commit'i | `53b9e562554b82da8e551e7a71b0ae05b99b976a` |
| 2.3.1 kaynak ağacı | `c26ee73dcf67b2d20de9356eb320fff51bc490fc` |
| Gerekli 2.3 tabanı | `a0674f5098cbf20cd5b397abcad5d9c543c1c973` |
| Taban kaynak ağacı | `8ff26438bf84fba914c7d16badcead78c9de30eb` |

`source-after-23.bundle`, 2.3 tabanından 2.3.1'e **32 dosyalık değişikliği** ve
tek yeni kaynak commit'ini taşır. Kaynağın doğrudan ebeveyni yukarıdaki 2.3
commit'idir. Bu bundle'ın kullanımı tam kaynak tabanının önceden bulunmasını
gerektirir.

- Dosya boyutu: **74.522 bayt**.
- SHA256: `a4e486444ce00d027180c71fbcca106c2a56a02213d681bfadf3d4551e3804f5`.
- Bundle'ın dışa aktardığı ref: `HEAD`.

## Geri kurma

Önceki tam 2.3 kaynak arşivi kendi `restore.py` betiğiyle bağımsız bir Git deposu
oluşturur. O kaynak deposunda, bundle yolunu bulunduğu konuma göre belirterek:

```sh
git cat-file -e a0674f5098cbf20cd5b397abcad5d9c543c1c973^{commit}
git bundle verify /path/to/source-after-23.bundle
git fetch /path/to/source-after-23.bundle HEAD
git switch -c recovery/lemmylevni-2.3.1 FETCH_HEAD
git rev-parse HEAD
git rev-parse HEAD^{tree}
```

Son iki komutun beklenen değerleri sırasıyla
`53b9e562554b82da8e551e7a71b0ae05b99b976a` ve
`c26ee73dcf67b2d20de9356eb320fff51bc490fc` olmalıdır.

`SOURCE-CHECKPOINT.json` değişen her dosyanın Git blob kimliğini, byte sayısını,
SHA256 değerini ve bundle'ın gerekli tabanını kaydeder. Kaynak HEAD'i, index'i
ve çalışma ağacı bu hazırlık sırasında değiştirilmedi.

Önceki doğrulanmış 2.3 teslim/kurtarma kaydı:
[7cbab8e0 — 2.3 final checkpoint](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/7cbab8e0fb591f0b1995b1f015da14c82787c43a/development/2.3/final).

GitHub checkpoint commit'i, asıl kaynak commit'inden ayrıdır. Asıl kaynak
geçmişi bundle ile geri kurulur; yukarıdaki kimlikler esas alınır.

Bu belgenin doğruladığı kapsam kaynak taşıması ve kimliğidir. Windows hedefli
derlemeler, CPU davranış testleri, kurulum doğrulaması ve paket sonuçları kendi
makine kayıtlarıyla ayrıca bağlanır. Fiziksel RX 9070 XT ve gerçek Windows oyun
yürütmesi bu kaynak hazırlığında yapılmadı.
