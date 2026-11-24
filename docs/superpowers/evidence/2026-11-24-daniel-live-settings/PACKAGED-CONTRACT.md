# Daniel 0.10-pre1: canlı ayar sözleşmesi ve dış çağrı sınırı

İnceleme tarihi: 24 Kasım 2026. Bu rapor kullanıcının sağladığı özgün 0.10-pre1 paketine dayanır; public 0.9 belgelerinden ABI çıkarımı yapmaz.

## Kesin sonuç

**Özgün 0.10-pre1 dağıtımındaki ayar şeması, Daniel NR’nin dört temel kontrolünü `apply: "live"` olarak tanımlar.** Bunları Daniel’ın doğası gereği yalnız yeniden başlatmada uygulanan ayarlar olarak nitelemek yanlış olur. Buna karşılık hostun dışa açtığı NeuralHub işlevleri içinde bir canlı ayar güncelleme/yeniden okuma API’si yoktur. **INI değişikliğinin çalışan hostta ne zaman yeniden okunduğu bu rapordaki metadata incelemesiyle kanıtlanmadı.**

Bu ayrım uygulanabilir düzeltme kararını belirler: yerel entegrasyonun INI’yi yalnız başlangıçta yazması bir eksik bağlantıdır; çalışan hostun dosya yenileme yolu ayrıca doğrulanmadan herhangi bir uydurma API/bitfield veya private RVA çağrısı eklenmemelidir.

## Girdi kimlikleri ve statik çıkarım

| Girdi | Bayt | SHA-256 |
|---|---:|---|
| Özgün `NeuralHub_v0.10.0-pre.1.zip` | 46.927.379 | `0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e` |
| İçindeki NSIS kurucu | 46.929.505 | `c18f28f5ad39a6cab7ac42a0afdd1e31465a69d61fce7e7c9f9144d68c29301f` |
| NSIS yükünden çıkan `neuralhub.exe` | 52.377.088 | `51f979967ecf308c8e49f1703fdc8762640bd0159698a64b8556756b4d98b860` |
| LZMS yükünden çıkan `neuralhub_host.dll` | 15.724.544 | `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` |

Kaynak ürün ZIP’i değiştirilmedi. Bütün çıkarımlar `reference-inputs/` altında yapıldı. NSIS LZMA akışı normal arşiv açımıyla çözüldü. Host, aynı manager kimliğine ait eski kaynak kanıtındaki `0x2311290` LZMS yük adresinden, resmî `ebiggers/wimlib` kaynaklarının LZMS çözücüsüyle açıldı. Çıkan dosyanın pinned SHA-256 eşleşmesi birebir doğrulandı. Hiçbir özgün Windows EXE/DLL çalıştırılmadı, DLL’ye patch yapılmadı, uygulama kodu disassemble/decompile edilmedi.

Hostun tam yolu: `/workspace/scratch/7aba58b42996/evidence/daniel-settings/reference-inputs/neuralhub_host.dll`.

## Dağıtımın kendi şeması

Manager içindeki UTF-8 JSON, dosya ofseti **5.616.943** konumundan değişmeden çıkarıldı: `reference-inputs/embedded-settings-schema.raw.json`. Okunabilir biçim: `packaged-settings-schema.json`. Kimlik/ofset özeti: `reference-inputs/settings-schema-evidence.json`.

Şemanın kendi `doc` alanı bunun NeuralHub/DLSS-NR’nin tek ayar şeması olduğunu, `gen_settings.py` tarafından DLL’nin `settings_schema.h` tablosuna ve `SETTINGS.md` belgesine dönüştürüldüğünü, manager’ın aynı şemayı gömerek ayar ekranlarını oluşturduğunu anlatıyor. `profile` alanı deneysel anahtarları çıkarılmış release şeması olduğunu belirtiyor. Bunlar dağıtılmış veri içindeki beyanlardır; kaynak dosyaların ayrıca dağıtıldığı iddia edilmiyor.

| Native bölüm/anahtar | Tip ve değerler | Varsayılan | Uygulama |
|---|---|---|---|
| `[DLSS-NR] Passes` | Tamsayı, 1–3 | 1 | `live` |
| `[DLSS-NR] Quality` | `Reference`, `Fast`, `Superfast` | `Fast` | `live` |
| `[DLSS-NR] StructureIntensity` | Ondalıklı, 0–2; adım 0,05 | 1 | `live` |
| `[DLSS-NR] ToneIntensity` | Ondalıklı, 0–2; adım 0,05 | 0 | `live` |

Bu dört kayıt ayrıca `scope: "per-game"`, `visibility: "user"`, `overlay: true` taşır. Quality için şema sayısal enum/bitfield değeri vermiyor; string değerleri sayısal API sabitleri gibi yorumlanmamalı.

