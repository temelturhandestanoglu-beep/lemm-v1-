# Lemmylevni — depo rehberi

Lemmylevni, AMD ekran kartlarında (öncelik RX 9000 / RDNA4) DLSS 5 Neural Rendering ve kare üretimi kullanmak için yapılmış bir OptiScaler çatalıdır. Bileşenleri:

- Mochizuki NR ve Daniel (NeuralHub) NR/MFG
- XeFG/XeMFG ve ANR FG
- F5 hareket motoru
- OpenSR
- x86 köprüleri

Bu dal (`ana`) yalnız belgelerden oluşur; derlenebilir kaynak değildir.

## Güncel sürüm: 1.1.7.1 (taslak ön sürüm)

| Ne | Nerede |
|---|---|
| Tam paket, kaynak ZIP, OKU, dosya listesi, SHA256SUMS | Release **`lemmylevni-1.1.7.1`** (taslak, prerelease; yayımlamayı depo sahibi yapar): https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.7.1 |
| Kaynak (git) | Dal **`kaynak/1.1.7.1`** = commit `a3f52507fe59c2525579ab1c5d38b19e4163c910`, tree `3bcaca85ceef48cd9ed0a44c542c0db24b536964` |
| Geliştirme dalı | `work/lemmylevni-1.1.7.1` (sonraki sürüm `kaynak/1.1.7.1`'den yeni `work/` dalıyla açılır, bkz. `AGENTS.md`) |
| Test durumu | CI derlemesi, paket mührü, 4 Windows kurucu yolu (kur, tekrar kur, geri al), model sahipliği 22/22, kurucu kesinti/kurtarma 16/16, birim testleri ve köprü regresyonları geçti. **Fiziksel GPU ve oyun testi yapılmadı.** |

1.1.7.1 ile gelenler (1.1.7'ye göre):
- NR motor geçişi: kalıcı hata almış Daniel arka ucu artık Mochizuki'ye geçişi, NR'yi kapatmayı ve NR talebini bırakmayı engellemiyor.
- MFG Unlocker 1.7.2 → 1.7.3 (XeMFG'nin 2x'te takılması düzeltildi).
- FSR Frame Generation 4.0.1 → 4.0.2 ve FidelityFX yükleyici 2.3.0.4555 (AMD FidelityFX SDK 2.4.0).
- Upstream OptiScaler düzeltmeleri: NGX tutamak use-after-free, 0x0 swapchain, Vulkan DLSSG kuyrukları; Phantom Blade Zero, Hellraiser: Revival ve Metro Redux oyun ayarları.
- F5/NR zamanlama kaydına kılavuz kaynağı ve Present bekleme bütçesi eklendi (davranış değişmedi).
- Sürüm kimliği 1.1.7.1 (dört parçalı sürümü runtime da kabul ediyor).

Ayrıntı: release içindeki `1.1.7.1-OKU.md`.

## Önceki sürümler

| Sürüm | Kaynak dalı | Release | Not |
|---|---|---|---|
| 1.1.7 | `kaynak/1.1.7` (`cc654188`) | `lemmylevni-1.1.7` | Release taslak durumda; yayımlanmadı |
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
