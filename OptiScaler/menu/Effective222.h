#pragma once
#include <cstdio>
#include <menu/GameAdvicePanel.h>
#include <dlssnr/Status222.h>
#include <dlssnr/person/PersonSummary.h>
#include <framegen/openfg/OpenFG_Route.h>
#include <dlssnr/backend/ContinuityReuse.h>
#include <misc/FrameLimit.h>
#include <type_traits>
#include <string_view>
#include <string>

// Rendered from the existing menu thread. No setting setter, probe, reload or save operation.
namespace Effective222
{
inline bool Turkish() { return std::string_view(MenuLocale::ActiveCode()) == "tr"; }
template<class Char> inline const char* T(const char* english, const Char* tr)
{
    return Turkish() ? reinterpret_cast<const char*>(tr) : english;
}
inline const char* Unknown() { return T("Unverified", u8"Doğrulanmadı"); }
inline const char* Auto() { return T("Auto", u8"Otomatik"); }
inline const char* Switch(bool b) { return b ? T("On",u8"Açık") : T("Off",u8"Kapalı"); }
template<class V> std::string Show(const V& v)
{
    if constexpr (std::is_same_v<V, bool>) return Switch(v);
    else if constexpr (std::is_enum_v<V>)
    {
        if constexpr (requires { EnumConfig<V>::mapping; })
            for (const auto& [key, name] : EnumConfig<V>::mapping)
                if (key == v) return std::string(name);
        return std::to_string(static_cast<int>(v));
    }
    else if constexpr (std::is_floating_point_v<V>)
    {
        char s[48];
        std::snprintf(s, sizeof s, "%.7g", double(v));
        return s;
    }
    else if constexpr (std::is_arithmetic_v<V>) return std::to_string(v);
    else if constexpr (std::is_same_v<V, std::string>)
        return v.size() <= 50 && v.find_first_of("/\\") == std::string::npos ? v : T("Custom",u8"Özel");
    else return T("Custom",u8"Özel");
}
template<class O> std::string Values(O& o)
{
    const auto chosen = o.value_as_chosen();
    std::string text = chosen ? Show(*chosen) : Auto();
    text += "  ->  ";
    if (o.has_value()) text += Show(o.value());
    else if constexpr (requires { o.value_or_default(); }) text += Show(o.value_or_default());
    else text += Auto();
    text += o.is_session_override() ? T(" (session)",u8" (oturum)") :
            chosen ? T(" (manual)",u8" (elle)") : T(" (default)",u8" (varsayılan)");
    return text;
}
struct Row { const char* key; const char* kind; std::string (*read)(Config&); };
inline void Inventory(Config& c)
{
    static const Row rows[] = {
#define OPTION222(field, kind) { #field, kind, [](Config& x) { return Values(x.field); } },
#include "Inventory222.inc"
#undef OPTION222
    };
    static ImGuiTextFilter search;
    static int page = 0;
    ImGui::TextWrapped("%s", T("Preference -> session request. Save to persist edits. Effective values without feedback are unverified.",
        u8"Tercih -> oturum isteği. Değişiklikleri kaydedin. Geri bildirim olmayan sonuçlar doğrulanmadı."));
    if (search.Draw(T("Find###find222", u8"Ara###find222"), -ImGui::GetFontSize() * 4)) page = 0;
    int found = 0;
    constexpr int perPage = 6;
    for (const auto& row : rows)
    {
        if (!search.PassFilter(row.key)) continue;
        if (found++ / perPage != page) continue;
        const auto tag = std::string_view(row.kind);
        const char* kind = !Turkish() ? row.kind : tag == "Legacy" ? T("",u8"Eski") :
            tag == "Internal" ? T("",u8"İç") : tag == "Diagnostic" ? T("",u8"Tanılama") : T("",u8"Ayar");
        ImGui::TextWrapped("%s  [%s]", row.key, kind);
        ImGui::TextWrapped("%s", row.read(c).c_str());
    }
    if (ImGui::SmallButton("<##prev222") && page > 0) --page;
    ImGui::SameLine();
    ImGui::Text("%d / %d", found ? page + 1 : 0, (found + perPage - 1) / perPage);
    ImGui::SameLine();
    if (ImGui::SmallButton(">##next222") && (page + 1) * perPage < found) ++page;
}
inline const char* Latency(LowLatencyMode mode)
{
    switch (mode)
    {
    case LowLatencyMode::None: return Switch(false);
    case LowLatencyMode::Auto: return Auto();
    case LowLatencyMode::LatencyFlex: return "LatencyFlex";
    case LowLatencyMode::AntiLag2: return "Anti-Lag 2";
    case LowLatencyMode::AntiLagVk: return "Anti-Lag Vulkan";
    case LowLatencyMode::XeLL: return "XeLL";
    case LowLatencyMode::Reflex: return "Reflex";
    case LowLatencyMode::FpsLimiter: return T("FPS limiter",u8"FPS sınırı");
    default: return Unknown();
    }
}
inline void Draw(Config& c, State& state, bool basic, GameAdvice::Probe probe = {})
{
    using namespace DlssNr::Status222;
    const auto now = GetTickCount64();
    const auto v = monitor.Read(now);
    const auto& f = v.frame;
    const auto& n = v.model;
    const bool nr = c.DlssNrEnabled.value_or_default();
    const bool silver = c.MochizukiInt4.value_or_default();
    const bool confirmed = nr && v.valid && f.result && v.modelKnown && n.frames && !n.building && !n.failed;
    const bool native = state.activeFgInput == FGInput::NvngxFG;
    const bool runtime = DlssNr::Backend::PresentRuntimeSupported();
    const auto session = OpenFG::Session(c, state, state.swapchainApi, runtime);
    const bool fallback = session.path == OpenFG::Path::VkFsrFallback;
    const bool open = state.activeFgNvngx == FGNvngxReplacement::OpenFG ||
                      (!native && !fallback && state.openFgActive && state.activeFgOutput == FGOutput::FSRFG);
    std::string engine = open ? std::string("OpenFG") : Show(state.activeFgOutput);
    if (native)
    {
        switch (state.activeFgNvngx)
        {
        case FGNvngxReplacement::None: engine = "DLSSG"; break;
        case FGNvngxReplacement::Nukems: engine = "Nukem"; break;
        case FGNvngxReplacement::Arturs: engine = "Enabler"; break;
        case FGNvngxReplacement::FFX: engine = "FFX"; break;
        case FGNvngxReplacement::Combo: engine = "Combo"; break;
        case FGNvngxReplacement::OpenFG: engine = "OpenFG"; break;
        default: engine = Unknown(); break;
        }
    }
    const char* model = !nr ? Switch(false) : v.modelKnown && n.building ?
        (c.MochizukiAco.value_or_default() ? T("Preparing (ACO requested)",u8"Hazırlanıyor (ACO istendi)") :
                                            T("Preparing",u8"Hazırlanıyor")) :
        !confirmed ? Unknown() : n.optimized ? "Silver Optimized" : n.smallOptimized ? "Small Optimized" :
        T("Standard",u8"Standart");
    const bool more = ImGui::CollapsingHeader(T("Effective settings###status222",u8"Etkin ayarlar###status222"));
    ImGui::TextWrapped("NR %s  /  FG %s  /  %s %s", model, engine.c_str(),
                       T("Requested",u8"İstek"), Switch(c.IsFGEnabled()));
    auto warn = [](const char* text) { ImGui::TextWrapped("%s", text); };
    if (state.fgSettingsChanged) warn(T("FG changes require saving and a restart.",u8"FG değişikliği için kaydedip yeniden başlatın."));
    OpenFG::Warn(c, state, runtime, Turkish(), [](const char* effect, const char* reason) {
        ImGui::TextWrapped("%s %s", effect, reason);
    });
    using P = OpenFG::Path;
    const bool refusedNative = (session.path == P::VkChild || session.path == P::VkUpscaler) &&
                               OpenFG::launched.native && !c.OpenFGVulkanNative.value_or_default();
    if (session.blocked)
        ImGui::TextWrapped("%s %s", T("Session FG off.",u8"Oturumda FG kapalı."), OpenFG::Explain(session.reason, Turkish()));
    else if (fallback)
        warn(T("OpenFG unavailable on this Vulkan device. FSR FG fallback selected.",
               u8"Bu Vulkan aygıtında OpenFG kullanılamıyor. FSR FG yedek yolu seçildi."));
    else if (open)
    {
        const char* path = session.path == P::VkNative ? "Vulkan Native" :
                           session.path == P::VkChild ? T("Vulkan, D3D12 child",u8"Vulkan, D3D12 çocuk pencere") :
                           session.path == P::VkUpscaler ? "Vulkan SR" :
                           session.path == P::Bridge ? "DX11 -> DX12" : session.path == P::Game ? "DLSSG / Nvngx" :
                           session.path == P::Direct ? "DX12" : Unknown();
        ImGui::TextWrapped("%s %s", T("Session route",u8"Oturum yolu"), path);
        if (refusedNative)
            warn(T("Vulkan Native unavailable in this session.",u8"Bu oturumda Vulkan Native kullanılamıyor."));
    }
    if ((session.reason == OpenFG::Reason::Device || fallback || refusedNative) &&
        OpenFG::Pending(c, state, runtime).open)
        warn(T("Next start will request OpenFG again.",u8"Sonraki açılışta OpenFG yeniden istenecek."));
    if (nr && v.modelKnown && n.failed) warn(T("NR failed. Check the model files.",u8"NR başarısız. Model dosyalarını kontrol edin."));
    if (confirmed && silver && !n.optimized) warn(T("Silver Optimized was requested but was not accepted.",u8"Silver Optimized istendi, ağ kabul etmedi."));
    if (nr && c.MochizukiGhost503.value_or_default())
    {
        unsigned reasons = GhostReasons(v);
        if (!c.MochizukiTemporal.value_or_default()) reasons |= TemporalOff;
        if (!c.MochizukiApplyModel.value_or_default()) reasons |= ModelOff;
        if (!c.MochizukiUseDepth.value_or_default()) reasons |= DisabledDepth;
        if (!silver || (confirmed && !n.optimized)) reasons |= NoSilver;
        if (reasons & TemporalOff) warn(T("Enable temporal history for #503.",u8"#503 için Zamansal geçmişi açın."));
        if (reasons & DirectionUnknown) warn(T("#503 depth direction unverified.",u8"#503 derinlik yönü doğrulanamadı."));
        if (reasons & Cut) warn(T("#503 history reset or scene cut.",u8"#503 geçmiş sıfırlaması veya sahne kesimi."));
        if (reasons & Cropped) warn(T("#503 blocked by continuity crop.",u8"Süreklilik kırpması #503'ü engelliyor."));
        if (reasons & ResourceError) warn(T("#503 resource setup failed.",u8"#503 kaynağı oluşturulamadı."));
        if (reasons & Delayed) warn(T("#503 needs the current frame.",u8"#503 güncel kare gerektirir."));
        if (reasons & Bypassed) warn(T("Original input passed through.",u8"Özgün girdi doğrudan geçirildi."));
        if (reasons & Busy) warn(T("#503 commands unavailable for this frame.",u8"Bu karede #503 komutu kaydedilemedi."));
        if (reasons & NoSilver) warn(T("#503 requires Silver Optimized.",u8"#503 için Silver Optimized gerekir."));
        if (reasons & (DisabledDepth | MissingDepth))
            warn(T("#503 needs real depth.",u8"#503 gerçek derinlik bekliyor."));
        if (reasons & (ModelOff | NoResult))
            warn(T("#503 needs model output.",u8"#503 model çıktısı bekliyor."));
        if (reasons & NoMotion) warn(T("#503 needs current motion.",u8"#503 güncel hareket bekliyor."));
        if (reasons & Warped) warn(T("#503 blocked by foveation.",u8"Merkez ağırlıklı çözünürlük #503'ü engelliyor."));
        if (reasons == Unconfirmed) warn(T("#503 was not accepted.",u8"#503 kabul edilmedi."));
        if (reasons == Unverified) warn(T("NR source unverified.",u8"NR kaynak karesi doğrulanamadı."));
        if (reasons == Pending || (!reasons && !confirmed)) warn(T("#503 waiting for a verified frame.",u8"#503 doğrulanmış kare bekliyor."));
        if (reasons == FirstFrame) warn(T("#503 initializing history.",u8"#503 geçmişi hazırlanıyor."));
        if (!reasons && confirmed) warn(f.combined ? "#503 + Boiling" : "#503");
    }
    if (nr && v.valid && more)
    {
        const char* from = f.receipt.output == Output::Current ? T("Current", u8"Güncel") :
                           f.receipt.output == Output::Delayed ? T("Delayed", u8"Gecikmeli") :
                           f.receipt.output == Output::Bypass ? T("Original", u8"Özgün") :
                           f.receipt.output == Output::Failed ? T("Unavailable",u8"Kullanılamıyor") : Unknown();
        ImGui::TextWrapped("%s %s  ·  %llu / %llu", T("NR input / source",u8"NR girdi / kaynak"), from,
                           (unsigned long long)f.receipt.input, (unsigned long long)f.receipt.source);
        if (f.recorded)
            warn(f.completed ? T("#503 GPU work completed", u8"#503 GPU işlemi tamamlandı") :
                 f.receipt.submitted ? T("#503 commands submitted",u8"#503 komutları gönderildi") :
                                       T("#503 commands recorded",u8"#503 komutları kaydedildi"));
    }
    if (nr && confirmed && n.pass == 7 && c.MochizukiFrameReuse.value_or_default())
        warn(T("Sade suspends Frame Reuse.",u8"Sade sırasında Frame Reuse beklemede."));
    if (nr && state.swapchainApi == API::DX12 && !DlssNr::Continuity::ReuseAllowed(c))
        warn(T("Frame Reuse mode blocks DX12 continuity. Select forward or disable reuse.",
               u8"Frame Reuse modu DX12 sürekliliğini engelliyor. İleri modu seçin veya yeniden kullanımı kapatın."));
    if (c.NrPersonPartition.value_or_default())
    {
        const bool before = DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::BeforeSr &&
                            (!c.DlssNrPresent.value_or_default() || state.currentFeature);
        warn(DlssNr::Person::Describe(DlssNr::Person::Summary(c, v, before, now, DlssNr::AmdBridge::PersonAvailability), Turkish()));
    }
    if (!more) return;
    GameAdvice::Panel(c, state, v, now, Turkish(), basic, probe);
    if (v.valid)
    {
        const char* point = f.path == Path::Present ? "Present" : f.path == Path::Before ? "Pre-SR" : "Post-SR";
        ImGui::TextWrapped("%s  %ux%u  #%llu  /  %s %llu", point, f.width, f.height, f.serial,
                           T("generation",u8"nesil"), static_cast<unsigned long long>(v.generation));
        ImGui::TextWrapped("%s %s  /  %s %s", f.f5 ? "F5" : T("Motion",u8"Hareket"), Switch(f.motion),
                           T("Depth",u8"Derinlik"), Switch(f.realDepth));
    }
    if (confirmed)
        ImGui::TextWrapped("%s #%llu  /  %s  /  %s", T("Model sample",u8"Model örneği"),
            static_cast<unsigned long long>(n.frames), n.architecture == 2 ? "ACO" :
            n.architecture == 1 ? "RDNA3 FP16" : n.architecture == 3 ? "RDNA2" : "FP8",
            n.pass == 7 ? "Sade" : n.pass == 4 ? "Frame Reuse" : n.pass == 3 ? "Spatial" :
            n.pass == 2 ? "Temporal" : n.pass == 1 ? "Normal" : Unknown());
    const auto api = state.swapchainApi;
    ImGui::TextWrapped("%s  /  %s %s  /  %s %s", api == API::DX12 ? "DX12" : api == API::DX11 ? "DX11" :
        api == API::DX9 ? "DX9" : api == API::Vulkan ? "Vulkan" : api == API::OpenGL ? "OpenGL" : Unknown(),
        T("FG input",u8"FG girişi"), Show(state.activeFgInput).c_str(), T("Output",u8"Çıkış"), Show(state.activeFgOutput).c_str());
    ImGui::TextWrapped("%s %s  /  %s %s", T("Authority",u8"Yetki"),
        (c.FGFollowsGame() || state.GameDlssgBlocksOwnFG()) ? T("Game",u8"Oyun") : "Mod",
        T("Latency",u8"Gecikme"), Latency(InputCommon::active_output()));
    if (open) ImGui::TextWrapped("OpenFG %s  ->  %s", c.OpenFGPreset.value_or_default() == 1 ? "A" : "C", OpenFG::Status().c_str());
    if (c.DlssNrPresent.value_or_default() && (state.activeFgOutput == FGOutput::XeFG || c.FGOutput.value_or_default() == FGOutput::XeFG))
        warn(T("XeFG uses final-image motion even with an upscaler. FG can still need motion with NR off.",
               u8"Yükseltici varken de XeFG son görüntü hareketini kullanır. NR kapalıyken FG hareket isteyebilir."));
    ImGui::TextWrapped("%s %.1f  /  %s %.1f  /  %s %.1f", T("XeFG target",u8"XeFG hedefi"),
        c.FGXeFGFramerateTargetDMFG.value_or_default(), T("Global limit",u8"Genel sınır"), c.FramerateLimit.value_or_default(),
        T("Limiter target",u8"Sınırlayıcı hedefi"), FrameLimit::targetFps());
    const bool generating = state.activeFgNvngx == FGNvngxReplacement::OpenFG &&
                            state.dlssgDetectedInterpolationCount > 0 && Nvngx_OpenFG::Generating();
    const float real = generating ? Nvngx_OpenFG::RealFps() : 0.f;
    auto& p = LemmyBench222::panel;
    if (real > 0.f) ImGui::TextWrapped("%s %.1f", T("Real FPS",u8"Gerçek FPS"), real);
    else if (p.phase == LemmyBench222::Phase::Done && !p.worker.busy.load(std::memory_order_acquire) &&
        (p.worker.copy || p.worker.success))
        ImGui::TextWrapped("%s  %s", T("Last measurement",u8"Son ölçüm"), p.worker.summary.c_str());
    else warn(T("Real FPS unverified. Use Measurement.",u8"Gerçek FPS doğrulanmadı. Ölçüm'ü kullanın."));
    if (basic) return;
    if (c.LemmyMatchMigrated)
        ImGui::TextWrapped("%s  %.2f / %.2f / %s / %s", T("Legacy tone, colour, black, light",u8"Eski ton, renk, siyah, ışık"),
            c.LemmyToneFidelity.value_or_default(), c.LemmyColourFidelity.value_or_default(),
            Switch(c.LemmyAdaptiveBlack.value_or_default()), Switch(c.LemmyLightColour.value_or_default()));
    Inventory(c);
}
} // namespace Effective222