Şemadaki **17 DLSS-NR anahtarının tümü** `live` işaretli: yukarıdakilere ek olarak `Model`, `SkinStructureIntensity`, `Style`, `ToneCurve`, `BlackLift` ve ikinci/üçüncü pass için Style/Structure/SkinStructure/Tone anahtarları. Güncel exposure kontrolü `[Compatibility] GameExposure` altında `Use`/`Ignore` olarak tanımlı. Eski overlay adlarıyla güncel INI anahtarları karıştırılmamalı.

`files.rules` sözleşmesi:

- Global anahtarlar store içindeki `settings.ini` dosyasındadır; manager sahibidir, DLL onu okur.
- Oyun başına dosya `neuralhub.ini` ve yalnız override değerleri içerir. Varsayılana eşit anahtar yazılmaz; Reset anahtarı kaldırır.
- NeuralHub store kullanılmadan eski yöntemle yüklemede oyun klasöründeki `neuralhub.ini` bütün anahtarlar için okunur.
- Debug anahtarları önce oyun INI’sinden, sonra global dosyadan okunur.

Bu dosya sahipliği beyanı canlı refresh zamanlaması veya IPC protokolü değildir.

## Export ve import tablosu

Pinned hostta **907 export var; tamamı adlandırılmış, unnamed/ordinal-only export yok.** NeuralHub önekli üç export:

| Export | RVA |
|---|---|
| `NeuralHub_HostAbi` | `0x60a20` |
| `NeuralHub_HostVersion` | `0x60a30` |
| `NeuralHub_HostStart` | `0x60a40` |

`HostReloadSettings`, `SetSettings`, NeuralHub ayar bildirimi veya `ffxConfigure` export’u yok. `UrlCacheReloadSettings` adı vardır, fakat bu WinINet proxy export yüzeyindedir; NR ayar çağrısı olarak kullanılamaz. Benzer WinHTTP settings export’ları da NR sözleşmesi değildir.

İlgili import adları: `GetFileAttributesExW`, `GetFileAttributesW`, `GetPrivateProfileSectionNamesW`, `GetPrivateProfileSectionW`, `GetPrivateProfileStringW`, `WritePrivateProfileStringW`. Statik import listesinde directory-change watcher veya named-pipe işlemleri görülmedi. `GetProcAddress` ile dinamik çözüm olasılığı nedeniyle bu yokluk, polling/IPC’nin bulunmadığını kanıtlamaz.

Ham metadata `host-pe-metadata.txt`, tam ayrıştırılmış export tablosu `host-exports.json` içindedir. `objdump -p` yalnız PE metadata’sı için kullanıldı.

## Hostun düz metinlerinden dar bulgular

Aşağıdakiler **dosya ofsetidir; RVA değildir**. Tam kayıt `host-settings-strings.json` içinde.

| Dosya ofseti | Metin / anlam |
|---|---|
| `0xe771b3` | `nrdx: the settings need other pipelines (Quality / tone); building them on a worker, NR paused meanwhile` |
| `0xe6d59d` | `nrdx: pipelines for the new settings %s after %.0f ms; NR %s` |
| `0xe6d6f2` | `settings: %s%s; set: %s` |
| `0xe653bd` | `settings: [%s] %s=%s from the overlay` |
| `0xe86f38` | `settings: [%s] %s reset to the default from the overlay (now %s)` |

İlk iki mesaj, kalite/ton değişimi için gerçek pipeline yenileme yolunun bulunduğunu destekler. Bunlar çağrı zincirinin veya dosya izleme periyodunun kanıtı değildir. `ini changed` biçimindeki eski sürüm log metni bu exact hostta bulunmadı.

## Açık kalan tek bağ

Dağıtımda canlı kontrol tanımları vardır; harici bir live settings export’u yoktur. Şimdi doğrulanması gereken bağ, çalışan hostun kendi INI yolu için dosya değişikliğini algılayıp anahtarları yeniden okumasıdır. Bu rapor bunu ne var ne yok ilan eder. Hostu boşaltıp yeniden yüklemek, uydurma `ffxConfigure` anahtarları veya shader sonrası taklit etki uygulamak bu kanıtların desteklediği çözüm değildir.

## Çözücü kaynakları

- NSIS arşiv biçimini doğrulamak için resmî 7-Zip: https://github.com/ip7z/7zip/blob/main/CPP/7zip/Archive/Nsis/NsisIn.cpp
- LZMS açımı için resmî wimlib: https://github.com/ebiggers/wimlib/blob/master/src/lzms_decompress.c

Bu dış kaynaklara yalnız genel arşiv/çözücü dosya adları gönderildi. Kullanıcı paketi, özel kod veya günlük içerikleri dış servislere aktarılmadı.
