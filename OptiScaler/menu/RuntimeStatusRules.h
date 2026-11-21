#pragma once
#include "../dlssnr/backend/LemmylevniControls.h"
#include "../dlssnr/backend/LemmylevniFastStatus.h"
#include "../dlssnr/backend/LemmylevniInterleavedStatus.h"
#include "../telemetry/ModelIdentity.h"
#include <string>
#include <string_view>

namespace Lemmylevni::RuntimeStatus
{
enum class Guide { Unknown, Absent, Present };
inline constexpr auto Unknown="Doğrulanamadı";
inline const char* ApiName(unsigned api)
{
    constexpr const char* names[]={Unknown,"D3D11","D3D12","Vulkan","D3D9","OpenGL"};
    return api<std::size(names) ? names[api] : Unknown;
}
inline std::string_view BridgeName(unsigned bridge)
{
    if (bridge==1) return "D3D11 → D3D12";
    if (bridge==2) return "D3D9 → D3D12";
    return Unknown;
}
inline std::string FgName(unsigned output, unsigned replacement, std::string_view custom)
{
    switch (output) {
    case 0: return "Kapalı";
    case 1: return "FSR FG";
    case 2:
        switch (replacement) {
        case 0: return "DLSS-G";
        case 1: return "DLSS-G (Nukems)";
        case 2: return "DLSS-G (Enabler)";
        case 3: return "DLSS-G (FFX)";
        case 4: return "DLSS-G (Combo)";
        case 5: return custom.empty() ? "Özel DLSS-G" : "Özel DLSS-G ("+std::string(custom)+")";
        case 6: return "Daniel DLSS MFG";
        default: return Unknown;
        }
    case 3: return "XeFG";
    case 4: return "Yeniden izdüşüm";
    default: return Unknown;
    }
}
enum class XeLane { None, Native, D3D9Host, Child, VulkanChild };
inline XeLane CountsLane(unsigned output, unsigned api, unsigned bridge, bool childShown)
{
    if (output!=3) return XeLane::None;
    if (api==3 || api==5) {
        if (!childShown) return XeLane::None;
        return api==3 ? XeLane::VulkanChild : XeLane::Child;
    }
    return bridge==2 ? XeLane::D3D9Host : XeLane::Native;
}
inline unsigned ModelKind(int selection)
{
    constexpr unsigned kinds[]={MOCHIZUKI_NR_MODEL_SMALL,MOCHIZUKI_NR_MODEL_EXPERIMENTAL,
                                MOCHIZUKI_NR_MODEL_CLASSIC,MOCHIZUKI_NR_MODEL_INT4};
    return selection>=0 && selection<4 ? kinds[selection] : 0u;
}
struct Inputs
{
    uint64_t now=0, published=0;
    bool nrEnabled=false, mochi=false, apply=false, observedWork=false, unsupportedMethod=false;
    std::optional<DlssNr::LemmylevniControls::Options> options;
    const MochizukiNrInfo* info=nullptr;
};
struct View
{
    std::string_view session=Unknown, precision=Unknown, method=Unknown;
    unsigned model=0, passes=0;
    uint64_t frame=0, age=0;
    bool interleaved=false, submitted=false, observedRoute=false;
    Guide motion=Guide::Unknown, depth=Guide::Unknown;
};
inline bool Recent(uint64_t now, uint64_t at) { return at && now>=at && now-at<=1500; }
inline const char* FastReason(unsigned reason)
{
    switch (reason) {
    case MOCHIZUKI_NR_FAST_PREPARING: return "Girdi hazırlanıyor";
    case MOCHIZUKI_NR_FAST_NETWORK_BUILDING: return "Ağ derleniyor";
    case MOCHIZUKI_NR_FAST_INVALID_INPUT: return "Kare girdisi eksik veya geçersiz";
    case MOCHIZUKI_NR_FAST_UNSUPPORTED_INPUT: return "Girdi biçimi desteklenmiyor";
    case MOCHIZUKI_NR_FAST_SESSION_NOT_READY: return "Oturum hazır değil";
    case MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE: return "Bu karede yöntem kullanılamıyor";
    case MOCHIZUKI_NR_FAST_NOT_RECORDED: return "Geçiş komutları kaydedilmedi";
    case MOCHIZUKI_NR_FAST_NOT_SUBMITTED: return "Kuyruk gönderimi bekleniyor";
    case MOCHIZUKI_NR_FAST_RECORD_FAILED: return "Kayıt veya gönderim başarısız";
    case MOCHIZUKI_NR_FAST_CANCELLED: return "Kare iptal edildi";
    case MOCHIZUKI_NR_FAST_SESSION_FAILED: return "Oturum başarısız";
    case MOCHIZUKI_NR_FAST_HOST_BYPASS: return "Bu karede NR atlandı";
    case MOCHIZUKI_NR_FAST_MODEL_BYPASSED: return "Model çıktısı uygulanmadı";
    case MOCHIZUKI_NR_FAST_SETTINGS_CHANGED: return "Yeni ayarla kare bekleniyor";
    case MOCHIZUKI_NR_FAST_BUFFERS_UNAVAILABLE: return "Kare kaynakları hazırlanamadı";
    default: return "Uygun kare bekleniyor";
    }
}
inline View Evaluate(const Inputs& in)
{
    using namespace DlssNr;
    View v;
    v.interleaved=in.options && in.options->interleaved>=2;
    if (!in.nrEnabled || !in.mochi) { v.session=v.method="Kapalı"; return v; }
    const auto* i=in.info;
    if (!i || !in.published) { v.session=v.method="Oturum gözlemi bekleniyor"; return v; }
    if (!Recent(in.now,in.published)) { v.session=v.method="Güncel gözlem yok"; return v; }
    if (i->failed) { v.session=v.method="Oturum başarısız"; return v; }
    v.session=i->building ? "Mochizuki · ağ derleniyor" : "Mochizuki oturumu gözlendi";
    const auto id=Telemetry::ModelIdentity::FromInfo(*i);
    if (id.Resolved()) {
        v.model=id.kind;
        if (i->network==1) v.precision="FP16";
        else if (i->network==2) v.precision="FP16 (ACO)";
        else if (!i->network) v.precision=id.kind==MOCHIZUKI_NR_MODEL_INT4?"Karma INT4":"FP8";
    }
    if (!in.apply) { v.method="Model çıktısı kapalı"; return v; }
    if (!LemmylevniFastStatus::HasTelemetry(*i)) { v.method="Bu sürüm geçişi bildirmiyor"; return v; }
    if (!Recent(in.now,i->fast_observed_tick)) { v.method="Güncel kare gözlemi yok"; return v; }
    const bool identified=i->struct_size>=MOCHIZUKI_NR_INFO_COMPLETION_BYTES &&
        (i->completion_flags&MOCHIZUKI_NR_DIAGNOSTIC_PREPARED) && i->prepared_session && i->prepared_job &&
        i->fast_frame_id && i->prepared_frame==i->fast_frame_id && id.Resolved() &&
        i->prepared_model_generation==id.generation && id.settingsGeneration &&
        i->prepared_settings_generation==id.settingsGeneration;
    const bool observed=identified && in.observedWork && i->fast_real_passes>0 && i->fast_settings_key;
    v.observedRoute=observed;
    if (!in.options) { v.method="Kayıtlı yöntem henüz okunmadı"; return v; }
    if (i->building) { v.method="Ağ derleniyor"; return v; }
    if (id.Resolved() && ModelKind(in.options->model)!=id.kind) {
        v.method="Seçilen modelle kare bekleniyor"; return v;
    }
    if (v.interleaved) {
        using namespace LemmylevniInterleavedStatus;
        const auto r=LemmylevniInterleavedStatus::Evaluate(in.options->interleaved,in.options->interleavedPreset,i,true,true,in.now);
        if (r.kind==Kind::LegacyRuntime) { v.method="Bu sürüm dönüşümlü geçişi bildirmiyor"; return v; }
        if (r.kind==Kind::SettingsPending) { v.method="Yeni ayarla kare bekleniyor"; return v; }
        if (r.kind==Kind::Submitted && observed && i->renodx_effective) {
            v.submitted=true; v.motion=Guide::Present;
            v.depth=r.depth ? Guide::Present : Guide::Absent;
        } else if (r.kind==Kind::Unavailable) {
            if (observed && i->renodx_effective && r.realPasses && !r.motion) {
                v.motion=Guide::Absent; v.method="Hareket girdisi yok, normal geçiş gönderildi";
                v.passes=r.realPasses; v.frame=i->fast_frame_id; v.age=in.now-i->fast_observed_tick;
            } else v.method=FastReason(i->fast_reason);
            return v;
        }
    } else {
        using namespace LemmylevniFastStatus;
        if (in.unsupportedMethod) { v.method="Seçilen hızlı yöntemi bu sürüm desteklemiyor"; return v; }
        const auto r=LemmylevniFastStatus::Evaluate(in.options->fast,i,true,true,in.now);
        if (r.kind==Kind::Off) { v.method="Kapalı"; return v; }
        if (r.kind==Kind::Neutral) { v.method="Nötr güç seçili"; return v; }
        if (r.kind==Kind::SettingsPending) { v.method="Yeni ayarla kare bekleniyor"; return v; }
        if (r.kind!=Kind::Submitted) { v.method=FastReason(r.reason); return v; }
        v.submitted=observed;
    }
    if (v.submitted) {
        v.method="Kuyruğa gönderildi";
        v.frame=i->fast_frame_id; v.age=in.now-i->fast_observed_tick; v.passes=i->fast_real_passes;
    } else v.method="Eşleşen gönderim gözlenmedi";
    return v;
}
} // namespace Lemmylevni::RuntimeStatus
