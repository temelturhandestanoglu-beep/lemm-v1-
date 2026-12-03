# Lemmylevni — depo rehberi

Lemmylevni, AMD ekran kartlarında (öncelik RX 9000 / RDNA4) DLSS 5 Neural Rendering ve kare üretimi kullanmak için yapılmış bir OptiScaler çatalıdır. Bileşenleri:

- Mochizuki NR ve Daniel (NeuralHub) NR/MFG
- XeFG/XeMFG ve ANR FG
- F5 hareket motoru
- OpenSR
- x86 köprüleri

Bu dal (`ana`) yalnız belgelerden oluşur; derlenebilir kaynak değildir.

## Güncel sürüm: 1.1.7

| Ne | Nerede |
|---|---|
| Tam paket, kaynak ZIP, OKU, SHA256SUMS | Release **`lemmylevni-1.1.7`**: https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.7 |
| Kaynak (git) | Dal **`kaynak/1.1.7`**. Commit ve tree kimliği release notunda ve `docs/PROJE-REHBERI.md` içinde yazılıdır |
| Geliştirme dalı | `work/lemmylevni-1.1.7` (1.1.7 sonrası iş için yeni dal açılır, bkz. `AGENTS.md`) |
| Test durumu | CI derlemesi ve paket mührü geçti. Gerçek Windows kurucu işlemleri 4 yolda geçti (x64 DXGI, x86 D3D9/DXGI/OpenGL). Kurucu model sahipliği 22/22 geçti. **Fiziksel GPU ve oyun testi yapılmadı.** |

1.1.7 ile gelenler:
- OpenSR: isteğe bağlı, varsayılan kapalı.
- XeFG tanılama ve bellek ölçümü.
- Optik akışta sahne kesimi düzeltmesi.
- FSR4 INT8 girdisinde sonsuz değer temizliği.
- Menü sadeleştirmeleri.
- Kurucuda "geri alma sonrası model dosyaları kalıyor" hatasının düzeltmesi.

Ayrıntı: release içindeki `1.1.7-OKU.md`.

## Önceki sürümler

| Sürüm | Kaynak dalı | Release | Not |
|---|---|---|---|
| 1.1.6 | `kaynak/1.1.6` (`401258c2`) | `lemmylevni-1.1.6` | Etiket yanlışlıkla `ana` commit'ine (`eca534c7`) bağlı; kaynak için dalı kullanın |
| 1.1.5 | `kaynak/1.1.5` (`b885f390`) | `lemmylevni-1.1.5` | Etiket doğru commit'te |
| 1.1.4 | `kaynak/1.1.4` (`e5013a88`) | `lemmylevni-1.1.4` | Etiket yama dalının ucunda (`51b85523`) |
| 1.1.3 | `kaynak/1.1.3` (`89d2bd93`) | `lemmylevni-1.1.3` | Etiket yama dalının ucunda (`6ed5ff95`) |
| 1.5, 1.5.6 | arşiv | `v1.5`, `v1.5.6` | Eski numaralandırma. 1.1.x serisi bunlardan **yenidir** |

## Belgeler

- `docs/PROJE-REHBERI.md` — mimari, bileşenler, NR/FG mantığı, API matrisi, derleme, paketleme, test, bilinen sorunlar, sürüm geçmişi. Yeni bir ajan buradan başlar.
- `AGENTS.md` — ajanların uyması gereken çalışma protokolü.
- `DAL-ENVANTERI.md` — dalların rolleri, ilişkileri ve temizlik önerileri.
- `ESKI-DALLAR.md` — 30 Kasım 2026 öncesindeki 153 dalın listesi (`arsiv/tum-dallar-20261130` dalında korunur).

## Dağıtım ve lisans

- OptiScaler tabanı GPL-3.0, Mochizuki NR kodu MIT'tir.
- Paket ayrıca NVIDIA (`nvngx_dlss`, `nvngx_dlssg`, `nvngx_dlssnr`), Daniel NeuralHub ve Apex Neural Rendering FG dosyalarını içerir. Bunlar sahiplerinin lisanslarına tabidir; depo sahibinin kararıyla pakette tutulur.
- Bu dosyalar git deposunda bulunmaz.

Çevrim içi veya hile korumalı oyunlarda kullanmayın.
