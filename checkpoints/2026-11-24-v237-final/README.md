# Lemmylevni 2.3.7 kaynak kontrol noktası

| Alan | Kimlik |
| --- | --- |
| Sabit ürün kaynak commit'i | `b5159982b03b3ae060efac51284dace26d69400f` |
| Ürün kaynak ağacı | `5605e38cd8ba5fc2489048594f7f6be1c989067d` |
| Tam kaynak dosya sayısı | 8.931 |
| Farkın tabanı | `bdcdbb83815aac0e4651bdc50376f8bd8c9b1306` |
| Birleştirilmiş bundle | 1.136.455 bayt |
| Bundle SHA-256 | `25feabfdbada153998b1713118b60c6ea8adccc5d3e40ad83e61a40fefb2e7d4` |

## Geri kurma

Git 2.23+ ve Python 3.12+ gerekir. Özel depoyu `checkpoint/v237-final-20261124`
dalından normal geçmişle klonlayın. Ardından klonun kökünde çalıştırın.

```sh
python3 checkpoints/2026-11-24-v237-final/restore.py --out /yeni/lemmylevni-2.3.7
```

Klon alındıktan sonra geri kurma çevrimdışı çalışır. Betik, önce altı parçanın
kodlanmış ve açılmış baytlarını denetler. Önceden saklanan 2.3.1 dosya eşleşmesi
ve Git nesnelerinden tam FPS tabanını geri kurar. Bundle içindeki gerçek
commit'leri getirir. Çıktının kaynak ağacı, dosya envanteri ve çalışma ağacı
durumu ile `git fsck --full --strict` sonucu doğrulanır.

Tam kaynak ağacı geri gelir. Yerel Git geçmişinin sığ sınırı
`53b9e562554b82da8e551e7a71b0ae05b99b976a` (2.3.1) commit'idir. Daha eski tam
geçmiş gerektiğinde 2.3.1 tam kaynak arşivinin çevrimdışı geri yükleyicisini
kullanın. Önceki `product-delta.bundle` ve bu dizindeki 2.3.7 bundle'ı sırasıyla
o tam depoya getirilebilir. `manifest.json` her iki paketin kimliklerini bağlar.

Bu GitHub commit'i, kaynak kurtarma dosyalarını barındırır. Ürünün kendi commit
kimliği ve ağacı yukarıdaki tabloda bulunur. Kurulum arşivi ve kurulum
doğrulama kayıtları bu kontrol noktasının kapsamı dışındadır.

[Önceki tam kaynak ve Git geçmişi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a79971b5e654a4d610a8d8d543d9df48003cfd86/development/2.3.1/final/README.md) · [FPS tabanı geri yükleme tarifi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/d1e92e277a69722e67c3a6d6f1be4d0256078ce6/development/fps-priority/README.md) · [Native Windows WARP kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45307396095)
