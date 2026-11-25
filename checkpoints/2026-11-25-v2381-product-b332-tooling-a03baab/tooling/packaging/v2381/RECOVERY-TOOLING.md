# B332 ürünü için ayrı paketleme aracı

Bu sürücü ürün kaynağını yeniden etiketlemez. Ürün, yedi native derleme,
41 CPU grubu ve kurucu kaynağı aşağıdaki commit'e bağlı kalır:

- Ürün: `b3327ed3adf1a177d1e7f2fe4b363a048979b1f5`
- Git tree: `30a4b2010745cdba37b83b7aa0e6f3aeff0b6e70`
- Tam kaynak manifesti: `29846929118affebf3cb67f14c7f48d88f383a286900a0af7bf428ac411fb82d`

Araç commit'i ayrıca sabitlenir. Ürün checkout'u değiştirilmez; yeni `.def`
pin'i bu ürüne uygulanmaz. CI3 NR DLL'sindeki mevcut `PrepareModel @9` export'u
incelenmiş tam ABI hash'iyle doğrulanır.

## Çalıştırma

Araç checkout'u ve ürün checkout'u ayrı, temiz Git worktree'leri olmalıdır.
`--tools-revision` incelenmiş araç commit'inin tam SHA'sı, `--driver-sha256` ise
o commit'teki `recovery_driver.py` dosyasının SHA-256 değeridir. Bu değerler
çalıştırma öncesinde sabitlenir; çalıştırma esnasında kendiliğinden kabul edilmez.

```bash
python3 -I -B /tools/packaging/v2381/recovery_driver.py \
  --tools-revision REVIEWED_FULL_COMMIT \
  --driver-sha256 REVIEWED_DRIVER_SHA256 \
  --product-repo /product-b332 \
  /build /new-output /base231.zip /base231-tree /previous238-nr-tree \
  /official-nvidia-dir /path/to/pwsh /verified-neuralhub-host.dll
```

Son sekiz girdi özgün `package-product.sh` ile aynı sıradadır. Çıktı yolu yeni
olmalı ve kaynak/girdi ağaçlarının dışında bulunmalıdır. Sürücü her fazı ayrı
`python -I -B` sürecinde çalıştırır: standard assemble, NR assemble, özgün
PowerShell INT4 testi, tam matrix, x64 lifecycle, x86 lifecycle ve finalize.

Ürün recipe'si gerçek b332 yolundan yüklenir. Yalnız `load('build')` sonucuna
incelenmiş NR ABI binding'i eklenir. Çalıştırılan iki haricî Python dosyası
`recovery_driver.py` ve `nr_export_contract.py` olarak kaydedilir. Contract
dosyasının kökeni `8c2b0df8844597ed96a42302412389263c241d1c`, SHA-256 değeri
`b2f5286b8a66f0d4f6f15f3f3f4b60cc8fda87311c942a8890d5b7bba0880f6f` olmalıdır.
Özgün ürün yardımcılarının araç ağacından yüklenmesi, baytları aynı olsa bile
reddedilir. Kaynak snapshot'ı, ürün ROOT'u, build makbuzları ve doğrulama
fonksiyonları yeniden yazılmaz.

Matrix, özgün `--cases` girişine tam `MATRIX_CASES` listesini geçirir. Bu,
binding'i kaybeden alt süreç yolunu önler. Özgün tam kanıt doğrulaması,
paket kimliği ve kaynak değişmezliği kontrolleri faz sonunda ayrıca yürütülür.

## Dış kanıtlar

- `tooling-inputs.json`: sabit ürün/araç kimlikleri, sekiz girdi ve özgün
  yedi build makbuzu ile CPU raporunun dosya kimlikleri.
- `tooling-phases/*.json`: gerçek faz komutu, önce/sonra kaynak ve araç
  kimlikleri, yüklenen ürün modüllerinin yolları/hash'leri ve çıktı kimlikleri.
- Özgün faz logları, INT4 JSON'u, matrix ve lifecycle kanıtları korunur.
- `tooling-delivery.json`: gerçek faz süreçlerinin komutları/çıkış kodları,
  log ve makbuz hash'leri, son ZIP ve değiştirilmemiş delivery receipt hash'i.
- `tooling-source/`: çalıştırılan sürücü, contract dosyası ve bu açıklama.

Ürün ZIP'i ve özgün `delivery-receipt.json` sonradan değiştirilmez. Dış araç
makbuzu bunları hash üzerinden bağlar. Bir faz başarısızsa ilerleme durur ve
mevcut kanıtlar saklanır; `passed=true` yazılmaz. Tam ürün kaynak ZIP'i üretilmez.

## Doğrulama kapsamı

```bash
python3 -B -m unittest discover -s packaging/v2381 -v
```

Dar testler ürün modüllerinin gerçek b332 kökenini, yanlış/dirty kaynak ve
araç kimliği reddini, tam matrix kapsamını ve özgün son kontrolleri sınar.
Testler paket oluşturmaz. Gerçek DLL ile salt okunur kontrol kendi CI3 kaynak
makbuzunu kullanır. Bu araç commit'inin test edilmesi tek başına paket veya
fiziksel GPU başarısı anlamına gelmez.
