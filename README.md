# Lemmylevni — depo rehberi

Lemmylevni, AMD ekran kartlarında (öncelik RX 9000 / RDNA4) DLSS 5 Neural Rendering ve kare üretimi kullanmak için yapılmış bir OptiScaler çatalıdır.

Bu dalda (`ana`) belgeler ve elle çalıştırılan iş akışları bulunur.

[Son sürümü indir](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/latest) · [Geliştirme dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1) · [Dal ve sürüm envanteri](DAL-ENVANTERI.md)

## Lemmylevni 2.1.6

[Lemmylevni-2.1.6-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.6/Lemmylevni-2.1.6-Tam-Kurulum.zip) dosyasını oyun klasörünün dışında bir yere çıkarın, `KUR.bat` ile oyunun `.exe` dosyasını seçin. Kaldırmak için `KALDIR.bat`.

2.1.x, 2.0.6 Stable Base üzerine kuruludur. Deneysel görüntü seçenekleri varsayılan olarak kapalıdır.

- **Görüntü ve renk koruması (eski oyunlar):** ton ve renk sadakati, HUD koruması, bantlaşma önleme, gölge ve hale koruması, sahneye göre siyah seviyesi, parlak bölgeler ve renk. NR'nin kaydırdığı siyahları ve renkleri oyunun kendi karesine doğru geri çeker.
- **XeFG ara karelerinde sabit HUD katmanı (deneysel):** 32 bit köprüdeki oyunlarda HUD'u ara karelerde keskin tutar.
- **F5 hareket motoru:** gölgelendirici kaynaklı çökme düzeltildi.

Test araçları, deneysel hareket düzeltmeleri ve kare kaydı sürümü 2.1.3'te kaldırıldı.

## 2.1.6 kararlılık güncellemesi

- **Mochizuki NR.** Bellek yetersizse ya da yeni model yüklenemezse uyumlu eski model korunur. Tek Vulkan kuyruğunda yükleme sırasında NR geçici olarak durabilir.
- **DX12 ve XeFG.** Yükseltici değiştiğinde eski FFX kaynaklarının bırakılması ertelenir. Kare numarası içeren Streamline girişlerinde eksik ve eski hareket verileri denetlenir.
- **FSR.** DX12’de doğal FP8 desteği olan kartlarda otomatik seçim, sürücü sunuyorsa FSR 4.1.2 veya daha yeni bir 4.x sürümüne öncelik verir. Menü, model bilgisi eksik olduğunda FSR 3’e dönüldüğünü varsaymaz. Elle seçilen sürüm korunur. Otomatiğe dönmek için **FFX Upscaler → Auto** seçin.

[Kurulum ve ayrıntılı sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/kaynak/2.1.6/lemmylevni/OKU.md)

## 2.1.5'ten gelen özellikler

- DX12 oyunlarında OptiScaler 30 saniye boyunca etkin yükseltici görmezse menüde uyarı verir. `OptiScaler.log` içindeki `LemmySR` satırları NGX, FidelityFX API, FSR 2 ve FSR 3 isteklerini ayrı gösterir. Son görüntüde NR, yükseltici olmadan da çalışabilir.
- Pasif renk ölçümü artık tam aralıklı Rec.709 SDR kullanan RGB10 görüntüleri de destekler. `LemmySDR` satırındaki `bits` alanı 8 ve 10 bit ölçümleri ayırır.
- 8 bit SDR'de “Parlak bölgeleri ve renkleri geri kazan” seçeneği, birlikte kararan parlak bölgeleri daha güçlü düzeltir. Varsayılan olarak kapalıdır.

2.1.4'teki XeFG çarpanı kayıt düzeltmesi korunuyor. Gecikme, VSync ve kare zamanlaması ayarları değişmedi.

| Ne | Nerede |
|---|---|
| Sürüm | [Lemmylevni 2.1.6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.6) · İki Mochizuki modeliyle tam kurulum, kaynak, OKU ve SHA256SUMS. [Önceki sürüm 2.1.5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.5) |
| Kaynak (git) | [kaynak/2.1.6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.6) · [d3eb7e54](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d3eb7e54b239e5f470f7db103c0e05b544643dbb) · [CI 49374782954](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49374782954) · [Yayım 49380251488](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49380251488) |
| Taban | `kaynak/2.0.6-stable-base` (2.0.6, oyunda kararlı denendi) |
| CI | `.github/workflows/lemmylevni-2.yml` (ayrıntı `AGENTS.md` 4b) |
| Yayımlama | `.github/workflows/surum-yayimla.yml` (`ana` dalında; depo sahibi çalıştırır) |

