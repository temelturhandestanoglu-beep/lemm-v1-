# Lemmylevni 1.1 Base R5 kaynak kurtarma

Bu checkpoint, tam R4 Git geçmişine iki aşamalı doğrulamayla R5 kaynak farkını uygular. Ürünü derlemez veya Windows/GPU/oyun testi çalıştırmaz. Paket üretimi ve gerçek replay ayrı kanıtlardır.

## Sabit kaynak kimlikleri

| Alan | Değer |
|---|---|
| R4 başlangıç commit | `257ba6b7946b1d23c61d966cf9cc860a74802e07` |
| R4 başlangıç tree | `0c8292cfc7bdc2c5e10bcd38a3e6da9069dd90a4` |
| R5 ürün commit | `7cb87d4125354a22355b99505aa9195dd85d0245` |
| R5 ürün tree | `d9fa033134677bf0be58c463146d942a7e40e68d` |
| Takip edilen dosya / içerik baytı | 11741 / 755504035 |
| Ulaşılabilir commit | 372; yeni commit: 3 |
| R4 uyumlu canonical manifest SHA-256 | `aeef3b377ab430e26e9656a5be6a0556be57c11adc7d54562566a4f4aa3188aa` |
| Tam dosya envanteri SHA-256 | `f27fb2b1564d7bf842ac1c6ae620a96c840a5fb84d329dcfeabe6eb2152dbb22` |
| Git bundle SHA-256 | `da1e553442e24be230da04583956d8b717c45d1d95a721be14937dbc05e70400` |
| CHECKPOINT-R5.json SHA-256 | `f4f3ed9ac4b4369f052813e7f81bb31e1eb0901d034f7c014b35033365d70baf` |
| RESTORE-R5.py SHA-256 | `28782d20a2a79253262b7f7e6a3e5eb25a0d6ed96259956b851a33fcd653cf89` |

Başlangıç kaynağı [sabit R4 kurtarma checkpoint'inden](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/735ded6ccc24fc00bcde749445bfc9de10f4f642/development/mochi-1.1/r4-hotfix-source) elde edilir. R4 tarifi R3 tam geçmişini nasıl kuracağınızı da gösterir. R4 oyun ZIP'i tam kaynak arşivi değildir.

## Kaynak kurtarma

Gerekenler: Linux/POSIX, Python 3.12+, Git. `RESTORE-R5.py`, `CHECKPOINT-R5.json` ve `parts/` dizininin bütün dosyaları aynı dizin yapısıyla indirilir. Parça başına en çok 48.000 Base64 baytı vardır; her parça, sırası, offset'i, birleşik içerik ve çözülmüş nesne SHA-256 ile doğrulanır.

Başlangıç deposu yalnızca okunur. Mevcut dalı daha yeni olabilir; helper yalnızca yukarıdaki sabit R4 commit'inin tam geçmişini kullanır. Çıktı ve receipt yolları önceden bulunmamalıdır ve giriş dizinlerinin dışında olmalıdır.

```bash
python3 -B ./r5-source/RESTORE-R5.py \
  --baseline-repo ./r4-working-copy \
  --checkpoint ./r5-source \
  --out ./r5-restored.git \
  --receipt ./r5-source-replay.json
```

Varsayılan çıktı tam **bare Git deposudur**. Helper önce yalnız R4'e ulaşan nesneleri kopyalar; R5 commit'inin henüz bulunmadığını kontrol eder. Shared object alternates kullanmadan incremental bundle'ı uygular. Tam geçmiş, her takip edilen dosyanın Git blob kimliği/baytları/SHA-256 değeri, tree içindeki executable modu ve `git fsck --full --strict --no-reflogs` doğrulanır. Çalışma dosyaları bu modda diske açılmaz; receipt bunu `working_tree_materialized: false` ile açıkça belirtir.

Doğrudan açılmış kaynak çalışma ağacı istenirse aynı komuta `--checkout` eklenir ve `--out ./r5-working-copy` gibi yeni bir yol seçilir. Bu durumda dosyaların disk baytları ve executable bitleri ayrıca kontrol edilir. Daha önce oluşturulan bare kaynaktan normal Git clone da yapılabilir.

Başarılı gerçek koşu, receipt dosyasında `source_recovery_passed: true` üretir. Kaynak helper'ı R5 hedef commit/tree/manifest/bundle kimliklerini kendi içinde sabitler. Değiştirilmiş metadata, eksik/bozuk parça, yanlış başlangıç, kirli/var olan çıktı ve beklenmeyen geçmiş reddedilir. Hata halinde kısmi çıktı korunur; onu başarılı kaynak saymayın, yeni bir çıktı yoluyla tekrar deneyin.

## Manifestlerin anlamı

`source_manifest_sha256`, R4 ile aynı schema1 canonical algoritmasını kullanır: revision ve yol→SHA-256 dosya eşlemesi. Taşınan schema2 envanter buna ek olarak Git blob, mode, dosya boyutu ve tree kimliğini içerir; onun canonical özeti `source_inventory_sha256` alanıdır. JSON dosyasının ham byte hash'i ayrıca transport kaydındadır. Bu üç hash aynı kavram değildir.

Derleme, CPU testleri, Windows yükleme ve fiziksel oyun kabulü kaynak kurtarma sonucundan çıkarılamaz. Remote yayın ve readback doğrulaması ayrı receipt'te belgelenmelidir.
