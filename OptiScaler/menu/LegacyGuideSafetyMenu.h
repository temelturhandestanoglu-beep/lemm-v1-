#pragma once
#include <imgui/imgui.h>
#include <dlssnr/amd/LegacyGuideSafety.h>

namespace Lemmylevni::UI
{
struct LegacyGuidePanelState
{
    bool observed=false,usingF5=false,mfgEligible=false;
    std::uint64_t observedTick=0;
    std::uint32_t width=0,height=0;
    AmdPresentExperimental::LegacyGuideSafety::Decision safety{};
};
inline const char* GuideReasonText(AmdPresentExperimental::LegacyGuideSafety::Reason reason)
{
    using AmdPresentExperimental::LegacyGuideSafety::Reason;
    switch(reason){
    case Reason::InvalidSource:return "Kaynak kimliği doğrulanamadı";
    case Reason::UnprovenCompletion:return "GPU işleminin tamamlandığı doğrulanamadı";
    case Reason::WarmingUp:return "Önceki görüntü ve hareket geçmişi bekleniyor";
    case Reason::InvalidStatistics:return "Güven sayaçları geçersiz";
    case Reason::InvalidMotion:return "Geçersiz hareket veya güven verisi algılandı";
    case Reason::SceneCut:return "Sahne kesintisi algılandı";
    case Reason::LowConfidence:return "Kılavuzların güven düzeyi düşük";
    case Reason::SourceChanged:return "Kaynak veya çözünürlük değişti";
    case Reason::FutureSample:return "Örnek kare sırası tutarsız";
    case Reason::Stale:return "Güven örneği eski";
    case Reason::Recovering:return "Art arda iki temiz örnek bekleniyor";
    case Reason::Ready:return "Tamamlanan örnek güven kurallarını geçti";
    default:return "Doğrulanamadı";
    }
}
inline void DrawLegacyGuideSafety(const LegacyGuidePanelState& view,std::uint64_t now)
{
    using namespace AmdPresentExperimental::LegacyGuideSafety;
    if(!ImGui::CollapsingHeader("Eski oyun hareket güveni##LemmyGuideSafety"))return;
    if(!view.observed || !view.observedTick || now<view.observedTick || now-view.observedTick>2000){
        ImGui::TextWrapped("Güncel güven ölçümü: Doğrulanamadı");return;
    }
    ImGui::TextWrapped("FG güven kapısı: %s",view.mfgEligible ? "Hazır" : "Uyarı");
    if(!view.usingF5){
        ImGui::TextWrapped("FidelityFX optik akış yolu kullanılıyor. Güven sayaçları: Ölçülemedi. Mevcut akış hazırlığı ayrı izlenir.");return;
    }
    const auto&s=view.safety;
    ImGui::TextWrapped("F5 güven kararı: %s",GuideReasonText(s.reason));
    if(s.sampleSerial){
        if(s.currentFrame)ImGui::TextWrapped("Güven örneği bu kareye ait ve GPU tamamlanması doğrulandı.");
        else ImGui::TextWrapped("Son tamamlanan güven örneği %llu kare önce; mevcut karenin aynı güvene sahip olduğu ölçülmedi.",
            static_cast<unsigned long long>(s.ageFrames));
        ImGui::Text("Art arda temiz örnek: %u / 2",s.cleanSamples);
    }
    const auto&c=s.counters;
    const bool counters=s.sampleSerial && c.pixels &&
        std::uint64_t(view.width)*view.height==c.pixels && c.invalid<=c.pixels && c.rejected<=c.pixels &&
        c.weakEvidence<=c.pixels && c.lowStructure<=c.pixels && c.unreliable<=c.rejected &&
        c.unreliable<=c.weakEvidence && s.reason!=Reason::InvalidStatistics;
    if(counters){
        const auto percent=[&](std::uint32_t n){return 100.0*double(n)/c.pixels;};
        ImGui::TextWrapped("Geçersiz hareket veya güven verisi: %u / %u piksel",c.invalid,c.pixels);
        ImGui::TextWrapped("Hedef hareket: %u | Ham hareket: %u",c.invalidTargetMotion,c.invalidRawMotion);
        ImGui::TextWrapped("Güven verisi: %u | Ret maskesi: %u",c.invalidConfidence,c.invalidMask);
        if(s.recovery.repairedOnly<=c.invalid)
            ImGui::TextWrapped("Doğrulanarak onarılan: %u | Kalan geçersiz: %u | Başarısız onarım: %u",
                s.recovery.repairedOnly,c.invalid-s.recovery.repairedOnly,s.recovery.failedRepair);
        ImGui::TextWrapped("FG geçmişi için reset: %s",s.continuityReset?"İsteniyor":"İstenmiyor");
        if(c.invalid)ImGui::TextWrapped("Aynı piksel birden fazla alt nedende sayılabilir.");
        ImGui::TextWrapped("Geçmişin kullanılmadığı alan: %.2f%%; zayıf ve reddedilen alan: %.2f%%",
            percent(c.rejected),percent(c.unreliable));
        ImGui::TextWrapped("Zayıf kanıt: %.2f%%; düşük yerel ayrıntı: %.2f%%",percent(c.weakEvidence),percent(c.lowStructure));
    }else ImGui::TextWrapped("Güven sayaçları: Ölçülemedi");
    ImGui::TextWrapped("Hareket F5 tahminidir. Güven eşikleri ve piksel sayaçları koruma kurallarıdır; ölçülmüş görüntü kalitesi değildir.");
    ImGui::TextWrapped("Bu durum son görüntü bağlamına aittir; seçili XeFG bağlamıyla eşleşmesi ayrıca doğrulanmalıdır.");
}
} // namespace Lemmylevni::UI
