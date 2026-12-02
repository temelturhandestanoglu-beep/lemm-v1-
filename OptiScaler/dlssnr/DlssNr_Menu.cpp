#include "amd/NrColourGuardState.h"
#include "pch.h"
#include "amd/NrLayersCore.h"
#include "capture/NrCaptureUI.h"
#include <menu/LemmylevniLocale.h>
#include "amd/PresentExperimental.h"
#include "amd/AmdBridge.h"
#include "amd/VulkanSeam.h"
#include "backend/Selector.h"
#include "backend/NrEngineMenu.h"
#include "backend/NrAssetCheck.h"
#include <framegen/nvngx/DanielRuntime.h>
#include "backend/LemmylevniControlsMenu.h"
#include "backend/MenuCompatibilityDrag.h"
#include "LemmyLutControl.h"
#include "backend/LegacyModePolicy.h"
#include "backend/LemmylevniPageSettings.h"
#include "backend/MochizukiProfilesMenu.h"
#include "backend/MochizukiNativeSettingsMenu.h"
#include <telemetry/GpuTimingDisplay.h>
#include <diagnostics/FrameLifecycle103.h>
#include <menu/NoUpscalerHint116.h>
#include <misc/GpuCopyRetirement103.h>
#include <misc/GpuOwnedObject103.h>
#include <misc/StageTiming103.h>
#include <type_traits>
#include "backend/LmxxfBackend.h"
#include "backend/mochizuki_runtime/MochizukiNrControls.h"
#include "person/PersonSettings.h"
#include "person/FaceModel.h"
#include "DlssNrFeature_Vk.h"

#include "DlssNr.h"
#include "DlssNr_ExposureScan.h"

#include <Config.h>
#include <Util.h>
#include <hooks/D3D12_Hooks.h>
#include <menu/menu_common.h>

#include <imgui/imgui.h>

#include <string>
#include <unordered_map>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>

