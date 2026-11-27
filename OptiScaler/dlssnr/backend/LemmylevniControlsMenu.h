#pragma once
#include "LemmylevniControls.h"
#include "LemmylevniFastStatus.h"
#include "LemmylevniInterleavedStatus.h"
#include "MochizukiFastHost.h"
#include "../../menu/LemmylevniHelp.h"
#include <imgui/imgui.h>

namespace DlssNr::LemmylevniControls
{
inline bool DrawNetwork(Options& options, bool originalModelInstalled, bool int4Available = false,
                        const char* int4Reason = "INT4 Mixed needs ACO, the old model and its INT4 weights and shaders.")
{
    bool changed = false;
    const char* models[] = { "CC_SMALL_FP8", "CC_SMALL_FP8_EXPERIMENTAL", "CC_SILVER_AARDWOLD (310.8)",
                             "INT4 Mixed (310.8)" };
    const int selected = std::clamp(options.model, 0, 3);
    const bool opened = ImGui::BeginCombo("Network##Lemmylevni", models[selected]);
    if (opened)
    {
        for (int i = 0; i < 4; ++i)
        {
            const bool available = i < 2 || (i == 2 ? originalModelInstalled : int4Available);
            ImGui::BeginDisabled(!available);
            if (ImGui::Selectable(models[i], selected == i))
            { options.model = i; changed = true; }
            ImGui::EndDisabled();
            if (!available)
                Lemmylevni::UI::Tooltip(i == 3 ? int4Reason : "The old model dlssnr.bin is not installed.");
            if (selected == i) ImGui::SetItemDefaultFocus();
        }
        ImGui::EndCombo();
    }
    else
        Lemmylevni::UI::Tooltip("Select the neural network. CC_SMALL_FP8 is the newer model; EXPERIMENTAL changes its image. "
            "The original 310.8 model and INT4 Mixed need the old weights. INT4 changes precision and image quality; "
            "it is not guaranteed to be faster than the newer small model. A change builds a network; the previous one "
            "may remain visible until it is ready. Save Settings keeps the host's INT4 choice for the next start.");
    if (selected == 3 && !int4Available) ImGui::TextDisabled("%s", int4Reason);
    return changed;
}
inline bool DrawFastPasses(Options& options)
{
    bool changed = ImGui::Checkbox("Passes (fast)##Lemmylevni", &options.fast.on);
    Lemmylevni::UI::Tooltip("Fast yöntemleri tek ağ sonucu üzerinde çalışır. Nöral ayrıntıda güç 0 da tek geçiştir; Fast kapatılınca kayıtlı normal geçiş sayısı geri gelir.");
    ImGui::BeginDisabled(!options.fast.on);
    int method = options.fast.method == nr::lemmy_fast::kNeuralDetail ? 2 : options.fast.method == nr::lemmy_fast::kEditStrength ? 1 : 0;
    if (ImGui::Combo("Fast method##Lemmylevni", &method, "Extrapolation\0Edit strength\0Nöral ayrıntı (tek geçiş)\0"))
    {
        options.fast.method = method == 2 ? nr::lemmy_fast::kNeuralDetail : method == 1 ? nr::lemmy_fast::kEditStrength : nr::lemmy_fast::kExtrapolation;
        changed = true;
    }
    Lemmylevni::UI::Tooltip("Ekstrapolasyon sonraki geçişleri yaklaşık hesaplar; düzenleme gücü ilk etkinin ölçeğini değiştirir. Nöral ayrıntı yalnızca ilk sonuçtaki sınırlı ayrıntıyı güçlendirir. Güç değerleri ayrı saklanır.");
    const bool editStrength = options.fast.method == nr::lemmy_fast::kEditStrength;
    const bool neuralDetail = options.fast.method == nr::lemmy_fast::kNeuralDetail;
    if (neuralDetail)
    {
        changed |= ImGui::SliderFloat("Nöral ayrıntı gücü##Lemmylevni", &options.fast.detail_strength, 0, 1, "%.2f");
        Lemmylevni::UI::Tooltip("Tek ağ sonucundaki sınırlı ayrıntıyı güçlendirir. 0, aynı tek geçiş sonucunu korur. İkinci ağ çalışmaz; iki gerçek geçişi taklit etmez. Varsayılan 0,25; gerçek oyun görüntüsü ve hızı ölçülmedi.");
    }
    else if (editStrength)
    {
        changed |= ImGui::SliderFloat("Edit strength##Lemmylevni", &options.fast.edit_strength, 0, 4, "%.2f");
        Lemmylevni::UI::Tooltip("Scale the model's edit: 0 removes it, 1 keeps its original strength, above 1 strengthens it. "
            "Strength 1 leaves the real-pass controls active. High values can exaggerate colour and lighting.");
    }
    else
    {
        changed |= ImGui::SliderFloat("Fast strength##Lemmylevni", &options.fast.passes, 1, 8, "%.2f");
        Lemmylevni::UI::Tooltip("Strength of the one-pass approximation. 1 leaves the real-pass controls active; higher values "
            "increase the effect without running extra model passes. High values may exaggerate edges and lighting.");
    }
    ImGui::BeginDisabled(editStrength || neuralDetail);
    changed |= ImGui::Checkbox("Match real passes##Lemmylevni", &options.fast.match);
    ImGui::EndDisabled();
    Lemmylevni::UI::Tooltip("Use the Lemmylevni fit to a real second pass, calibrated at Fast strength 2. "
        "Other strengths remain approximations. Off uses the original fast-pass shaping. Requires the Extrapolation method.");
    ImGui::EndDisabled();
    return changed;
}
// Lemmylevni 1.4.9: mochi 0.0.9's Passes (fast) Interleaved (the RenoDX stage), an alternative to Passes (fast).
inline bool DrawInterleaved(Options& options)
{
    bool on = options.interleaved >= 2;
    bool changed = ImGui::Checkbox("Interleaved geçişler (mochi 0.0.9)##Lemmylevni", &on);
    if (changed)
        options.interleaved = on ? 3 : 0;
    Lemmylevni::UI::Tooltip("Geçmiş hazırken kare başına tek ağ geçişi çalışır; açılışta ve geçmiş sıfırlandığında N geçişin tamamı çalışır. N geçişin her biri sırayla, öteki geçişlerin katkısı "
        "hareket vektörleriyle taşınır. Duran sahnede N gerçek geçişle aynı; hızlı harekette, sis, duman ve patlamada "
        "iz (ghosting) bırakabilir. Hareket vektörü olmayan oyunda tek geçiş çalışır. Açıkken Passes (fast) devre dışı.");
    ImGui::BeginDisabled(!on);
    int n = on ? options.interleaved : 3;
    if (ImGui::SliderInt("Interleaved geçiş sayısı##Lemmylevni", &n, 2, 8))
    {
        options.interleaved = n;
        changed = true;
    }
    int preset = options.interleavedPreset == 2 ? 1 : 0;
    if (ImGui::Combo("Interleaved yöntemi##Lemmylevni", &preset, "1 (0.0.8.4, mochi varsayılanı)\0" "2 (kararlı görünüm)\0"))
    {
        options.interleavedPreset = preset + 1;
        changed = true;
    }
    Lemmylevni::UI::Tooltip("1: mochi'nin varsayılanı. 2: ekrandaki düşük frekanslı düzeltmeyi kareler arasında "
        "kararlı tutar. Değişiklik geçmişi sıfırlar.");
    ImGui::EndDisabled();
    return changed;
}
inline void DrawInterleavedStatus(const Options& options, const MochizukiNrInfo* info,
                                  bool nrEnabled, bool modelApplied, uint64_t now)
{
    using namespace LemmylevniInterleavedStatus;
    const auto status=Evaluate(options.interleaved,options.interleavedPreset,info,nrEnabled,modelApplied,now);
    const char* line="Interleaved: güncel kare bekleniyor";
    switch(status.kind) {
    case Kind::Off: line="Interleaved: kapalı";break;
    case Kind::NrDisabled: line="Interleaved: seçili, NR kapalı";break;
    case Kind::ModelDisabled: line="Interleaved: seçili, ağ çıktısı uygulanmıyor";break;
    case Kind::LegacyRuntime: line="Interleaved: seçili; bu çalışma zamanı gerçek Interleaved durumunu bildirmiyor";break;
    case Kind::SettingsPending: line="Interleaved: seçili ayarlar henüz çalışma zamanında gözlenmedi";break;
    case Kind::Unavailable: line="Interleaved: son gözlenen karede uygulanamadı";break;
    case Kind::Submitted: line="Interleaved: GPU kuyruğuna gönderildi";break;
    case Kind::Waiting: break;
    }
    ImGui::TextWrapped("%s",line);
    if(status.kind==Kind::Submitted || (status.kind==Kind::Unavailable && status.realPasses)) {
        ImGui::TextWrapped("Son gözlenen kare: %llu (%llu ms önce) | gerçek ağ geçişi: %u | Hareket: %s | Derinlik: %s",
            static_cast<unsigned long long>(info->fast_frame_id),static_cast<unsigned long long>(now-info->fast_observed_tick),
            status.realPasses,status.motion?"var":"yok",status.depth?"var":"yok");
        if(status.kind==Kind::Submitted)
            ImGui::TextWrapped("%s",status.reset?"Geçmiş yenileniyor: bu karede Interleaved yuvaları yeniden hesaplandı.":"Geçmiş hazır: bu karede sıradaki Interleaved yuvası hesaplandı.");
        if(status.kind==Kind::Unavailable && !status.motion)
            ImGui::TextWrapped("Geçerli hareket olmadan Interleaved çalışmaz; uygun karede tek normal geçişe döner.");
    }
    if(status.kind==Kind::Submitted)
        ImGui::TextWrapped("Bu durum komut gönderimini doğrular; GPU tamamlanması veya görüntü kalitesi ölçümü değildir. Geçmiş sıfırlamasında N geçiş; ek Reset Warm-up çalışmaları bu geçiş sayısına dahil değildir.");
}
inline void DrawFastStatus(const Options& options, const MochizukiNrInfo* info,
                           bool nrEnabled, bool modelApplied, uint64_t now)
{
    DrawInterleavedStatus(options,info,nrEnabled,modelApplied,now);
    if(options.interleaved>=2) {
        ImGui::TextWrapped("Fast ayarı: %s. Interleaved seçiliyken Fast etkisi kullanılmaz; kayıtlı tercih korunur.",
            options.fast.on?"açık":"kapalı");
        return;
    }
    using namespace LemmylevniFastStatus;
    if (nr::lemmy_fast::single_result(options.fast) && MochizukiFastHost::known.load() &&
        MochizukiFastHost::Unsupported(options.fast, MochizukiFastHost::features.load())) {
        ImGui::TextWrapped("Nöral ayrıntı desteklenmiyor: çalışma zamanını güncelleyin veya eski Fast yöntemini seçin. NR çağrısı yapılmaz; özgün kare korunur.");
        return;
    }
    const auto status = Evaluate(options.fast, info, nrEnabled, modelApplied, now);
    const char* title = "Fast Pass: ON, waiting";
    const char* detail = "Waiting for a suitable frame from the running NR engine.";
    ImVec4 colour(1.f, .78f, .25f, 1.f);
    switch (status.kind)
    {
    case Kind::Off:
        title = "Fast Pass: OFF"; detail = "The current setting is off. Earlier frame counters do not make it active.";
        colour = ImVec4(.7f, .7f, .7f, 1.f); break;
    case Kind::Neutral:
        title = "Fast Pass: ON, neutral strength"; detail = "Strength 1 bypasses Fast processing. The real-pass count remains in use."; break;
    case Kind::NrDisabled:
        title = "Fast Pass: waiting for NR"; detail = "Neural Rendering is off. Fast Pass cannot run until NR is enabled."; break;
    case Kind::ModelDisabled:
        title = "Fast Pass: not applied (no-effect mode)"; detail = "Network only (no effect) is enabled. The frame keeps the original image."; break;
    case Kind::LegacyRuntime:
        title = "Fast Pass: runtime status unavailable";
        detail = "This runtime version does not report Fast Pass execution. The checkbox only shows the saved request."; break;
    case Kind::SettingsPending:
        title = "Fast Pass: waiting for the new settings";
        detail = "The previous frame used different Fast controls. Waiting for a frame with the current settings."; break;
    case Kind::Unavailable:
        title = "Fast Pass: cannot run on the last observed frame"; colour = ImVec4(1.f, .48f, .32f, 1.f); break;
    case Kind::Submitted:
        title = "Fast Pass: submitted to the GPU on the last observed frame";
        detail = "This frame recorded Fast commands and its Vulkan queue submission succeeded.";
        colour = ImVec4(.35f, .9f, .55f, 1.f); break;
    case Kind::Waiting: break;
    }
    if (status.kind == Kind::Unavailable || status.kind == Kind::Waiting)
    {
        switch (status.reason)
        {
        case MOCHIZUKI_NR_FAST_PREPARING: detail = "The current frame is being prepared; Fast work has not been submitted."; break;
        case MOCHIZUKI_NR_FAST_NETWORK_BUILDING: detail = "The network or the requested resources are being built. Waiting for a suitable frame."; break;
        case MOCHIZUKI_NR_FAST_INVALID_INPUT: detail = "The frame input is missing or invalid. Fast Pass was skipped."; break;
        case MOCHIZUKI_NR_FAST_UNSUPPORTED_INPUT: detail = "The frame format or transfer path is unsupported. Fast Pass was skipped."; break;
        case MOCHIZUKI_NR_FAST_SESSION_NOT_READY: detail = "The NR runtime session is not ready."; break;
        case MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE: detail = "The current runtime or input cannot use Fast Pass. The requested real-pass stack is preserved."; break;
        case MOCHIZUKI_NR_FAST_NOT_RECORDED: detail = "The runtime did not record Fast commands for this frame."; break;
        case MOCHIZUKI_NR_FAST_NOT_SUBMITTED: detail = "Fast preparation does not confirm execution. Waiting for a successful GPU queue submission."; break;
        case MOCHIZUKI_NR_FAST_RECORD_FAILED: detail = "Frame recording or submission failed. Fast Pass was not confirmed for this frame."; break;
        case MOCHIZUKI_NR_FAST_CANCELLED: detail = "The frame was cancelled before its result was used."; break;
        case MOCHIZUKI_NR_FAST_SESSION_FAILED: detail = "The NR runtime session failed. Earlier successful frames are no longer current."; break;
        case MOCHIZUKI_NR_FAST_HOST_BYPASS: detail = "The host skipped the NR processing path for this frame."; break;
        case MOCHIZUKI_NR_FAST_STALE: detail = "No recent frame observation is available. Earlier success is not a current running status."; break;
        case MOCHIZUKI_NR_FAST_MODEL_BYPASSED: detail = "The network output was bypassed; the original image was kept."; break;
        case MOCHIZUKI_NR_FAST_BUFFERS_UNAVAILABLE: detail = "The frame resources could not be prepared. Fast Pass was skipped."; break;
        default: break;
        }
    }
    if (nr::lemmy_fast::single_result(options.fast)) {
        if (status.kind == Kind::Neutral) detail = "Ayrıntı gücü 0: tek normal ağ sonucu korunur; kayıtlı çoklu geçiş kullanılmaz.";
        else if (status.kind == Kind::Unavailable && status.reason == MOCHIZUKI_NR_FAST_RUNTIME_UNAVAILABLE)
            detail = "Nöral ayrıntı bu karede kullanılamıyor: aynı karede tek normal geçiş kullanılır.";
    }
    ImGui::PushTextWrapPos(0.f);
    ImGui::TextColored(colour, "%s", ImGui::TranslateTextFormat(title));
    ImGui::PopTextWrapPos();
    ImGui::TextWrapped("%s", ImGui::TranslateTextFormat(detail));
    if (info && (status.kind == Kind::Submitted || status.kind == Kind::Unavailable) &&
        HasTelemetry(*info) && info->fast_real_passes && info->fast_settings_key == nr::lemmy_fast::settings_key(options.fast))
        ImGui::TextWrapped("Last submitted frame: %llu | requested real passes: %u | submitted real passes: %u",
                           static_cast<unsigned long long>(info->fast_frame_id), info->fast_requested_passes,
                           info->fast_real_passes);
    if (status.kind == Kind::Submitted)
        ImGui::TextWrapped("Queue submission confirms recorded commands, not GPU completion or image quality.");
}
// Use the runtime predicate, including strength 1 and legacy edit-strength settings.
template <class Draw> inline void DrawRealPassControls(const Options& options, Draw draw)
{
    const bool interleaved=options.interleaved>=2;
    const bool fastActive = !interleaved && (nr::lemmy_fast::active(options.fast) || nr::lemmy_fast::single_result(options.fast));
    if(interleaved)
        ImGui::TextWrapped("Interleaved seçili: aşağıdaki normal geçiş sayısı Interleaved kapatıldığında kullanılır. Interleaved'in N değeri yukarıdadır.");
    else if (fastActive)
        ImGui::TextWrapped("Fast Pass is requested. Its runtime status shows whether the last observed frame used it. Turn it off to edit the real-pass count below.");
    else if (options.fast.on)
        ImGui::TextWrapped("The selected fast method is neutral. The real pass count below is active.");
    ImGui::BeginDisabled(fastActive || interleaved);
    draw();
    ImGui::EndDisabled();
}
inline bool DrawEdgeProtection(Options& options)
{
    if (nr::lemmy_fast::single_result(options.fast))
        ImGui::TextWrapped("Nöral ayrıntıda hale ve parlama koruması yalnızca ek parlak ayrıntıyı azaltır; 1 bu ek artışı tamamen kapatır.");
    bool changed = ImGui::SliderFloat("Halo guard##Lemmylevni", &options.fast.halo_guard, 0, 1);
    Lemmylevni::UI::Tooltip("Limit extra bright outlines introduced by later or fast passes. 0 disables the guard; "
        "1 applies its strongest protection. It does not remove every edge effect from the first model pass.");
    changed |= ImGui::SliderFloat("Glow guard##Lemmylevni", &options.fast.glow_guard, 0, 1);
    Lemmylevni::UI::Tooltip("Limit extra light bleeding from bright areas into dark edges during later or fast passes. "
        "0 disables it; 1 applies its strongest protection. Some glow belongs to the first model pass itself.");
    return changed;
}
inline bool DrawWarmup(Options& options)
{
    const bool changed = ImGui::SliderInt("Reset warm-up##Lemmylevni", &options.warmup, 0, 8);
    Lemmylevni::UI::Tooltip("Extra network runs after the temporal history resets, for example after a scene cut. "
        "Higher values can reduce sudden tone changes but add GPU work on reset frames. 0 disables the extra runs.");
    return changed;
}
// Aggregate renderer for embedded integrations and CPU interaction checks. The
// native host places these same renderers in the matching sections of its page.
inline bool DrawControls(Options& options, bool originalModelInstalled, bool int4Available = false,
                         const char* int4Reason = "INT4 Mixed needs ACO, the old model and its INT4 weights and shaders.")
{
    ImGui::SeparatorText("Neural rendering");
    bool changed = DrawNetwork(options, originalModelInstalled, int4Available, int4Reason);
    changed |= DrawFastPasses(options);
    changed |= DrawInterleaved(options);
    changed |= DrawEdgeProtection(options);
    changed |= DrawWarmup(options);
    return changed;
}
} // namespace DlssNr::LemmylevniControls
