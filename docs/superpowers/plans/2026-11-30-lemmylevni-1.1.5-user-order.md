# Lemmylevni 1.1.5 deneysel: güncelleme iş emri (1.1.4 üstüne)

Bu belge kendi başına yeterlidir. Daha önce gönderilen "1.1.4 ek iş emri (E0–E5)" belgesinin yerine geçer; o
belgeyi uygulama. Tasarım kararları verilmiştir. Senin işin **uygulamak, test etmek, derlemek, paketlemek**.
Alternatif önerme, kapsam genişletme. Bir adım burada yazıldığı gibi uygulanamıyorsa (metin bulunamıyor, imza
farklı, derlenmiyor) en yakın eşdeğerini yapma. O maddeyi durdur, dosya ve satırla raporla, sonraki maddeye geç.

**Ana kural: yeni her şey varsayılan KAPALI.** Seçenek kapalıyken davranış 1.1.4 ile aynı kalır. Her maddenin bir
**kapalı-eşitlik testi** var.

---

## 0. Başlangıç durumu ve kurallar

Claude 1.1.4'ü bağımsız olarak doğruladı:
- Yamalar `0011–0013`, `kaynak/1.1.3` + `0001–0010` üstüne temiz uygulanıyor. Ağaç `180d3ca838ea4b6e4832f648f0cf26d24f9da370`.
- `Kaynak.zip` içindeki 12.279 dosyanın hepsi bu ağaçla aynı blob.
- C1, C2 (15/15 + 42/42), C3 20/20, C4 ve sürüm testleri yeniden koşuldu ve geçti.
- Paket: 4.081 dosya 1.1.3 ile aynı, 29 değişen, 2 eklenen, 0 silinen.
- Dört release dosyasının SHA-256 değerleri doğru.

Kurallar:
- Taban: commit `e5013a88ee12281b31d363ab5cf0125ae170d9ec` (1.1.4).
- Çalışma dalı `work/lemmylevni-1.1.5`; bu dal `kaynak/1.1.4`'ten açılır (K0).
- Sıra: **K0 → V1 → E1 → E2 → E3 → E4 → E5 → D → Rapor**. Her madde ayrı commit (`E1: ...`).
- Her madde için sıra şöyle: önce yeni test 1.1.4 tabanında RED verir, sonra değişiklik yapılır, sonra test GREEN
  verir. Ardından kapalı-eşitlik testi çalışır, en sonda tüm CPU grupları yeniden koşar.
- Bir madde 2 denemede kabul edilmezse `git revert` ile geri al, rapora yaz, sonrakine geç. Saat sınırı yok.
- Yama yedeği 1.1.4'teki gibidir: `0001-K0-...patch` ve sonrası `work/lemmylevni-1.1.5-yamalar` dalına gider.
  `series` ve `SHA256SUMS` güncellenir, uzak baytlar geri okunarak doğrulanır.
- Yasaklar 1.1.4'teki gibi geçerlidir:
  - NVIDIA/ANR/Daniel ikilisini depoya koyma.
  - Daniel'e yama yapma.
  - MIT mochi'ye GPL kod girmez.
  - force-push yok.
  - Yeni `HostProgress::Call` veya `GuideProgress::Call` sarmalayıcısı ekleme.
  - Test edilmeyeni "doğrulandı" diye yazma.
- C1 varsayılanı (`NrPresentWaitCapMs=100`) **değişmez**. 1.1.4 böyle yayımlandı.
- Eklentiler:
  - Bu belgeyi Prompt Perfect veya başka bir araçla yeniden yazma, özetleme ya da "iyileştirme"; satırlar aynen
    uygulanır.
  - Superpowers iş akışı (RED/GREEN, `docs/superpowers/evidence`) kullanılabilir. Bu belgeyle çelişirse bu belge
    geçerlidir.
  - Context7 ve Stack Overflow for Agents yalnız API belgesi veya derleme hatası araştırmak için kullanılır.
    Bulunan bilgi tasarımı değiştirmez; çelişki varsa durdur ve raporla.
  - Replit, GitLab ve Firecrawl kullanılmaz. Derleme sabit araç zincirinde, depo GitHub'da kalır.
- Bilerek dışarıda. Bunlar için kod yazma, yalnız rapora yaz:
  - B1'in kare kare FFX yedeği: `FinishExport` kare başına tek bir hareket üreticisi kabul ediyor
    (`receipt.resource == motion`). Yerine E2 geldi.
  - B3'ün çift stage'i: yuva başına tamamlanma ve çift derinlik gerektiriyor. Yerine E5 geldi.
  - B6'nın çift GL giriş çifti: NR canvas sahipliği (`CanvasReadyForWrite`, `heldBack`) kaynak başına tutuluyor.
    Yerine E3 geldi.

---

## K0. Depo düzeni (kod yok)

Depo kuralı şu: her sürümün kaynağı `kaynak/<sürüm>` dalında, normal git geçmişiyle durur. 1.1.4 için bu dal
açılmamış.

1. `kaynak/1.1.4` dalını normal push ile aç; dal `e5013a88ee12281b31d363ab5cf0125ae170d9ec` commit'ini göstersin.
   Push etmeden önce şunları doğrula:
   - `git rev-parse e5013a88^{tree}` = `180d3ca838ea4b6e4832f648f0cf26d24f9da370`.
   - `git merge-base --is-ancestor 89d2bd934c325ad486161dc25aedabfd2e3c32d0 e5013a88` başarılı.
   - Push'tan sonra `git ls-remote` ile uzak commit'i oku.
2. `ana` dalındaki `README.md`'nin "Güncel sürüm" bölümünü 1.1.4 için güncelle. Normal commit, force yok:
   - Kaynak: `kaynak/1.1.4`, commit `e5013a88…`.
   - Release: `lemmylevni-1.1.4`.
   - Paket SHA-256: `1cf57a85f5168b40b9937cd7f83d452c1c15798589ad6f986f4c4e23bf95faab`.
   - Yama yedeği: `work/lemmylevni-1.1.4-yamalar`.
   - Madde durumu: C1–C4 tam.
   - Ayrıca "Çalışma kuralları" 1. maddesindeki `kaynak/1.1.3` ifadesini `kaynak/<son sürüm>` yap.
3. `work/lemmylevni-1.1.5` dalını `kaynak/1.1.4`'ten aç. Diğer dallara dokunma.

## V1. Belirlenimlilik açıklaması (kod yok, yalnız rapor)

