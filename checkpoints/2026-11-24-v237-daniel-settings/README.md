# Daniel NR ayar düzeltmesi — kaynak checkpoint'i

Bu checkpoint, donmuş 2.3.7 kaynağı `b5159982b03b3ae060efac51284dace26d69400f` üzerine uygulanan gerçek Git delta bundle'ını taşır. Ürün commit'i ile bu dosyaları saklayan GitHub checkpoint commit'i ayrı kimliklerdir.

## Sabit kaynak kimliği

| Alan | Değer |
|---|---|
| Ürün commit'i | `fabf2633a28f2a3a88f929a0bf61e06428fe5a73` |
| Ürün tree | `34c9f5103ed2ff0003a44e22e8c382f8c850d062` |
| İzlenen dosya | 8963 |
| İzlenen dosya baytları | 490521826 |
| Kanonik manifest SHA-256 | `8ffa81c278c85ccedfd6bc855c9781918be584aba819b2c6370cdf7c8f43977f` |
| HEAD'den erişilen commit | 207 |
| Geçmiş | Tam; shallow değil |
| Delta bundle boyutu | 101336 bayt |
| Delta bundle SHA-256 | `ebdb9b0feb4cc6211da99d6ed621558086a3e3bb9bafca48014796114bbe3c7d` |

`manifest.json`, taban ve hedef kimliklerini, her base64 parçanın hem kodlanmış hem çözülmüş boyutunu/özetini ve birleşik bundle kimliğini sabitler. Kanonik manifest, `schema=1`, `revision` ve `files: {yol: SHA256}` nesnesinin anahtarları sıralanmış, UTF-8, `ensure_ascii=False`, boşluksuz JSON biçimidir. Dosya kipleri ayrıca gerçek Git blob'ları ve tree ile doğrulanır.

## Hazır tam geçmişli b515 tabanından geri kurma

Python 3.11 veya üzeri ve Git gerekir. Dosya kiplerinin korunabildiği bir dosya sistemi kullanılır. Girdi tabanının HEAD'i b515 olmalı, çalışma ağacı temiz ve geçmişi tam olmalıdır. Hedef dizin yeni olmalıdır.

```bash
python3 -B /checkpoint/restore.py \
  --base-repo /recovery/source-v237 \
  --out /recovery/source-daniel-settings \
  > /recovery/source-daniel-settings-receipt.json
```

Araç önce tabanın bütün izlenen baytlarını ve kiplerini doğrular. Yeni ve bağımsız Git nesne deposu oluşturur, tabanı kopyalayan yerel fetch'i ve doğrulanmış delta fetch'ini uygular. Hedef commit/tree, dosya sayısı, toplam bayt, kanonik SHA-256, tam geçmiş ve `git fsck --full --strict` doğrulamasından sonra hedef dizini görünür hale getirir. Taban deposuna yazmaz; ağ kullanmaz; kaynak depoya bağlı alternates veya hard link bırakmaz. Geri kurma makbuzu standart çıktıya verilir.

## Scratch kaybolduysa tam b515 tabanını yeniden kurma

Gerekli kalıcı girdiler `manifest.json` içindeki `durable_base_inputs` alanında sabittir:

