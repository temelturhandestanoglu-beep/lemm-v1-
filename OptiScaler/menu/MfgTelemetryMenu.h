#pragma once
#include <imgui/imgui.h>
#include <telemetry/MfgTelemetry.h>
#include <telemetry/NrContinuity.h>
#include <telemetry/FrameProvenance.h>
#include <telemetry/FramePacing.h>
#include <telemetry/GpuTimingDisplay.h>
#include "ModelComparisonMenu.h"
#include "PresentationObserverMenu.h"
#include "LegacyGuideSafetyMenu.h"

namespace Lemmylevni::UI
{
inline const char* HealthText(Telemetry::Health health)
{
    switch (health) {
    case Telemetry::Health::Ready: return "Başlatıldığı doğrulandı";
    case Telemetry::Health::Off: return "Kapalı";
    case Telemetry::Health::Failed: return "Başlatılamadı";
    default: return "Doğrulanamadı";
    }
}
inline const char* MotionText(Telemetry::Motion motion)
{
    switch (motion) {
    case Telemetry::Motion::Native: return "Oyunun sağladığı hareket vektörleri";
    case Telemetry::Motion::Estimated: return "Optik akışla tahmin edildi; gerçek derinlik değildir";
    case Telemetry::Motion::Invalid: return "Geçersiz; kare üretimine gönderilmemeli";
    default: return "Doğrulanamadı";
    }
}
inline void TelemetryMetric(const char* name, Telemetry::Metric metric, const char* unit, const char* source)
{
    ImGui::TableNextRow(); ImGui::TableSetColumnIndex(0); ImGui::TextWrapped("%s", name);
    ImGui::TableSetColumnIndex(1);
    if (metric.known) ImGui::Text("%.2f %s", metric.value, unit);
    else ImGui::TextUnformatted("Ölçülemedi");
    ImGui::TableSetColumnIndex(2); ImGui::TextWrapped("%s", source);
}
inline void TelemetryCount(const char* name, int multiplier)
{
    if (multiplier > 0) ImGui::Text("%s: %d×", name, multiplier);
    else ImGui::Text("%s: Doğrulanamadı", name);
}
// Returns true only when the persisted opt-in changes. UI reads snapshots;
// it never takes a graphics/FG mutex or calls an SDK while it draws.
inline bool DrawMfgTelemetry(bool& enabled, double now, const MochizukiNrInfo* runtimeInfo = nullptr,
                             std::uint64_t runtimeNow = 0, const PresentationPanelHost* observer = nullptr,
                             const LegacyGuidePanelState* guideSafety = nullptr, bool nrEnabled = true)
{
    using namespace Telemetry;
    const auto continuity = NrContinuity::Published.Read(runtimeNow);
    if (ImGui::CollapsingHeader("Eski oyunlarda NR sürekliliği##NrContinuity")) {
        if (!continuity.frames) ImGui::TextWrapped("Henüz son görüntü NR çağrısı gözlenmedi.");
        else {
            ImGui::TextWrapped("%s%s", continuity.stale ? "Ölçüm güncel değil: " : "", NrContinuity::Name(continuity.outcome));
            ImGui::Text("Çağrı: %llu | NR geçişi bildirilen: %llu | Sıfır geçiş: %llu",
                (unsigned long long)continuity.frames,(unsigned long long)continuity.real,(unsigned long long)continuity.bypass);
            ImGui::Text("Çıktısız/başarısız: %llu | Geçişi belirsiz: %llu | NR kapalı: %llu",
                (unsigned long long)continuity.skipped,(unsigned long long)continuity.unknown,(unsigned long long)continuity.off);
            ImGui::Text("En uzun çıktı kesintisi: %llu çağrı",(unsigned long long)continuity.maxSkipStreak);
            ImGui::Text("Reset girdileri: kılavuz %llu | kaynak %llu | odaklama %llu | NR açılışı %llu",
                (unsigned long long)continuity.guideResets,(unsigned long long)continuity.sourceResets,
                (unsigned long long)continuity.foveationResets,(unsigned long long)continuity.nrOnResets);
            ImGui::Text("Tahmini sahne değişimi: %llu",(unsigned long long)continuity.sceneCuts);
            ImGui::Text("CPU aşamaları (ms): önceki kare bekleme %.3f | kılavuz %.3f | NR kaydı %.3f | gönderim %.3f | toplam %.3f",
                continuity.waitUs/1000.,continuity.guideUs/1000.,continuity.recordUs/1000.,continuity.submitUs/1000.,continuity.cpuTotalUs/1000.);
            if(continuity.completionWaited) ImGui::Text("Kare/kılavuz tamamlanmasını bekleme: %.3f ms (pencerede en uzun %.3f ms)",
                continuity.completionWaitUs/1000.,continuity.completionWaitMaxUs/1000.);
            else ImGui::TextUnformatted("Bu karede CPU tamamlanma beklemesi uygulanmadı.");
            if(continuity.intervalCount) ImGui::Text("NR çağrı aralığı (ms): p50 %.3f | p95 %.3f | en uzun %.3f (%u örnek)",
                continuity.intervalP50Ms,continuity.intervalP95Ms,continuity.intervalMaxMs,continuity.intervalCount);
            if(continuity.resultAgeKnown) ImGui::Text("Gönderilmiş NR girdisinin yaşı: %llu ms | çalışma zamanı karesi %llu",
                (unsigned long long)continuity.resultAgeMs,(unsigned long long)continuity.resultFrame);
            else ImGui::TextUnformatted("Gönderilmiş NR girdisinin yaşı: bilinmiyor");
            ImGui::Text("Son sıfırlama maskesi: %u | sayaç: %llu",continuity.lastResetFlags,(unsigned long long)continuity.lastResetAt);
            ImGui::TextWrapped("CPU süreleri ve gönderilen girdinin yaşı GPU tamamlanmasını veya ekrandaki sonucun yaşını kanıtlamaz. Sıfırlama maskesi: 1 kılavuz, 2 kaynak, 4 odaklama, 8 NR açılışı.");
            if (continuity.lastProblem[0]) ImGui::TextWrapped("Son kesinti: %s",continuity.lastProblem.data());
        }
        ImGui::TextWrapped("Sayaçlar son görüntü NR yoluna aittir. Gönderim ve çalışma zamanı bildirimi, GPU tamamlanması veya ekrana ulaşma kanıtı değildir. OptiScaler.log: NR-CONTINUITY. Kılavuz reseti doğrudan model resetinin tamamlandığını kanıtlamaz.");
    }
    if(ImGui::CollapsingHeader("Kare kökeni ve tamamlanma##NrProvenance136")) {
        const auto p=FrameProvenance::Published.Read(runtimeNow);
        const auto q=FramePacing::Published.Read();
        if(q.owner && runtimeNow>=q.at && runtimeNow-q.at<=2000) {
            ImGui::Text("Host NR bekleyen işi: %d | bütçe nedeniyle atlanan: %llu | en uzun seri: %llu",
                q.pending,(unsigned long long)q.skipped,(unsigned long long)q.maxStreak);
            ImGui::TextWrapped("Bu sayaç host'un tek yeniden kullanılabilir iş yerini gösterir; XeFG'nin iç kuyruğu değildir. -1: doğrulanamadı.");
        }
        ImGui::Text("Kaynak: %llu / nesil: %llu | NR giriş karesi: %llu",
            (unsigned long long)p.current.token.source,(unsigned long long)p.current.token.generation,(unsigned long long)p.current.token.sequence);
        if(p.ageKnown) {
            ImGui::Text("Tamamlanması gözlenen NR karesi: %llu | girdi yaşı: %llu ms",
                (unsigned long long)p.completed.token.sequence,(unsigned long long)p.ageMs);
            ImGui::Text("Çalışma zamanı karesi: %llu | gözlem sayacı: %llu",
                (unsigned long long)p.completed.runtimeFrame,(unsigned long long)p.completed.observedAt);
        } else ImGui::TextUnformatted("Güncel ve tamamlanması doğrulanmış NR sonucu yok.");
        ImGui::Text("FG teslim kimliği: %llu | Present kabulü: %s",
            (unsigned long long)p.current.sdkId,p.current.presentAt?(p.current.presentSucceeded?"Başarılı":"Başarısız"):"Gözlenmedi");
        ImGui::TextWrapped("Giriş karesi, NR host yoluna girişte atanır; oyunun simülasyon kimliği değildir. Tamamlanma, tüketici fence değerinin CPU tarafından gözlenmesidir; GPU bitiş zamanı veya fiziksel ekran ölçümü değildir. FG teslimi, ilgili yola göre kaynak kabulü veya SDK etiketlemesidir. Bağlanmamış sunum yolları gözlenmedi olarak kalır.");
    }
    const bool changed = ImGui::Checkbox("Telemetriyi etkinleştir##LemmyTelemetry", &enabled);
    SetEnabled(enabled);
    if (!enabled) {
        LastPresentationReportView={};LastPresentationReportAt=-1;
        DrawModelComparison(For(Route::Neural).Read(now), now);
        ImGui::TextWrapped("MFG/GPU süre telemetrisi kapalı; önceki ölçümleri temizlendi. NR sürekliliği tanılaması bu önizlemede ayrı çalışır.");
        return changed;
    }
    static int selected = 0;
    ImGui::Combo("Ölçüm yolu##LemmyTelemetryRoute", &selected,
        "Yerel DirectX 12\0OpenGL / DirectX yardımcı pencere\0Vulkan yardımcı pencere\0" "32 bit / DX9 yardımcı uygulama\0");
    auto s = For(static_cast<Route>(selected)).Read(now);
    PresentationPanelState presentation;
    if(observer && observer->read)presentation=observer->read(s.displayTarget,enabled);
    LastPresentationReportView=presentation;LastPresentationReportAt=now;
    const bool observedDisplay=PresentationValuesUsable(presentation);
    const auto displayValue=presentation.snapshot.displayedFps;
    const bool observesGamePresents = selected == static_cast<int>(Route::Native);
    const auto neural = For(Route::Neural).Read(now);
    static GpuTimingDisplay neuralText;
    const auto currentModel=runtimeInfo?ModelIdentity::FromInfo(*runtimeInfo):ModelIdentity{};
    const auto shownNeural=neuralText.Update(neural,now,nrEnabled&&runtimeInfo&&!runtimeInfo->failed,currentModel);
    s.antiLag = AntiLagState.load(std::memory_order_relaxed);
    if (!s.context) ImGui::TextWrapped("Henüz ölçülebilir bir XeFG bağlamı gözlenmedi. Oyunun kullandığı ölçüm yolunu seçin.");
    TelemetryCount("İstenen MFG çarpanı", s.requested);
    TelemetryCount("SDK tarafından kabul edilen çarpan", s.accepted);
    TelemetryCount("Doğrulanmış SDK kapasitesi", s.capacity);
    ImGui::TextWrapped("Gerçekte uygulanan MFG çarpanı: Doğrulanamadı. Her kare grubunun tamamlandığını gösteren bağımsız üretim ve sunum kanıtı gerekir.");
    if (ImGui::BeginTable("LemmyTelemetryValues", 3, ImGuiTableFlags_Borders | ImGuiTableFlags_SizingStretchProp)) {
        ImGui::TableSetupColumn("Ölçüm", ImGuiTableColumnFlags_WidthStretch, 1.15f);
        ImGui::TableSetupColumn("Değer", ImGuiTableColumnFlags_WidthStretch, .65f);
        ImGui::TableSetupColumn("Kaynak ve kapsam", ImGuiTableColumnFlags_WidthStretch, 1.6f);
        ImGui::TableHeadersRow();
        TelemetryMetric("Oyun FPS", observesGamePresents ? s.gameFps : Metric {}, "FPS",
            observesGamePresents ? "Başarılı oyun Present çağrıları; menü yenileme hızı değildir" :
                                  "Bu yardımcı yol oyunun bütün Present çağrılarını gözlemlemiyor");
        if (!observesGamePresents)
            TelemetryMetric("SDK yoluna giren gerçek kare hızı", s.gameFps, "FPS",
                "Yardımcı pencerenin başarılı Present çağrıları; oyunun toplam FPS değeri değildir");
        TelemetryMetric("Bağımsız üretilen ara kare sayısı", s.generatedFrames, "kare", "SDK bu sayıyı ayrı sağlamıyor");
        TelemetryMetric("İşletim sistemi sunum hızı (yeni kareler)",
            {observedDisplay && displayValue.known!=0,displayValue.value}, "FPS",
            "Bağımsız PresentMon gözlemi; açıkça tekrarlanan kareler hariç. Fiziksel ekran sunumu ölçümü bağlı değil");
        TelemetryMetric("SDK sunum kuyruğu", s.sdkQueuedFps, "FPS", "SDK framesPresented; ekrana ulaşma kanıtı değildir");
        TelemetryMetric("SDK sunum oranı", s.sdkQueuedRatio, "×", "Sunum kuyruğundaki kare / oyun Present olayı");
        TelemetryMetric("Son SDK sunum grubundaki kare", s.lastSdkQueued, "kare", "Tek durum sorgusu; üretim kapasitesinden hesaplanmaz");
        TelemetryMetric("NR GPU işlem süresi", shownNeural, "ms", "Ayrı son görüntü bağlamında tamamlanan D3D12 ölçümleri. Metin 250 ms aralıkla yenilenir; ham örnekler değişmez. Giriş hazırlığı, odaklı küçültme, ağı bekleme ve geri açmayı kapsar.");
        TelemetryMetric("Kare üretimi GPU işlem süresi", s.generationMs, "ms", "XeFG iç kuyruğu için bağımsız zaman damgası yok");
        TelemetryMetric("Optik akış GPU işlem süresi", neural.flowMs, "ms", "Ayrı son görüntü bağlamı; optik akış ve kılavuz hazırlığı için tamamlanan GPU zaman damgaları");
        TelemetryMetric(observesGamePresents ? "Ortalama oyun kare süresi" : "Ortalama SDK giriş aralığı",
            s.averageFrameMs, "ms", "En fazla son 2 saniye / 512 başarılı Present olayı; seçili yolun sayacı");
        TelemetryMetric(observesGamePresents ? "En uzun oyun kare süresi" : "En uzun SDK giriş aralığı",
            s.maximumFrameMs, "ms", "Aynı ölçüm penceresi ve yol");
        TelemetryMetric(observesGamePresents ? "Kare aralığı standart sapması" : "SDK giriş aralığı standart sapması",
            s.frameDeviationMs, "ms", "Seçili yolun gerçek kare giriş zamanlaması; ara kare zamanlaması değildir");
        TelemetryMetric("Girişten ekrana toplam gecikme", s.inputToDisplayMs, "ms", "Bu ölçümü sağlayan bir giriş/ekran sensörü bağlı değil");
        ImGui::EndTable();
    }
    const auto presentationAction=DrawPresentationObserver(presentation);
    if(observer && observer->apply && presentationAction!=PresentationAction::None)
        observer->apply(presentationAction,s.displayTarget);
    ImGui::Text("XeLL: %s", HealthText(s.xell));
    ImGui::Text("Anti-Lag 2: %s", HealthText(s.antiLag));
    ImGui::TextWrapped("XeFG hareket verileri: %s", MotionText(s.motion));
    ImGui::TextWrapped("NR/optik akış hareket verileri (ayrı bağlam): %s", MotionText(neural.motion));
    ImGui::Text("Optik akış (NR işlem yolu): %s", neural.motion == Motion::Estimated ? "Hareket tahmini kaydedildi" :
        neural.issue == Issue::FlowFailed ? "Başarısız" : neural.issue == Issue::FlowWarming ? "İlk kareler bekleniyor" : "Doğrulanamadı");
    ImGui::TextWrapped("XeFG tanılaması: %s", IssueText(s.issue));
    ImGui::TextWrapped("NR/optik akış tanılaması: %s", IssueText(neural.issue));
    DrawLegacyGuideSafety(guideSafety ? *guideSafety : LegacyGuidePanelState{},runtimeNow);
    ImGui::TextWrapped("NR/optik akış ölçümleri ayrı bir son görüntü bağlamından gelir; seçili XeFG bağlamıyla eşleşmeleri doğrulanmadı.");
    if (s.sdkResult != 0) ImGui::Text("SDK sonuç kodu: %d", s.sdkResult);
    ImGui::TextWrapped("Kapasite ve kabul, gerçek kare üretiminin kanıtı değildir. CPU süresi, GPU süresi ve Present aralığı toplam giriş gecikmesi olarak gösterilmez.");
    DrawRuntimeModel(runtimeInfo, runtimeNow);
    DrawModelComparison(neural, now);
    return changed;
}
} // namespace Lemmylevni::UI
