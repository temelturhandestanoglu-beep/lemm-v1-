#pragma once
#include "RuntimeStatusRules.h"
#include "../dlssnr/backend/LmxxfBackend.h"
#include "../dlssnr/backend/MochizukiFastHost.h"
#include "../dlssnr/backend/MochizukiIdle.h"
#include "../dlssnr/backend/Selector.h"
#include "../dlssnr/amd/ChildFgSettings.h"
#include "../dlssnr/amd/AmdBridge.h"
#include "../framegen/HostFgSwitchSettings.h"
#include "../framegen/nvngx/DanielRuntime.h"
#include <imgui/imgui.h>

namespace Lemmylevni::RuntimeStatus
{
inline void Row(const char* label, std::string_view value)
{
    ImGui::TableNextRow();
    ImGui::TableSetColumnIndex(0);
    ImGui::TextDisabled("%s",label);
    ImGui::TableSetColumnIndex(1);
    ImGui::TextWrapped("%.*s",int(value.size()),value.data());
}
inline void IdleRow(const char* label, DlssNr::Idle::Route route, uint64_t now)
{
    using namespace DlssNr::Idle;
    Snapshot s;
    if (!TrySnapshot(route,s)) { Row(label,"Doğrulanamadı · Kayıtlı oturum yok"); return; }
    if (!s.owner || !s.since || s.since>now) { Row(label,Unknown); return; }
    const char* stateText=Unknown;
    switch (s.state) {
    case DlssNr::Idle::State::NoSession: stateText="Oturum yok"; break;
    case DlssNr::Idle::State::Warm: stateText="Oturum bellekte"; break;
    case DlssNr::Idle::State::Grace: stateText="Boşta kalma süresi bekleniyor"; break;
    case DlssNr::Idle::State::Pending: stateText="Kaynak bırakma bekliyor"; break;
    case DlssNr::Idle::State::Released: stateText="NR oturumu bırakıldı"; break;
    case DlssNr::Idle::State::Reloading: stateText="Oturum yeniden hazırlanıyor"; break;
    case DlssNr::Idle::State::Retained: stateText="Kaynaklar korunuyor · bu NR motorunu yeniden açmak için oyunu yeniden başlatın"; break;
    case DlssNr::Idle::State::Unsupported: stateText="Çalışma zamanı otomatik bırakmayı desteklemiyor"; break;
    case DlssNr::Idle::State::OptedOut: stateText="Otomatik bırakma kapalı"; break;
    }
    const char* reason=nullptr;
    switch (s.reason) {
    case Reason::None: break;
    case Reason::Job: reason="Bekleyen iş var"; break;
    case Reason::Builder: reason="Ağ derleniyor"; break;
    case Reason::Queue: reason="D3D12 kuyrukları bekleniyor"; break;
    case Reason::Vulkan: reason="Vulkan işleri bekleniyor"; break;
    case Reason::Device: reason="Aygıt durumu doğrulanamadı"; break;
    case Reason::Untracked: reason="İş sahipliği doğrulanamadı"; break;
    case Reason::Worker: reason="Arka plan işlemi kullanılamıyor"; break;
    case Reason::Runtime: reason="Çalışma zamanı bırakmayı doğrulamadı"; break;
    }
    std::string text=stateText;
    if (reason) text+=" · "+std::string(reason);
    text+=" · Sahip "+std::to_string(s.owner)+" · "+std::to_string((now-s.since)/1000)+
          " sn · Bırakma sayısı "+std::to_string(s.releases);
    Row(label,text);
}

inline void DrawRuntimeStatus(Config& config, ::State& state, bool activeUpscaler, bool withDx12, double telemetryNow)
{
    using namespace DlssNr;
    static_assert(DX11==1 && DX12==2 && Vulkan==3 && DX9==4 && OpenGL==5);
    static_assert(unsigned(SwapchainInteropApi::Dx11wDx12)==1 && unsigned(SwapchainInteropApi::Dx9wDx12)==2);
    static_assert(unsigned(FGOutput::FSRFG)==1 && unsigned(FGOutput::DLSSG)==2 &&
                  unsigned(FGOutput::XeFG)==3 && unsigned(FGOutput::Reprojection)==4);
    static_assert(unsigned(FGNvngxReplacement::Custom)==5 && unsigned(FGNvngxReplacement::Daniel)==6);
    if (!ImGui::BeginTable("##LemmylevniRuntimeStatus",2,ImGuiTableFlags_SizingStretchProp)) return;
    ImGui::TableSetupColumn("##alan",ImGuiTableColumnFlags_WidthStretch,0.8f);
    ImGui::TableSetupColumn("##deger",ImGuiTableColumnFlags_WidthStretch,1.7f);

    const bool bridge=state.swapchainInteropApi!=SwapchainInteropApi::None;
    const bool helper=_stricmp(state.gameExe.c_str(),"OptiScalerDx9Host.exe")==0;
    Row("Oyun API’si",GameApi(state.api,state.swapchainApi,unsigned(state.swapchainInteropApi),helper));
    Row(helper ? "Yardımcı işlemin sunum yüzeyi" : "Oyun sunum yüzeyi",ApiName(state.swapchainApi));
    if (bridge) Row("Sunum köprüsü",BridgeName(unsigned(state.swapchainInteropApi)));
    if (withDx12 && state.api!=DX12) Row("Yükseltme yolu","D3D12 köprüsü");

    Inputs in;
    in.now=GetTickCount64();
    in.nrEnabled=config.DlssNrEnabled.value_or_default();
    in.mochi=Backend::ActiveKindFromConfig()==Backend::Kind::Mochizuki;
    in.apply=config.MochizukiApplyModel.value_or_default();
    in.options=LemmylevniControls::TryReadObservedOptions();
    if (in.options)
        in.options->model=LemmylevniControls::SelectedModel(in.options->model,
            !in.options->officialModelExplicit&&config.MochizukiOriginalModel.value_or_default(),false);
    const bool known=MochizukiFastHost::known.load();
    const auto features=MochizukiFastHost::features.load();
    in.observedWork=known && (features&MOCHIZUKI_NR_FEATURE_OBSERVED_WORK);
    in.unsupportedMethod=known && in.options && MochizukiFastHost::Unsupported(in.options->fast,features);
    MochizukiNrInfo info{};
    bool finalImage=false;
    in.currentScope=CurrentScope(activeUpscaler,config.DlssNrPresent.value_or_default(),AmdBridge::UpscalerStatusOwner());
    if (Backend::LmxxfBackend::TryMochizukiInfo(info,in.published,finalImage,in.observedScope.owner)) {
        in.info=&info;
        in.observedScope.route=finalImage ? NrRoute::FinalImage : NrRoute::Upscaler;
    }
    const auto v=Evaluate(in);
    const auto requested=Backend::ParseKind(config.NrBackend.value_or_default());
    const auto running=Backend::ActiveKindFromConfig();
    const auto engineName=[](Backend::Kind kind){return kind==Backend::Kind::Daniel?"Daniel NeuralHub 0.10":
        kind==Backend::Kind::Mochizuki?"Mochizuki":"Kapalı";};
    Row("Seçilen NR motoru",engineName(requested));
    if(requested!=running)Row("Bu başlangıçtaki NR motoru",engineName(running));
    if(running==Backend::Kind::Daniel) {
        Row("NR durumu",in.nrEnabled?DanielRuntime::NrStatus():"NR kapalı");
        Row("NR dosyaları",DanielRuntime::IsNrAvailable()?"Host, model ve görüntü taşıyıcı dosyaları doğrulandı":"Dosyalar doğrulanamadı");
        Row("Host oturumu",DanielRuntime::NrReady()?"Başlatıldı":"Hazır değil");
        Row("Seçilen kalite",config.DanielNrQuality.value_or_default());
        Row("Seçilen geçiş sayısı",std::to_string(config.DanielNrPasses.value_or_default()));
        Row("Seçilen yapı yoğunluğu",std::to_string(config.DanielNrStructure.value_or_default()));
        Row("Seçilen ton yoğunluğu",std::to_string(config.DanielNrTone.value_or_default()));
        if (const auto written=DanielRuntime::WrittenNrSettings()) {
            Row("İletilen kalite",written->quality);
            Row("İletilen geçiş sayısı",std::to_string(written->passes));
            Row("İletilen yapı yoğunluğu",std::to_string(written->structure));
            Row("İletilen ton yoğunluğu",std::to_string(written->tone));
            Row("Daniel ayar iletimi",DanielRuntime::NrSettingsStatus());
        }
        Row("Gerçek ağ geçişi ölçümü","Ölçülmedi");
        if(DanielRuntime::NrSettingsRestartNeeded())Row("Bekleyen değişiklik","Bu host oturumunda Daniel NR açık değil. Motor seçimini kaydedip oyunu yeniden başlatın.");
    } else {
    Row("NR oturumu",v.session);
    Row("Gözlenen NR yolu",!v.observedRoute ? Unknown : finalImage ?
        "Son görüntü · D3D12 girdisi → Mochizuki Vulkan kuyruğu" :
        "Yükseltme geçişi · D3D12 girdisi → Mochizuki Vulkan kuyruğu");
    if (v.historical) {
        const auto model=Telemetry::ModelIdentity::FromInfo(info);
        std::string last=finalImage ? "Son görüntü" : "Yükseltme geçişi";
        last+=" · Sahip "+std::to_string(in.observedScope.owner)+" · "+Telemetry::ModelName(model.kind);
        if (in.now>=in.published) last+=" · "+std::to_string(in.now-in.published)+" ms önce";
        Row("Geçmiş NR kaydı",last);
    }
    Row("Seçilen model",in.options ? Telemetry::ModelName(ModelKind(in.options->model)) : Unknown);
    Row("Yüklenen model",Telemetry::ModelName(v.model));
    Row("Hesaplama duyarlığı",v.precision);
    const bool fast=in.options && in.options->fast.on;
    Row("Hızlı geçiş isteği",!in.options ? Unknown : !fast ? "Kapalı" :
        v.interleaved ? "Açık · dönüşümlü geçiş öncelikli" : "Açık");
    Row("Dönüşümlü geçiş isteği",!in.options ? Unknown : v.interleaved ?
        std::to_string(in.options->interleaved)+" geçiş" : "Kapalı");
    std::string method(v.method);
    if (v.frame)
        method+=" · Kare "+std::to_string(v.frame)+" · "+std::to_string(v.age)+" ms önce · "+
                std::to_string(v.passes)+" gerçek geçiş";
    Row("Son geçiş gözlemi",method);
    auto guide=[](Guide value) {
        if (value==Guide::Present) return "Kullanıldı";
        if (value==Guide::Unused) return "Kullanılmadı";
        if (value==Guide::Stale) return "Gözlem eskidi";
        return Unknown;
    };
    Row("Dönüşümlü işte kılavuz kullanımı",std::string("Hareket: ")+guide(v.motion)+" · Derinlik: "+guide(v.depth));
    }

    const auto selected=HostFgSwitch::TryRequested();
    const auto active=HostFgSwitch::Current();
    Row("Seçilen kare üretimi",selected ? FgName(selected->output,selected->replacement,selected->custom) : Unknown);
    const auto lane=CountsLane(active.output,state.swapchainApi,unsigned(state.swapchainInteropApi),
                               AmdPresentExperimental::childFgShown.load());
    const bool child=lane==XeLane::VulkanChild || lane==XeLane::Child;
    Row("Süreç için yapılandırılan çıkış",FgName(active.output,active.replacement,active.custom));
    auto multiplier=[](int count){return count>=2 && count<=6 ? std::to_string(count)+"×" : std::string(Unknown);};
    if (selected && selected->output==unsigned(FGOutput::XeFG)) {
        std::string preference="Otomatik";
        if (config.FGXeFGInterpolationCount.has_value()) {
            const int count=config.FGXeFGInterpolationCount.value();
            preference=count>=1 && count<=5 ? multiplier(count+1) : Unknown;
        }
        Row(config.FGXeFGDynamicMFG.value_or_default() ? "Seçilen XeFG üst sınırı" : "Seçilen XeFG çarpanı",preference);
    }
    Telemetry::CountReceipt receipt;
    if (lane!=XeLane::None && config.IsFGEnabled()) {
        using Telemetry::Route;
        const auto owner=child ? AmdPresentExperimental::childFgStatusOwner.load() :
                                 reinterpret_cast<std::uintptr_t>(state.currentFG);
        const auto route=lane==XeLane::VulkanChild ? Route::VulkanChild : lane==XeLane::Child ? Route::Child :
                         lane==XeLane::D3D9Host ? Route::Dx9Host : Route::Native;
        receipt=Telemetry::For(route).TryCounts(owner,telemetryNow);
    }
    Row("Gözlenen SDK yolu",SdkRoute(lane,receipt.observed));
    Row("Son XeFG isteği / SDK kabulü",multiplier(receipt.requested)+" / "+multiplier(receipt.accepted));
    Row("Ekranda ölçülen çarpan","Ölçülmedi");
    if(running==Backend::Kind::Mochizuki) {
        IdleRow("Yükseltmede NR belleği",Idle::Route::PreSr,in.now);
        IdleRow("Son görüntüde NR belleği",Idle::Route::FinalImage,in.now);
    }
    ImGui::EndTable();
}
} // namespace Lemmylevni::RuntimeStatus
