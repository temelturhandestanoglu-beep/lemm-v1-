# Lemmylevni — ajan çalışma protokolü

Bu depoda birden fazla yapay zekâ ajanı çalıştı. Birbirinin işini ezen push'lar oldu, kopya dallar açıldı, release'ler ve etiketler yanlış commit'lere bağlandı. Bu protokol bunları önlemek içindir. Depo sahibinin güncel iş emri bu dosyadan önceliklidir. Bu dosya PR #10'daki ajan rehberinin güncellenmiş hâlidir.

## 1. Başlamadan önce
1. `docs/PROJE-REHBERI.md` ve bu dosyayı oku.
2. Aşağıdakileri kaydet:
   - `git rev-parse HEAD`
   - `git branch --show-current`
   - `git status --short`
3. Dalın uzak ucunu kontrol et: `git fetch` ve ardından `git log HEAD..origin/<dal>`. Uzakta senin bilmediğin commit varsa dur. Başka bir ajan çalışıyor olabilir; depo sahibine sor.
4. Aynı dala aynı anda yalnız **bir** ajan yazar. Depo sahibi hangi ajanın hangi dalda çalıştığını belirler.

## 2. Dal kuralları
| Dal | Kim yazar | Kural |
|---|---|---|
| `ana` | Yalnız belge; sürüm sonunda | Kod yok. Force-push yok |
| `kaynak/<sürüm>` | Yayın anında bir kez | Yayımlanmış sürümün sabit kaynağı. Sonradan commit eklenmez |
| `work/<sürüm>` | O sürümün tek geliştirme dalı | Yeni sürüm, son `kaynak/<sürüm>` dalından açılır |
| `work/<sürüm>-<konu>` | Tek ajan | Kısa ömürlü; iş bitince ana geliştirme dalına alınır, sonra silinmesi önerilir |
| `work/<sürüm>-yamalar` | Kanıt yedeği | Yalnız ekleme yapılır; silinmez |
| `arsiv/*`, `paket-test-data` | Kimse | Salt okunur |

- Force-push, `git reset --hard origin` sonrası push ve geçmişi yeniden yazma yasaktır.
- Dal, etiket ve release silme işlemleri yalnız depo sahibinin açık onayıyla yapılır. Silinecek dalın uç SHA'sı önce `DAL-ENVANTERI.md` dosyasına yazılır.
- `audit/`, `checkpoint/`, `build/`, `ci/` adlı dal açılmaz. Kanıtlar dal içindeki `evidence/` klasörüne ya da release dosyasına konur.

## 3. Değişiklik disiplini
1. Önce kanıt: dosya, fonksiyon, satır ve mevcut davranış. Fonksiyon adından davranış çıkarma; çağıranları ve çağrılanları oku.
2. Kesin hata, olası risk ve bilinmeyen durumu ayır.
3. Test sırası: önce başarısız test (RED), sonra düzeltme, sonra başarılı test (GREEN). Mevcut testin beklentisini gevşeterek "geçirme".
4. Küçük, izole commit at. Commit mesajında ne değiştiğini ve neden değiştiğini yaz.
5. GPU senkronizasyonu (fence, kuyruk sahipliği, COM ömrü, kaynak durumu) değişikliklerinde her kareye bloklayıcı CPU beklemesi eklemek varsayılan çözüm değildir.
6. Yeni özellik varsayılan olarak kapalı gelir. Mevcut özellik (F5, ANR FG, XeMFG, Legacy profiller dahil) depo sahibinin onayı olmadan kaldırılmaz.
7. Lisans:
   - GPL kodu MIT lisanslı `third_party/mochizuki` içine taşınmaz.
   - TheAutomatic (PolyForm NC) kodu alınmaz.
   - Daniel yazılımına yama yapılmaz, tersine mühendislik uygulanmaz.
   - NVIDIA, ANR ve Daniel ikili dosyaları git deposuna eklenmez.

## 4. Test ve doğrulama dili
- CI testleri CPU, WARP veya lavapipe üzerinde çalışır. Bunlar fiziksel GPU ya da oyun testi **değildir** ve öyle yazılmaz.
- Oyunda denenmeyen bir şey "çalışıyor" diye işaretlenmez. Oyun kabul matrisini depo sahibi doldurur.
- Bir test geçmezse sürüm üretilmez.

## 4b. Güncel temel · 2.1.22

[Çalışma dizini](DAL-ENVANTERI.md#çalışma-dizini) · [Doğrulama raporu](evidence/2.1.22/README.md) · [GitHub geçmişi](evidence/2.1.22/GITHUB-GECMISI.md)

[2.1.22 sürümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.22) · [Sabit kaynak `kaynak/2.1.22`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.22) · [Etiket `lemmylevni-2.1.22`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.22)

Ürün kaydı [`63312fbb6eed0e4ce8f803119dc171c88f5ac9be`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be)

[Ana testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) · [İzole deneyler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541180871) · [Yayın doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029)

Yeni çalışmaya `kaynak/2.1.22` üzerinden başlayın. Eski sürümlerdeki dal adları ve tek seferlik yayın tetikleyicileri yalnız o döneme aittir. Sonraki yayını depo sahibi elle başlatır.

<a name="4b-güncel-temel--2121"></a>

## 4c. Tarihsel kayıt · 2.1.21

[Ana paket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.21) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.21) · [15 test işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52271901720)

