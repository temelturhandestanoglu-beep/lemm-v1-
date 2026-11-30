# Lemmylevni — depo rehberi

Lemmylevni: OptiScaler çatalı + Mochizuki NR + Daniel (NeuralHub) NR/MFG + XeMFG + ANR FG + F5 hareket motoru.
Özel depo; paketler kişisel kullanım içindir (bkz. "Dağıtım").

## Güncel sürüm: 1.1.4 (ön sürüm, oyunda test edilmedi)

| Ne | Nerede |
|---|---|
| Tam kaynak (normal git geçmişi, 458 commit) | dal **`kaynak/1.1.4`** — commit `e5013a88ee12281b31d363ab5cf0125ae170d9ec` (ağaç `180d3ca838ea4b6e4832f648f0cf26d24f9da370`) |
| Paket + kaynak zip + OKU | Releases → **`lemmylevni-1.1.4`** |
| Paket SHA-256 | `1cf57a85f5168b40b9937cd7f83d452c1c15798589ad6f986f4c4e23bf95faab` (`Lemmylevni-1.1.4-Tam.zip`) |
| 1.1.3 → 1.1.4 yamaları (yedek) | dal `work/lemmylevni-1.1.4-yamalar` (13 yama; `kaynak/1.1.3` üstüne `git am` ile commit kimlikleri birebir çıkar) |
| 1.1.3 tabanı | `kaynak/1.1.3` — commit `89d2bd934c325ad486161dc25aedabfd2e3c32d0` |

1.1.4 madde durumu: C1 yalnız-NR bekleme sınırı (varsayılan 100 ms; 4000 = 1.1.3 davranışı) tam · C2 60 saniyelik
ölçüm tam · C3 FPS durum satırı (varsayılan kapalı) tam · C4 renk sadakati (varsayılan 0) tam. Ayrıntı: release
içindeki `1.1.4-OKU.md`.

Devam eden iş: **1.1.5 deneysel** — dal `work/lemmylevni-1.1.5-yamalar` (yama yedekleri).

## Önceki sürümler

| Sürüm | Kaynak dalı | Release |
|---|---|---|
| 1.1.3 | `kaynak/1.1.3` (`89d2bd93`) | `lemmylevni-1.1.3` — paket SHA-256 `f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f` |

## Çalışma kuralları (asistanlar dahil)

1. Yeni iş en son `kaynak/<sürüm>` dalından açılan bir dalda yapılır (`work/<sürüm>-<konu>`); bitince
   `kaynak/<yeni sürüm>` dalı olarak normal git geçmişiyle itilir. Bundle/base64 ile kaynak taşınmaz.
2. Yalnız bu dallar kalıcıdır: `ana`, `kaynak/*`, `arsiv/tum-dallar-20261130`, `paket-test-data`, aktif `work/*`.
   `audit/`, `checkpoint/`, `build/`, `ci/` dalı açılmaz; kanıtlar release dosyası ya da Notion kaydı olur.
3. Test edilmeyen şey "doğrulandı" yazılmaz; oyun/GPU testi ayrı belirtilir.
4. main'e ve başkasının dalına force-push yapılmaz.

## Eski dallar

30 Kasım 2026 temizliği öncesindeki 153 dalın hepsi **`arsiv/tum-dallar-20261130`** dalının geçmişinde
korunur (her dalın son commit'i bir üst commit olarak bağlıdır). Liste ve commit kimlikleri: o daldaki
`DALLAR.md`. Silinmiş bir dalı geri getirmek için:

```sh
git push origin <commit>:refs/heads/<dal-adı>
```

## Derleme

- Windows çapraz derleme: `packaging/toolchain/README.md` (sabit LLVM/xwin/SDK tarifi) ve
  `packaging/h025/rebuild/build-*-cross.py`.
- GitHub Actions 25 Kasım 2026'dan beri hesap ödeme/harcama limiti nedeniyle çalışmıyor
  (Settings → Billing and plans).

## Dağıtım

Paketin `Ekler/` klasöründe NVIDIA'nın `nvngx_dlssnr.dll` dosyası (RTX Remix 1.6.1'den) ve Daniel'in NeuralHub
kurucusu bulunur. Bunlar başkalarına aittir; paket herkese açık paylaşılmamalıdır.

## Kayıtlar

Proje hafızası Notion'da: "Lemmylevni — Proje hafızası ve ana arşiv", "Agent Operating Guide",
"Lemmylevni — GENEL PROJE HAFIZASI".
