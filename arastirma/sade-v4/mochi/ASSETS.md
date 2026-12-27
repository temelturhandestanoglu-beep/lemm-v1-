# Small ve Silver için iki yerel deney kökü

[2.1.19 tam kurulum arşivi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.19/Lemmylevni-2.1.19-Tam-Kurulum.zip) 425.732.672 bayt. [GitHub yayın kaydındaki](https://api.github.com/repos/temelturhandestanoglu-beep/lemm-v1-/releases/tags/lemmylevni-2.1.19) ek kimliği 942962998. İndirilen ZIP’in SHA-256 değeri kayıtla aynı, `1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda`.

İki modelin SHA-256 değerleri [trained.sh](../real/trained.sh) ile doğrulandı. Her deney kökünde yalnız ilgili model ve aynı 133 ortak dosya bulunur.

| Kök ve model | Model SHA-256 | Kök toplamı, bayt |
|---|---|---:|
| `small/dlssnr-amd/dlssnr-small.bin` | `7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33` | 152.544.585 |
| `silver/dlssnr-amd/dlssnr.bin` | `2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd` | 186.383.897 |

`dlssnr-amd` altında 44 dosya `shaders-rdna2` kökünde, 17 dosya onun `runtime`, 12 dosya `temporal` altında. Ayrıca `shaders/runtime` içinde 17 ve `shaders/renodx` içinde 43 dosya var. Toplam 125 SPIR-V ve 8 metin. Göreli yollar ASCII sırasına konup her satıra SHA-256, iki boşluk, yol ve LF yazıldığında listenin SHA-256 değeri `09ae6796d5cc1e14b469df611ec99dfc01c5bc5d6289ca8a7d65f5cb6c93cdac`.

## Tekrar

Python 3.10+ ile bu dizinde, depo dışında size ait özel bir hedef kullanın. ZIP’i dışarıda tutun. İlk komutlar iki yeni kök üretir. Önceden hazırlanmış köklerde yalnız `--verify` çalıştırılır.

```bash
umask 077
D=$(mktemp -d)
Z=/path/to/Lemmylevni-2.1.19-Tam-Kurulum.zip
python3 -B assets.py "$Z" "$D"
python3 -B assets.py "$Z" "$D" --verify
python3 -B -m unittest -v test_assets.py
```

[assets.py](assets.py) önce ZIP kimliğini denetler. Yalnız iki dosya adı ve önceki izin listesindeki düz yolları kullanır. Bağlantı, yinelenen ad, 512 MiB üstü kök veya farklı özet işlemi durdurur. Özel geçici dizindeki iki kopya doğrulanınca ayrı ayrı taşınır. Aynı hedefte eşzamanlı yazıcı kullanmayın. Mevcut köklere yazılmaz. `--verify` her iki dosya ağacını, arşivi ve model kimliklerini denetler.

Dokuz yapay sınama ve gerçek ZIP’ten ayrı bir geçici dizine yeniden üretim başarılı. Buradaki denetim dosya kimliğini ölçer. Ağ çıkarımı, sürücü uyumu veya oyun performansı için sonuç vermez.
