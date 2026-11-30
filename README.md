# Lemmylevni — depo rehberi

Lemmylevni: OptiScaler çatalı + Mochizuki NR + Daniel (NeuralHub) NR/MFG + XeMFG + ANR FG + F5 hareket motoru.
Özel depo; paketler kişisel kullanım içindir (bkz. "Dağıtım").

## Güncel sürüm: 1.1.3 (ön sürüm, kısmi kapsam, oyunda test edilmedi)

| Ne | Nerede |
|---|---|
| Tam kaynak (normal git geçmişi, 445 commit) | dal **`kaynak/1.1.3`** — commit `89d2bd934c325ad486161dc25aedabfd2e3c32d0` |
| Paket + kaynak zip + raporlar | Releases → **`lemmylevni-1.1.3`** |
| Paket SHA-256 | `f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f` (`Lemmylevni-1.1.3-Tam.zip`) |
| 1.1.2 → 1.1.3 yamaları (yedek) | dal `work/lemmylevni-1.1.3-yamalar` |
| 1.1.2 tabanı | `kaynak/1.1.3` geçmişinde commit `13618158c033429e921c77a0c854d4480dc97499` |

1.1.3 madde durumu: B1 F5+MFG kısmi · B2 DX9 geç cevap tam · B3 DX9 bekleme kısmi · B4 NR 100 ms sınırı **yok
(geri alındı)** · B5 zamanlayıcı seçeneği tam · B6 OpenGL FG kısmi · B7 lisans tam. Ayrıntı: release içindeki
`1.1.3-OKU.md`, `1.1.3-SONUC.md`.

## Çalışma kuralları (asistanlar dahil)

1. Yeni iş `kaynak/1.1.3`'ten açılan bir dalda yapılır (`work/<sürüm>-<konu>`); bitince `kaynak/<yeni sürüm>`
   dalı olarak normal git geçmişiyle itilir. Bundle/base64 ile kaynak taşınmaz.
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
