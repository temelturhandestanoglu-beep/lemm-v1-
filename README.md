# Lemmylevni — depo rehberi

Lemmylevni: OptiScaler çatalı + Mochizuki NR + Daniel (NeuralHub) NR/MFG + XeMFG + ANR FG + F5 hareket motoru.
Özel depo; paketler kişisel kullanım içindir (bkz. "Dağıtım").

## Güncel sürüm: 1.1.5 (deneysel ön sürüm, oyunda test edilmedi)

| Ne | Nerede |
|---|---|
| Tam kaynak (normal git geçmişi, 471 commit) | dal **`kaynak/1.1.5`** — commit `b885f390ef6a8266ad364555c2e809855eb46ef7` (ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`) |
| Paket + kaynak zip + OKU + kanıt arşivleri | Releases → **`lemmylevni-1.1.5`** (etiket de `b885f390`'ı gösterir) |
| Paket SHA-256 | `9c03026c5e1d12ca66af2606b6f3b449c10f72097a4b8247fab918624ed601cf` (`Lemmylevni-1.1.5-Tam.zip`) |
| Kaynak zip SHA-256 | `b9e7f26b6013f5dab63f44916c9d2effd1e9e6c7ee7c2f1c605a1497c9947edf` (`Lemmylevni-1.1.5-Kaynak.zip`; içeriği `b885f390` ağacıyla dosya dosya aynı) |
| 1.1.4 → 1.1.5 yamaları (yedek) | dal `work/lemmylevni-1.1.5-yamalar` (13 yama + `checkpoints/`). `kaynak/1.1.4` üstüne `git am` ile her adımda ağaç birebir çıkar; commit kimlikleri çıkmaz (commit'ler GitHub API ile atıldı, committer bilgisi farklı). Asıl commit'ler `kaynak/1.1.5` dalındadır. |
| 1.1.4 tabanı | `kaynak/1.1.4` — commit `e5013a88ee12281b31d363ab5cf0125ae170d9ec` |

1.1.5 madde durumu (yeni ayarların hepsi varsayılan kapalı; kapalıyken davranış 1.1.4 ile aynı):
- M1 60 saniyelik ölçüm varsayılan menü modunda da biter (1.1.4'te bitmiyordu): tam.
- E1 F5 güven eşikleri menüde (varsayılan %15 / %10): tam.
- E2 F5 çok reddederse oturum boyunca FidelityFX'e geçiş (varsayılan kapalı): tam.
- E3 OpenGL XeFG giriş beklemesi (varsayılan 0 ms): tam.
- E4 ölçüm özetinde deneysel ayarlar satırı: tam.
- E5 x86 DXGI paylaşılan fence: geri alındı, pakette yok (1.1.6 adayı).

Ayrıntı ve oyun içi test sırası: release içindeki `1.1.5-OKU.md`.

Claude bağımsız doğrulaması (1 Aralık 2026): altı release dosyasının SHA-256 değerleri `SHA256SUMS.txt` ile aynı;
paket 1.1.4'e göre 4083 aynı / 29 değişen / 2 eklenen / 0 silinen; 11 sahipli ikili temiz derleme kaydıyla aynı;
Kaynak ZIP'teki 13.432 dosya `b885f390` ağacıyla bayt bayt aynı; CPU gruplarının 49/53'ü Claude ortamında tam
geçti (kalan 4'ü PowerShell veya DXC istediği için orada çalıştırılamadı). Kurucu matrisi Claude tarafından
tekrarlanmadı. `work/lemmylevni-1.1.5` dalı `kaynak/1.1.5` ile aynı commit'tedir.

Sıradaki iş: **1.1.6** — 1.1.5 oyun ölçümlerinden sonra planlanacak.

## Önceki sürümler

| Sürüm | Kaynak dalı | Release |
|---|---|---|
| 1.1.4 | `kaynak/1.1.4` (`e5013a88`) | `lemmylevni-1.1.4` — paket SHA-256 `1cf57a85f5168b40b9937cd7f83d452c1c15798589ad6f986f4c4e23bf95faab`; yamalar `work/lemmylevni-1.1.4-yamalar`. Bilinen sorun: varsayılan menü modunda 60 saniyelik ölçüm başlar ama bitmez (1.1.5'te düzeltildi). |
| 1.1.3 | `kaynak/1.1.3` (`89d2bd93`) | `lemmylevni-1.1.3` — paket SHA-256 `f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f` |

## Çalışma kuralları (asistanlar dahil)

1. Yeni iş en son `kaynak/<sürüm>` dalından açılan bir dalda yapılır (`work/<sürüm>-<konu>`); bitince
   `kaynak/<yeni sürüm>` dalı olarak normal git geçmişiyle itilir. Bundle/base64 ile kaynak taşınmaz.
2. Yalnız bu dallar kalıcıdır: `ana`, `kaynak/*`, `arsiv/tum-dallar-20261130`, `paket-test-data`, aktif `work/*`.
   `audit/`, `checkpoint/`, `build/`, `ci/` dalı açılmaz; kanıtlar release dosyası ya da Notion kaydı olur.
3. Test edilmeyen şey "doğrulandı" yazılmaz; oyun/GPU testi ayrı belirtilir.
4. `ana`ya ve başkasının dalına force-push yapılmaz.
5. İş bölümü: Claude analiz eder, iş emrini yazar ve doğrular; ChatGPT uygular. ChatGPT `kaynak/*` dalı açmaz ve
   `ana`ya dokunmaz; sürüm sonunda bunları Claude yapar.

## Eski dallar

30 Kasım 2026 temizliği öncesindeki 153 dalın hepsi **`arsiv/tum-dallar-20261130`** dalının geçmişinde
korunur (her dalın son commit'i bir üst commit olarak bağlıdır). Liste ve commit kimlikleri: o daldaki
`DALLAR.md` (kopyası bu dalda: `ESKI-DALLAR.md`). Silinmiş bir dalı geri getirmek için:

```sh
git push origin <commit>:refs/heads/<dal-adı>
```

## Derleme

- Windows çapraz derleme: `packaging/toolchain/README.md` (sabit LLVM/xwin/SDK tarifi) ve
  `packaging/h025/rebuild/build-*-cross.py`.
- GitHub Actions 25 Kasım 2026'dan beri hesap ödeme/harcama limiti nedeniyle çalışmıyor
  (Settings → Billing and plans).
- Kaynağı sabit bir klasör yolunda derleyin (ör. `/workspace/lemmylevni-src`): klasör yolu ve `NR_BUILD_STAMP`
  PE baytlarını değiştirir (1.1.5 V1 bulgusu).

### Test ortamı (CPU grupları)

- Komut: `python3 packaging/v115/run_cpu.py --repo <kaynak> --out <çıktı> --workers 2 --revision <commit>`;
  geçerli dal adı `work/lemmylevni-1.1.5` olmalı (betik bunu denetler).
- `--workers 2`'den fazlası bellek yetmezliğinde derleyiciyi öldürebilir (1.1.5'te bir koşu bu yüzden 52/53).
- PowerShell 7 gerekir: kurucu testleri ve 24, 43, 44. gruplar.
- DXC gerekir (`LEMMYLEVNI_DXC`): 36. grup. Yazılım Vulkan / lavapipe gerekir (`LEMMYLEVNI_TEST_VK_ICD`): 36 ve 41.
  gruplar.
- Root olarak çalıştırılırsa 33. gruptaki "erişim reddedildi" testi yanlış kırılır (root dosya izinlerini
  atlar); root olmayan kullanıcıyla ya da `CAP_DAC_OVERRIDE` kaldırılarak çalıştırın.

## Dağıtım

Paketin `Ekler/` klasöründe NVIDIA'nın `nvngx_dlssnr.dll` dosyası (RTX Remix 1.6.1'den) ve Daniel'in NeuralHub
kurucusu bulunur. Bunlar başkalarına aittir; paket herkese açık paylaşılmamalıdır.

## Kayıtlar

Proje hafızası Notion'da. Yeni bir asistan önce "BAŞLANGIÇ — Lemmylevni güncel durum (önce burayı oku)"
sayfasını okur. Ayrıntılı kayıtlar: "Lemmylevni — Proje hafızası ve ana arşiv", "Agent Operating Guide",
"Lemmylevni — GENEL PROJE HAFIZASI".