1. [2.3.1 tam kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-5c726c875f6c8191a9f7fe5f6fc1d1ac_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal). Dosya `Lemmylevni-2.3.1-final-Kaynak.zip`, 476652992 bayt, SHA-256 `970e8122f9e89517f29fe9df33c76b93ab5b0aeca9d4722adcce80e4bc54e94c`. Kalıcı makbuz [a79971b5 commit'indeki README](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a79971b5e654a4d610a8d8d543d9df48003cfd86/development/2.3.1/final/README.md).
2. FPS bundle'ı: `d1e92e277a69722e67c3a6d6f1be4d0256078ce6:development/fps-priority/product-delta.bundle`, 36859 bayt, SHA-256 `b304b14e0305cfdae34f02289a75c8617bf19b58386f4a460eec79c3de40cbb3`.
3. [Önceki 2.3.7 checkpoint'i](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/a4200914ea7c6dc30c5c03466e50da9063403917/checkpoints/2026-11-24-v237-final): `README.md`, `restore.py`, `manifest.json`, `part-000.b64`–`part-005.b64`. Bu parçalar 1136455 baytlık `v237-after-fps.bundle` dosyasını verir; SHA-256 `25feabfdbada153998b1713118b60c6ea8adccc5d3e40ad83e61a40fefb2e7d4`.

Önceki 2.3.7 `restore.py` tek başına çalıştırıldığında **53b9 sınırında shallow** bir depo kurar. Tam geçmiş için yukarıdaki 2.3.1 kaynak arşivindeki özgün `restore.py` kullanılır, ardından iki gerçek bundle sırayla uygulanır:

```bash
python3 -B /unpacked/Lemmylevni-2.3.1-final-Kaynak/restore.py \
  --out /recovery/source-v237

git -C /recovery/source-v237 bundle verify /inputs/product-delta.bundle
git -C /recovery/source-v237 fetch --no-tags --no-recurse-submodules \
  /inputs/product-delta.bundle refs/heads/fps-verify-target
git -C /recovery/source-v237 -c core.autocrlf=false checkout --detach FETCH_HEAD

git -C /recovery/source-v237 bundle verify /inputs/v237-after-fps.bundle
git -C /recovery/source-v237 fetch --no-tags --no-recurse-submodules \
  /inputs/v237-after-fps.bundle HEAD
git -C /recovery/source-v237 -c core.autocrlf=false checkout --detach FETCH_HEAD
```

FPS bundle'ı, tüm bu sabit checkpoint commit'lerini içeren özel depo kopyasından `git show` ile ikili dosyaya alınır. Önceki 2.3.7 checkpoint dosyaları sabit a420 commit'inden alınır. O dizindeki özgün `restore.py` modülünün `materialize_bundle(manifest['delta'], yeni_bundle_yolu)` işlevi, her parçanın boyutunu/özetini denetleyerek bundle'ı çözer; bu işlev taban geri kurma işlemini çalıştırmaz. Girdilerin boyut ve SHA-256 değerleri kullanılmadan önce doğrulanır. Tam geçmişli bu zincir b515'e 8931 dosya ve 205 erişilebilir commit ile ulaşır; yeni `restore.py` bunları tekrar doğrular.

## Önceki checkpoint'in kısa geri kurma yolu

Yalnız önceki a420 checkpoint'inin standart `restore.py --out ...` çıktısı varsa yeni araçta `--allow-shallow-base` açıkça verilebilir:

```bash
python3 -B /checkpoint/restore.py \
  --base-repo /recovery/old-checkpoint-b515 \
  --allow-shallow-base \
  --out /recovery/source-daniel-settings \
  > /recovery/source-daniel-settings-receipt.json
```

Bu seçenek yalnız `53b9e562554b82da8e551e7a71b0ae05b99b976a` sınırını kabul eder. Taban 35, hedef 37 erişilebilir commit taşır. Dosyalar, kipler, HEAD/tree ve kanonik manifest tam geçmişli sonuçla aynıdır; daha eski Git geçmişi bulunmaz. Makbuz bu durumu `history_shallow=true` ve `full_history=false` olarak kaydeder. Varsayılan yol tam geçmiş gerektirir; seçenek eski geçmişi tamamlamaz.

## Saklama ve kapsam

Kalıcı checkpoint için gereken küçük dosyalar `README.md`, `restore.py`, `manifest.json` ve bütün `part-*.b64` dosyalarıdır. Önceki sabit checkpoint'ler ve 2.3.1 tam kaynak arşivi zincirin kalıcı önkoşullarıdır. GitHub'daki kopya doğrulanırken dosyalar yeni bir dizine yeniden indirilir ve yukarıdaki geri kurma tekrar yapılır. Yerel üretim tek başına uzak saklama doğrulaması sayılmaz.

Bu kaynak checkpoint'i, bir Windows ürün arşivi veya GPU çalıştırma kanıtı değildir. Ürün teslim dosyalarının ve oyun içi doğrulamanın kimlikleri kendi makbuzlarında tutulur.