namespace DlssNr
{

// The "(?)" marker every control carries, matching the rest of the menu.
static void HelpMarker(const char* tip)
{
    Lemmylevni::UI::HelpMarker(tip);
}

// Horizontal air between same-row controls. Checkbox labels already include
// ItemSpacing; these gaps keep version / combo / checkbox from colliding.
static void HGap(float em)
{
    ImGui::SameLine();
    ImGui::Dummy(ImVec2(ImGui::GetFontSize() * em, 0.0f));
    ImGui::SameLine();
}

// A native Vulkan upscaler: the AMD runtime runs on a D3D12 copy of its inputs (amd/VulkanSeam).
static void VulkanSeamLine()
{
    if (const auto frames = VkSeam::Frames(); frames > 0)
        ImGui::TextWrapped("Vulkan: NR runs before Super Resolution on a D3D12 copy of the frame (%llu frames).",
                           frames);
}

// A slider that only writes its value when the handle is released.
//
// Some controls -- intensity, the structure and tone strengths -- are read by the model once, when
// the feature is built, so changing one rebuilds the whole feature. Writing on every pixel of a drag
// meant a rebuild per frame, felt as the picture hitching while you scrub. The slider still tracks
// live under the cursor; only the commit that triggers the rebuild waits for release. Cheap controls
// that are just shader constants (detail, colour, paper white) do not use this -- they can afford to
// apply live.
template <typename Option>
static bool DeferredSlider(const char* label, Option* opt, float mn, float mx, float def, const char* fmt = "%.2f",
                           bool inheritReset = false)
{
    static std::unordered_map<ImGuiID, float> pending;
    const ImGuiID id = ImGui::GetID(label);

    auto it = pending.find(id);
    float value = it != pending.end() ? it->second : (opt->has_value() ? opt->value() : def);
    bool changed = false;

    if (ImGui::SliderFloat(label, &value, mn, mx, fmt))
        pending[id] = value;

    if (ImGui::IsItemDeactivatedAfterEdit())
    {
        auto committed = pending.find(id);

        if (committed != pending.end())
        {
            *opt = std::clamp(committed->second, mn, mx);
            pending.erase(committed);
            changed = true;
        }
    }

    ImGui::SameLine();

    const std::string resetId = std::string("Reset##") + label;
    if (ImGui::SmallButton(resetId.c_str()))
    {
        if (inheritReset)
            *opt = std::optional<float> {};
        else
            *opt = def;
        pending.erase(id);
        changed = true;
    }

    return changed;
}

// An absent later-pass setting inherits pass 1. The first combo item represents that absence; the
// remaining items map directly to the model's zero-based profile values.
static bool InheritedProfileCombo(const char* label, CustomOptional<uint32_t, NoDefault>* opt, const char* const* names,
                                  int nameCount)
{
    int selected = 0;

    if (opt->has_value())
        selected = std::clamp((int) opt->value(), 0, nameCount - 2) + 1;

    if (!ImGui::Combo(label, &selected, names, nameCount))
        return false;

    if (selected == 0)
        *opt = std::optional<uint32_t> {};
    else
        *opt = (uint32_t) (selected - 1);

    return true;
}

// One per-pass control: a checkbox that decides whether this pass has an opinion, and the slider it
// enables. Unchecked follows the global setting, which is what an untouched pass does.
static bool PassOverrideSlider(const char* label, std::optional<float>* own, float global, float mn, float mx, int pass)
{
    bool changed = false;
    bool has = own->has_value();

    const std::string useId = std::string("##use") + label + std::to_string(pass);

    if (ImGui::Checkbox(useId.c_str(), &has))
    {
        if (has)
            *own = global;
        else
            own->reset();

        changed = true;
    }

    ImGui::SameLine();
    ImGui::BeginDisabled(!has);

    float value = own->value_or(global);
    const std::string sliderId = std::string(label) + "##" + std::to_string(pass);

    if (ImGui::SliderFloat(sliderId.c_str(), &value, mn, mx, "%.2f") && has)
    {
        *own = value;
        changed = true;
    }

    ImGui::EndDisabled();

    if (!has)
    {
        ImGui::SameLine();
        ImGui::TextDisabled("global");
    }

    return changed;
}

// Same completed sample stream as the evidence panel. Do not revive the old,
// indefinitely cached EMA after a model/context change or telemetry shutdown.
static void NeuralPassLine(Config* config, const char* help)
{
    using namespace Lemmylevni::Telemetry;
    static GpuTimingDisplay display;
    const auto now=Util::MillisecondsNow();MochizukiNrInfo info{};
    const auto currentModel=DlssNr::Backend::LmxxfBackend::MochizukiInfo(info)?ModelIdentity::FromInfo(info):ModelIdentity{};
    const auto metric=display.Update(For(Route::Neural).Read(now),now,config->DlssNrEnabled.value_or_default(),currentModel);
    if(metric.known)ImGui::TextColored(ImVec4(0.4f,0.9f,0.5f,1.0f),"NR GPU işlem süresi: %.1f ms",metric.value);
    else ImGui::TextDisabled("NR GPU işlem süresi: Ölçülemedi");
    HelpMarker(help);
}

static void DrawFrameLifecycle103()
{
    if(!ImGui::CollapsingHeader("Kare ve kaynak denetimi##FrameLifecycle103"))return;
    int view=native::motion_debug::Selected()+1;
    const char* views[]={"Kapalı","Yerel oyun hareketi","FFX / F5 hareketi","Hareket güveni",
        "Geçmiş ret maskesi","Gerçek derinlik","Sahne kesmesi","Kare kimliği ve nesil"};
    if(ImGui::Combo("Görüntü tanılaması##Motion103",&view,views,IM_ARRAYSIZE(views)))
        AmdPresentExperimental::SetMotionDebugView(view-1);
    ImGui::TextWrapped("Tanılama görünümü oyun görüntüsünün yerine çizilir. Doğrulanmış girdi yoksa desenli alan gösterilir. Güven bir olasılık değildir; yalnız geçerli kareye ait destek ölçümüdür.");
    const auto sample=Lemmylevni::Diagnostics::Frame103::Read();
    const auto now=Lemmylevni::Diagnostics::Frame103::Qpc();
    const auto frequency=Lemmylevni::Diagnostics::Frame103::Frequency();
    if(!sample.end || now<sample.end || frequency<=0 || double(now-sample.end)>frequency){
        ImGui::TextDisabled("Güncel native Present makbuzu yok.");
    }else{
        const auto& id=sample.bundle.identity;
        const auto& receipt=sample.bundle.Get(FrameLifecycle::ResourceRole::Motion);
        ImGui::Text("Sağlayıcı: %s | sahip: %llX | zincir: %llX",sample.provider.c_str(),
            static_cast<unsigned long long>(sample.owner.owner),static_cast<unsigned long long>(sample.chain));
        ImGui::Text("Oturum: %llu | nesil: %llu | render: %llu | Present: %llu",
            id.sessionGeneration,id.swapchainGeneration,id.renderFrameId,id.presentId);
        ImGui::Text("Kuyruk: %llX | fence: %llX / %llu",static_cast<unsigned long long>(receipt.producerQueue),
            static_cast<unsigned long long>(receipt.completionFence),receipt.completionValue);
        ImGui::Text("Tam kare: %s | üretici sırası: %s | GPU tamamlandı: %s",
            sample.exact?"doğrulandı":"bilinmiyor",sample.producerOrdered?"doğrulandı":"bilinmiyor",
            sample.producerCompleted?"evet":"kanıt yok");
        ImGui::Text("Son Present: %.3f ms | dönüş: %08X",sample.durationUs/1000.,sample.result);
        if(!sample.fallback.empty())ImGui::TextWrapped("Gerçek kareye dönüş: %s",sample.fallback.c_str());
        ImGui::TextDisabled("Üretilen ve ekranda gösterilen kare sayısı: bağımsız ölçüm yok.");
    }
    const auto guides=AmdPresentExperimental::GuideSafetyStatus();
    if(guides.observedTick && GetTickCount64()>=guides.observedTick && GetTickCount64()-guides.observedTick<=1000){
        const auto& estimate=guides.estimate;
        const char* source=estimate.source==FrameLifecycle::MotionSource::Native?"oyun":
            estimate.source==FrameLifecycle::MotionSource::F5?"F5":estimate.source==FrameLifecycle::MotionSource::Ffx?"FFX":"yok";
        ImGui::Text("Hareket kaynağı: %s | önceki/güncel: %llu / %llu",source,
            estimate.previous.renderFrameId,estimate.current.renderFrameId);
        ImGui::Text("Hareket makbuzu: %s | sıfırlama nedeni: %u",FrameLifecycle::Name(guides.producerStatus),
            static_cast<unsigned>(guides.safety.temporalReason));
        if(estimate.confidence.available)ImGui::Text("Ret oranı: %.1f%% | güven karesi: %llu",
            estimate.confidence.rejectedFraction*100.,estimate.confidence.identity.renderFrameId);
    }
    const auto copies=GpuCopyRetirement103::Status();
    constexpr double mib=1024.0*1024.0;
    ImGui::Text("Kopya belleği: etkin %.1f MiB | bekletilen %.1f MiB | ayrılan %.1f MiB",
        copies.activeBytes/mib,copies.retiredBytes/mib,copies.reservedBytes/mib);
    ImGui::Text("İzlenen kopya tepe belleği: %.1f MiB | bekletilen tepe: %.1f MiB | kaynak yenileme: %llu",
        copies.peakBytes/mib,copies.peakRetiredBytes/mib,
        static_cast<unsigned long long>(copies.replacementsPublished));
    ImGui::Text("Bekletilen kaynak: %llu / %llu | sınır: %.0f MiB | ertelenen yenileme: %llu",
        static_cast<unsigned long long>(copies.retired),
        static_cast<unsigned long long>(GpuCopyRetirement103::MaxObjects),
        GpuCopyRetirement103::MaxBytes/mib,copies.refusals);
    if(copies.pressure)ImGui::TextWrapped("Eski GPU kopyalarının son kullanımı henüz kanıtlanamadı. Yeni kopya isteyen yol güvenli biçimde erteleniyor; seçtiğiniz kalite ve çözünürlük korunuyor.");
    const auto helpers=ShaderOwned103::Status();
    ImGui::Text("Yardımcı kaynak tahsisi: ertelenen %llu | sahipliği belirsiz %llu",
        static_cast<unsigned long long>(helpers.allocationRefusals),
        static_cast<unsigned long long>(helpers.ownershipFailures));
    if(helpers.pressure)ImGui::TextWrapped("GPU kaynak takip alanı dolu. Etkilenen yeni işlem erteleniyor; bekleyen kaynaklar korunuyor.");
    const char* stageNames[]={"Sağlayıcı kapatma","Vendor SDK çağrısı","Fence bekleme","Sunum zinciri bırakma"};
    for(const auto& stage:Lemmylevni::Diagnostics::Stage103::ReadAll()){
        using namespace Lemmylevni::Diagnostics::Stage103;
        if(stage.phase==Phase::Unseen)continue;
        const char* phase=stage.phase==Phase::Running?"çalışıyor":stage.phase==Phase::Returned?"döndü":
            stage.phase==Phase::Exception?"istisna":"dönüş sonucu yok";
        ImGui::Text("%s: %s | %.3f ms",stageNames[static_cast<unsigned>(stage.kind)],phase,
            stage.phase==Phase::Running?stage.elapsedMs:stage.durationMs);
        ImGui::TextDisabled("%s | çağrı: %llu",stage.site.data(),stage.serial);
        if(stage.hasResult)ImGui::Text("Gerçek sonuç (%s): 0x%llX | %s",Name(stage.domain),stage.result,
            stage.success?"başarılı dönüş":"başarısız dönüş");
    }
}

// RenoDX's composition (RenoComposition.h): shared by the three runtimes, drawn in each one's Effect section.
static void RenoCompositionControls(Config* config, bool withIntensity = true)
{
    bool on = config->DlssNrRenoComposition.value_or_default();
    if (ImGui::Checkbox("RenoDX composition", &on))
        config->DlssNrRenoComposition = on;
    HelpMarker("Puts the network's change back on the game's own picture as a bounded gain, the way"
               "\nRenoDX's DLSS Neural Rendering add-on does, instead of taking the network's picture."
               "\nHighlights the network clipped keep their range, and near-black areas are left alone."
               "\nMost useful in HDR games. Off by default.");
    ImGui::BeginDisabled(!on);
    if (withIntensity)
    {
        float intensity = config->DlssNrRenoIntensity.value_or_default();
        if (ImGui::SliderFloat("Effect intensity", &intensity, 0.0f, 2.0f, "%.2f"))
            config->DlssNrRenoIntensity = intensity;
        HelpMarker("The weight of the network's change. 0 is the game's own picture, 1 the change as the"
                   "\nnetwork made it. Above 1 the brightness change is pushed further, still inside the"
                   "\nhighlight guard, and the colour change stays as it was.");
    }
    float guard = config->DlssNrRenoGuard.value_or_default();
    if (ImGui::SliderFloat("Highlight guard", &guard, 1.0f, 8.0f, "%.1fx"))
        config->DlssNrRenoGuard = guard;
    HelpMarker("The most the composition may brighten or darken a pixel, as a multiple of what it was."
               "\nOne number from the brightness, applied to the whole colour, so it bounds light without"
               "\ntouching hue. 2.0x by default; raise it only if bright areas look held back.");
    float colour = config->DlssNrRenoColour.value_or_default();
    if (ImGui::SliderFloat("Composition colour", &colour, 0.0f, 1.0f, "%.2f"))
        config->DlssNrRenoColour = colour;
    HelpMarker("1 carries the network's colour change; 0 keeps the game's own colour at the network's"
               "\nbrightness.");
    float clamp = config->DlssNrRenoChromaClamp.value_or_default();
    if (ImGui::SliderFloat("Colour limit", &clamp, 0.25f, 2.0f, "%.2f stops"))
        config->DlssNrRenoChromaClamp = clamp;
    HelpMarker("The largest colour change the composition lets through, in stops. The brightness change"
               "\nis held by the highlight guard.");
    bool pedestal = config->DlssNrRenoPedestal.value_or_default();
    if (ImGui::Checkbox("Remove black lift", &pedestal))
        config->DlssNrRenoPedestal = pedestal;
    HelpMarker("Takes off the brightening the network adds in near-black areas, so blacks stay black.");
    ImGui::EndDisabled();
}

// Person protection (NrPersonPartition, person/), drawn in the lmxxf and mochizuki pages: passes are the page's.
static void PersonProtectionControls(Config* config, UINT passes, bool finalOutputOnly = false)
{
    bool on = config->NrPersonPartition.value_or_default();
    if (ImGui::Checkbox("Person protection", &on))
    {
        config->NrPersonPartition = on;
        DlssNr::AmdBridge::InvalidateHistory();
    }
    if (finalOutputOnly)
        HelpMarker("Yükseltici öncesinde güncel kişi maskesi ile hareket ve derinlik kılavuzları gerekir. "
                   "Koruma, özgün kareyle Daniel’in son çıktısını kullanır. Ayrı person-model bileşeni gerekir.");
    else
        HelpMarker("Experimental. Finds people in the frame on the CPU, in a process of its own, and with two or more"
               "\npasses keeps the first pass's result on them; the rest of the frame takes every pass. With one pass"
               "\nonly the strength and detail below act. Needs the person-model folder beside OptiScaler (models"
               "\nand ONNX Runtime). Where the mask is missing, late or the game's motion and depth are unusable, the"
               "\nframe keeps NR as it is. Off by default.");
    if (!on)
        return;
    int model = std::clamp(config->NrPersonModel.value_or_default(), 0, 2);
    if (ImGui::Combo("Person model", &model, "PP-HumanSeg\0YOLO11n-seg\0YuNet (faces only)\0"))
    {
        config->NrPersonModel = model;
        DlssNr::AmdBridge::InvalidateHistory();
    }
    if (finalOutputOnly)
        HelpMarker("PP-HumanSeg ve YOLO11n-seg kişiyi, YuNet yüzü maskeler. Aynı anda tek model çalışır.");
    else
        HelpMarker("Only the chosen model runs. PP-HumanSeg (default) and YOLO11n-seg cover the whole body; YuNet"
               "\nkeeps a soft oval on each face it finds, so hair and clothes take every pass. Small, turned or"
               "\nhidden faces can be missed. CPU time per mask, measured on an 8-core desktop CPU: about 6 ms,"
               "\n40 ms and 2 ms. A change restarts the model.");
    if (model == 2)
    {
        const unsigned size = DlssNr::Person::Face::BoundedSize(config->NrFaceInputSize.value_or_default());
        int choice = size == 384 ? 1 : size == 416 ? 2 : size == 448 ? 3 : 0;
        static const char* sizes[] = { "320", "384", "416", "448" };
        if (ImGui::Combo("Face input size", &choice, sizes, 4))
        {
            config->NrFaceInputSize = choice == 1 ? 384 : choice == 2 ? 416 : choice == 3 ? 448 : 320;
            DlssNr::AmdBridge::InvalidateHistory();
        }
        HelpMarker("The size YuNet sees the whole frame at. Larger finds smaller faces and costs more CPU time."
                   "\n320 by default.");
    }
    const auto bounded = DlssNr::Person::Settings { config->NrPersonStrength.value_or_default(),
                                                    config->NrPersonDetailGain.value_or_default(),
                                                    config->NrPersonDebugMask.value_or_default() }
                             .Bounded();
    float strength = bounded.strength, detail = bounded.detail;
    if (ImGui::SliderFloat("Person strength", &strength, 0.0f, 1.0f, "%.2f"))
        config->NrPersonStrength = strength;
    if (finalOutputOnly)
        HelpMarker("Maskenin içinde 0 oyunun özgün görüntüsünü, 1 Daniel’in son çıktısını seçer.");
    else
        HelpMarker("How much of NR's change reaches the people in the mask: 1 the pass they keep, 0 the game's own"
               "\npicture there. Before the stabilizer and RenoDX's composition, which still act on the result.");
    if (ImGui::SliderFloat("Person detail", &detail, 0.0f, 1.0f, "%.2f"))
        config->NrPersonDetailGain = detail;
    HelpMarker("Lowers only the fine detail NR adds to people; its broader light and colour stay. 1 leaves it."
               "\nThe whole person mask, not skin or faces.");
    bool overlay = bounded.debugMask;
    if (ImGui::Checkbox("Show person mask", &overlay))
        config->NrPersonDebugMask = overlay;
    HelpMarker("Tints the mask green, to see what is found and how it follows motion. While on, the log gets a"
               "\nline about the masks every two seconds.");
    if (finalOutputOnly && strength == 1.f && detail == 1.f && !overlay)
        ImGui::TextWrapped("Kişi maskesinde koruma için güç veya ayrıntı değerini düşürün.");
    else if (!finalOutputOnly && passes < 2 && strength == 1.f && detail == 1.f && !overlay)
        ImGui::TextWrapped("One pass: lower the strength or the detail for the protection to do anything.");
    if (const auto status = DlssNr::AmdBridge::PersonStatus(); !status.empty())
        ImGui::TextDisabled("%s", status.c_str());
}

static void DrawFoveationControls(Config* config, bool daniel = false)
{
    int foveation = std::clamp(config->NrFoveation.value_or_default(), 0, 3);
    if (ImGui::Combo("Odaklı görüntü işleme##MochizukiFoveation", &foveation,
                     "Kapalı\0Hafif\0Dengeli\0Agresif\0"))
        config->NrFoveation = foveation;
    HelpMarker("Merkezdeki ayrıntıyı koruyarak çevredeki ağ örneklerini azaltır. Varsayılan Kapalıdır."
               "\nDesteklenmeyen çalışma yollarında uygulanmaz. Çözünürlük ve profil değişiminde geçmiş yeniden kurulur."
               "\nHız kazancı ve görüntü kalitesi gerçek oyunda ölçülmeden doğrulanmış sayılmaz.");
    if (foveation != 0)
    {
        const auto report = DlssNr::AmdBridge::FoveationReport();
        const double age = Util::MillisecondsNow() - report.atMs;
        if (!report.context || report.selectedProfile != foveation || age < 0 || age > 2000)
            ImGui::TextWrapped("Odaklı görüntü işleme: güncel kayıt doğrulanamadı.");
        else if (!report.pathSupported)
            ImGui::TextWrapped("Odaklı görüntü işleme: bu çalışma yolu desteklenmiyor; özgün görüntü yolu korunuyor.");
        else if (report.ReductionRecorded())
        {
            ImGui::Text(daniel ? "Kaydedilen taşıyıcı girişi: %u×%u; tam görüntü: %u×%u"
                               : "Kaydedilen ağ girişi: %u×%u; tam görüntü: %u×%u",
                        report.pass.grid.workWidth, report.pass.grid.workHeight,
                        report.pass.grid.width, report.pass.grid.height);
            if (daniel)
                ImGui::TextWrapped("Küçük girişte host çıktısı ve tam boyuta geri açma kaydedildi.");
            else ImGui::TextWrapped("Küçültülmüş ağ ve görüntünün geri açılması kaydedildi. GPU tamamlanması, hız kazancı ve görüntü kalitesi ayrıca doğrulanmalıdır.");
        }
        else if (report.pass.reason == AmdPreSr::Foveation::Reason::WaitingForGpu)
            ImGui::TextWrapped("Odaklı görüntü işleme: önceki GPU işi bekleniyor; bu karede güvenli geçiş uygulanıyor.");
        else if (report.pass.reason == AmdPreSr::Foveation::Reason::Failed ||
                 report.pass.reason == AmdPreSr::Foveation::Reason::UnprovenOwnership)
            ImGui::TextWrapped("Odaklı görüntü işleme: kaynak veya gönderim doğrulanamadı; güvenli geçiş uygulanıyor.");
        else
            ImGui::TextWrapped("Odaklı görüntü işleme: küçültülmüş ağ kaydı henüz doğrulanamadı.");
    }
}

static void DrawColourGuardControls(Config* config)
{
    bool colourGuard=config->NrColourGuard.value_or_default();
    if(ImGui::Checkbox("NR tonunu koru##NrColourGuard",&colourGuard))config->NrColourGuard=colourGuard;
    HelpMarker("Kaynak ve NR renklerini aynı karede karşılaştırır. Kararlı sahnelerden otomatik renk referansları öğrenir;"
               " kamera yönüyle değişen ortak mavi/sarı kaymayı sınırlar. NR parlaklığını ve referanstaki renk tonunu korur."
               " Yeterli kanıt yoksa düzeltme yapmaz. Yalnızca doğrulanmış SDR Present yollarında çalışır; HDR'de etkisizdir.");
    ImGui::BeginDisabled(!colourGuard);
    bool manualColour=config->NrColourGuardManualLock.value_or_default();
    if(ImGui::Checkbox("Seçtiğim tonu kilitle##NrColourGuardManual",&manualColour)){
        config->NrColourGuardManualLock=manualColour;
        AmdPreSr::NrColourGuard::PublishedStatus.store(AmdPreSr::NrColourGuard::Status::NeedReference);
    }
    HelpMarker("Manuel kilit açıkken otomatik referans öğrenilmez ve seçtiğiniz ton başka bir sahneyle değiştirilmez."
               " Eşleşmeyen sahnelerde düzeltme bekler; seçtiğiniz referans korunur."
               " Model, ayar, çözünürlük değişimi, kaynak/geçmiş sıfırlaması veya geçici NR kesintisinden sonra yeniden seçmeniz gerekebilir."
               " Oyun yeniden açıldığında referansı tekrar seçin.");
    float colourLimit=manualColour?config->NrColourGuardManualLimit.value_or_default():config->NrColourGuardLimit.value_or_default();
    if(ImGui::SliderFloat("Renk düzeltme sınırı##NrColourGuardLimit",&colourLimit,.25f,2.f,"%.2f durak",ImGuiSliderFlags_AlwaysClamp))
    {if(manualColour)config->NrColourGuardManualLimit=colourLimit;else config->NrColourGuardLimit=colourLimit;}
    float fidelity=config->NrChromaFidelity.value_or_default();
    if(ImGui::SliderFloat("Renk sadakati##NrChromaFidelity114",&fidelity,0.f,1.f,"%.2f",ImGuiSliderFlags_AlwaysClamp))
        config->NrChromaFidelity=fidelity;
    HelpMarker("0: NR'nin renkleri olduğu gibi. 1: renk tonu ve doygunluk oyunun orijinalinden, ışık ve ayrıntı NR'den."
               " Yüzlerin ve renklerin NR ile değişmesini sınırlar. Yalnız NR renk koruması açıkken etkilidir.");
    if(ImGui::Button("NR tonunu seç ve kilitle##NrColourGuardCapture")){
        config->NrColourGuardManualLock=true;manualColour=true;
        AmdPreSr::NrColourGuard::RequestCapture();
    }
    HelpMarker("Renk koruması ve LUT öncesindeki NR çıkışını manuel referans yapar. Yeniden seçim o anki NR tonunu yeni hedef yapar."
               " Manuel düzeltme sınırı başlangıçta 2 duraktır; otomatik ayarınız ayrı korunur."
               " Siyah, tek renkli veya yetersiz sahne reddedilirse mevcut manuel referans korunur."
               " Renk eşleşmesi, parlaklık ve taşma korumaları güç artırıldığında da çalışır.");
    using ColourStatus=AmdPreSr::NrColourGuard::Status;
    using ColourGate=AmdPreSr::NrColourGuard::Gate;
    const auto colourGate=AmdPreSr::NrColourGuard::MenuGate(
        AmdPreSr::NrColourGuard::PublishedGate.load(),AmdPreSr::NrColourGuard::PublishedGateAt.load(),
        GetTickCount64(),config->DlssNrEnabled.value_or_default(),
        Backend::ActiveKindFromConfig()==Backend::Kind::Daniel || config->MochizukiApplyModel.value_or_default());
    const auto colourStatus=AmdPreSr::NrColourGuard::PublishedStatus.load();
    const char* colourText=!colourGuard?"Renk koruması şu anda kapalı.":
        !config->DlssNrEnabled.value_or_default()?"Seçenek açık; NR kapalı olduğu için renk koruması uygulanmıyor.":
        colourGate==ColourGate::ModelNotApplied?"Seçenek açık; NR modelinin görüntüye uygulanması kapalı.":
        colourGate==ColourGate::ColourInactive?"Seçenek açık; mevcut NR işi renk katkısı üretmiyor. Renk koruması uygulanmıyor.":
        colourGate==ColourGate::UnverifiedColour?"Seçenek açık; NR motoru bu işin renk katkısını doğrulayamıyor.":
        colourGate==ColourGate::Unsupported?"Bu görüntü yolu veya renk kodlaması desteklenmiyor.":
        colourGate==ColourGate::WaitingForPublicOutput?"Seçenek açık; Daniel motorundan güncel görüntü bekleniyor.":
        colourGate==ColourGate::WaitingForModel||colourGate==ColourGate::Off?"Seçenek açık; güncel ve doğrulanmış NR işi bekleniyor.":
        colourStatus==ColourStatus::Ready?(manualColour?"Manuel ton kilitli; yalnızca güvenilir renk eşleşmelerinde uygulanır.":"Referans hazır; yalnızca güvenilir eşleşmelerde uygulanır."):
        colourStatus==ColourStatus::Requested?"Referans isteği GPU sonucunu bekliyor.":
        colourStatus==ColourStatus::Rejected?(manualColour?"Seçim reddedildi; varsa önceki manuel ton korundu. Farklı bir görüntüde tekrar seçin.":"Bu referans için kanıt yetersiz; otomatik öğrenme sürüyor."):
        colourStatus==ColourStatus::Unsupported?"Bu görüntü yolu veya renk kodlaması desteklenmiyor.":
        colourStatus==ColourStatus::Failed?"Renk koruması kullanılamadı; NR görüntüsü korunuyor.":
        colourStatus==ColourStatus::Off?"Renk koruması şu anda kapalı.":
        manualColour?"Manuel referans bekleniyor; beğendiğiniz görüntüde tonu seçin.":"Kararlı ve çeşitli renkler bekleniyor; otomatik öğrenme sürüyor.";
    ImGui::TextWrapped("%s",colourText);
    ImGui::EndDisabled();
}

static void DrawSourceDetailControls(Config* config, bool daniel = false)
{
    bool sourceDetail = config->NrSourceDetail.value_or_default();
    if (ImGui::Checkbox("Kaynak ayrıntısını koru##NrSourceDetail", &sourceDetail))
        config->NrSourceDetail = sourceDetail;
    HelpMarker("Modelin ince parlaklık ayrıntısı kaynak kareyle çeliştiğinde onu kaynağa yaklaştırır;"
               " modelin renk oranlarını korur ve genel tonunu esas alır. Cilt algılamaz ve önceki kareleri kullanmaz.");
    ImGui::BeginDisabled(!sourceDetail);
    float sourceDetailStrength = config->NrSourceDetailStrength.value_or_default();
    if (ImGui::SliderFloat("Kaynak ayrıntısı koruma gücü##NrSourceDetailStrength", &sourceDetailStrength,
                           0.0f, 1.0f, "%.2f", ImGuiSliderFlags_AlwaysClamp))
        config->NrSourceDetailStrength = sourceDetailStrength;
    HelpMarker("0 düzeltme yapmaz; 1 izin verilen en güçlü düzeltmedir. Varsayılan güç 0,75'tir."
               " Kaynaktaki gürültü ve tırtıklı kenarlar da korunabilir.");
    ImGui::EndDisabled();
    if (daniel)
        ImGui::TextWrapped("SDR olduğu doğrulanan D3D12 son görüntü ve desteklenen D3D9/D3D11 köprülerinde kullanılabilir. "
                           "Yükseltici öncesi ve HDR görüntülerde uygulanmaz.");
    else ImGui::TextWrapped("Yalnızca SDR olduğu doğrulanan yerel D3D12 son görüntü (Present) yolunu destekler."
                       " HDR'de, diğer API'lerde ve yükseltici öncesi/sonrası NR yollarında etkisizdir."
                       " Çalışma modunu değiştirmez; ilgili son görüntü yolu ayrıca açık olmalıdır.");
}

// mochizuki's RenoDX stage (backend/MochizukiRenoKeys.inc): RenoDX's own settings, drawn a group at a time where the
// page puts them. Passes, resolution and encoding rebuild the network, so they commit when the control is released;
// the rest apply on the next frame.
static bool RenoChoice(std::string_view key, const char* label, int* v, int lo, int hi)
{
    if (key.ends_with("Style"))
        return ImGui::Combo(label, v, "Standard\0Natural\0Cinematic\0");
    static const std::pair<std::string_view, const char*> combos[] = {
        { "MochizukiRenoTransferMode", "Bounded ratio\0Consistent\0" },
        { "MochizukiRenoDetailStability", "Auto\0Off\0Always\0" },
        { "MochizukiRenoLookUpsample", "Auto\0Edge-aware\0Classic\0Area input\0" },
        { "MochizukiRenoLookStabilize", "Off\0Static\0Motion\0" },
        { "MochizukiRenoSdrBlackRestore", "Auto\0Every block\0Smooth\0" },
        { "MochizukiRenoDisplayPedestal", "Auto\0Always\0Smooth\0" },
        { "MochizukiRenoCodecMode", "Classic\0Anchored\0Auto\0Display\0" },
        { "MochizukiRenoSourceEncoding", "From the format\0SDR\0Linear\0PQ\0" },
        { "MochizukiRenoFeedMode", "Auto\0Content meter\0Game exposure\0" },
        { "MochizukiRenoNormGovernor", "Off\0Slew\0Stable\0" },
    };
    for (const auto& [name, items] : combos)
        if (key == name)
            return ImGui::Combo(label, v, items);
    // The pass count: released, not dragged, since every count rebuilds the network.
    static std::unordered_map<ImGuiID, int> editing;
    const ImGuiID id = ImGui::GetID(label);
    int shown = editing.contains(id) ? editing[id] : *v;
    ImGui::SliderInt(label, &shown, lo, hi);
    if (ImGui::IsItemActive())
        editing[id] = shown;
    if (!ImGui::IsItemDeactivatedAfterEdit())
        return false;
    editing.erase(id);
    *v = shown;
    return true;
}

// The settings of one MochizukiRenoKeys.inc group, or the key `only` alone; `skip` leaves one key out.
static void MochizukiRenoGroup(Config* config, int wanted, std::string_view only = {}, std::string_view skip = {})
{
    const bool unlock = config->MochizukiRenoUnlockPasses.value_or_default();
    const auto shown = [&](std::string_view key, int group)
    {
        return key != "MochizukiRenoUnlockPasses" &&
               (only.empty() ? group == wanted && key != skip : key == only);
    };
    const auto rebuilds = [](std::string_view key)
    { return key == "MochizukiRenoResolutionScale" || key == "MochizukiRenoLinearUnitNits"; };
#define MZR_F(name, def, lo, hi, group, label, member, help)                                                           \
    if (shown(#name, group))                                                                                           \
    {                                                                                                                  \
        if (rebuilds(#name))                                                                                           \
            DeferredSlider(label, &config->name, lo, hi, def);                                                         \
        else if (float v = config->name.value_or_default(); ImGui::SliderFloat(label, &v, lo, hi, "%.2f"))             \
            config->name = v;                                                                                          \
        HelpMarker(help);                                                                                              \
    }
#define MZR_U(name, def, lo, hi, group, label, member, help)                                                           \
    if (shown(#name, group))                                                                                           \
    {                                                                                                                  \
        const bool passCount = std::string_view(#name) == "MochizukiRenoPasses";                                    \
        const auto configured = config->name.value_or_default();                                                    \
        const int top = passCount ? 4 : hi;                                                                         \
        if (passCount && unlock && configured > 4)                                                                  \
            ImGui::TextColored(ImVec4(1.f, 0.8f, 0.f, 1.f), "INI'de %u geçiş ayarlı", configured);                  \
        int v = int(std::min(configured, uint32_t(top)));                                                           \
        if (RenoChoice(#name, label, &v, lo, top))                                                                     \
            config->name = uint32_t(std::clamp(v, int(lo), top));                                                      \
        HelpMarker(help);                                                                                              \
    }
#define MZR_B(name, def, lo, hi, group, label, member, help)                                                           \
    if (shown(#name, group))                                                                                           \
    {                                                                                                                  \
        if (bool v = config->name.value_or_default(); ImGui::Checkbox(label, &v))                                      \
            config->name = v;                                                                                          \
        HelpMarker(help);                                                                                              \
    }
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    // Locked again, the stack goes back to RenoDX's own four passes at most.
    if (!config->MochizukiRenoUnlockPasses.value_or_default() && config->MochizukiRenoPasses.value_or_default() > 4)
        config->MochizukiRenoPasses = 4u;
}

// A group in a tree node of its own, closed until opened.
static void MochizukiRenoTree(Config* config, const char* title, int group, const char* note = nullptr)
{
    if (!ImGui::TreeNode(title))
        return;
    MochizukiRenoGroup(config, group);
    if (note)
        ImGui::TextWrapped("%s", note);
    ImGui::TreePop();
}

// Back to the default: the key is unset, so Save Settings drops it from the INI.
template <class... Option> static void Unset(Option&... opts)
{
    ((opts = std::optional<typename Option::value_type> {}), ...);
}

static void UnsetReno(Config* c)
{
    Unset(c->DlssNrRenoComposition, c->DlssNrRenoIntensity, c->DlssNrRenoGuard, c->DlssNrRenoColour,
          c->DlssNrRenoChromaClamp, c->DlssNrRenoPedestal);
}

static void UnsetPerson(Config* c)
{
    Unset(c->NrPersonPartition, c->NrPersonModel, c->NrFaceInputSize, c->NrPersonStrength, c->NrPersonDetailGain,
          c->NrPersonDebugMask);
}

// Every control a runtime's page shows, except where NR runs (Enable, NR without upscaling, the placement before or
// after SR and RR, the runtime choice), what needs a restart (MochizukiAco) and the exposure anchors captured in
// this game.


// The mochizuki runtime's network, for its page: 1 the RX 7000 one (RDNA3: FP16 matrices, compiled by the driver), 2
// the same from ACO's gfx11 code, 0 the FP8 one or no session. `off`: why the RX 7000 network stays off, when the
// runtime said so (its self-check failed: the status carries the reason, "[unsupported] ..." at the start).
static uint32_t MochizukiNetwork(std::string& off)
{
    static constexpr std::string_view kOff = "RDNA3 network off: ", kNoNr = " (NO NR)";
    const std::string status = DlssNr::AmdBridge::Status();
    if (const size_t at = status.find(kOff); at != std::string::npos)
    {
        off = status.substr(at + kOff.size());
        if (off.ends_with(kNoNr))
            off.resize(off.size() - kNoNr.size());
    }
    MochizukiNrInfo info {};
    return DlssNr::Backend::LmxxfBackend::MochizukiInfo(info) &&
                   info.struct_size >= offsetof(MochizukiNrInfo, network) + sizeof info.network
               ? info.network
               : 0;
}

static void ResetMochizuki(Config* c)
{
    // The keys the page no longer shows (no effect in the RenoDX stage) go back to their defaults too.
    c->SetNrAssetOriginal(std::nullopt);
    Unset(c->MochizukiHistoryStrength, c->MochizukiStabilizerStrength, c->MochizukiStabilizerThreshold,
          c->MochizukiCascadeDetail, c->MochizukiAntiHalo,
          c->MochizukiJitterHistory, c->MochizukiAntiHaloStrength, c->MochizukiPassEstimate, c->MochizukiApplyModel,
          c->MochizukiUseDepth, c->MochizukiDynamicResolution, c->MochizukiPreprocess, c->MochizukiPreprocessExposure,
          c->MochizukiPreprocessBias, c->MochizukiPreprocessCurve, c->MochizukiPreprocessContrast,
          c->MochizukiPreprocessSaturation, c->MochizukiLayerMode, c->MochizukiNoiseEveryFrame,
          c->MochizukiStyleGrade, c->NrFoveation, c->NrSourceDetail, c->NrSourceDetailStrength, c->NrColourGuard, c->NrColourGuardLimit);
#define MZR_F(name, def, lo, hi, group, label, member, help) Unset(c->name);
#define MZR_U MZR_F
#define MZR_B MZR_F
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    UnsetPerson(c);
    // Unset, it would fall back to LmxxfTemporal; its default is on.
    c->MochizukiTemporal = true;
}



// Beside the runtime's name, asked once more before it acts.
template <class Reset> static void ResetAllButton(const char* runtime, Config* config, Reset reset)
{
    static bool saveFailed = false;
    ImGui::SameLine();
    if (ImGui::SmallButton("Reset page"))
    {
        saveFailed = false;
        ImGui::OpenPopup("Reset all##nr");
    }
    if (ImGui::BeginPopup("Reset all##nr"))
    {
        ImGui::Text("Put every %s setting on this page back to its default?", runtime);
        ImGui::TextDisabled("Save Settings keeps it for the next start.");
        if (ImGui::Button("Reset"))
        {
            bool saved = true;
            if constexpr (std::is_same_v<decltype(reset(config)), bool>) saved = reset(config);
            else reset(config);
            saveFailed = !saved;
            if (saved) ImGui::CloseCurrentPopup();
        }
        ImGui::SameLine();
        if (ImGui::Button("Cancel"))
            ImGui::CloseCurrentPopup();
        if (saveFailed)
            ImGui::TextColored(ImVec4(1, .5f, .3f, 1), "Could not save runtime settings. Host settings were not reset.");
        ImGui::EndPopup();
    }
}

static std::optional<DanielRuntime::Shared::NrSettings> danielFailedSettings;
static std::optional<DanielRuntime::Shared::NrSettings> danielUnfinishedSettings;

void CommitPendingDanielNrSettings()
{
    // Hiding the panel ends an active edit even without another ImGui frame.
    // Consume only that edit; ordinary hidden frames and failed requests must
    // not cause repeated writes. The visible panel owns explicit retries.
    if (!danielUnfinishedSettings) return;
    const auto requested = *danielUnfinishedSettings;
    danielUnfinishedSettings.reset();
    if (danielFailedSettings == requested) return;
    if (DanielRuntime::RequestNrSettings(requested)) danielFailedSettings.reset();
    else danielFailedSettings = requested;
}

void RenderMenu(Config* config, float menuResScale)
{

    // DLSS Neural Rendering -----------------------------
    ImGui::Spacing();
    // Open from the start: it is the whole of the Neural tab.
    if (auto ch = ScopedCollapsingHeader("DLSS Neural Rendering", ImGuiTreeNodeFlags_DefaultOpen); ch.IsHeaderOpen())
    {
        ScopedIndent indent {};
        ImGui::Spacing();
        if (Lemmylevni::NoUpscalerHint::Active()) // 1.1.6 G5
        {
            ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(1.f, 0.8f, 0.f, 1.f));
            ImGui::TextWrapped("%s", Lemmylevni::NoUpscalerHint::Text);
            ImGui::PopStyleColor();
        }

        DrawFrameLifecycle103();
        LemmylevniControls::ObserveStorageRoots observedRoots;

        static auto* assetCheck=new Backend::NrAssetCheck;
        assetCheck->Tick(GetTickCount64());
        Backend::EngineMenu::Draw(Backend::ObservedSelection(),Backend::RequestedSelection().kind,
            config->NrEngineSwitchSupported(),[] { return Backend::NrAssetCheck::Picker(); },
            [] { assetCheck->Click(); },[&](Backend::Kind next,bool available){config->QueueNrEngine(next,available);});
        ImGui::Separator();

        // Keep new official controls discoverable even when Mochi assets are missing or
        // its owner is still preparing. Daniel's page and selection remain independent.
        const bool mochiSelected=Backend::ParseKind(config->NrBackend.value_or_default())==Backend::Kind::Mochizuki;
        auto menuSettings=(mochiSelected || Backend::ActiveKindFromConfig()==Backend::Kind::Mochizuki)?LemmylevniControls::ObserveMenuSettings():nullptr;
        if(mochiSelected && !menuSettings)ImGui::TextDisabled("Mochi ayarları bekleniyor.");
        const bool officialControlsOwn=mochiSelected && (!menuSettings || LemmylevniControls::DrawNativeSettings(menuSettings->route,&menuSettings->document));

        if (Backend::ActiveKindFromConfig() == Backend::Kind::Daniel ||
            Backend::ParseKind(config->NrBackend.value_or_default()) == Backend::Kind::Daniel)
        {
            ImGui::TextDisabled("Daniel NR · NeuralHub 0.10");
            ImGui::TextWrapped("%s", DanielRuntime::NrStatus().c_str());
            const auto current = DanielRuntime::Shared::FromConfig(*config);
            int model = current.model == "HT" ? 1 : current.model == "CC" ? 2 : 0;
            const char* models[] = {"Otomatik", "HT · Classic (eski ağ)", "CC · Small (yeni ağ)"};
            if (ImGui::Combo("Daniel modeli", &model, models, IM_ARRAYSIZE(models)))
                config->DanielNrModel = std::string(model == 1 ? "HT" : model == 2 ? "CC" : "Auto");
            bool editing = ImGui::IsItemActive();
            const auto& quality = current.quality;
            int selectedQuality = quality == "reference" ? 0 : quality == "superfast" ? 2 : 1;
            const char* qualities[] = {"Referans", "Hızlı", "Çok hızlı"};
            if (ImGui::Combo("Daniel hesaplama kalitesi", &selectedQuality, qualities, IM_ARRAYSIZE(qualities)))
                config->DanielNrQuality = std::string(selectedQuality == 0 ? "reference" : selectedQuality == 2 ? "superfast" : "fast");
            editing |= ImGui::IsItemActive();
            int passes = static_cast<int>(std::clamp(config->DanielNrPasses.value_or_default(), 1u, 3u));
            if (ImGui::SliderInt("Daniel geçiş sayısı", &passes, 1, 3))
                config->DanielNrPasses = static_cast<uint32_t>(passes);
            ImGui::SetItemTooltip("Normal ağ geçişi tercihi. Hızlı kuvvet 1 üzerindeyken saklanır, hızlı filtre kapanınca geri gelir.");
            editing |= ImGui::IsItemActive();
            bool fast = current.fast;
            if (ImGui::Checkbox("Daniel hızlı geçişler", &fast)) config->DanielNrFastEnabled = fast;
            editing |= ImGui::IsItemActive();
            float strength = current.strength;
            if (ImGui::SliderFloat("Daniel hızlı geçiş kuvveti", &strength, 1.f, 8.f, "%.2f", ImGuiSliderFlags_AlwaysClamp))
                config->DanielNrFastStrength = strength;
            editing |= ImGui::IsItemActive();
            ImGui::SetItemTooltip("Hızlı geçişler açıkken 1 üzerindeki kuvvet, Daniel'dan tek ağ geçişi ister. "
                                  "Ek GPU filtresi sonraki geçişlerin görünümünü yaklaşık üretir.");
            float structure = current.structure;
            float tone = current.tone;
            if (ImGui::SliderFloat("Daniel yapı yoğunluğu", &structure, 0.f, 2.f, "%.2f"))
                config->DanielNrStructure = structure;
            editing |= ImGui::IsItemActive();
            if (ImGui::SliderFloat("Daniel ton yoğunluğu", &tone, 0.f, 2.f, "%.2f"))
                config->DanielNrTone = tone;
            editing |= ImGui::IsItemActive();
            const auto requestedSettings = DanielRuntime::Shared::FromConfig(*config);
            const auto writtenSettings = DanielRuntime::RequestedOrWrittenNrSettings();
            if (writtenSettings)
            {
                // A failed readback can leave the file's contents uncertain.
                // Returning to the last successful values is therefore also a
                // delivery request, even when the snapshots compare equal.
                const bool pending = *writtenSettings != requestedSettings || danielFailedSettings.has_value();
                if (pending && editing) danielUnfinishedSettings = requestedSettings;
                else danielUnfinishedSettings.reset();
                bool retry = false;
                if (pending && danielFailedSettings == requestedSettings)
                    retry = ImGui::Button("Daniel ayarlarını yeniden ilet");
                // A release frame need not report a new Slider value. Compare
                // the completed request instead, without any I/O while dragging
                // or on unchanged redraws. A failed request retries only on an
                // explicit action or a different value.
                if (pending && !editing && (danielFailedSettings != requestedSettings || retry))
                {
                    if (DanielRuntime::RequestNrSettings(requestedSettings)) danielFailedSettings.reset();
                    else danielFailedSettings = requestedSettings;
                }
                ImGui::TextWrapped("%s", DanielRuntime::NrSettingsStatus().c_str());
                ImGui::TextWrapped("Sürgüyü bıraktığınızda veya menüyü kapattığınızda değişiklik oyun içinde iletilir. Kalite değişiminde yeni ayar hazırlanırken NR geçici olarak durabilir. Ayarları Kaydet, tercihleri sonraki açılışa saklar.");
            }
            else
                ImGui::TextWrapped("Daniel NR bu oturumda hazır değil. Bu tercihler kaydedilip Daniel NR ile yeni bir oyun oturumu başlatılınca kullanılır.");
            ImGui::Separator();
        }

        if (State::Instance().currentFeature == nullptr)
        {
            // This edits requests only. Provider/swapchain ownership remains in
            // the existing initialization path and is never changed on the UI thread.
            using namespace LegacyModes;
            auto& state = State::Instance();
            static bool restartPending = false;
            const bool configuredXe = config->FGInput.value_or_default() == FGInput::Upscaler &&
                                      config->FGOutput.value_or_default() == FGOutput::XeFG;
            const int selected = Selected(config->DlssNrEnabled.value_or_default(),
                                          config->IsFGEnabled(), configuredXe);
            const char* modes[] = { "Yalnız sinir ağıyla görüntü işleme", "Yalnız XeMFG", "Sinir ağıyla görüntü işleme + XeMFG" };
            if (ImGui::BeginCombo("Eski oyun çalışma modu", selected >= 0 ? modes[selected] : "Özel ayarlar / kapalı"))
            {
                for (int i=0;i<3;++i)
                {
                    if (!ImGui::Selectable(modes[i], selected == i)) continue;
                    const Live live {false, config->DlssNrPresent.value_or_default(),
                        state.activeFgInput == FGInput::Upscaler && state.activeFgOutput == FGOutput::XeFG,
                        state.externalFrameGeneration};
                    const auto plan = PlanFor(static_cast<Mode>(i), live);
                    if (!plan.allowed) continue;
                    config->DlssNrEnabled = plan.nr;
                    config->PublishNrIdlePolicy();
                    config->FGEnabled = plan.mfg;
                    config->DlssNrPresent = plan.frontend;
                    config->ExternalFrameGeneration = false;
                    if (plan.mfg) {
                        config->FGInput = FGInput::Upscaler;
                        config->FGOutput = FGOutput::XeFG;
                        state.fgChanged = true;
                    }
                    restartPending = restartPending || plan.restart;
                    state.fgSettingsChanged = state.fgSettingsChanged || plan.restart;
                }
                ImGui::EndCombo();
            }
            HelpMarker("Yükselticisiz oyunlar için bağımsız NR ve XeMFG isteklerini ayarlar."
                       "\nYalnız XeMFG modunda NR kapalı kalır; hareket tahmini için ortak görüntü yolu açık tutulur."
                       "\nSeçim, motorun veya kare üretiminin başarıyla çalıştığı anlamına gelmez. Destek ve gerçek üretim telemetride ayrıca doğrulanır.");
            if (restartPending)
                ImGui::TextWrapped("Sağlayıcı veya görüntü sunum yolu değişiyor. Ayarları Kaydet seçeneğini kullanın ve oyunu yeniden başlatın.");
        }
        else
            ImGui::TextWrapped("Eski oyun çalışma modları yalnız yükselticisiz oyunlarda kullanılabilir. Bu oyunun NR ve kare üretimi ayarları ayrı yönetilir.");

        bool enabled = config->DlssNrEnabled.value_or_default();
        if (ImGui::Checkbox("Enable NR", &enabled)) {
            config->DlssNrEnabled = enabled;
            config->PublishNrIdlePolicy();
        }

        // The same binding as Neural Rendering in Keybinds, with a state and ID of its own.
        ImGui::SameLine(0.0f, 16.0f * menuResScale);
        MenuCommon::RenderKeybind("Toggle key##DlssNrMenu", 16, config->DlssNrToggleKey);
        if (!enabled)
            if (const auto note = DlssNr::AmdBridge::StandDownNote(); !note.empty())
            {
                ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(1.f, .45f, .35f, 1.f));
                ImGui::TextWrapped("%s", note.c_str());
                ImGui::PopStyleColor();
            }

        bool present = config->DlssNrPresent.value_or_default();
        if (ImGui::Checkbox("NR without upscaling (D3D9/D3D11/D3D12/Vulkan/OpenGL)", &present))
            config->DlssNrPresent = present;
        HelpMarker("Runs NR on the D3D9, D3D11, D3D12, Vulkan or OpenGL frame when the game has no upscaler."
                   "\nUses the selected NR engine's supported D3D12 route. The HUD is included."
                   "\nThe selected motion engine estimates guides. D3D11 uses a bound shader-readable depth buffer when available."
                   "\nVulkan shares the image with D3D12 when the driver permits; otherwise host readback adds latency."
                   "\nA classic D3D9 device copies each frame through system memory; D3D9Ex shares it with D3D12."
                   "\nOpenGL needs OptiScaler installed as opengl32.dll and shares the back buffer with D3D12."
                   "\nScene cuts reset history; the runtime noise seed is fixed on supported versions.");
        if (present && !DlssNr::Backend::PresentRuntimeSupported())
            ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "%s",
                               "Bu oturumda desteklenen bir NR motoru seçilmedi; sinir ağıyla görüntü işleme kapalı.");
        if (present && State::Instance().currentFeature != nullptr)
            ImGui::TextColored(
                ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "%s",
                "This game has an upscaler, and NR runs inside it. NR without upscaling still sets XeFG's"
                "\nmotion vector options for frame generation; turn it off for this game.");
        if (present) {
            bool latency = config->LegacyLowLatency.value_or_default();
            if (ImGui::Checkbox("Source-frame low latency (experimental)", &latency)) config->LegacyLowLatency=latency;
            HelpMarker("For no-upscaler XeMFG on the standard DirectX 9/11/12 presentation routes: sends approximate source-frame timing to the selected latency output."
                       "\nAuto uses XeLL. The Framerate page can select a supported Anti-Lag 2 or Reflex output."
                       "\nSleeps after Present; uses the same frame IDs for XeMFG resources and presents. On native routes this precedes the next game frame."
                       "\n32-bit bridged games retain their configured pipeline. With Pipelined=true the next game frame overlaps host work, so host sleep cannot pace that frame's input."
                       "\nPipelined=false waits for the full host Present and sleep at each handoff, which can reduce throughput."
                       "\nOpenGL/Vulkan child presenters are not supported. Switching to a game SDK input requires a game restart.\nEngine input sampling is not available, so this cannot remove all input lag."
                       "\nNo measured latency reduction is claimed. LatencyFlex with XeMFG remains unsupported.");
            int engine = config->LegacyFlowEngine.value_or_default() == 1 ? 1 : 0;
            const char* engines[] = { "FidelityFX (classic)", "F5 motion (experimental)" };
            if (ImGui::Combo("Motion engine", &engine, engines, 2)) config->LegacyFlowEngine = uint32_t(engine);
            HelpMarker("Motion guides for games without an upscaler. F5 uses camera-aware, edge-aware matching."
                       "\nFeeds the existing NR and XeMFG route at full output resolution. Changing it resets history."
                       "\nExperimental: GPU cost and ghosting improvement have not been measured in this build."
                       "\nApplies to motion across the whole image.");
            if (engine == 1) {
                bool camera=config->LegacyFlowCamera.value_or_default();
                if (ImGui::Checkbox("Camera motion support", &camera)) config->LegacyFlowCamera=camera;
                HelpMarker("Uses a camera-motion estimate where local matching has little detail. Independent objects still use local motion.");
                bool edges=config->LegacyFlowEdges.value_or_default();
                if (ImGui::Checkbox("Protect motion edges", &edges)) config->LegacyFlowEdges=edges;
                HelpMarker("Weights nearby pixels by appearance and, when available, real depth. Helps keep foreground and background motion apart.");
                bool still=config->LegacyFlowStillHud.value_or_default();
                if (ImGui::Checkbox("Protect still HUD", &still)) config->LegacyFlowStillHud=still;
                HelpMarker("After eight unchanged frames, the camera estimate needs stronger evidence to move a still region. This is not a semantic HUD mask.");
                bool exposureGuard=config->NrExposureGuard.value_or_default();
                if(ImGui::Checkbox("Pozlama değişimini yerel sis/dumandan ayır##NrExposure136",&exposureGuard))config->NrExposureGuard=exposureGuard;
                HelpMarker("Varsayılan kapalıdır. Dokuz bölgeden en az sekizi hafif parlaklık değişiminde uyuşursa yerel geçmiş kontrolü pozlamayı telafi eder. Ani parlama, örtülme ve tutarsız hareket reddedilmeye devam eder. Bu bir duman tanıma modeli değildir; bütün ekranı kaplayan dumanla pozlama her zaman ayırt edilemez.");
                bool background=config->LegacyFlowBackground.value_or_default();
                if (ImGui::Checkbox("Recover uncovered background", &background)) config->LegacyFlowBackground=background;
                HelpMarker("Uses real depth from two frames to give newly revealed background its surface's motion. Has no effect with synthetic depth."
                           "\nUses the existing XeFG inverted-depth setting; an incorrect depth convention can worsen results.");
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
                bool autoFfx=config->F5AutoFfxPercent.value_or_default()>0;
                if(ImGui::Checkbox("F5 çok reddederse FidelityFX'e geç (deneysel)##F5AutoFfx115",&autoFfx))
                    config->F5AutoFfxPercent=autoFfx?30:0;
                if(autoFfx){
                    int autoPercent=config->F5AutoFfxPercent.value_or_default();
                    if(ImGui::SliderInt("Geçiş eşiği##F5AutoFfxPercent115",&autoPercent,10,90,"%%%d",ImGuiSliderFlags_AlwaysClamp))
                        config->F5AutoFfxPercent=autoPercent;
                }
                HelpMarker("Varsayılan kapalı. Açıkken art arda üç pencerede (her biri 240 F5 kararı) kararların bu oranı veya fazlası"
                           " gerçek düşük güven yüzünden MFG kılavuzu alamazsa hareket motoru bu oyun oturumu için FidelityFX'e geçer."
                           " Sıfırlamadan sonraki 120 karar, derinliğin olmadığı ve kılavuzun hazırlanamadığı kararlar sayılmaz."
                           "\nGeçişte FG geçmişi bir kez sıfırlanır. Seçeneği kapatıp açmak veya hareket motorunu değiştirmek F5'e döndürür."
                           " Geçiş OptiScaler.log'da F5-AUTO-FFX satırıyla görünür.");
            }
        }
        bool hudLayers=config->NrHudLayers.value_or_default();
        if(ImGui::Checkbox("Oyunun doğrulanmış HUDless katmanını koru##NrHudLayers136",&hudLayers))config->NrHudLayers=hudLayers;
        HelpMarker("Varsayılan kapalıdır. Yerel D3D12/XeFG girişinde oyun aynı kareye ait HUDless renk sağlarsa NR dünya katmanına uygulanır; HUD, altyazı ve nişangâh farkları özgün görüntüden korunur. OptiScaler menüsü çıkarılmış oyun görüntüsü HUDless kabul edilmez. Eski oyunlarda bu girdi çoğunlukla yoktur. Silah HUD olarak tanınmaz; iki görüntüde bulunan ön plan geometri olarak kalır. Derinlik/hareket koruması yalnız bu girdiler geçerliyse çalışır.");
        if(hudLayers){
            const auto at=Lemmylevni::NrLayers::StatusAt.load();const auto now=GetTickCount64();
            const int state=at && now>=at && now-at<=2000?Lemmylevni::NrLayers::Status.load():0;
            ImGui::TextWrapped("HUD katmanı: %s",state==3?"Aynı kareye ait katman birleştirme kaydedildi; GPU görüntüsü doğrulanmadı":state==2?"Katman birleştirilemedi; özgün oyun karesi korundu":state==1?"Oyunun sağladığı uygun HUDless girdi yok":"Güncel katman kanıtı yok");
        }
        if (Backend::ActiveKindFromConfig() == Backend::Kind::Mochizuki)
        {
            if(ImGui::Button("Aynı girdilerle karşılaştırma için 8 kare kaydet##NrCapture136"))Lemmylevni::NrCapture::Request();
            HelpMarker("İsteğe bağlı tanılama. Yalnız bağımsız Mochizuki NR yolunda gerçek model geçişlerini kaydeder. İlk karede NR geçmişi sıfırlanır; 512 MiB sınırı vardır. Renk, varsa hareket ve derinlik, model kimliği ve oturum ayarları yazılır. Tekrar aracı güncel dlssnr-amd.ini içindeki Fast Passes ayarlarını kullanır. Kayıt sırasında takılma olabilir; hız testi değildir. HUD, son kompozisyon ve XeMFG kaydı değildir. Sekiz kare tamamlanmadan geçerli kayıt oluşmaz.");
            ImGui::TextWrapped("Karşılaştırma kaydı: %s",Lemmylevni::NrCapture::Status().c_str());
            if(Lemmylevni::NrCapture::Requested.load() && ImGui::Button("Bekleyen kayıt isteğini iptal et##NrCaptureCancel136")){
                if(Lemmylevni::NrCapture::Requested.exchange(false)){Lemmylevni::NrCapture::Busy=false;Lemmylevni::NrCapture::Status("Başlamamış kayıt isteği iptal edildi.");}
            }
        }
        bool badge = config->DlssNrBadge.value_or_default();
        if (ImGui::Checkbox("NR ON badge", &badge))
            config->DlssNrBadge = badge;

        HelpMarker("Puts the \"NR ON\" badge in a corner of the frame while Neural Rendering"
                   "\nruns, so a screenshot or a video says it was on. It goes away by itself"
                   "\nwhen NR is switched off, and needs no restart.");

        if (badge)
        {
            static const char* cornerNames[] = { "Top left", "Top right", "Bottom left", "Bottom right" };
            int corner = (int) std::min<uint32_t>(config->DlssNrBadgeCorner.value_or_default(), 3);
            if (ImGui::Combo("Badge corner", &corner, cornerNames, IM_ARRAYSIZE(cornerNames)))
                config->DlssNrBadgeCorner = (uint32_t) corner;

            float badgeScale = config->DlssNrBadgeScale.value_or_default();
            if (ImGui::SliderFloat("Badge size", &badgeScale, 0.5f, 3.0f, "%.1fx"))
                config->DlssNrBadgeScale = std::clamp(badgeScale, 0.5f, 3.0f);
        }





        if (Backend::ActiveKindFromConfig() == Backend::Kind::Daniel)
        {
            ImGui::SeparatorText("Daniel NR görüntü ayarları");
            DrawFoveationControls(config, true);
            float strength = config->MochizukiStabilizerStrength.value_or_default();
            if (ImGui::SliderFloat("Zamansal sabitleme##DanielStabilizer", &strength, 0.f, 1.f, "%.2f"))
                config->MochizukiStabilizerStrength = strength;
            HelpMarker("Sıfırda kapalıdır. Güncel Daniel çıktısı ve geçerli hareket geçmişi varsa kareler arasındaki küçük etki değişimlerini yumuşatır.");
            float threshold = config->MochizukiStabilizerThreshold.value_or_default();
            if (ImGui::SliderFloat("Sabitleme eşiği##DanielStabilizerThreshold", &threshold, .5f, 8.f, "%.1f / 255"))
                config->MochizukiStabilizerThreshold = threshold;
            DrawColourGuardControls(config);
            DrawSourceDetailControls(config, true);
            LemmyLut::Controls().Draw();
            if (auto section = ScopedCollapsingHeader("Kişi koruması (yükseltici öncesi)##DanielPerson"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                PersonProtectionControls(config, 1, true);
            }
            return;
        }

        // mochizuki's Vulkan network inside upstream's RenoDX stage, with settings of its own (the Mochizuki* keys, and
        // MochizukiReno* for the stage) in place of the controls below. Passes, the NR resolution and the source
        // encoding rebuild the network, so they commit when the control is released; everything else applies on the
        // next frame.
        if (DlssNr::AmdBridge::HasFiles() &&
            DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
        {
            ImGui::NewLine();
            ImGui::TextDisabled("Lemmylevni neural rendering");
            static thread_local LemmylevniControls::CompatibilityDrag compatibilityDrag;
            if(!compatibilityDrag.Prepare(menuSettings,mochiSelected,officialControlsOwn))return;
            std::string rdna3Off;
            const uint32_t network = MochizukiNetwork(rdna3Off);
            const bool rdna3 = network != 0 || !rdna3Off.empty();
            Appearance::Draw(*config);
            Appearance::DrawResultPreset(*config,menuSettings->options);
            auto lemmy = menuSettings->options;
            bool lemmyChanged = false;
            lemmy.model = LemmylevniControls::SelectedModel(lemmy.model,
                !lemmy.officialModelExplicit&&config->AssetModelFlags().original, false);
            const auto lemmyBeforeEdit = lemmy;
            const auto oldInstalled = menuSettings->originalInstalled;
            if(!menuSettings->originalInstalled)ImGui::TextDisabled("Eski modelin kurulum durumu bilinmiyor.");
            HelpMarker("Lemmylevni Edition neural rendering, using the Mochizuki Vulkan engine. "
                       "The controls below share this page; no separate NR Control window is needed. "
                       "Changes apply in game. Save Settings keeps host options for the next start; ACO needs a restart.");
            ResetAllButton("Lemmylevni neural rendering", config, [&](Config* c) {
                return LemmylevniControls::ResetPage(lemmy, LemmylevniControls::Write, [&] { ResetMochizuki(c); });
            });
            NeuralPassLine(config, "Tamamlanmış son görüntü yolu GPU ölçümlerini 250 ms aralıkla gösterir. "
                                   "Giriş hazırlığı, odaklı küçültme, Vulkan ağını bekleme ve geri açma dahildir. "
                                   "Ham örnekler ve model karşılaştırma kayıtları değişmez. Telemetri kapalıysa veya "
                                   "geçerli model/bağlam örneği yoksa Ölçülemedi gösterilir. Bu değer oyun FPS'i veya toplam giriş gecikmesi değildir.");
            // The RX 7000's network (no FP8 there: mauri870's port to FP16 matrices), or why it stays off.
            if (!rdna3Off.empty())
            {
                ImGui::TextColored(ImVec4(1.0f, 0.35f, 0.35f, 1.0f), "RX 7000 network off: %s", rdna3Off.c_str());
                HelpMarker("Before the RX 7000 network runs, the runtime checks how the driver lays out the GPU's"
                           "\nmatrices and compiles every one of its pipelines once, apart from the game. One of"
                           "\nthose failed, so NR stays off rather than draw a wrong picture or crash. The verdict"
                           "\nis kept for this driver (dlssnr-amd\\rdna3-check.txt); a new driver is checked again."
                           "\nmochizuki_nr.log has the details.");
            }
            else if (network)
            {
                ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "RX 7000 (experimental, FP16 network%s)",
                                   network == 2 ? ", ACO" : "");
                HelpMarker("The RX 7000 has no FP8, so this runs mauri870's port of the network to FP16"
                           "\nmatrices: slower than on an RX 9000, and about 2 GB more VRAM at 1080p. The GPU's"
                           "\nmatrix layout and every pipeline were checked before the first build."
                           "\nExperimental: if the picture looks wrong, turn NR off and report it.");
            }
            // A build takes from seconds to over a minute, and the frames go without NR (or on the previous network)
            // meanwhile: say so where the cost will appear, so it does not look broken.
            if (MochizukiNrInfo info {}; config->DlssNrEnabled.value_or_default() &&
                                         DlssNr::Backend::LmxxfBackend::MochizukiInfo(info) && info.building)
            {
                const bool fields =
                    info.struct_size >= offsetof(MochizukiNrInfo, build_total) + sizeof info.build_total;
                const uint32_t stage = fields ? info.build_stage : 0;
                // Planning and the weights are quick; the pipelines are most of a build.
                float progress = stage <= 1 || stage == 6 ? 0.02f : stage == 2 ? 0.05f : stage == 3 ? 0.10f : 0.98f;
                if (stage == 4)
                    progress = 0.12f + 0.85f * (info.build_total ? float(info.build_done) / info.build_total : 0.f);
                if (stage == 6)
                    ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.0f, 1.0f),
                                       "Checking the RX 7000 network: on a new driver every pipeline is compiled"
                                       "\nonce apart from the game first. This takes 1 to 2 minutes; NR shows"
                                       "\nwhen it is ready.");
                else
                    ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.0f, 1.0f),
                                       "Building the network: NR shows when it is ready. The first build in a"
                                       "\ngame can take a minute; the next ones a few seconds.");
                char label[48];
                if (stage == 4 && info.build_total)
                    std::snprintf(label, sizeof label, ImGui::TranslateTextFormat("pipelines %u / %u"), info.build_done, info.build_total);
                else
                    std::snprintf(label, sizeof label, "%s",
                                  stage == 2   ? "reading the weights"
                                  : stage == 3 ? "uploading the weights"
                                  : stage == 5 ? "finishing"
                                  : stage == 6 ? "checking the RX 7000 pipelines"
                                               : "planning");
                ImGui::ProgressBar(progress, ImVec2(-1.0f, 0.0f), label);
            }

            // The runtime takes only the seam before Super Resolution. EvaluateAtSeam ignores ApplyAfterRR for it,
            const ImVec4 warning(0.95f, 0.70f, 0.20f, 1.0f);
            if (config->DlssNrApplyAfterRR.value_or_default())
            {
                ImGui::TextColored(warning, "ApplyAfterRR is on. Mochizuki runs before Super"
                                            "\nResolution only and ignores it.");
                if (ImGui::Button("Run before Super Resolution"))
                {
                    config->DlssNrApplyAfterRR = false;
                    DlssNr::AmdBridge::InvalidateHistory();
                }
                HelpMarker("Sets ApplyAfterRR to false. Mochizuki runs before Super Resolution and Ray Reconstruction.");
            }

            const auto liveSlider = [](const char* label, CustomOptional<float>& option, float lo, float hi)
            {
                float value = option.value_or_default();
                if (ImGui::SliderFloat(label, &value, lo, hi, "%.2f"))
                    option = value;
            };

            // The network runs inside upstream's RenoDX stage: RenoDX encodes the frame for it and composes each
            // pass back, with the MochizukiReno* settings drawn by group below.
            const uint32_t renoPasses = config->MochizukiRenoPasses.value_or_default();
            // An INI without MochizukiTemporal follows LmxxfTemporal, as LmxxfBackend::Record does.
            const bool temporalSet = config->MochizukiTemporal.has_value() ? config->MochizukiTemporal.value()
                                                                           : config->LmxxfTemporal.value_or_default();
            // One page: common controls stay visible, one setting per row.
            ImGui::SeparatorText("Network");
            const bool networkSelected = LemmylevniControls::DrawNetwork(lemmy, oldInstalled);
            lemmyChanged |= networkSelected;

            DrawFoveationControls(config);
            ImGui::SeparatorText("Passes");
            lemmyChanged |= compatibilityDrag.Draw(LemmylevniControls::DrawFastPasses,lemmy);
            lemmyChanged |= compatibilityDrag.Draw(LemmylevniControls::DrawInterleaved,lemmy);
            {
                MochizukiNrInfo fastInfo {};
                const bool hasInfo = Backend::LmxxfBackend::MochizukiInfo(fastInfo);
                LemmylevniControls::DrawFastStatus(lemmy, hasInfo ? &fastInfo : nullptr,
                    config->DlssNrEnabled.value_or_default(), config->MochizukiApplyModel.value_or_default(),
                    GetTickCount64());
            }
            LemmylevniControls::DrawRealPassControls(lemmy, [&]
            {
                MochizukiRenoGroup(config, 2);
                if (renoPasses >= 2) MochizukiRenoTree(config, "Pass 2 settings", 3);
                if (renoPasses >= 3) MochizukiRenoTree(config, "Pass 3 settings", 4);
                if (renoPasses >= 4) MochizukiRenoTree(config, "Pass 4 and later settings", 5,
                    "Passes 5 and later use these settings too.");
            });

            ImGui::SeparatorText("RenoDX");
            ImGui::TextWrapped("This engine uses RenoDX processing. These settings control its image.");
            MochizukiRenoGroup(config, 1);
            bool styleGrade = config->MochizukiStyleGrade.value_or_default();
            if (ImGui::Checkbox("Style grading", &styleGrade)) config->MochizukiStyleGrade = styleGrade;
            HelpMarker("Grade Natural and Cinematic after the network. Standard is unchanged. No rebuild.");
            MochizukiRenoGroup(config, 6, "MochizukiRenoColorStrength");
            {
                bool fsrNative=config->LegacyFsrNative.value_or_default();
                if(ImGui::Checkbox("FSR 4.1.2 - yerel çözünürlük (deneysel)##LegacyFsrNative",&fsrNative))config->LegacyFsrNative=fsrNative;
                HelpMarker("Oyunun çözünürlüğü düşürülmez. FSR 4.1.2 modeli oyunun son görüntüsünü kendi çözünürlüğünde zamansal olarak işler."
                           " Jitter yoktur, hareket görüntüden tahmin edilir, HUD görüntünün içindedir; motora entegre FSR 4 kalitesi değildir."
                           " Yalnızca 32-bit köprü ve D3D11 oyunlarında, gerçek sahne derinliği yakalanırken çalışır."
                           " OptiScaler klasöründe 4.1.2 sürümlü amd_fidelityfx_upscaler_dx12.dll gerekir. Görüntü kalitesi henüz ölçülmedi.");
                if(fsrNative){
                    bool fsrUpscale=config->LegacyFsrUpscale.value_or_default();
                    if(ImGui::Checkbox("FSR ile yükselt (Kalite / Dengeli / Performans)##LegacyFsrUpscale",&fsrUpscale))config->LegacyFsrUpscale=fsrUpscale;
                    HelpMarker("Mod, oyunun kendi ayarından seçtiğin çözünürlükle belirlenir: oyun ekrandan düşük çözünürlükte çizer, FSR 4.1.2 ekran çözünürlüğüne yükseltir."
                               " Ekran genişliğinin yaklaşık 1/1,5'i Kalite, 1/1,7'si Dengeli, 1/2'si Performans; ekranla aynıysa Yerel."
                               " Örnek 2560x1440 ekran: 1707x960 Kalite, 1506x847 Dengeli, 1280x720 Performans. 3840x2160 ekran: 2560x1440 Kalite, 2259x1270 Dengeli, 1920x1080 Performans."
                               " FSR'nin çalışamadığı karelerde (derinlik yok, hareket ısınıyor) görüntü düz ölçeklemeyle büyütülür; o kareler FSR değildir."
                               " Kapalıyken düşük çözünürlük eskisi gibi oyun çözünürlüğünde işlenir.");
                    if(fsrUpscale){
                        // A calculator, not a switch: the game itself must be set to the resolution shown. The mod
                        // cannot make an old game render at another size than the one the game chose.
                        const char* targets[]={"Yerel (1,0x)","Kalite (1,5x)","Dengeli (1,7x)","Performans (2,0x)","Ultra Performans (3,0x)"};
                        const float ratios[]={1.0f,1.5f,1.7f,2.0f,3.0f};
                        int fsrTarget=0;
                        {
                            const float saved=config->LegacyFsrRenderScale.value_or_default();
                            for(int i=1;i<5;++i)if(std::fabs(saved-ratios[i])<0.05f)fsrTarget=i;
                        }
                        ImGui::SetNextItemWidth(260.0f);
                        if(ImGui::Combo("FSR modu##LegacyFsrTarget",&fsrTarget,targets,5))config->LegacyFsrRenderScale=ratios[fsrTarget];
                        HelpMarker("32-bit DX11 oyunlarda (köprü) ve oyun tam ekran çalışırken: oyunun kendi çözünürlük ayarına dokunmadan sahne bu oranda küçük çizilir, FSR ekran çözünürlüğüne yükseltir."
                                   " Oyunu yeniden başlatınca geçerli olur. Deneyseldir: oyunun bazı efektleri (bulanıklık, parlama, yansıma) bozuk görünebilir; öyleyse Yerel'e alıp oyunu yeniden başlatın."
                                   " Diğer oyunlarda (D3D9, 64-bit, pencere modu) bu seçim oyunu küçültmez; aşağıda yazan çözünürlüğü oyunun kendi ayarından seçmeniz gerekir.");
                        unsigned dw=AmdPresentExperimental::LegacyFsr::PublishedDisplayWidth.load(),dh=AmdPresentExperimental::LegacyFsr::PublishedDisplayHeight.load();
                        if(!dw || !dh){dw=static_cast<unsigned>(GetSystemMetrics(SM_CXSCREEN));dh=static_cast<unsigned>(GetSystemMetrics(SM_CYSCREEN));}
                        ImGui::TextWrapped("Bu mod için oyunun kendi ayarından seçilecek çözünürlük: %ux%u (çıkış %ux%u). Oyun tam bunu sunmuyorsa en yakınını seçin.",
                                           static_cast<unsigned>(dw/ratios[fsrTarget]+0.5f),static_cast<unsigned>(dh/ratios[fsrTarget]+0.5f),dw,dh);
                        int nrOrder=config->LegacyFsrNrFirst.value_or_default()?0:1;
                        ImGui::TextUnformatted("NR sırası:");
                        ImGui::SameLine();
                        bool changed=ImGui::RadioButton("Yükseltmeden önce##LegacyFsrNrFirst",&nrOrder,0);
                        ImGui::SameLine();
                        changed|=ImGui::RadioButton("Yükseltmeden sonra##LegacyFsrNrAfter",&nrOrder,1);
                        if(changed)config->LegacyFsrNrFirst=nrOrder==0;
                        HelpMarker("Önce: NR oyunun düşük çözünürlüğünde çalışır (daha az piksel, daha hızlı), sonra FSR NR'li görüntüyü yükseltir."
                                   " Sonra: FSR önce yükseltir, NR ekran çözünürlüğünde çalışır (daha yavaş, NR ekran pikselinde işler)."
                                   " Yalnızca oyun ekrandan düşük çözünürlükteyken fark eder. Değişince NR ağı yeni çözünürlükte yeniden kurulur (birkaç saniye).");
                    }
                    using namespace AmdPresentExperimental::LegacyFsr;
                    const auto phase=static_cast<Phase>(PublishedPhase.load());
                    const bool stale=GetTickCount64()-PublishedAt.load()>2000;
                    if(stale)ImGui::TextWrapped("FSR: bu oyun yolundan henüz kare gelmedi.");
                    else if(phase==Phase::Active){
                        const unsigned rw=PublishedRenderWidth.load(),rh=PublishedRenderHeight.load(),dw=PublishedDisplayWidth.load(),dh=PublishedDisplayHeight.load();
                        if(rw && rw<dw)ImGui::TextWrapped("FSR: Çalışıyor - %s (%ux%u -> %ux%u), FSR 4.1.2 modeli, tahmini hareket, jitter yok. GPU: %.2f ms",ModeText(rw,dw),rw,rh,dw,dh,PublishedGpuMs.load());
                        else ImGui::TextWrapped("FSR: %s GPU: %.2f ms",PhaseText(phase),PublishedGpuMs.load());
                    }
                    else if(fsrUpscale && PendingShown())ImGui::TextWrapped("FSR: %s Şu an düz (uzamsal) ölçekleme gösteriliyor.",PhaseText(phase));
                    else ImGui::TextWrapped("FSR: %s",PhaseText(phase));
                }
            }
            {
                bool dred=config->Dx12CrashDiagnostics.value_or_default();
                if(ImGui::Checkbox("Çökme tanılama (DRED)##Dx12CrashDiagnostics",&dred))config->Dx12CrashDiagnostics=dred;
                HelpMarker("Ekran kartı sürücüsü cihazı düşürdüğünde son GPU işlemlerini log dosyasına yazar."
                           " Oyunu yeniden başlatınca etkinleşir. Açıkken biraz performans götürür; yalnızca çökme ararken açın.");
            }
            DrawColourGuardControls(config);
            MochizukiRenoGroup(config, 6, "MochizukiRenoTransferStrength");
            if (ImGui::TreeNode("Advanced RenoDX settings"))
            {
                MochizukiRenoGroup(config, 6, "MochizukiRenoChromaClamp");
                MochizukiRenoGroup(config, 6, "MochizukiRenoTransferMode");
                MochizukiRenoGroup(config, 6, "MochizukiRenoStyleHighlightGuard");
                MochizukiRenoGroup(config, 6, "MochizukiRenoDetailStability");
                MochizukiRenoGroup(config, 6, "MochizukiRenoSdrBlackRestore");
                MochizukiRenoGroup(config, 6, "MochizukiRenoDisplayPedestal");
                MochizukiRenoGroup(config, 6, "MochizukiRenoCodecMode");
                MochizukiRenoGroup(config, 6, "MochizukiRenoNeuralFloorGuard");
                MochizukiRenoGroup(config, 8, "MochizukiRenoLookMode");
                if (ImGui::TreeNode("Look details"))
                {
                    ImGui::BeginDisabled(!config->MochizukiRenoLookMode.value_or_default());
                    MochizukiRenoGroup(config, 8, {}, "MochizukiRenoLookMode");
                    ImGui::EndDisabled(); ImGui::TreePop();
                }
                ImGui::TreePop();
            }
            ImGui::SeparatorText("Image protection");
            lemmyChanged |= compatibilityDrag.Draw(LemmylevniControls::DrawEdgeProtection,lemmy);
            lemmyChanged |= compatibilityDrag.Draw(LemmylevniControls::DrawWarmup,lemmy);
            DrawSourceDetailControls(config);
            LemmyLut::Controls().Draw();

            if (auto section = ScopedCollapsingHeader("Person protection##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                PersonProtectionControls(config, UINT(std::clamp(renoPasses, 1u, 30u)));
            }
            if (auto section = ScopedCollapsingHeader("Encoding and exposure##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoTree(config, "Encoding", 9);
                if (ImGui::TreeNode("Preprocess"))
                {
                    bool prep = config->MochizukiPreprocess.value_or_default();
                    if (ImGui::Checkbox("Enable##prep", &prep))
                        config->MochizukiPreprocess = prep;
                    HelpMarker(
                        "Changes the picture the network is shown (exposure, display curve, contrast,"
                        "\nsaturation) and takes every change back out of its answer, so it changes how"
                        "\nthe network edits the frame, not the frame itself."
                        "\n\nAuto exposure helps games that do not hand their exposure to the upscaler"
                        "\n(a frame that turns green or grainy). The first time it is on the network is"
                        "\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage's divisor, and a curve its"
                        "\nencoding curve. mochizuki0323's Preprocess.");
                    ImGui::BeginDisabled(!prep);
                    int exposure = int(std::min(config->MochizukiPreprocessExposure.value_or_default(), 2u));
                    if (ImGui::Combo("Exposure##prep", &exposure, "Off\0Auto\0Fixed (bias only)\0"))
                        config->MochizukiPreprocessExposure = uint32_t(exposure);
                    // -3..3 here: far from 0 the network sees a frame near black or white and its answer comes back
                    // blotchy. MochizukiPreprocessBias in the INI still takes -8..8.
                    HelpMarker("Off leaves exposure preprocessing inactive. Auto measures image brightness. Fixed uses the bias alone. "
                               "This changes what the network sees; check dark and bright scenes after changing it.");
                    DeferredSlider("Exposure bias (EV)##prep", &config->MochizukiPreprocessBias, -3.0f, 3.0f, 0.0f);
                    HelpMarker("Brightness offset shown to the network, in exposure stops. Positive is brighter, negative darker. "
                               "The preprocessing transform is taken back out of the answer; the network's edit can still change.");
                    int curve = int(std::min(config->MochizukiPreprocessCurve.value_or_default(), 6u));
                    if (ImGui::Combo("Curve##prep", &curve, "None\0Neutral\0Reinhard\0Filmic\0GT\0ACES\0AgX\0"))
                        config->MochizukiPreprocessCurve = uint32_t(curve);
                    HelpMarker("Tone curve used around the network. None applies no curve. The other choices change how "
                               "bright and dark detail is presented to the model; compare both after a change.");
                    DeferredSlider("Contrast##prep", &config->MochizukiPreprocessContrast, 0.5f, 2.0f, 1.0f);
                    HelpMarker("Contrast of the image shown to the network around middle grey. 1 is neutral. "
                               "Large changes can alter the model's response to shadows and highlights.");
                    DeferredSlider("Saturation##prep", &config->MochizukiPreprocessSaturation, 0.05f, 2.0f, 1.0f);
                    HelpMarker("Colour saturation shown to the network. 1 is neutral. The transform is reversed around "
                               "the model, but its colour edits may differ. No separate display filter is added.");
                    ImGui::EndDisabled();
                    if (ImGui::SmallButton("Reset##prep"))
                    {
                        config->MochizukiPreprocessExposure = 1u;
                        config->MochizukiPreprocessBias = 0.0f;
                        config->MochizukiPreprocessCurve = 3u;
                        config->MochizukiPreprocessContrast = 1.0f;
                        config->MochizukiPreprocessSaturation = 1.0f;
                    }
                    ImGui::TreePop();
                }
            }
            if (auto section = ScopedCollapsingHeader("Temporal stability##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                bool temporal = temporalSet;
                if (ImGui::Checkbox("Temporal history", &temporal))
                    config->MochizukiTemporal = temporal;
                HelpMarker("The network also reads its own result from the previous frame, moved along the"
                           "\ngame's motion vectors. Keeps the effect steadier in motion. Off runs every frame"
                           "\non its own.");
                ImGui::BeginDisabled(!temporal);
                liveSlider("History strength", config->MochizukiHistoryStrength, 0.0f, 1.0f);
                HelpMarker("How much of the previous frame's result the network's last block blends into this"
                           "\none. Lower follows changes faster and steadies less. Even at 0 the network still"
                           "\nreads the history; turn Temporal history off to drop it.");
                bool jitterHistory = config->MochizukiJitterHistory.value_or_default();
                if (ImGui::Checkbox("Jitter-aligned history (experimental)", &jitterHistory))
                    config->MochizukiJitterHistory = jitterHistory;
                HelpMarker("With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the"
                           "\ncamera jitter), which the game's motion vectors leave out. On, the history is"
                           "\nfetched where the last frame's sample really was: finer detail may hold steadier."
                           "\nNeeds Temporal history. No effect without an upscaler.");
                ImGui::EndDisabled();
                bool noise = config->MochizukiNoiseEveryFrame.value_or_default();
                if (ImGui::Checkbox("Vary noise without motion vectors", &noise))
                    config->MochizukiNoiseEveryFrame = noise;
                HelpMarker("Frames without motion vectors (or with temporal history off): the network's noise seed"
                           "\nmoves every frame, as NVIDIA's DLL does. Off keeps it still, since without a history to"
                           "\naverage it a moving seed shimmers on a still picture.");
                liveSlider("Stabilizer", config->MochizukiStabilizerStrength, 0.0f, 1.0f);
                HelpMarker("Smooths small frame-to-frame changes of the neural effect along the game's motion"
                           "\nvectors, after the runtime and before the upscaler. Changes larger than the threshold"
                           "\npass through, and the game's own image is untouched. 0 turns it off; higher values can"
                           "\nsoften fine detail in motion.");
                float stabilizerThreshold = config->MochizukiStabilizerThreshold.value_or_default();
                if (ImGui::SliderFloat("Stabilizer threshold", &stabilizerThreshold, 0.5f, 8.0f, "%.1f / 255"))
                    config->MochizukiStabilizerThreshold = stabilizerThreshold;
                HelpMarker("Largest frame-to-frame change of the effect, in 1/255, that the stabilizer smooths.");
                MochizukiRenoTree(config, "Guides", 10);
            }
            if (auto section = ScopedCollapsingHeader("Performance and advanced##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoGroup(config, 7);
                // Neither is made for the RX 7000 network yet: the driver compiles it, and it has no int4 variant.
                ImGui::BeginDisabled(rdna3);
                bool aco = config->MochizukiAco.value_or_default();
                if (ImGui::Checkbox("ACO machine code (restart)", &aco))
                    config->MochizukiAco = aco;
                ImGui::EndDisabled();
                HelpMarker(rdna3 ? "Not on the RX 7000: ACO's machine code is made for the RX 9000 only, so the"
                                   "\ndriver compiles the RX 7000 network."
                                 : "Runs the network as machine code made in advance by ACO, the Linux driver's compiler,"
                                   "\ninstead of compiling it with AMD's Windows one: about a fifth faster, the same picture."
                                   "\nTested by its author on AMD Software 26.9.2 only; if the game crashes or the picture is"
                                   "\nwrong, turn it off. Save Settings and start the game again to apply it.");
                // MochizukiDynamicResolution: exact, auto or always; anything else is auto, as the host sends it.
                const std::string dynamicResolution = config->MochizukiDynamicResolution.value_or_default();
                int drs = dynamicResolution == "exact" ? 1 : dynamicResolution == "always" ? 2 : 0;
                if (ImGui::Combo("Dynamic resolution", &drs, "Auto\0Exact\0Always\0"))
                    config->MochizukiDynamicResolution = drs == 1 ? "exact" : drs == 2 ? "always" : "auto";
                HelpMarker("For games that change their render resolution as they run. Auto: once it drops"
                           "\nbelow the game's colour buffer, one network, built for the largest resolution"
                           "\nseen, serves every frame, which moves inside it; the network then costs that"
                           "\nlargest resolution's time. Exact: the network is rebuilt for each resolution, a"
                           "\nsecond or two without NR every time. Always: as Auto from the first frame, also"
                           "\nwhen the game makes its buffers again at another size.");
                bool networkOnly = !config->MochizukiApplyModel.value_or_default();
                if (ImGui::Checkbox("Network only (no effect)", &networkOnly))
                    config->MochizukiApplyModel = !networkOnly;
                HelpMarker("Runs the network at its full cost but shows the frame as the game drew it, to"
                           "\nmeasure the cost or compare with and without the effect.");
            }
            if (auto section = ScopedCollapsingHeader("Info##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                ImGui::TextWrapped("%s", DlssNr::AmdBridge::Status().c_str());
                VulkanSeamLine();
                if (const auto runtimeStatus = DlssNr::AmdBridge::RuntimeStatus(); !runtimeStatus.empty())
                    ImGui::TextWrapped("%s", runtimeStatus.c_str());
                if (MochizukiNrInfo info {}; DlssNr::Backend::LmxxfBackend::MochizukiInfo(info))
                {
                    if (info.building)
                        ImGui::TextDisabled("Building the network; frames pass through until it is ready.");
                    if (info.model_w)
                        ImGui::Text("Network %ux%u for a %ux%u frame, %u pass%s", info.model_w, info.model_h,
                                    info.frame_w, info.frame_h, info.max_passes,
                                    "");
                    if (info.gpu_ms_median > 0)
                        ImGui::Text("Ağ geri çağrısı GPU: medyan %.2f ms, p95 %.2f ms", info.gpu_ms_median,
                                    info.gpu_ms_p95);
                    else
                        ImGui::TextDisabled("Ağ geri çağrısı GPU: bilinmiyor");
                    if (info.struct_size >= MOCHIZUKI_NR_INFO_TIMING_BYTES) {
                        if ((info.timing_flags & MOCHIZUKI_NR_TIMING_STAGE_VALID) && info.stage_samples)
                            ImGui::Text("Tamamlanan Stage GPU: medyan %.2f ms, p95 %.2f ms (%u örnek, %u gerçek geçiş)",
                                info.stage_ms_median, info.stage_ms_p95, info.stage_samples, info.timing_passes);
                        else ImGui::TextDisabled("Tamamlanan Stage GPU: bilinmiyor");
                        if ((info.timing_flags & MOCHIZUKI_NR_TIMING_BRIDGE_VALID) && info.bridge_samples)
                            ImGui::Text("Köprü GPU: medyan %.2f ms, p95 %.2f ms (%u örnek)",
                                info.bridge_ms_median, info.bridge_ms_p95, info.bridge_samples);
                        else ImGui::TextDisabled("Köprü GPU: bilinmiyor");
                        ImGui::TextDisabled("Bu süreler oyun, kare üretimi ve ekran gecikmesini ölçmez.");
                    }
                    if (info.build_seconds > 0)
                        ImGui::Text("Last network build %.1f s", info.build_seconds);
                    if (temporalSet && info.frames)
                        ImGui::Text("History used on %u%% of recent frames", info.history_consumed_pct);
                    if (info.struct_size >= offsetof(MochizukiNrInfo, preprocess_ev) + sizeof info.preprocess_ev &&
                        std::isfinite(info.preprocess_ev))
                        ImGui::Text("Preprocess auto exposure %+.2f EV", info.preprocess_ev);
                    // A runtime from before the stage was always on runs the network on its own, which the
                    // settings above no longer reach.
                    if (info.model_w && !(info.struct_size >= offsetof(MochizukiNrInfo, renodx_effective) +
                                                                  sizeof info.renodx_effective &&
                                          info.renodx_effective))
                        ImGui::TextColored(warning, "This MochizukiNrRuntime.dll runs the network outside the RenoDX"
                                                    "\nstage, so the settings above do not reach it: update it.");
                    if (info.motion_refused_dxgi)
                        ImGui::TextColored(warning,
                                           "The game's motion vectors (DXGI format %u) are not supported: running"
                                           "\nwithout history.",
                                           info.motion_refused_dxgi);
                    if (info.failed)
                        ImGui::TextColored(ImVec4(1.0f, 0.35f, 0.35f, 1.0f), "Failed: %s", info.last_error);
                }
                ImGui::TextWrapped("Runs before Super Resolution only. The first start builds the network in about"
                                   " half a minute; later starts take a second or two.");
            }
            if (lemmyChanged)
            {
                if (!LemmylevniControls::WriteChanges(lemmy, lemmyBeforeEdit))
                    ImGui::TextColored(ImVec4(1, .5f, .3f, 1), "Could not save runtime settings. Host model choice was not changed.");
                else if (networkSelected)
                {
                    const auto flags = LemmylevniControls::ModelFlags(lemmy.model);
                    config->SetNrAssetOriginal(flags.original);
                }
            }
            return;
        }

        ImGui::TextWrapped("Mochizuki motoru veya doğrulanmış model dosyaları bulunamadı. Kurucudan model denetimini çalıştırın.");
    }
}

} // namespace DlssNr