`kaynak/2.1.21` ve `lemmylevni-2.1.21` aynı [`9532cdcd5d791e10b106ff6b1c886a3a044bd35a`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) kaydına bağlıdır. Geliştirme dalı `work/lemmylevni-2.1.21`. Temiz kurulum standart Small, tek gerçek geçiş ve Orijinal profil ile başlar. Yedi geçiş yöntemi korunur. Üç yeni görüntü seçeneği kapalıdır.

- Sonraki çalışmaya sabit kaynaktan başlayın. [Test raporu ve açık bulgular](evidence/2.1.21/README.md), [dal envanteri](DAL-ENVANTERI.md) ve [elenen yöntemler](evidence/2.1.17-sade/ARASTIRMA.md#elenen-yöntemler) başvuru kayıtlarıdır.
- Dört ek seçim yalnız `MochizukiRenoFastVariant` ile etkinleşir. Eski `MochizukiRenoFastMethod` değerini otomatik etkinleştirmeyin. Dönüşümlü birinci ön ayarı kullanır. [Ayar kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/lemmylevni/OKU.md)
- 2.1.19 paketi iki standart modelin doğrulanmış kaynağıdır. 2.1.20’den yükseltme ayrıca sınandı. CPU, WARP ve yazılımsal Vulkan sonuçlarıyla fiziksel kart, oyun ve Silver OPTIMIZED kalitesi hakkında karar verilmez.
- Depo sahibinin 2.1.21 yayın talebi için kullanılan [tek seferlik başlangıç](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/dbdf1e335a3484d13b5ee48798d1ce68bb79e1ad) yalnızca 52257634392 numaralı test kaydına bağlandı. Otomatik tetikleyici kaldırıldı. Sonraki sürümlerde yayın yine depo sahibinin elle başlatmasıyla yapılır.

### 17 Aralık 2026’daki işleyiş ve geçmiş denetimler
- **O tarihteki geliştirme dalı** `work/lemmylevni-mochizuki-only` (kaldırıldı). 2.1.15’in sabit kaynağı `kaynak/2.1.15`, commit `263491d175b034449427062ef6c476620940c03a`.
- **Ana hat:** `.github/workflows/lemmylevni-2.yml`, `work/lemmylevni-mochizuki-only` ve `work/lemmylevni-2.1` dal adlarını tanır. Eski dalın kendi CI tanımı tarihsel bir kayıttır. İşleri:
  1. `testler`: birim ve kaynak testleri (`tests/lemmylevni2/run.py`), OpenNR 0.7.2 kare üretimi kilidi (`fg-korunan.txt`, `smooth_lock.py`)
  2. `open-runtimes` OpenFG ve OpenSR derler. Etkin dalda Mochizuki çalışma zamanı `build` içinde derlenir. Ayrı `mochizuki-kaynak` işi bu dalda çalışmaz.
  3. `hareket`: D3D12 kaynak ömrü (`tests/sr_retirement_warp.cpp`) ve F5 hareket motoru (`tests/motion/warp.cpp`, `f5_warp.py`) WARP üzerinde
  4. `renk-sahne`: görüntü korumasının sahne seçenekleri, önceki koruma sürümleriyle WARP karşılaştırması; pasif renk ölçümü (`arastirma/renk/pasif/check.py`)
  5. `build`: Windows derlemesi ve WARP üzerinde görüntü koruması
  6. `tam-paket`: 2.1.14 tam paketiyle karşılaştırma, Türkçe kurucu testleri (Windows PowerShell 5.1, Direct3D 9 yolu dahil). Release oluşturmaz (`deb63c4f`'ten beri).
- **Diğer iş akışları:**
  - `surum-yayimla.yml` (`ana`): depo sahibi Actions'tan çalıştırır, `onay` = `YAYIMLA`. İçindeki sabit `COMMIT`'in başarılı CI çalışmasından `lemmylevni-2-build` ve `open-runtimes` dosyalarını alır (30 gün saklanır). Modelleri yayımlanmış 2.1.14 paketinden SHA-256 ile doğrulayarak alır, tam paketi aynı araçla yeniden kurar, 2.1.14 ile karşılaştırır, kurucu testlerini tekrar çalıştırır. Sonra taslak oluşturur, dosyaları indirip doğrular, Latest olarak yayımlar ve `kaynak/<sürüm>` dalını açar. Yayımlanmış bir sürümü, başka commit'teki bir etiketi ya da kendi bırakmadığı bir taslağı değiştirmez.
  - Eski `depo-temizligi.yml` 14 Aralık listelerine bağlıydı. [Tarihsel kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b2ccc6a1a308d447622b87da7180dc4dfed99c56/.github/workflows/depo-temizligi.yml) işlem geçmişini açıklar.
  - `smooth.yml`: F5 Smooth düzeltmesini WARP'ta doğrular; `legacy_motion` değişince çalışır.
  - `just_build*.yml`, `release_debug.yml`: üst kaynak derlemeleri.
- `smooth_lock.py` 142 kilitli dosyayı karşılaştırır. 2.1.13 için yeniden sabitlenen altı dosyayı önce 2.1.12 biçimine döndürüp eski kontrolleri uygular. Yeni iki yardımcı başlığın da özeti sabittir.
- **Kaldırılanlar (2.1.3, `d86b7f7b`):** kör oyun testi, pasif SDR ölçümünün ayarı ve test zamanlaması (ölçüm 2.1.4'te ayarsız döndü), deneysel hareket düzeltmeleri (H1, kenar ve ters dönüş), kare kaydı sürümü, modelsiz güncelleme paketi, yan paket hatları ve araştırma iş akışları (`hud213`, `gamewarp`, `quality213`, `edge-warp`, `renk-lab`, `akis-deneyi`, `h1-e4`, `game213-draft`, `edge-draft`, `sdr-full`). Kodları git geçmişinde (`a24fb9cd`), ölçüm kayıtları `arastirma/` altında.
- **Pasif renk ölçümü (2.1.4'ten beri, `PassiveSdr.h`):** 2.1.5 ile 8 bit SDR yanında 10 bit tam aralıklı Rec.709 SDR ölçülür. `bits` alanı bunları ayırır. Depo sahibinin isteğiyle (14 Aralık) her zaman açık, menüsüz ve ayarsız. "Yeni özellik varsayılan kapalı" kuralının bilinçli istisnasıdır. Görüntüyü değiştirmez. NR açıkken 15 s sonra, sonra 30 s'de bir `OptiScaler.log`'a `LemmySDR v=1` satırı yazar: `in` oyunun karesi, `nr` korumadan önce NR, `out` ekrana giden kare. Özet: `python arastirma/renk/pasif/review.py OptiScaler.log`.
- **HUD katmanı:** `XeFG_Dx12.cpp` içindeki `LEMMY_HUD213` blokları kilitli; onaylı özetleri `smooth_lock.py`'dedir. Bloklar `dlssnr/amd/GameTrial.h` içindeki her zaman kapalı ölçüm arayüzünü çağırır.
- **Bilinen kalıcı kırmızı:** `clang-format Check` OptiScaler'ın tamamını clang-format 22 ile denetler. Son 100 çalışmanın hepsinde başarısız; üst kaynak kodundan gelir. 23 Aralık 2026’da depo sahibinin onayıyla Actions ayarından kapatıldı. Kilitli dosyalar biçimlendirilmez.
- **Oturum yetkisi:** Claude oturumları release oluşturamaz, düzenleyemez, silemez. Dal da silemez (API ve git 403, 23 Aralık 2026). Geçici derleme dosyası ve çalışma kaydı silebilir. Oturumun push'uyla başlayan CI çalışmaları da release oluşturamaz: `Contents: write` iznine rağmen `HTTP 403: Resource not accessible by integration` (run 49172077132). Yayımlama ve silme depo sahibinin işidir: `surum-yayimla.yml` yalnız `ana` dalında elle çalışır. Ajan bu iş akışını kendisi başlatmaz.
- **Sürüm numarası:** Şunlar birlikte değişir:
  - `OptiScaler/resource.h` (`VER_LEMMYLEVNI_VERSION`, `VER_FORK_TAG`)
  - `lemmylevni-2.yml` (`PACKAGE_RELEASE -Version`, `YENI_SURUM`, `AD`). `ONCEKI_*` değerleri iki iş akışında da doğrulanmış model paketini gösterir. Yeni paket doğrulanana kadar korunur.
  - `ana` dalındaki `surum-yayimla.yml` (`COMMIT`, `ETIKET`, `BASLIK`, `AD`, `KAYNAK_DALI`, `YENI_SURUM`)
  - `lemmylevni/Kur.ps1` başlığı
- **Bir push yeni CI başlatır.** Ana hat çalışan işi iptal etmez. Sırada bekleyen eski çalışma ise yeni push gelince iptal edilir. Gereksiz push yapma.

## 5. Sürüm akışı
1. Geliştirme `work/<sürüm>` dalında yapılır. CI bu dalda derler, paketi mühürler ve Windows kurucu yollarını çalıştırır.
2. Bütün işler geçince ajan `ana` dalındaki `surum-yayimla.yml` dosyasında `COMMIT` değerini o commit'e sabitler. Depo sahibi iş akışını çalıştırır; iş akışı taslağı oluşturur, indirip doğrular ve yayımlar.
3. Aynı iş akışı `kaynak/<sürüm>` dalını o commit'te açar. Ardından `ana` belgeleri güncellenir.
4. Etiket, kaynak dalının ucundaki commit'e bağlanır. `ana` veya yama dalı commit'ine bağlanmaz.

## 6. Son rapor
Raporda şunlar bulunur:
- değişen dosyalar
- commit'ler
- geçen ve kalan testler
- kanıtın yeri (CI run ID'si)
- yapılmayan GPU ve oyun testleri
- açık riskler
