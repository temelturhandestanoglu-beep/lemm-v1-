# 1.04 rc2 — 5366a76 kaynak checkpoint'i

Bu dizin tam kaynak geçmişinin **artımlı** devamını korur. Yeni ürün teslimi veya gerçek oyun başarısı kaydı değildir. GitHub'a bu işlem tarafından yazılmadı.

## Kesin kaynak kimliği

- Commit: `5366a762494729e3e8c5c15e19392a5218b1ee59`
- Tree: `58be66c1ce46aabfec9625530c5f877a079e07fe`
- Önkoşul ve doğrudan parent: `dc570a7bb55138bd14921f36020459655535a40c`
- Gerçek erişilebilir commit sayısı: **338**; shallow değil.
- İzlenen dosya sayısı: **9665**; toplam içerik: **494698306 bayt**.
- Canonical kaynak manifesti SHA-256: `1bac642e8d00db0a2b146c9e5fca42c4f668878ed82a8a6455e00e1fb238282d`.

`source-manifest.json`, üretim kaynak kimliği yordamının döndürdüğü snapshot'ın UTF-8, sort_keys=true, ensure_ascii=false, separators=(",", ":") ile ve sonuna newline eklenmeden yazılmış tam halidir. Dosyanın SHA-256'sı canonical digest ile aynıdır. `SOURCE.json` özet kimliği; `CHECKPOINT.json` önkoşul, kapsam ve eski başarısız kapı bağlarını taşır. `CHANGES.patch` yalnız okunabilir inceleme içindir; gerçek commit/tree/geçmiş `source.bundle` içindedir.

## Kurtarma

Bundle tek başına tam kaynak değildir. Önce `dc570a7bb55138bd14921f36020459655535a40c` commit'ini ve önceki gerçek geçmişi checkpoint zincirinden kurtarın. `SHA256SUMS.txt` ile bu dizindeki dosyaları doğrulayın. Metin aktarımı kullanıldıysa `source.bundle.b64` dosyasını base64 decode edip bundle SHA-256'sını `b188ce1bd32dbe83d58108a69580de36fc8b636f87e75ff29226fb7d404f4c56` ile karşılaştırın; beklenen boyut 2618 bayttır.

Önkoşul geçmişine sahip kurtarma deposunda `git bundle verify /tam/yol/source.bundle`, sonra `git fetch /tam/yol/source.bundle HEAD` ve `git switch --detach 5366a762494729e3e8c5c15e19392a5218b1ee59` çalıştırılabilir. Ardından HEAD, tree, temiz çalışma ağacı, 338 commit, non-shallow geçmiş ve source-manifest.json içindeki her dosyanın SHA-256'sı doğrulanmalıdır. `packaging/h025/rebuild/source_identity.py` içindeki `source_snapshot` / `snapshot_digest` aynı canonical kimliği yeniden üretir.

## Yapılan doğrulama

Kaynak her izlenen dosyanın Git blob'una kadar doğrulandı. Bundle'ın tek önkoşulu `dc570a7bb55138bd14921f36020459655535a40c` ve HEAD'i `5366a762494729e3e8c5c15e19392a5218b1ee59`. Base64 roundtrip eşit. Kaynak dışında geçici bare depoya bundle gerçekten açıldı; önkoşul nesneleri mevcut depodan salt okunur alternates ile kullanıldı. Yeni revizyon için gereken **7** yeni nesnenin tamamının alınan pack içinde bulunduğu ayrıca doğrulandı; bu kontrol yeni nesnelerin alternates üzerinden yanlışlıkla hazır sayılmasını önler. Alınan pack `13` nesne içeriyor. Commit/tree/geçmiş sayısı, iki değişen blob, patch eşitliği ve `git fsck --strict` geçti. Geçici doğrulama deposu kaldırıldı; çalışma kaynağı değişmedi. Ayrıntılar `VERIFICATION.json` ve `bundle-verification.txt` içinde.

## Değişiklik ve kabul sınırı

`dc570a7` sonrasında yalnız `packaging/v238/settings_retry.py` ve `packaging/v104/test_release.py` değişti. İlk dosya aynı ürün sürümündeki upgrade/retry aşamalarında beklenen core'u ürün sürümüne göre değil aşamanın doğrulanmış tam paket kimliğine göre seçer. İkinci dosya gerçek fixture sınırını kullanan regresyon kapsamını ekler. Üretim runtime veya gönderilen installer kaynakları değişmedi.

Önceki `dc570a7` full build ve genel matris kanıtları o eski revizyona aittir. x64 settings-retry upgrade kapısı başarısız oldu; x86/finalize tamamlanmadı. Eski kanıt arşivi `failed-dc570a7-verification.zip`, SHA-256 `58dfdca27ac36006aba9b7a5db0c8099caa0e896d316692c96f04a2a69c8e241`, 31442902 bayt. Bu arşiv bu dizine kopyalanmadı. Eski kanıtlar yeni kaynak için yeniden etiketlenmez.

Yeni `5366a76` için `build-rc2-r2` çalışması ve sonra `package-rc2-r2` bütün zorunlu kapıları ayrı kimliklerle tamamlamalı. Checkpoint hazırlanırken yeni ürün build/installer/ZIP kabul sonucu henüz yok. Fiziksel GPU/oyun, görsel kalite veya FPS başarısı iddiası yok.