**Test durumu:**
- CI: derleme, birim testleri, kurulum ve kaldırma testleri, yazılım GPU'su (WARP) üzerinde görüntü koruması, renk ölçümü ve F5 testleri.
- Gerçek kart: RX 9070 XT ve World at War'da 2.1.3 38 dakika sorunsuz çalıştı (XeFG açık, HUD katmanı ve görüntü korumasının deneysel seçenekleri dahil). 2.1.4'te World at War günlüğünden 11 pasif renk örneği alındı.
- 2.1.6 için WARP testinde 4K çıkış sabitken 2558×1439 ve 1920×1080 arasında beş dakikada 175.060 geçiş yapıldı. 525.180 piksel denetimi geçti.
- 2.1.6 fiziksel ekran kartında denenmedi. Cronos’taki çökmenin giderilip giderilmediği ve NR kapatıldığında ne kadar VRAM geri kazanıldığı henüz doğrulanmadı. Exodus Demo’daki bağlantı sorunu bu sürümün kapsamı dışında.

Modeller: tam kurulum ZIP'i iki Mochizuki modelini (`dlssnr-amd/dlssnr.bin`, `dlssnr-amd/dlssnr-small.bin`) içerir. Kurucu onları doğrular ve kopyalar.

## Önceki seri: 2.0.x (OpenNR tabanı)

2.0 serisi, Lemmylevni 1.1.x yerine [OpenNR-OptiScaler](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler) üzerine kuruldu. 2.0.3'ten itibaren taban **`v0.7.2-opennr`**'dir. Kare üretimi OpenNR 0.7.2 çekirdeğini kullanır. Üzerine eklenenler: F5 hareket motoru, Daniel 0.10 NR, Mochizuki Frame Reuse ve 0.1.1-alpha-hotfix düzeltmeleri, OpenFG 0.1.1 ve OpenSR 0.1.2 (CI'da kaynaktan derlenir), Türkçe `KUR.bat` / `KALDIR.bat`.

2.0.0–2.0.6 ve 2.1.0–2.1.2 taslak olarak duruyor. 2.0.6'nın kaynağı `kaynak/2.0.6-stable-base` dalındadır.

## Önceki seri: 1.1.x

1.1.x serisi kendi tabanında duruyor; dalları, etiketleri ve taslakları korunuyor. 1.1.7.2'den sonra `work/lemmylevni-1.1.8` dalında 1.1.8, 1.1.9 ve 1.1.9.1 taslakları hazırlandı (`lemmylevni-1.1.8`, `lemmylevni-1.1.9`, `lemmylevni-1.1.9.1`).

### 1.1.7.2 (taslak ön sürüm)

| Ne | Nerede |
|---|---|
| Tam paket, kaynak ZIP, OKU, dosya listesi, SHA256SUMS | Release **`lemmylevni-1.1.7.2`** (taslak, prerelease; yayımlamayı depo sahibi yapar): https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-1.1.7.2 |
| Kaynak (git) | Dal **`kaynak/1.1.7.2`** = commit `ea3f4cb3966242bea87a2a82ae680a77571aac33`, tree `0bc530d38c4f10332a7af558b2a2495329cc314b` |
| Geliştirme dalı | `work/lemmylevni-1.1.7.2` `kaynak/1.1.7.2` ile aynı commit'teydi; 14 Aralık temizliğinde silindi |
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
- [Depo envanteri](DAL-ENVANTERI.md) — güncel dal dağılımı, korunan taslaklar ve tamamlanan temizlik kayıtları.
- `ESKI-DALLAR.md` — 30 Kasım 2026 öncesindeki 153 dalın listesi (`arsiv/tum-dallar-20261130` dalında korunur).

## Dağıtım ve lisans

- OptiScaler tabanı GPL-3.0, Mochizuki NR kodu MIT'tir.
- 1.1.x paketleri ayrıca NVIDIA (`nvngx_dlss`, `nvngx_dlssg`, `nvngx_dlssnr`), Daniel NeuralHub ve Apex Neural Rendering FG dosyalarını içerir.
- 2.0.x paketlerinde NVIDIA DLL'leri ve NeuralHub yoktur. Ancak tam kurulum ZIP'i, NVIDIA'nın DLSS-NR ağırlıklarından üretilen iki Mochizuki modelini içerir.
- Bu dosyalar sahiplerinin lisanslarına tabidir ve depo sahibinin kararıyla pakette tutulur. Hiçbiri git deposunda bulunmaz.

Çevrim içi veya hile korumalı oyunlarda kullanmayın.