1.1.3 ile 1.1.4 arasında `third_party/mochizuki` ve `OptiScaler/dlssnr/backend` dizinlerinde değişiklik yok.
`89d2bd93..e5013a88` farkında üretim kodu yalnız C1–C4'ün dokunduğu `OptiScaler/` dosyalarında, bir de
`tools/test-nr-colour-guard.py` içinde değişmiş. Buna rağmen şu ikililerde bayt farkı var
(Claude'un ölçümü, fark kümesi sayısı):

| Dosya | Fark kümesi | Beklenen neden |
|---|---|---|
| `opennr/x86/*.dll`, `OptiScalerDx9Host.exe`, `DanielMFG/carrier/amd_fidelityfx_dx12.dll`, `nr_present_probe.exe` | 12 bayt / 7 bayt | PE zaman damgası, sağlama, sürüm kaynağı |
| `opennr/MochizukiNative.dll` | 686 küme | **açıklanmalı** |
| `opennr/MochizukiNrRuntime.dll` | 76 küme | **açıklanmalı** |
| `Olcum-Araclari/NR-TEKRAR.exe` (ve `Teshis/` kopyası) | 468 küme | OptiScaler dlssnr kaynağını derliyorsa C1/C4; doğrula |

Önce her ikilinin hangi tariften ve hangi kaynak dosyalarından derlendiğini yaz. C1–C4'ün değiştirdiği bir
başlığı (`Config.h`, `PresentExperimental.h` vb.) içeriyorsa fark beklenir; bunu derleme komutlarıyla göster.

Yapılacak: Bu üç ikili için 1.1.3 ve 1.1.4 paketlerindeki dosyaların bölüm bazında SHA-256 değerlerini çıkar
(`llvm-readobj --sections` ve bölüm baytları). Hangi bölümlerin değiştiğini ve nedenini yaz. Beklenen neden,
`NR_BUILD_STAMP` (kaynak commit'i) ve sürüm kaynağıdır.

Doğrulama: Mochizuki tarifini 1.1.4 kaynağıyla, damga `89d2bd934c325ad486161dc25aedabfd2e3c32d0` olarak bir kez
yeniden derle ve 1.1.3 paketindeki `MochizukiNative.dll` ile karşılaştır. Beklenen: PE başlığı ve sürüm kaynağı
dışında aynı olması.

Sonucu `docs/superpowers/evidence/<tarih>-v1-determinism/result.json` olarak kaydet.
- Fark açıklanamıyorsa 1.1.5'i durdurma; rapora "açıklanamadı" yaz.

---

## E1. F5 güven eşikleri menüde (varsayılan %15 / %10, değişmez)

Davranış kodu değişmez. `F5LegacyFlow::Record` eşikleri zaten her karede `Config`'ten okuyor
(`F5LegacyFlow.cpp` ≈198). Menüden değişince hemen etkili olur. Sağlayıcı imzasına girmediği için geçmiş sıfırlanmaz.

`OptiScaler/dlssnr/DlssNr_Menu.cpp`, `if (engine == 1) {` bloğunun içinde, şu satırların hemen **altına** ekle:
```cpp
                HelpMarker("Uses real depth from two frames to give newly revealed background its surface's motion. Has no effect with synthetic depth."
                           "\nUses the existing XeFG inverted-depth setting; an incorrect depth convention can worsen results.");
```
Eklenecek kod:
```cpp
                int f5Enter=static_cast<int>(config->F5ConfidenceEnterPercent.value_or_default());
                if(ImGui::SliderInt("F5 güven: reddetme eşiği (deneysel)##F5Enter115",&f5Enter,2,60,"%%%d",ImGuiSliderFlags_AlwaysClamp)){
                    config->F5ConfidenceEnterPercent=static_cast<uint32_t>(f5Enter);
                    if(config->F5ConfidenceExitPercent.value_or_default()>=static_cast<uint32_t>(f5Enter))
                        config->F5ConfidenceExitPercent=static_cast<uint32_t>(f5Enter-1);
                }
                int f5Exit=static_cast<int>((std::min)(config->F5ConfidenceExitPercent.value_or_default(),
                                                       config->F5ConfidenceEnterPercent.value_or_default()-1));
                if(ImGui::SliderInt("F5 güven: geri dönme eşiği (deneysel)##F5Exit115",&f5Exit,1,(std::max)(1,f5Enter-1),"%%%d",ImGuiSliderFlags_AlwaysClamp))
                    config->F5ConfidenceExitPercent=static_cast<uint32_t>(f5Exit);
                HelpMarker("Varsayılan %15 / %10; değiştirilmezse davranış aynıdır. F5, güvenilmez piksel oranı reddetme eşiğine ulaşınca"
                           " o karenin hareket kılavuzunu MFG'ye vermez; oran geri dönme eşiğinin altına inince yeniden verir."
                           "\nEşiği yükseltmek MFG'ye daha çok kare verir (daha az takılma), ama hatalı hareketli karelerde ara karede"
                           " bozulma artabilir. Düşürmek tersini yapar. Hemen etkilidir; geçmiş sıfırlanmaz.");
```
Testler (`tests/test_f5_thresholds_menu115.py`):
- İki slider ve `##F5Enter115` / `##F5Exit115` kimlikleri `engine == 1` bloğunun içinde.
- Config varsayılanı 15/10 değişmemiş. INI okuma/yazma satırları 1.1.4 ile bayt bayt aynı.
- Bu commit'te `DlssNr_Menu.cpp` dışında üretim dosyası değişmemiş.

---

## E2. F5 çok reddederse oturum boyunca FidelityFX'e geç (varsayılan kapalı)

Amaç: F5'in sık sık MFG kılavuzu vermediği oyunlarda MFG'nin takılmasını, var olan sağlayıcı geçişiyle
(kullanıcının menüden motoru değiştirmesiyle aynı yol) önlemek. Kılavuz makbuz modeline dokunulmaz.

### E2.1. Yeni dosya `OptiScaler/dlssnr/amd/F5AutoFfx.h`
```cpp
#pragma once
#include <cstdint>

namespace Lemmylevni::F5Auto {
constexpr std::uint32_t Window = 240;
struct State {
    std::uint32_t percentSeen = 0, engineSeen = 0, frames = 0, rejected = 0;
    bool ffx = false;
};
inline void Follow(State& s, std::uint32_t percent, std::uint32_t engine)
{
    if (percent != s.percentSeen || engine != s.engineSeen) {
        s = {};
        s.percentSeen = percent;
        s.engineSeen = engine;
    }
}
// Before the provider is chosen. A changed option or engine clears the switch.
inline bool UseFfx(State& s, std::uint32_t percent, std::uint32_t engine)
{
    Follow(s, percent, engine);
    return percent != 0 && engine == 1 && s.ffx;
}
// Once per F5 guide decision. True only on the decision that switches to FidelityFX.
inline bool Observe(State& s, std::uint32_t percent, std::uint32_t engine, bool counted, bool eligible)
{
    Follow(s, percent, engine);
    if (percent == 0 || engine != 1 || s.ffx || !counted) return false;
    ++s.frames;
    if (!eligible) ++s.rejected;
    if (s.frames < Window) return false;
    const bool switchNow = std::uint64_t(s.rejected) * 100u >= std::uint64_t(s.frames) * percent;
    s.frames = s.rejected = 0;
    s.ffx = switchNow;
    return switchNow;
}
}
```
Bunu `OptiScaler.vcxproj` ve `.filters` dosyalarına `ClInclude` olarak ekle (C3'teki `LemmylevniStatusLine.h` gibi).

### E2.2. Config
- `Config.h`, `NrPresentWaitCapMs` satırının altına: `CustomOptional<int> F5AutoFfxPercent { 0 };`
- `Config.cpp` okuma, `NrPresentWaitCapMs` okuma bloğunun (≈547) altına:
  ```cpp
  if(auto value=readInt("DlssNr","F5AutoFfxPercent");value.has_value())
      F5AutoFfxPercent.set_from_config(*value<=0?0:std::clamp(*value,10,90));
  ```
- Yazma, `NrPresentWaitCapMs` `SetValue` satırının altına:
  `ini.SetValue("DlssNr", "F5AutoFfxPercent", GetIntValue(Instance()->F5AutoFfxPercent.value_for_config()).c_str());`

### E2.3. `OptiScaler/dlssnr/amd/PresentExperimental.h`
1. Include listesine (`#include "F5CutPrefix.h"` altına): `#include "F5AutoFfx.h"`
2. Context üyesi, ≈352 satırındaki `bool guideResetPending=false,lastMfgEligible=false,lastUsesF5=false;` satırının
   altına: `Lemmylevni::F5Auto::State f5Auto{};`
3. Context içinde `void UpdateGuideSafety(` tanımının hemen **üstüne** şu yardımcıyı ekle:
   ```cpp
   bool F5Requested() {
       const auto* config=Config::Instance();
       const auto engine=config->LegacyFlowEngine.value_or_default();
       return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,
           static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),engine);
   }
   ```
4. Üç yerde motor kontrolünü değiştir. Başka hiçbir şeye dokunma:
   - ≈1364: `const bool requestF5 = !usingNative && config->LegacyFlowEngine.value_or_default() == 1;`
     → `const bool requestF5 = !usingNative && F5Requested();`
   - ≈1794: `cutDeadline=orderedFg && Config::Instance()->LegacyFlowEngine.value_or_default()==1;`
     → `cutDeadline=orderedFg && F5Requested();`
   - ≈2018: `if(orderedFg && !usingNative && Config::Instance()->LegacyFlowEngine.value_or_default()==1) {`
     → `if(orderedFg && !usingNative && F5Requested()) {`
5. `UpdateGuideSafety` içinde `if(sceneCut) { ... }` bloğundan sonra, `using R=FrameLifecycle::ResetReason;`
   satırından hemen önce:
   ```cpp
   if(Lemmylevni::F5Auto::Observe(f5Auto,
          static_cast<std::uint32_t>(Config::Instance()->F5AutoFfxPercent.value_or_default()),
          Config::Instance()->LegacyFlowEngine.value_or_default(),
          useF5 && submissionProven && !stopped && lastFlowValid && !sceneCut &&
              lastGuideFrame.boundaryReason==FrameLifecycle::ResetReason::None,
          lastMfgEligible)) {
       Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::F5AutoFfx);
       [[maybe_unused]] GuideProgress::PreserveLastError preserve;
       LOG_WARN("F5-AUTO-FFX: >= {}% of the last {} F5 decisions gave no MFG guides; FidelityFX optical flow is used until the option or the motion engine changes",
                Config::Instance()->F5AutoFfxPercent.value_or_default(),Lemmylevni::F5Auto::Window);
   }
   ```
   `Counter::F5AutoFfx` E4'te eklenir. E2'yi E4'ten önce yaptığın için sayacı **bu commit'te** ekle:
   `LemmylevniMeasure.h` enum'unda `Stall,` sonrasına, `Count`'tan önce `F5AutoFfx,`. Dosya biçimi E4'te değişir.
6. Geçiş anında başka bir şey yapma. Sonraki karede `requestF5=false` olur. Bunun sonucu, var olan yolun
   ürettiği şeylerdir: `f5Preparation.Invalidate()`, `useFfx=true`, sağlayıcı imzası değişimi (`ProviderReinit`,
   bir kez geçmiş sıfırlaması) ve `GUIDE-PROVIDER old=F5 new=FFX` logu.

### E2.4. Menü (`DlssNr_Menu.cpp`, E1 sliderlarının altına, yine `engine == 1` bloğunda)
```cpp
                bool autoFfx=config->F5AutoFfxPercent.value_or_default()>0;
                if(ImGui::Checkbox("F5 çok reddederse FidelityFX'e geç (deneysel)##F5AutoFfx115",&autoFfx))
                    config->F5AutoFfxPercent=autoFfx?30:0;
                if(autoFfx){
                    int autoPercent=config->F5AutoFfxPercent.value_or_default();
                    if(ImGui::SliderInt("Geçiş eşiği##F5AutoFfxPercent115",&autoPercent,10,90,"%%%d",ImGuiSliderFlags_AlwaysClamp))
                        config->F5AutoFfxPercent=autoPercent;
                }
                HelpMarker("Varsayılan kapalı. Açıkken son 240 F5 kararının bu oranı veya fazlası MFG kılavuzu alamazsa (sahne kesmeleri"
                           " sayılmaz) hareket motoru bu oyun oturumu için FidelityFX'e geçer. Geçişte FG geçmişi bir kez sıfırlanır."
                           "\nSeçeneği kapatıp açmak veya hareket motorunu değiştirmek F5'e döndürür. Geçiş OptiScaler.log'da F5-AUTO-FFX satırıyla görünür.");
```

### E2.5. Durum satırı etiketi (`menu_common.cpp`, C3 çağrısı)
Şu çağrıyı:
```cpp
lines.push_back({Lemmylevni::StatusLine::Format(statusLineState,true,now,snapshot.context!=0,
    snapshot.usingF5,config->LegacyFlowEngine.value_or_default()==0,snapshot.mfgEligible)});
```
şununla değiştir:
```cpp
const auto motionSource=snapshot.estimate.source;
const bool legacyMotion=motionSource==FrameLifecycle::MotionSource::Ffx ||
    (motionSource==FrameLifecycle::MotionSource::None && config->LegacyFlowEngine.value_or_default()==0);
lines.push_back({Lemmylevni::StatusLine::Format(statusLineState,true,now,snapshot.context!=0,
    snapshot.usingF5,legacyMotion,snapshot.mfgEligible)});
```
`Format` fonksiyonu değişmez. `test_status_line114.py` içinde yalnız çağrı yerinin beklenen metnini güncelle.

### E2.6. Testler (`tests/test_f5_auto_ffx115.py` ve C++ birim testi)
- `Observe` ve `UseFfx` birim testleri:
  - percent=0 iken 10.000 çağrıda bile asla geçiş yok.
  - percent=30 iken 240 kararda 71 ret → geçiş yok, sayaçlar sıfırlanır. 72 ret → tam o kararda `true`,
    sonra hep `UseFfx=true`.
  - `counted=false` kararlar sayılmaz.
  - percent 30'dan 0'a dönünce durum temizlenir.
  - Motor 1'den 0'a, sonra yeniden 1'e dönünce durum temizlenir.
- **Kapalı eşitlik:** `F5AutoFfxPercent=0` iken üç yer için `F5Requested()` sonucu, bütün `LegacyFlowEngine`
  değerlerinde eski `LegacyFlowEngine==1` ifadesiyle aynı.
  - `tests/test_present_guide_safety.py` bütün vakalarıyla yeniden koşar: 17 `b1-*` vakası dahil, `b1-legacy`
    dizisi `10111011101101111011101110111011`. Çıktılar 1.1.4 ile bayt bayt aynı olmalı.
- Açık durum fixture'ı (var olan F5 güvenlik fixture altyapısıyla): percent=30 ve kararların %50'si
  reddedilmiş olsun.
  - 240. kararda `F5-AUTO-FFX` sayacı 1 artar.
  - Sonraki karede sağlayıcı FFX olur (`requestF5=false`) ve tek bir `ProviderReinit` olur.
  - Sonraki 600 karede yeniden geçiş veya salınım yok.

---

## E3. OpenGL XeFG: giriş meşgulse kısa bekle (varsayılan 0 = kapalı)

Bugünkü durum şöyle. `FgPresenter::CanWrite()` önceki karenin kopyası bitmemişse hemen `Pause()` yapar:
XeFG durur, alt pencere gizlenir. Ardından `GLPresentExperimental.cpp` `Wanted()` false döner; o kare NR'siz
gösterilir ve XeFG yeniden açılınca sıfırlanır. Seçenek açıkken bu durumda önce en çok N ms beklenir.

### E3.1. Config
- `Config.h`: `CustomOptional<int> GlFgInputWaitMs { 0 };` (E2'deki satırın altına)
- `Config.cpp` okuma: `if(auto value=readInt("DlssNr","GlFgInputWaitMs");value.has_value()) GlFgInputWaitMs.set_from_config(std::clamp(*value,0,33));`
- Yazma: `ini.SetValue("DlssNr", "GlFgInputWaitMs", GetIntValue(Instance()->GlFgInputWaitMs.value_for_config()).c_str());`

### E3.2. `OptiScaler/dlssnr/amd/FgChildPresenter.h`
1. Üyeler, `bool copyBusy = false;` satırının altına:
   ```cpp
   HANDLE inputWait = nullptr; // auto-reset; closed only where copy events are closed
   std::uint64_t inputWaits = 0, inputLate = 0;
   double inputWaitSumMs = 0, inputWaitMaxMs = 0;
   ```
2. `bool CanWrite()` imzasını `bool CanWrite(DWORD waitMs = 0)` yap. Gövdede yalnız şu değişiklik var: bu iki satır
   ```cpp
           const uint64_t completed = fence->GetCompletedValue();
           if (completed == UINT64_MAX)
               return Release();
   ```
   şununla değişir:
   ```cpp
           uint64_t completed = fence->GetCompletedValue();
           if (completed == UINT64_MAX)
               return Release();
           if (waitMs)
           {
               uint64_t newest = 0;
               for (const auto& copy : copies)
                   if (copy.value > completed) newest = (std::max)(newest, copy.value);
               if (newest)
               {
                   if (!inputWait) inputWait = CreateEventW(nullptr, FALSE, FALSE, nullptr);
                   const auto waitStart = std::chrono::steady_clock::now();
                   if (inputWait && ResetEvent(inputWait) &&
                       SUCCEEDED(fence->SetEventOnCompletion(newest, inputWait)))
                       WaitForSingleObject(inputWait, waitMs);
                   completed = fence->GetCompletedValue();
                   if (completed == UINT64_MAX)
                       return Release();
                   const double waited = std::chrono::duration<double, std::milli>(
                       std::chrono::steady_clock::now() - waitStart).count();
                   ++inputWaits;
                   inputWaitSumMs += waited;
                   inputWaitMaxMs = (std::max)(inputWaitMaxMs, waited);
                   const bool late = completed < newest;
                   Lemmylevni::Measure::Count(late ? Lemmylevni::Measure::Counter::GlInputLate
                                                   : Lemmylevni::Measure::Counter::GlInputWait);
                   if (late && ++inputLate == 1)
                       LOG_WARN("{} XeFG: the previous copy was still running after {} ms; this frame stays native", api, waitMs);
                   if (inputWaits % 300 == 0)
                       LOG_INFO("{} XeFG input wait: {} waits, {} late, mean/max {:.3f}/{:.3f} ms", api, inputWaits,
                                inputLate, inputWaitSumMs / inputWaits, inputWaitMaxMs);
               }
           }
   ```
   Fonksiyonun geri kalanı (döngü, `pending` ve `Pause()`) aynı kalır ve güncel `completed` değerini kullanır.
3. `Release()` içinde, `copy.completed` olaylarının kapatıldığı döngünün hemen **altına**:
   ```cpp
           if (inputWait)
           {
               // The same retirement marker covers this registration (newest <= serial).
               CloseHandle(inputWait);
               inputWait = nullptr;
           }
   ```
4. `LemmylevniMeasure.h` enum'una, `F5AutoFfx,` sonrasına `GlInputWait, GlInputLate,` ekle (`Count`'tan önce).
   `FgChildPresenter.h` bu başlığı içermiyorsa `#include <telemetry/LemmylevniMeasure.h>` ekle.

### E3.3. `OptiScaler/dlssnr/amd/GLPresentExperimental.cpp`
Yalnız `Wanted()` içindeki çağrı değişir:
`const bool childReady = route.fg.CanWrite();`
→ `const bool childReady = route.fg.CanWrite(static_cast<DWORD>(std::clamp(Config::Instance()->GlFgInputWaitMs.value_or_default(),0,33)));`
`Process()` ve `PresentGenerated()` içindeki `CanWrite()` çağrıları **değişmez**. Böylece karede en çok bir kez beklenir.
Vulkan yolu `CanWrite` çağırmıyor; dokunma.

### E3.4. Menü (`menu_common.cpp`, "MFG telemetri ve gecikme" içinde, C1 bloğunun son `TextWrapped` satırından sonra)
```cpp
            int glWait=std::clamp(ctx.config->GlFgInputWaitMs.value_or_default(),0,33);
            if(ImGui::SliderInt("OpenGL XeFG: giriş meşgulse bekle (deneysel)##GlFgInputWait115",&glWait,0,33,"%d ms",ImGuiSliderFlags_AlwaysClamp))
                ctx.config->GlFgInputWaitMs=glWait;
            ImGui::TextWrapped("Yalnız OpenGL oyunlarda, XeFG açıkken. 0 = kapalı (1.1.4 davranışı): önceki kare kopyası bitmemişse o kare NR'siz"
                               " gösterilir ve XeFG kısa süre durur. Açıkken en çok seçilen süre kadar beklenir; kopya yetişirse kare normal işlenir."
                               " Gecikme yalnız GPU geride kaldığında artar.");
```

### E3.5. Testler (1.1.3 B6 fixture altyapısıyla, `tests/test_gl_input_wait115.py`)
- **Kapalı eşitlik:** `waitMs=0` iken bekleyen kopya varsa `CreateEventW`, `SetEventOnCompletion` ve
  `WaitForSingleObject` çağrılmaz. `Pause()` ve `false` sonucu 1.1.4 ile aynı. Bekleyen kopya yoksa `true`.
- `waitMs=8`, sahte fence 3 ms sonra tamamlanıyor: tek kayıt yapılır (değer = en yeni bekleyen), `true` döner,
  `Pause()` çağrılmaz, `GlInputWait` +1.
- `waitMs=8`, fence hiç tamamlanmıyor: bekleme 8 ms ile sınırlı, `false` döner, `Pause()` çağrılır, `GlInputLate` +1,
  `LOG_WARN` yalnız ilk seferde.
- `UINT64_MAX` (cihaz kaybı) hem beklemeden önce hem sonra `Release()` yoluna gider.
- `Release()` `inputWait` tanıtıcısını yalnız emeklilik işaretinden sonra kapatır. Bekleme zaman aşımına
  uğramış bir kayıt varken erken kapatma yok.

---

## E4. 60 saniyelik ölçüme deneysel ayarlar satırı

`OptiScaler/telemetry/LemmylevniMeasure.cpp` özeti:
1. `"atlanan (100 ms sınırı) "` metnini `"atlanan (süre sınırı) "` yap. Kullanıcı sınırı menüden değiştirebiliyor.
2. `"\nSTALL: " << count(Counter::Stall) << '\n'` satırından sonra, `lastSummary = text.str();` satırından önce
   7. satırı ekle:
   ```cpp
   text << "Deneysel: F5 eşik %" << config->F5ConfidenceEnterPercent.value_or_default()
        << "/%" << config->F5ConfidenceExitPercent.value_or_default()
        << " | F5->FFX " << (config->F5AutoFfxPercent.value_or_default() ? "%" + std::to_string(config->F5AutoFfxPercent.value_or_default()) : std::string("kapalı"))
        << " (geçiş " << count(Counter::F5AutoFfx) << ")"
        << " | NR sınırı " << config->NrPresentWaitCapMs.value_or_default() << " ms"
        << " | renk sadakati " << std::setprecision(2) << config->NrChromaFidelity.value_or_default() << std::setprecision(1)
        << " | GL bekleme " << config->GlFgInputWaitMs.value_or_default() << " ms (bekledi " << count(Counter::GlInputWait)
        << ", yetişmedi " << count(Counter::GlInputLate) << ")"
        << " | DX11-32 fence " << (config->DxgiX86SharedFence.value_or_default() ? "açık" : "kapalı") << '\n';
   ```
   `DxgiX86SharedFence` alanını **bu commit'te** ekle. Davranışı yok:
   - `Config.h`: `CustomOptional<bool> DxgiX86SharedFence { false };`
   - `Config.cpp` okuma: `DxgiX86SharedFence.set_from_config(readBool("DxgiX86", "SharedFence"));`
   - Yazma: `ini.SetValue("DxgiX86", "SharedFence", GetBoolValue(Instance()->DxgiX86SharedFence.value_for_config()).c_str());`

   E5 geri alınırsa tek bir commit yap. Bu commit şunları kaldırır: bu alan, okuma ve yazma satırları,
   ölçüm satırındaki `| DX11-32 fence ...` parçası.
3. Başlık satırındaki `"Lemmylevni 1.1.4 ölçüm — "` metnini `"Lemmylevni 1.1.5 ölçüm — "` yap. C2 testlerinde "altı satır" beklentisini "yedi satır"
   yap ve yeni satırın biçimini sabit değerlerle sına (varsayılanlar:
   `Deneysel: F5 eşik %15/%10 | F5->FFX kapalı (geçiş 0) | NR sınırı 100 ms | renk sadakati 0.00 | GL bekleme 0 ms (bekledi 0, yetişmedi 0) | DX11-32 fence kapalı`).

---

## E5. 32-bit DX11: oyun tarafındaki GPU beklemesini paylaşılan fence ile host'a taşı (varsayılan kapalı)

Bugünkü durum: `tools/dx9-x86/proxy_dxgi.cpp` `Stage::Capture` (≈1306–1330) her karede şunları yapar: ortak
dokuya kopyalar, `End(done11)` çağırır, sonra `Wait()` içinde `YieldProcessor()` ile oyunun GPU'su o noktaya kadar
her şeyi bitirene dek döner. Bu yüzden oyunun CPU'su ile GPU'su her karede sıraya girer.

Seçenek açıkken oyun kopyadan sonra paylaşılan bir `ID3D11Fence`'e sinyal verir ve beklemeden kareyi gönderir.
Host, okumadan önce bu fence'i sınırlı süre bekler.

Değişmeyenler:
- ACK sırası ve tek stage.
- D3D9 (`proxy.cpp`) ve OpenGL (`proxy_gl.cpp`) proxy'leri.
- Protokol eski host ve proxy ile uyumlu kalır. Yeni yol yalnız iki taraf da yeni ise ve seçenek açıksa çalışır.

### E5.1. Menü (x64 OptiScaler; Config alanı E4'te eklendi)
- Menü, `menu_common.cpp`, E3 slider metninin altına:
  ```cpp
            if(Util::IsDx9BridgeHost()){
                bool sharedFence=ctx.config->DxgiX86SharedFence.value_or_default();
                if(ImGui::Checkbox("32-bit DX11: GPU eşitlemesi paylaşılan fence ile (deneysel)##DxgiX86SharedFence115",&sharedFence)){
                    ctx.config->DxgiX86SharedFence=sharedFence;
                    ctx.config->SaveIni();
                }
                ImGui::TextWrapped("Yalnız 32-bit DirectX 11 oyunlarda. Oyunu yeniden başlatınca etkili olur. Kapalı (1.1.4 davranışı): oyun her karede kendi"
                                   " GPU kopyasının bitmesini bekler. Açık: bu bekleme yardımcı uygulamaya geçer, oyun sonraki kareye başlayabilir;"
                                   " FPS artabilir, gecikme en çok bir kare artabilir. DirectX 9 ve OpenGL'i etkilemez.");
            }
  ```
  (`SaveIni()` çağrısının örneği `XeFGFlipQueue` checkbox'ıdır. Proxy aynı `OptiScaler.ini` dosyasının
  `[DxgiX86]` bölümünü okur; `RenderScale` de aynı şekilde çalışır.)

### E5.2. Protokol, `tools/dx9-x86/dx9_wire.h`
1. `Kind` enum'una `LifecycleSession = 10` sonrasına: `GameFence = 11`
2. `constexpr uint32_t HostIdentity = 8, HostLifecycleFrame = 16;` satırının altına:
   ```cpp
   // 1.1.5 E5: the host waits for a game-side D3D11 shared fence before it reads a frame marked FrameGameFence.
   constexpr uint32_t HostGameFence = 32;
   ```
3. `FrameIntervalMask` satırını şöyle yap: `constexpr uint32_t FrameIntervalMask = 0xFF, FrameDepth = 0x100, FrameDeferredAck = 0x200, FrameGameFence = 0x400;`
   Ve şu açıklamayı ekle: FrameGameFence taşıyan karede `textCount <= 12` olur ve `text[12..15]` (8 bayt)
   oyunun sinyal verdiği 64 bit fence değeridir.
4. `#pragma pack(push, 1)` bloğunda, `Depth` yapısının altına:
   ```cpp
   // handle: an NT handle of a D3D11 shared fence, duplicated into the host process; the host closes it.
   struct GameFence
   {
       uint64_t generation = 0, handle = 0;
   };
   ```
5. static_assert'lere: `static_assert(sizeof(GameFence) == 16 && std::is_trivially_copyable_v<GameFence>);`
   ve `static_assert(sizeof(wchar_t) == 2 && sizeof(Frame::text) == 32);`
6. `BodyBytes` içine: `case Kind::GameFence: return sizeof(GameFence);`

### E5.3. Köprü, `tools/dx9-x86/bridge.h`
1. `DepthStage` concept'inin altına:
   ```cpp
   template <class Stage>
   concept GameFenceStage = requires(Stage& stage, dx9wire::GameFence& fence, HANDLE process, uint64_t handle) {
       { stage.FenceBuild(fence, process) } -> std::same_as<bool>;
       stage.FenceReclaim(process, handle);
       stage.FenceAnswered(true);
       { stage.FenceFrame() } -> std::same_as<bool>;
       { stage.FenceValue() } -> std::same_as<uint64_t>;
   };
   ```
2. `Bridge` üyeleri: `bool localIpcSkipped = false, stageSetupPending = false;` satırına `fenceSetupPending = false` ekle.
3. `DrainControl`:
   - `Kind::Drop` durumundaki `built = stageSetupPending = dropRequested = false;` satırını
     `built = stageSetupPending = fenceSetupPending = dropRequested = false;` yap.
   - `Kind::Build` durumundaki `built = stageSetupPending = true;` satırını `built = stageSetupPending = fenceSetupPending = true;` yap.
   - `case Kind::Depth:` bloğunun altına:
     ```cpp
             case Kind::GameFence:
                 if constexpr (GameFenceStage<typename Api::Stage>) stage.FenceAnswered(ack.result == Result::Ready);
                 Log("stage %llu: game-side shared fence %s by the host", generation,
                     ack.result == Result::Ready ? "taken" : "refused");
                 break;
     ```
     (`stageSetupPending` buna dokunmaz.)
4. `Drop()` içindeki `dropRequested = stageSetupPending = false;` satırını
   `dropRequested = stageSetupPending = fenceSetupPending = false;` yap.
5. `Ensure()` içinde `if (!stageSetupPending) return built;` satırının hemen **altına**, Depth bloğundan önce:
   ```cpp
           if constexpr (GameFenceStage<typename Api::Stage>)
           {
               if (fenceSetupPending)
               {
                   fenceSetupPending = false; // offered once per stage; a deferred receipt is drained above
                   dx9wire::GameFence fence;
                   if ((host.capabilities & HostGameFence) && (host.capabilities & HostLifecycleFrame) &&
                       stage.FenceBuild(fence, host.process.value))
                   {
                       fence.generation = generation;
                       bool fenceIssued = false;
                       if (!Control(Kind::GameFence, &fence, sizeof(fence), deadline, fenceIssued))
                       {
                           if (!fenceIssued) stage.FenceReclaim(host.process.value, fence.handle);
                           return false;
                       }
                   }
               }
           }
   ```
6. `Present()` içinde, `typed` kopyalayan `{ std::lock_guard guard(typedLock); ... }` bloğunun hemen **altına**:
   ```cpp
           if constexpr (GameFenceStage<typename Api::Stage>)
               if (stage.FenceFrame())
               {
                   request.syncInterval |= FrameGameFence;
                   request.textCount = (std::min)(request.textCount, 12u);
                   const uint64_t value = stage.FenceValue();
                   std::memcpy(&request.text[12], &value, sizeof(value));
               }
   ```
   (`typed.erase(0, request.textCount)` küçültülmüş sayıyı kullanır. Kalan karakterler sonraki karelere kalır.)

### E5.4. Oyun tarafı, `tools/dx9-x86/proxy_dxgi.cpp` `struct Stage`
1. Üyeler (`HANDLE shared = nullptr;` altına):
   ```cpp
   ComPtr<ID3D11Fence> gameFence;
   ComPtr<ID3D11DeviceContext4> context4;
   bool gameFenceTaken = false, gameFenceFrame = false;
   uint64_t gameFenceValue = 0;
   ```
   Gerekirse `#include <d3d11_4.h>`.
2. Yöntemler:
   ```cpp
   void ReleaseGameFence() { gameFence.Reset(); context4.Reset(); gameFenceTaken = gameFenceFrame = false; gameFenceValue = 0; }
   bool FenceBuild(dx9wire::GameFence& out, HANDLE process)
   {
       ReleaseGameFence();
       if (!Setting(L"SharedFence", false) || !d3d11 || !shared || !context) return false;
       ComPtr<ID3D11Device5> device5;
       HANDLE local = nullptr, remote = nullptr;
       if (FAILED(d3d11.As(&device5)) || FAILED(context.As(&context4)) ||
           FAILED(device5->CreateFence(0, D3D11_FENCE_FLAG_SHARED, IID_PPV_ARGS(&gameFence))) ||
           FAILED(gameFence->CreateSharedHandle(nullptr, GENERIC_ALL, nullptr, &local)))
       {
           Log("shared fence unavailable on this device; the CPU wait stays");
           ReleaseGameFence();
           return false;
       }
       const BOOL duplicated = DuplicateHandle(GetCurrentProcess(), local, process, &remote, 0, FALSE, DUPLICATE_SAME_ACCESS);
       CloseHandle(local);
       if (!duplicated) { ReleaseGameFence(); return false; }
       out.handle = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(remote));
       return true;
   }
   void FenceReclaim(HANDLE process, uint64_t handle)
   {
       // The host never saw this handle. Take back and close its duplicate (as Build does for a section).
       Handle reclaimed;
       (void)DuplicateHandle(process, reinterpret_cast<HANDLE>(static_cast<uintptr_t>(handle)), GetCurrentProcess(),
                             &reclaimed.value, 0, FALSE, DUPLICATE_CLOSE_SOURCE | DUPLICATE_SAME_ACCESS);
       ReleaseGameFence();
   }
   void FenceAnswered(bool taken) { if (taken) gameFenceTaken = true; else ReleaseGameFence(); }
   bool FenceFrame() const { return gameFenceFrame; }
   uint64_t FenceValue() const { return gameFenceValue; }
   ```
3. `Release()` içine `ReleaseGameFence();` ekle.
4. `Capture()`:
   - Başta `depthFrame = false;` satırının yanına `gameFenceFrame = false;` ekle.
   - `d3d11` dalında şu bloğu:
     ```cpp
                 if (shared)
                 {
                     context->End(done11.Get());
                     return Wait([&] { return context->GetData(done11.Get(), nullptr, 0, 0); });
                 }
     ```
     şununla değiştir:
     ```cpp
                 if (shared)
                 {
                     if (gameFenceTaken)
                     {
                         const uint64_t value = gameFenceValue + 1;
                         if (SUCCEEDED(context4->Signal(gameFence.Get(), value)))
                         {
                             context->Flush();
                             gameFenceValue = value;
                             gameFenceFrame = true;
                             return true;
                         }
                         Log("shared fence signal failed; this stage returns to the CPU wait");
                         ReleaseGameFence();
                     }
                     context->End(done11.Get());
                     return Wait([&] { return context->GetData(done11.Get(), nullptr, 0, 0); });
                 }
     ```
   - `d3d10` dalı ve bellek (`readback`) yolu değişmez.

### E5.5. Host, `tools/dx9-x86/host.cpp`
1. Üyeler (`Handle copyEvent;` altına): `ComPtr<ID3D11Fence> gameFence; Handle gameFenceEvent; uint64_t gameFenceMisses = 0;`
2. Cihaz kurulumunda, `copyEvent.reset(CreateEventW(...))` satırının altına:
   `gameFenceEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));`
   Bu olay host ömrü boyunca **kapatılmaz** (geç bir `SetEventOnCompletion` sinyali zararsızdır; her uyanmada değer
   yeniden okunur).
3. `Release()` içine `gameFence.Reset();` ekle. `Build()` `Release()`'i zaten çağırıyor.
4. Hello cevabı: `case Kind::Hello:` içinde, değerlendirme sırası belirsiz olmasın diye önce
   `const bool helloOk = Hello(body.hello);` yaz, sonra
   `Reply(Kind::Hello, helloOk ? Result::Ready : Result::Failed, 0, 0, 0, HostDepth | HostPackedDepth | HostDeferred | HostIdentity | (beginFrame && endFrame ? HostLifecycleFrame : 0) | (copyFence && gameFenceEvent ? HostGameFence : 0));`
5. `body` union'una `dx9wire::GameFence gameFence;` ekle. Yeni durum:
   ```cpp
               case Kind::GameFence:
                   ok = Reply(Kind::GameFence, TakeGameFence(body.gameFence));
                   break;
   ```
   Yöntem:
   ```cpp
       Result TakeGameFence(const dx9wire::GameFence& request)
       {
           Handle handle(reinterpret_cast<HANDLE>(static_cast<uintptr_t>(request.handle))); // closed on return
           gameFence.Reset();
           ComPtr<ID3D11Device5> device5;
           if (!built || request.generation != build.generation || !handle || !gameFenceEvent ||
               FAILED(device.As(&device5)) || FAILED(device5->OpenSharedFence(handle.value, IID_PPV_ARGS(&gameFence))))
           {
               gameFence.Reset();
               Log("stage %llu: game-side shared fence refused", request.generation);
               return Result::Failed;
           }
           Log("stage %llu: game-side shared fence taken", request.generation);
           return Result::Ready;
       }
   ```
6. Bekleme yöntemi:
   ```cpp
       // Bounded CPU wait on this host thread; never a GPU-side Wait on a peer fence.
       bool WaitGameFence(uint64_t value)
       {
           const uint64_t limit = (std::min)(lifecycle->softDeadline, GetTickCount64() + CopyWaitMs);
           for (;;)
           {
               const uint64_t completed = gameFence->GetCompletedValue();
               if (completed == UINT64_MAX) return false;
               if (completed >= value) return true;
               const DWORD left = Remaining(limit);
               if (!left) return false;
               if (!ResetEvent(gameFenceEvent.value) || FAILED(gameFence->SetEventOnCompletion(value, gameFenceEvent.value)))
                   return false;
               const HANDLE handles[] { gameFenceEvent.value, game.value };
               const DWORD waited = WaitForMultipleObjects(2, handles, FALSE, left);
               if (waited != WAIT_OBJECT_0 && waited != WAIT_TIMEOUT) return false;
           }
       }
   ```
7. `Frame()` içinde `if (!built || frame.generation != build.generation) return Reply(...Failed...);` satırının
   hemen **altına**, `addText` çağrısından **önce**:
   ```cpp
           if (frame.syncInterval & FrameGameFence)
           {
               uint64_t value = 0;
               if (!lifecycle || !gameFence || frame.textCount > 12)
                   return Reply(Kind::Frame, Result::Failed, 0, frame.id);
               std::memcpy(&value, &frame.text[12], sizeof(value));
               if (!value || !WaitGameFence(value))
               {
                   if (++gameFenceMisses == 1 || gameFenceMisses % 60 == 0)
                       Log("frame %llu: game-side copy not complete within the admission slice (%llu misses); native fallback",
                           frame.id, gameFenceMisses);
                   // No GPU read of the shared colour or depth was issued for this frame.
                   return CompleteFrame(PendingCopy{frame, DXGI_ERROR_WAS_STILL_DRAWING, true, false});
               }
           }
   ```
   `missed=true` olduğu için `CompleteFrame`, var olan `NativeFallback` cevabını verir. Proxy bunu `Answer()`
   içinde zaten işliyor.

### E5.6. Testler (`tests/test_game_fence115.py`, var olan B2/B3 köprü ve host fixture altyapısıyla)
**Bu testler zorunludur.** Host fixture'ı kurulamazsa E5'i YAPILMADI olarak raporla ve revert et.

Köprü (sahte Api, Stage ve pipe):
1. **Kapalı eşitlik:** `FenceBuild` false iken üç senaryoda pipe'a yazılan istek baytları ve sırası 1.1.4 ile
   bayt bayt aynı: build, depth, 600 kare (yazılan karakterli kareler dahil).
2. Açık, host `HostGameFence|HostLifecycleFrame` bildiriyor:
   - Sıra Build → GameFence → Depth.
   - Karelerde `FrameGameFence` var, `textCount <= 12`.
   - `text[12..15]` değeri her karede bir artar.
   - 16 karakter yazılmışsa 12'si gider, 4'ü sonraki kareye kalır.
3. Host `HostGameFence` bildirmiyor: GameFence hiç gönderilmez, istekler 1. maddeyle aynı.
4. GameFence gönderilemedi (`issued=false`): `FenceReclaim` bir kez çağrılır, `Ensure` false döner.
   Sonraki `Ensure` GameFence'i yeniden göndermez ve Depth'i bir kez gönderir.
5. GameFence cevabı ertelendi (soft-miss): sonraki `Ensure` cevabı boşaltır, `FenceAnswered` bir kez çağrılır,
   Depth tam bir kez gönderilir.
6. `FenceAnswered(false)` sonrasında hiçbir karede bayrak yok. Drop veya yeniden Build fence'i yeniden teklif eder.

Host (sahte cihaz, fence ve pipe):

7. Fence 2 ms'de tamamlanıyor: kopya (`CopyResource`) fence'ten **sonra** çağrılır, cevap Presented.
8. Fence tamamlanmıyor: süre `min(soft, 150 ms)` ile sınırlı; `CopyResource`, `UpdateSubresource` ve
   `DecodeDepth` **hiç** çağrılmaz; cevap NativeFallback; ilk kaçırmada log yazılır.
9. `textCount=13` veya `lifecycle` yok veya `gameFence` yok: cevap Failed, kopya yok.
10. `GetCompletedValue()==UINT64_MAX`: NativeFallback, kopya yok.
11. Hello cevabında `HostGameFence` bit'i yalnız `copyFence && gameFenceEvent` iken var.

Derleme: x86 proxy (`proxy_dxgi`) ve x64 host, sabit araç zinciriyle derlenmeli. D3D9 ve GL proxy derlemeleri
değişmeden geçmeli.

---

## D. Derleme ve paket (1.1.4 düzeni, `packaging/v114` → `packaging/v115`)

1. Sürüm, `OptiScaler/resource.h`: `VER_FORK_VERSION "1.1.5"`, `VER_FORK_RELEASE_BUILD "release-1.1.5"`,
   `VER_FORK_FILE_VERSION 1, 1, 5, 0`.
   - `tests/test_release_version115.py` dosyasını 114 testinin kopyası olarak aç.
   - `tests/test_nr_build_contract164.py` içindeki 114 başvurularını 115 yap.
2. `packaging/v114` → `packaging/v115` kopyası. Madde listesi: `E1`–`E5`, yalnız GREEN olanlar.
   - Değişmeyen dosya karşılaştırması 1.1.4 paketine (`1cf57a85…`) göre yapılır.
3. Kurucu varsayılanları yalnız anahtar yoksa yazılır, kayıtlı değerler değişmez:
   - `[DlssNr]`: `F5AutoFfxPercent=0`, `GlFgInputWaitMs=0`
   - `[DxgiX86]`: `SharedFence=false`

   1.1.4'ün varsayılanları aynen kalır: `NrPresentWaitCapMs=100`, `NrChromaFidelity=0`,
   `[Menu] LemmylevniStatusLine=false`.
   - Kurucu senaryolarına "1.1.4 üstüne yükseltme" ve "1.1.4'e geri alma" eklenir. 1.1.2 ve 1.1.3 senaryoları kalır.
4. Temiz derleme kuralları 1.1.4 ile aynı: 9 tarif, önbellekten nesne kullanımı 0.
   - E5 yapıldıysa `bridge.h` değiştiği için dört x86 ikilisinin hepsi (`dxgi.dll`, `d3d9.dll`, `opengl32.dll`,
     `OptiScalerDx9Host.exe`) değişir. D3D9 ve GL için davranış eşitliğini E5.6'daki 1. madde (kapalı eşitlik)
     kanıtlar; bu iki proxy için de aynı istek baytı karşılaştırmasını çalıştır ve kanıt dosyasına yaz.
5. Release:
   - Etiket `lemmylevni-1.1.5`, **prerelease**, başlık `Lemmylevni 1.1.5 (deneysel)`.
   - Dosyalar: `Lemmylevni-1.1.5-Tam.zip`, `Lemmylevni-1.1.5-Kaynak.zip`, `SHA256SUMS.txt`, `1.1.5-OKU.md`.
   - Sonra `kaynak/1.1.5` dalını normal push ile aç ve `ana` README'yi güncelle (K0'daki gibi).
6. Notion'daki "BAŞLANGIÇ — Lemmylevni güncel durum" sayfasına 1.1.5 satırını ekle.
7. `1.1.5-OKU.md`'ye aşağıdaki bölümü **olduğu gibi** koy. Geri alınan maddelerin satırını sil.

```markdown
## Deneysel ayarlar ve test sırası (her ayar Insert menüsünden; INI düzenlemek gerekmez)

Bütün yeni ayarlar varsayılan kapalıdır; kapalıyken 1.1.4 ile aynı davranır. 1.1.4'ün ayarları aynen geçerlidir.
Her ayar için: önce kapalıyken 60 saniyelik ölçüm, sonra açıkken aynı sahnede 60 saniyelik ölçüm.
Ölçüm: Insert → MFG telemetri ve gecikme → "60 saniyelik ölçüm başlat". Dosya: OptiScaler.log yanında Lemmylevni-Olcum-*.txt.
Ölçüm dosyasının son satırı ("Deneysel: ...") hangi ayarların açık olduğunu gösterir.
Her testte "FPS katmanında Lemmylevni durum satırı" açık olsun. Çevrimiçi ve hile korumalı modlarda deneme.

| Ayar | Menüde yeri | Varsayılan | Ne zaman dene | Neye bak |
|---|---|---|---|---|
| F5 güven eşikleri | NR → Motion engine = F5 | %15 / %10 | F5 + MFG takılıyorsa | reddetme %25, geri dönme %15; durum satırında "MFG uygun: hayır" azalmalı |
| F5 çok reddederse FidelityFX'e geç | NR → Motion engine = F5 | kapalı | eşik değişikliği yetmezse | log'da F5-AUTO-FFX; durum satırında "Hareket: Legacy" |
| OpenGL XeFG giriş beklemesi | MFG telemetri ve gecikme | 0 ms (kapalı) | yalnız OpenGL oyun + XeFG | 8 ms; ölçümde "yetişmedi" sayısı |
| 32-bit DX11 GPU eşitlemesi | MFG telemetri ve gecikme | kapalı | yalnız 32-bit DirectX 11 oyun | aç, oyunu yeniden başlat; FPS; dxgi-x86.log'da "shared fence taken". Black Flag Resynced DirectX 12 kullanır, bu ayar onu etkilemez |
```

## Rapor
- K0: `kaynak/1.1.4` uzak commit'i, ağaç kimliği, `ana` README commit'i.
- V1: üç ikilinin fark nedeni (bölüm bazında) ve damgalı yeniden derleme sonucu.
- E1–E5 her biri için: TAMAM / YAPILMADI / GERİ ALINDI + bir cümle + RED/GREEN/kapalı-eşitlik test sayıları.
- "Bilerek dışarıda": B1 kare kare FFX yedeği, B3 çift stage, B6 çift GL giriş çifti.
- Paket: 1.1.4'e göre aynı/değişen/eklenen/silinen dosya sayıları ve değişen çalışma zamanı ikililerinin listesi.
- Windows, GPU ve oyun testi yapılmadı. Hiçbir madde için "çalışıyor" deme.
