# Lemmylevni — depo rehberi

Lemmylevni, AMD ekran kartlarında (öncelik RX 9000 / RDNA4) DLSS 5 Neural Rendering ve kare üretimi kullanmak için yapılmış bir OptiScaler çatalıdır. Bileşenleri:

- Mochizuki NR ve Daniel (NeuralHub) NR/MFG
- XeFG/XeMFG ve ANR FG
- F5 hareket motoru
- OpenSR
- x86 köprüleri

Bu dal (`ana`) yalnız belgelerden oluşur; derlenebilir kaynak değildir.

## Güncel sürüm: 1.1.7.2 (taslak ön sürüm)

| Ne | Nerede |
|---|---|
| Tam paket, kaynak ZIP, OKU, dosya listesi, SHA256SUMS | Release **`lemmylevni-1.1.7.2`** (taslak, prerelease; yayımlamayı depo sahibi yapar): https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.7.2 |
| Kaynak (git) | Dal **`kaynak/1.1.7.2`** = commit `ea3f4cb3966242bea87a2a82ae680a77571aac33`, tree `0bc530d38c4f10332a7af558b2a2495329cc314b` |
| Geliştirme dalı | `work/lemmylevni-1.1.7.2` (sonraki sürüm `kaynak/1.1.7.2`'den yeni `work/` dalıyla açılır) |
| Test durumu | CI: derleme, paket mührü, 4 Windows kurucu yolu, kurtarma, model sahipliği 22/22, 53 CPU grubu, NR bekleme 8/8 ve XeMFG kurtarma 7/7 (RED 1.1.7.1'de) geçti. Taslak indirilip 25 denetimle doğrulandı. **Fiziksel GPU ve oyun testi yapılmadı.** |

1.1.7.2 ile gelenler (1.1.7.1'e göre):
- FG açıkken önceki kareyi bekleme süresi gizlice 16 ms'ydi; aşılınca NR ve kılavuz karesi atlanıyor, NR/F5 geçmişi sıfırlanıyor, XeFG birkaç kare üretmiyor, ANR duraklıyordu. Artık FG açıkken de varsayılan en çok 100 ms bekleniyor (menüden değiştirilebilir).
- Tek bir SetEnabled hatası XeMFG'yi oturum boyunca kapatıyordu; artık onaylı kapatma ve sınırlı yeniden deneme ile kurtarılıyor.
- `GUIDE-HEALTH-1172` log satırı ve ölçüm özetinde XeMFG/ANR sayaçları.

Açık: DX12 son görüntü yolunda FG açıkken her karede GPU tamamlanması bekleniyor (XeFG ve ANR). Plan: Claude projesi `claude/lemmylevni-dx12-tamamlanma-beklemesi-arastirma.md` ve `-anr-ek.md` (1.1.7.3, varsayılan kapalı deneysel seçenek).

Ayrıntı: release içindeki `1.1.7.2-OKU.md`.

## Önceki sürümler

| Sürüm | Kaynak dalı | Release | Not |
|---|---|---|---|
| 1.1.7.1 | `kaynak/1.1.7.1` (`a3f52507`) | `lemmylevni-1.1.7.1` | Release taslak durumda; yayımlanmadı |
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
