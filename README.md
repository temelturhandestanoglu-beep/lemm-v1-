# Lemmylevni — depo rehberi

Lemmylevni, AMD ekran kartlarında (öncelik RX 9000 / RDNA4) DLSS 5 Neural Rendering ve kare üretimi kullanmak için yapılmış bir OptiScaler çatalıdır.

Bu dal (`ana`) yalnız belgelerden oluşur; derlenebilir kaynak değildir.

## Güncel seri: 2.0.x (OpenNR v0.7.1 tabanı)

2.0 serisi, Lemmylevni 1.1.x yerine [OpenNR-OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler) `v0.7.1-opennr` tabanı üzerine kuruludur. Üzerine eklenenler:

- F5 hareket motoru (menüden seçilir, varsayılan kapalı)
- Daniel 0.10 NR (NeuralHub kullanıcıda kurulu olmalı)
- Mochizuki Frame Reuse (varsayılan kapalı)
- Türkçe `KUR.bat` / `KALDIR.bat`

Kare üretimi OpenNR'ninkidir: XeFG/XeMFG ve OpenFG.

| Ne | Nerede |
|---|---|
| Güncel sürüm | **2.0.2** (taslak ön sürüm; yayımlamayı depo sahibi yapar). Release **`lemmylevni-2.0.2`**: `Lemmylevni-2.0.2-Tam-Kurulum.zip`, kaynak ZIP, OKU, SHA256SUMS |
| Kaynak (git) | Dal **`work/lemmylevni-2.0`** (taslağın açıklamasında kaynak commit yazar) |
| CI | `.github/workflows/lemmylevni-2.yml`: testler, üst kaynak Mochizuki derlemesi, Windows derlemesi, tam paket (2.0.1 ile karşılaştırma, Türkçe kurulum testi, taslak) |
| Önceki 2.0.x | `lemmylevni-2.0.1` (Mochizuki Frame Reuse, tam kurulum ZIP'i) ve `lemmylevni-2.0.0` taslakları olduğu gibi duruyor |

2.0.2'nin 2.0.1'e göre farkı:

- Mochizuki `v0.1.1-alpha-hotfix`'in çekirdek düzeltmeleri (R9G9B9E5 ve A8B8G8R8 sRGB biçimleri).
- OpenNR 0.7.2'den iki değişiklik:
  - Ölçekleyici NR'yi devralınca Mochizuki ağının VRAM'den bırakılması.
  - Takılan bir kareden sonra Mochizuki'nin kendiliğinden toparlanması.

Kare üretimi, F5, kare zamanlaması ve profiller değişmedi; CI bunu dosya dosya denetliyor.

**Modeller:** Tam kurulum ZIP'i iki Mochizuki modelini (`dlssnr-amd/dlssnr.bin`, `dlssnr-amd/dlssnr-small.bin`) **içerir**. Kurucu onları doğrular ve kopyalar; kullanıcı model sağlamaz.

**Test durumu:** CI'ın her işinin sonucu taslağın açıklamasında yazar. **Fiziksel GPU testi ve oyun testi yapılmadı.**

## Önceki seri: 1.1.x

1.1.x serisi kendi tabanında duruyor; dalları, etiketleri ve taslakları korunuyor. 1.1.7.2'den sonra `work/lemmylevni-1.1.8` dalında 1.1.8, 1.1.9 ve 1.1.9.1 taslakları hazırlandı (`lemmylevni-1.1.8`, `lemmylevni-1.1.9`, `lemmylevni-1.1.9.1`).

### 1.1.7.2 (taslak ön sürüm)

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

### Daha eski sürümler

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
- 1.1.x paketleri ayrıca NVIDIA (`nvngx_dlss`, `nvngx_dlssg`, `nvngx_dlssnr`), Daniel NeuralHub ve Apex Neural Rendering FG dosyalarını içerir.
- 2.0.x paketlerinde NVIDIA DLL'leri ve NeuralHub yoktur. Ancak tam kurulum ZIP'i, NVIDIA'nın DLSS-NR ağırlıklarından üretilen iki Mochizuki modelini içerir.
- Bu dosyalar sahiplerinin lisanslarına tabidir ve depo sahibinin kararıyla pakette tutulur. Hiçbiri git deposunda bulunmaz.

Çevrim içi veya hile korumalı oyunlarda kullanmayın.
