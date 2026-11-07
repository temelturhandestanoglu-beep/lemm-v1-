#pragma once
#include <imgui/imgui.h>
#include <telemetry/PresentationObservation.h>
#include <telemetry/MfgTelemetry.h>

namespace Lemmylevni::UI
{
struct PresentationPanelState
{
    bool targetAvailable=false, active=false, hasSnapshot=false;
    const char* statusText="Kapalı";
    std::uint32_t errorCode=0;
    Telemetry::Presentation::Snapshot snapshot{};
};
// UI-thread snapshot for a diagnostic request. Reading the live observer host
// can stop a session when its target differs, so reports must not call it.
inline PresentationPanelState LastPresentationReportView{};
inline double LastPresentationReportAt=-1;
enum class PresentationAction { None, Start, Stop };
struct PresentationPanelHost
{
    PresentationPanelState (*read)(const Telemetry::DisplayTarget&,bool)=nullptr;
    void (*apply)(PresentationAction,const Telemetry::DisplayTarget&)=nullptr;
};

inline bool PresentationValuesUsable(const PresentationPanelState& view)
{
    using namespace Telemetry::Presentation;
    return view.hasSnapshot && view.snapshot.state==ObserverState::Running &&
        !(view.snapshot.flags & (WindowEventLoss | WindowOverflow | WindowInvalidRecord |
            Stale | ClockInvalid | StreamAmbiguous | EtwStatusUnavailable));
}
inline void PresentationMetricRow(const char* name, Telemetry::Presentation::Value value,
                                  const char* unit, bool usable)
{
    ImGui::TableNextRow();ImGui::TableSetColumnIndex(0);ImGui::TextWrapped("%s",name);
    ImGui::TableSetColumnIndex(1);
    if(usable && value.known && Telemetry::Presentation::Finite(value.value) && value.value>=0)
        ImGui::Text("%.2f %s",value.value,unit);
    else ImGui::TextUnformatted("Ölçülemedi");
}
inline void PresentationCountRow(const char* name, std::uint64_t count, bool usable)
{
    ImGui::TableNextRow();ImGui::TableSetColumnIndex(0);ImGui::TextWrapped("%s",name);
    ImGui::TableSetColumnIndex(1);
    if(usable)ImGui::Text("%llu",static_cast<unsigned long long>(count));
    else ImGui::TextUnformatted("Ölçülemedi");
}
// This UI only reads a bounded snapshot already validated by the client. It
// cannot launch a process, start ETW or infer missing fields from SDK settings.
inline PresentationAction DrawPresentationObserver(const PresentationPanelState& view)
{
    using namespace Telemetry::Presentation;
    PresentationAction action=PresentationAction::None;
    const auto&s=view.snapshot;const bool usable=PresentationValuesUsable(view);
    ImGui::SeparatorText("Bağımsız sunum gözlemi");
    ImGui::TextWrapped("Gözlemci: %s",view.statusText ? view.statusText : "Doğrulanamadı");
    if(view.errorCode)ImGui::Text("Sistem sonuç kodu: %u",view.errorCode);
    if(view.active){if(ImGui::Button("Sunum gözlemini durdur##LemmyStopObserver"))action=PresentationAction::Stop;}
    else {
        ImGui::BeginDisabled(!view.targetAvailable);
        if(ImGui::Button("Sunum gözlemini başlat##LemmyStartObserver"))action=PresentationAction::Start;
        ImGui::EndDisabled();
    }
    if(!view.targetAvailable)
        ImGui::TextWrapped("Süreç ve pencere kimliği henüz doğrulanmadı. Oyunun kullandığı XeFG ölçüm yolunu seçin.");
    ImGui::TextWrapped("Bu gözlemci siz başlatınca çalışır. Telemetri kapatıldığında durur. PresentMon olayları seçilen sürecin ve pencerenin tek bir sunum zinciriyle eşleştirilir.");
    if(view.hasSnapshot){
        ImGui::TextWrapped("Süreç: %u; pencere: 0x%llX; sunum zinciri: 0x%llX",s.source.processId,
            static_cast<unsigned long long>(s.source.hwnd),static_cast<unsigned long long>(s.source.swapChain));
        if(s.flags & WindowEventLoss)ImGui::TextWrapped("Sunum olayları kayboldu. Eksik pencerenin hız ve gecikme değerleri gösterilmez.");
        if(s.flags & WindowOverflow)ImGui::TextWrapped("Gözlem kapasitesi aşıldı. Eksiksiz yeni ölçüm penceresi bekleniyor.");
        if(s.flags & WindowInvalidRecord)ImGui::TextWrapped("Geçersiz sunum kaydı algılandı. Bu ölçüm penceresi doğrulanamadı.");
        if(s.flags & Stale)ImGui::TextWrapped("Sunum ölçümü güncel değil. Önceki değerler kullanılmaz.");
        if(s.flags & ClockInvalid)ImGui::TextWrapped("Sunum gözlemcisinin saat kaynağı doğrulanamadı.");
        if(s.flags & StreamAmbiguous)ImGui::TextWrapped("Bu pencere için birden fazla sunum zinciri gözlendi. Otomatik seçim yapılmadı.");
        if(s.flags & EtwStatusUnavailable)ImGui::TextWrapped("Olay izleme oturumunun kayıp bilgisi alınamadı.");
        if(s.flags & HasUnknownFrameType)ImGui::TextWrapped("Bazı karelerin türü bilinmiyor. Bu karelerden oyun/ara kare ayrımı veya MFG çarpanı hesaplanmaz.");
    }
    if(ImGui::BeginTable("LemmyIndependentPresentation",2,ImGuiTableFlags_Borders|ImGuiTableFlags_SizingStretchProp)){
        ImGui::TableSetupColumn("Ölçüm",ImGuiTableColumnFlags_WidthStretch,2.f);
        ImGui::TableSetupColumn("Değer",ImGuiTableColumnFlags_WidthStretch,1.f);ImGui::TableHeadersRow();
        PresentationMetricRow("İşletim sisteminde görüntülenen yeni kare hızı",s.displayedFps,"FPS",usable);
        PresentationMetricRow("Özgün olarak işaretli görüntülenen karelerin hızı",s.originalFps,"FPS",usable);
        PresentationMetricRow("XeFG olarak işaretli görüntülenen ara karelerin hızı",s.xeFGFps,"FPS",usable);
        PresentationMetricRow("Gözlenen sunum çarpanı — pencere ortalaması",s.observedMultiplier,"×",usable);
        PresentationCountRow("Özgün olarak işaretli görüntülenen kareler",s.counts.displayedOriginal,usable);
        PresentationCountRow("XeFG olarak işaretli görüntülenen ara kareler",s.counts.displayedXeFG,usable);
        PresentationCountRow("Diğer sağlayıcıların görüntülenen ara kareleri",s.counts.displayedOtherGenerated,usable);
        PresentationCountRow("Türü bilinmeyen görüntülenen kareler",s.counts.displayedUnknown,usable);
        PresentationCountRow("Tekrarlanan kareler",s.counts.displayedRepeated,usable);
        PresentationCountRow("Atılan sunumlar",s.counts.droppedPresents,usable);
        PresentationCountRow("Başarısız sunumlar",s.counts.failedPresents,usable);
        PresentationCountRow("Sonucu belirlenemeyen sunumlar",s.counts.unresolvedPresents,usable);
        PresentationMetricRow("Giriş işaretinden işletim sistemi görüntülemesine",s.inputToDisplayMs,"ms",usable);
        PresentationMetricRow("Kare başlangıç işaretinden işletim sistemi görüntülemesine",s.frameStartToDisplayMs,"ms",usable);
        ImGui::EndTable();
    }
    ImGui::TextWrapped("Sayaçlar en fazla son 2 saniyeyi kapsar. Açıkça tekrar olarak işaretlenen kareler yeni kare hızına katılmaz. XeFG ayrımı için sağlayıcının ham kare türü işareti gerekir.");
    ImGui::TextWrapped("Her kare grubu için kesin MFG çarpanı: Doğrulanamadı. Pencere ortalaması, her oyun karesi için aynı sayıda ara kare üretildiğini kanıtlamaz.");
    ImGui::TextWrapped("Gecikme kaynağı: aynı oyun karesinin giriş işareti veya XeLL kare başlangıç işareti ile işletim sistemi sunum zaman damgası. Eksik işaret varsa değer ölçülemez. Fiziksel ekranın ışık çıkışı ölçülmez.");
    return action;
}
} // namespace Lemmylevni::UI
