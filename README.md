# Lemmylevni — depo rehberi

Lemmylevni: OptiScaler çatalı + Mochizuki NR + Daniel (NeuralHub) NR/MFG + XeMFG + ANR FG + F5 hareket motoru.
Paketler kişisel kullanım içindir (bkz. "Dağıtım"). Bu dal yalnızca depo rehberidir; derlenebilir kaynak `kaynak/*` dallarındadır.

**Hızlı erişim:** [Güncel kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/1.1.6) · [1.1.6 yayını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.6) · [Ajan çalışma rehberi](AGENTS.md) · [Dal envanteri](DAL-ENVANTERI.md)

## Güncel sürüm: 1.1.6 (deneysel ön sürüm, oyunda test edilmedi)

| Ne | Nerede |
|---|---|
| Tam kaynak (normal git geçmişi, 1.1.5 üstüne 51 commit) | dal **`kaynak/1.1.6`** — commit `401258c262274875673f86e016c39757b64eed04` |
| Paket | [GitHub yayını](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.6) 1 Aralık 2026 tarihinde açıldı; iki ZIP içeriyor (`Lemmylevni-1.1.6-Tam-1.zip`, `Lemmylevni-1.1.6-Tam-2-Ekler.zip`; aynı klasöre çıkarılır). GitHub ön sürüm işareti kapalı olsa da teknik durum deneysel; oyun doğrulaması yok. Yayın hedefi `ana`; kaynak kimliği için yukarıdaki sabit commit esas alınır. |
| Çalışma dalları | `work/lemmylevni-1.1.6` (`8d38652b`, A3'e kadar), `claude/1.1.6-a4-dogrulama` (= `kaynak/1.1.6`), yedek yamalar `work/lemmylevni-1.1.6-yamalar` |
| CI (401258c2) | 53 grup birim testi, 1.1.6 madde testleri, OptiScaler.dll derlemesi: geçti |

1.1.6 madde durumu (yeni ayarların hepsi varsayılan kapalı; varsayılan görüntü 1.1.5 ile aynı):
- Tamam: K0, A1–A9, B1, B2, B4, F1, F2, G1–G5, H1–H3, H5, H6. A4 kaynakta; paketteki x86 ikilileri 1.1.5'ten aynen
  alındığı için pakette etkisiz.
- Zaten doğruydu: C1, F4. Kullanıcı yolunda etkisiz, eklenmedi: C2. Geri alındı: B3. Altyapı yok: B5.
- 1.1.7'ye kaldı: F3, H4, S1–S3 (NR ayar kaynağı göstergesi), G4 yığın dökümü, temizlik (R1–R8), x86 ikililerinin
  1.1.6 kaynağından yeniden derlenmesi, tam kurulum senaryoları.

Teslim kaydı: Claude projesi `claude/lemmylevni-1.1.6-teslim.md`. Windows, GPU ve oyun testi yapılmadı.

Sıradaki iş: **1.1.7** (adaylar: `claude/lemmylevni-1.1.7-adaylar.md`).

## Önceki sürümler

| Sürüm | Kaynak dalı | Release |
|---|---|---|
| 1.1.5 | `kaynak/1.1.5` (`b885f390`) | `lemmylevni-1.1.5` — paket SHA-256 `9c03026c5e1d12ca66af2606b6f3b449c10f72097a4b8247fab918624ed601cf`; yamalar `work/lemmylevni-1.1.5-yamalar`. E5 (x86 paylaşılan fence) geri alınmıştı; 1.1.6'da A4 olarak döndü. |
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
- GitHub Actions 1 Aralık 2026'da yeniden çalıştı (1.1.6 iş akışları geçti).
- Kaynağı sabit bir klasör yolunda derleyin (ör. `/workspace/lemmylevni-src`): klasör yolu ve `NR_BUILD_STAMP`
  PE baytlarını değiştirir (1.1.5 V1 bulgusu).

### Test ortamı (CPU grupları)

- Komut: `python3 packaging/v116/run_cpu.py --repo <kaynak> --out <yeni-çıktı> --workers 2 --revision <tam-commit>`;
  1.1.6 doğrulaması için yerel dal adı `work/lemmylevni-1.1.6` olmalı (betik bunu denetler).
- `--workers 2`'den fazlası bellek yetmezliğinde derleyiciyi öldürebilir (1.1.5'te bir koşu bu yüzden 52/53).
- PowerShell 7 gerekir: kurucu testleri ve 24, 43, 44. gruplar.
- DXC gerekir (`LEMMYLEVNI_DXC`): 36. grup. Yazılım Vulkan / lavapipe gerekir (`LEMMYLEVNI_VULKAN_ICD`): 36 ve 41.
  gruplar.
- Root olarak çalıştırılırsa 33. gruptaki "erişim reddedildi" testi yanlış kırılır (root dosya izinlerini
  atlar); root olmayan kullanıcıyla ya da `CAP_DAC_OVERRIDE` kaldırılarak çalıştırın.

Çıktı dizini kaynak ağacının dışında ve henüz mevcut olmayan bir dizin olmalıdır. `results.json` ve 53 grup kanıtı doğrulanmadan başarı raporlanmaz. 1.1.7 için ilgili sürümün iş emri ve test koşucusu esas alınır.

## Dağıtım

Paketin `Ekler/` klasöründe NVIDIA'nın `nvngx_dlssnr.dll` dosyası (RTX Remix 1.6.1'den) ve Daniel'in NeuralHub
kurucusu bulunur. Bunlar başkalarına aittir; paket herkese açık paylaşılmamalıdır. **2 Aralık 2026 denetimi:** depo görünürlüğü public ve 1.1.6 yayını açık; eklerin dağıtım hakları ve görünürlük depo sahibi tarafından kontrol edilmelidir. Bu dokümantasyon değişikliği görünürlüğü veya yayın dosyalarını değiştirmez.

## Kayıtlar

Proje hafızası Notion'da. Yeni bir asistan önce "BAŞLANGIÇ — Lemmylevni güncel durum (önce burayı oku)"
sayfasını okur. Ayrıntılı kayıtlar: "Lemmylevni — Proje hafızası ve ana arşiv", "Agent Operating Guide",
"Lemmylevni — GENEL PROJE HAFIZASI".
