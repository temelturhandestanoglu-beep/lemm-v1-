#include "pch.h"
#include "amd/PresentExperimental.h"
#include "amd/AmdBridge.h"
#include "amd/AmdPreSr.h"
#include "amd/VulkanSeam.h"
#include "backend/Selector.h"
#include "backend/MochizukiBackend.h"
#include "backend/ContinuityReuse.h"
#include "backend/mochizuki_runtime/MochizukiNrControls.h"
#include "person/PersonSettings.h"
#include "person/PersonSummary.h"
#include "person/FaceModel.h"
#include "DlssNrFeature_Vk.h"

#include "DlssNr.h"
#include "DlssNr_ExposureScan.h"

#include <Config.h>
#include <framegen/openfg/OpenFG_Route.h>
#include <Util.h>
#include <hooks/D3D12_Hooks.h>
#include <menu/menu_common.h>

#include <imgui/imgui.h>

#include <string>
#include <unordered_map>
#include <algorithm>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>

#include <menu/i18n/MenuLocaleImGui.h>
#include "amd/DividerMenu222.h"

namespace LemmyHud213
{
extern std::atomic<uint64_t> session;
}

namespace DlssNr
{

// The "(?)" marker every control carries, matching the rest of the menu.
static void HelpMarker(const char* tip)
{
    ImGui::SameLine();
    ImGui::TextDisabled("(?)");

    if (ImGui::IsItemHovered())
    {
        ImGui::BeginTooltip();
        ImGui::PushTextWrapPos(ImGui::GetFontSize() * 40.0f);
        ImGui::TextUnformatted(tip);
        ImGui::PopTextWrapPos();
        ImGui::EndTooltip();
    }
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

// GPU time the game's queue spends on the model each frame, from the bridge's timestamps.
static void NeuralPassLine(Config* config, const char* help)
{
    const float ms = DlssNr::AmdBridge::NeuralMs();
    if (ms <= 0 || !config->DlssNrEnabled.value_or_default())
        return;
    ImGui::TextColored(ImVec4(0.4f, 0.9f, 0.5f, 1.0f), "Neural pass: %.1f ms per frame (%.0f fps on its own)", ms,
                       1000.f / ms);
    if (help)
        HelpMarker(help);
}

// Show only the first incompatible setting. A compatible configuration alone cannot prove that the
// current frame passed the motion, timing, memory and readiness checks in AmdBridge.
static void ContinuitySettingNotice(Config* config, bool nativeBefore)
{
    if (!nativeBefore)
        ImGui::TextWrapped("Continuity needs native DX12 before upscaling.");
    else if (!DlssNr::Continuity::ReuseAllowed(*config))
        ImGui::TextWrapped("Disable Frame Reuse or use a forward mode. Split needs one real pass or a fast mode.");
    else if (config->MochizukiDynamicResolution.value_or_default() != "auto")
        ImGui::TextWrapped("Continuity needs Auto dynamic resolution.");
    else if (!config->MochizukiTemporal.value_or_default())
        ImGui::TextWrapped("Continuity needs temporal processing.");
    else if (config->NrFoveation.value_or_default() < 0 || config->NrFoveation.value_or_default() > 3)
        ImGui::TextWrapped("Continuity supports Off, Light, Medium or Strong foveation.");
    else if (config->NrPersonPartition.value_or_default() && DlssNr::AmdBridge::PersonRunning())
        ImGui::TextWrapped("Person protection is blocking continuity.");
    else if (config->MochizukiPreprocess.value_or_default())
        ImGui::TextWrapped("Preprocessing is blocking continuity.");
    else if (config->MochizukiJitterHistory.value_or_default())
        ImGui::TextWrapped("Jitter history correction is blocking continuity.");
    else if (config->MochizukiRenoSourceEncoding.value_or_default() != 0)
        ImGui::TextWrapped("Continuity needs source encoding from the format.");
    else if (config->MochizukiRenoFollowInputRes.value_or_default())
        ImGui::TextWrapped("Following render resolution is blocking continuity.");
}

// Foveated NR ([DlssNr] Foveation): before the upscaler (mochizuki) and NR without upscaling.
static void FoveationControls(Config* config)
{
    int mode = std::clamp(config->NrFoveation.value_or_default(), 0, 4);
    if (ImGui::Combo("Foveated NR (experimental)", &mode, "Off\0Light\0Medium\0Strong\0Custom (INI)\0"))
        config->NrFoveation = mode;
    HelpMarker("The network runs on a smaller copy of the frame: full resolution in the centre, lower toward"
               "\nthe edges, and its change is put back on the full frame, so the game's own detail stays"
               "\neverywhere and only the effect gets softer at the sides. NR pixels at 16:9: about 80% light,"
               "\n70% medium, 45-50% strong. Each change rebuilds the network and restarts its history."
               "\nBefore the upscaler it runs with mochizuki only (the render frame is warped, the upscaler"
               "\nkeeps its jitter); off while person protection runs."
               "\nCustom takes FoveationCentreWidth/Height, FoveationFalloff and FoveationEdge from the INI.");
}

// Lemmylevni 2.1: NR without upscaling's image guard (dlssnr/amd/GoruntuKoruma.h). Old games: the frame NR changes
// is the final image, so its tone, colour and HUD can be checked against the game's own.
static void GoruntuKorumaControls(Config* config)
{
    if (!ImGui::TreeNode("Lemmylevni image guard (old games)"))
        return;
    // The new slider replaces the old controls, but must not opt an existing profile into a new shader.
    const bool canMatch = DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki &&
                          AmdPresentExperimental::IsTarget() && !State::Instance().currentFeature &&
                          DlssNr::Backend::MochizukiPlacementNow() != DlssNr::Backend::MochizukiPlace::Present;
    if (canMatch)
    {
        float match = std::clamp(config->LemmyLevelMatch.value_or_default(), 0.f, 1.f) * 100.f;
        if (ImGui::SliderFloat("Tone and colour match", &match, 0.f, 100.f, "%.0f%%"))
            config->ChooseLevelMatch(std::clamp(match, 0.f, 100.f) / 100.f);
        HelpMarker("Takes back the average shift NR makes in light and colour, area by area. The detail NR adds stays."
                   "\nAt zero it is off. The higher it is, the closer to the game's own light and colour."
                   "\nWorks without upscaling in 8-bit SDR or full-range 10-bit SDR (Rec.709, gamma 2.2).");
        const auto format = State::Instance().currentSwapchainDesc.BufferDesc.Format;
        const bool ten = format == DXGI_FORMAT_R10G10B10A2_UNORM;
        // The D3D10/11 bridges use the UNORM twin of these back buffers.
        const bool srgbTwin = format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB || format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB;
        if (match > 0.f &&
            (config->MochizukiRenoSourceEncoding.value_or_default() > 1u ||
             (format != DXGI_FORMAT_UNKNOWN && !srgbTwin && !AmdPresentExperimental::SdrBackBuffer(format)) ||
             (ten && !PresentOutput::current.space.valid)))
            ImGui::TextWrapped("Tone and colour match needs 8-bit SDR or confirmed full-range 10-bit SDR "
                               "(Rec.709, gamma 2.2).");
    }
    // The older tone and colour controls also applied where the new slider is unavailable.
    if (config->LemmyMatchMigrated)
    {
        if (canMatch)
            ImGui::TextWrapped("Your 2.1.15 colour settings are preserved. Move the slider to replace them with "
                               "tone and colour match.");
        else
            ImGui::TextWrapped("Your 2.1.15 colour settings are preserved. Tone and colour match is unavailable here.");
        if (ImGui::SmallButton("Turn off previous colour corrections"))
            config->ChooseLevelMatch(0.f);
    }
    if (canMatch)
    {
        const auto capture = LemmyCapture216::Current();
        const bool busy = capture == LemmyCapture216::Pending || capture == LemmyCapture216::Saving;
        ImGui::BeginDisabled(busy);
        if (ImGui::SmallButton("Save one frame for comparison"))
            LemmyCapture216::Request();
        ImGui::EndDisabled();
        HelpMarker("Saves the game, raw NR and final image locally. Includes game HUD. No upload."
                   "\nRequires 8-bit SDR, no upscaling, no foveation and no delayed Frame Reuse.");
        if (busy)
            ImGui::TextDisabled("Saving the comparison...");
        else if (capture == LemmyCapture216::Saved)
            ImGui::TextWrapped("Open karsilastir.html in the latest folder under LocalAppData\\Lemmylevni\\Kareler.");
        else if (capture == LemmyCapture216::Unsupported)
            ImGui::TextWrapped("No aligned SDR frame. Check NR, foveation and Frame Reuse.");
        else if (capture == LemmyCapture216::Error)
            ImGui::TextWrapped("Could not save the comparison. Check disk space and permissions.");
    }
    bool dither = config->LemmyDither.value_or_default();
    if (ImGui::Checkbox("Dither (no banding)", &dither))
        config->LemmyDither = dither;
    HelpMarker("Adds invisible noise of half a step before NR's result is rounded to the screen's 8 bits, so"
               "\nsmooth gradients (sky, fog, dark scenes) show no bands.");
    bool temporalGuard = config->LemmyGuardTemporal.value_or_default();
    if (ImGui::Checkbox("Stable still areas (experimental)", &temporalGuard))
        config->LemmyGuardTemporal = temporalGuard;
    if (temporalGuard && State::Instance().currentSwapchainDesc.BufferDesc.Format == DXGI_FORMAT_R10G10B10A2_UNORM)
        ImGui::TextWrapped("Stable still areas can only be enabled in 8-bit SDR. Your selection is retained.");
    if (AmdPresentExperimental::GuardDelayedNow())
        ImGui::TextWrapped("Frame Reuse can show an older NR frame. Without its matching source, tone and colour, "
                           "halo, HUD and temporal corrections pause.");
    ImGui::TreePop();
}

// Person protection (NrPersonPartition, person/), drawn in the mochizuki pages: passes are the page's.
static void PersonProtectionControls(Config* config, UINT passes)
{
    static int checkedModel = -1;
    bool on = config->NrPersonPartition.value_or_default();
    using Availability = DlssNr::Person::Availability;
    int model = std::clamp(config->NrPersonModel.value_or_default(), 0, 2);
    const bool tr = strcmp(MenuLocale::ActiveCode(), "tr") == 0;
    auto invalidate = [] {
        if (AmdBridge::PersonRunning()) AmdBridge::InvalidateHistory();
        else Status222::monitor.Clear();
    };
    if (ImGui::Checkbox("Person protection", &on))
    {
        checkedModel = -1;
        config->NrPersonPartition = on;
        invalidate();
    }
    HelpMarker("Experimental. Finds people in the frame on the CPU, in a process of its own, and with two or more"
               "\npasses keeps the first pass's result on them; the rest of the frame takes every pass. With one pass"
               "\nonly the strength and detail below act. Needs the person-model folder beside OptiScaler (models"
               "\nand ONNX Runtime). Where the mask is missing, late or the game's motion and depth are unusable, the"
               "\nframe keeps NR as it is. Off by default.");
    const bool changed = ImGui::Combo("Person model", &model, "PP-HumanSeg\0YOLO11n-seg\0YuNet (faces only)\0");
    if (changed)
    {
        checkedModel = -1;
        config->NrPersonModel = model;
        invalidate();
    }
    HelpMarker("Only the chosen model runs. PP-HumanSeg (default) and YOLO11n-seg cover the whole body; YuNet"
               "\nkeeps a soft oval on each face it finds, so hair and clothes take every pass. Small, turned or"
               "\nhidden faces can be missed. CPU time per mask, measured on an 8-core desktop CPU: about 6 ms,"
               "\n40 ms and 2 ms. A change restarts the model.");
    const bool refresh = ImGui::Button("Check person files again");
    const auto now = GetTickCount64();
    const auto view = Status222::monitor.Read(now);
    const bool before = Backend::MochizukiPlacementNow() == Backend::MochizukiPlace::BeforeSr &&
                        (!config->DlssNrPresent.value_or_default() || State::Instance().currentFeature);
    const auto request = Person::Summary(*config, view, before, now, AmdBridge::PersonAvailability);
    // Keep the manual report visible. Only clicks and model changes probe the files.
    if (refresh)
        checkedModel = model;
    if (checkedModel == model ||
        (request != Availability::Off && request != Availability::Unsupported && request != Availability::Ineffective))
    {
        const auto files = DlssNr::AmdBridge::PersonFiles(model, refresh || changed);
        ImGui::TextWrapped("Optional files are outside the standard package. Use person-model next to the DLL.");
        ImGui::TextWrapped("person-worker.exe  %s", Person::FileLabel(files.worker, tr));
        ImGui::TextWrapped("onnxruntime.dll  %s", Person::FileLabel(files.runtime, tr));
        ImGui::TextWrapped("%s  %s", Person::ModelName(model), Person::FileLabel(files.model, tr));
    }
    if (!on)
    {
        ImGui::TextWrapped("%s", Person::Describe(Availability::Off, tr));
        return;
    }
    if (model == 2)
    {
        const unsigned size = DlssNr::Person::Face::BoundedSize(config->NrFaceInputSize.value_or_default());
        int choice = size == 384 ? 1 : size == 416 ? 2 : size == 448 ? 3 : 0;
        static const char* sizes[] = { "320", "384", "416", "448" };
        if (ImGui::Combo("Face input size", &choice, sizes, 4))
        {
            config->NrFaceInputSize = choice == 1 ? 384 : choice == 2 ? 416 : choice == 3 ? 448 : 320;
            invalidate();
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
    const auto state = Person::Summary(*config, Status222::monitor.Read(now), before, now, AmdBridge::PersonAvailability);
    ImGui::TextWrapped("%s", Person::Describe(state, tr));
    if (passes > 1 && before)
        ImGui::TextWrapped("A valid mask preserves the first pass.");
    if (state == Availability::Failed || state == Availability::Applied)
        ImGui::TextWrapped("%s", AmdBridge::PersonStatus().c_str());
}

// mochizuki's RenoDX stage (backend/MochizukiRenoKeys.inc): RenoDX's own settings, drawn a group at a time where the
// page puts them. Passes, resolution and encoding rebuild the network, so they commit when the control is released;
// the rest apply on the next frame.
static void PassStatus217(Config* config)
{
    if (config->MochizukiRenoPassesMode.value_or_default() && config->MochizukiFrameReuse.value_or_default())
        ImGui::TextWrapped("Fast modes pause Frame Reuse and keep its settings.");
    MochizukiNrInfo info {};
    if (!DlssNr::Backend::MochizukiBackend::MochizukiInfo(info) ||
        info.struct_size < offsetof(MochizukiNrInfo, pass_path) + sizeof info.pass_path || info.failed || info.building)
    {
        ImGui::TextDisabled("Waiting for NR pass data.");
        return;
    }
    const auto variant = config->MochizukiRenoFastVariant.value_or_default();
    const bool restored = config->MochizukiRenoPassesMode.value_or_default() &&
                          !config->MochizukiRenoFastUseExtrapolation.value_or_default() && variant >= 1u && variant <= 4u;
    switch (info.pass_path)
    {
    case 1:
        // Runtime path 1 also covers the single-pass extrapolation route.
        if (config->MochizukiRenoPassesMode.value_or_default() &&
            config->MochizukiRenoFastUseExtrapolation.value_or_default())
            ImGui::TextDisabled("Fast extrapolation");
        else if (restored)
            ImGui::TextDisabled("Last NR path: one network pass");
        else
            ImGui::TextDisabled("Last NR path: real passes");
        break;
    case 2:
        if (restored && variant == 4u)
            ImGui::TextDisabled("Last NR path: Interleaved");
        else if (info.struct_size >= offsetof(MochizukiNrInfo, depth_path) + sizeof info.depth_path && info.depth_path == 2)
            ImGui::TextDisabled("Last NR path: temporal fallback with motion and depth protection");
        else if (info.struct_size >= offsetof(MochizukiNrInfo, depth_path) + sizeof info.depth_path &&
                 info.depth_path == 1)
            ImGui::TextDisabled("Last NR path: temporal fallback with motion, priming depth");
        else
            ImGui::TextDisabled("Last NR path: temporal fallback with motion");
        break;
    case 3:
        ImGui::TextDisabled("Last NR path: Sade using the current frame only");
        break;
    case 4:
        ImGui::TextDisabled("Last NR path: Frame Reuse");
        break;
    case 5:
    case 6:
    case 7:
        ImGui::TextDisabled("Last NR path: Sade");
        break;
    default:
        ImGui::TextDisabled("Waiting for NR pass data.");
        break;
    }
}

static bool RenoChoice(std::string_view key, const char* label, int* v, int lo, int hi)
{
    if (key.ends_with("Style"))
        return ImGui::Combo(label, v, "Standard\0Natural\0Cinematic\0");
    static const std::pair<std::string_view, const char*> combos[] = {
        { "MochizukiRenoTransferMode", "Bounded ratio\0Consistent\0" },
        { "MochizukiRenoDetailStability", "Auto\0Off\0Always\0" },
        { "MochizukiRenoLookUpsample", "Auto\0Edge-aware\0Classic\0Area input\0" },
        { "MochizukiRenoLookStabilize", "Off\0Static\0Motion\0" },
        { "MochizukiRenoSdrBlackRestore", "Auto\0Every block\0Smooth\0Off\0" },
        { "MochizukiRenoDisplayPedestal", "Auto\0Always\0Smooth\0Off\0" },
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

// Sanitize both INI input and typed edits. Merely opening the menu must not rewrite a saved profile.
static void FastStrengthSlider(const char* label, CustomOptional<float>& option, float lo, float hi, float def)
{
    const auto bounded = [=](float v) { return std::isfinite(v) ? std::clamp(v, lo, hi) : def; };
    float value = bounded(option.value_or_default());
    if (ImGui::SliderFloat(label, &value, lo, hi, "%.2f"))
        option = bounded(value);
}

// Both menus share one explicit choice. Viewing old INI files must never migrate their hidden FastMethod.
static int PassMode217(Config* config, bool basic = false)
{
    const bool fast = config->MochizukiRenoPassesMode.value_or_default() != 0;
    const bool extrapolate = config->MochizukiRenoFastUseExtrapolation.value_or_default();
    const auto variant = config->MochizukiRenoFastVariant.value_or_default();
    const int choice = variant >= 1u && variant <= 4u ? int(variant) + 2 : 1;
    int mode = !fast ? 0 : extrapolate ? 2 : choice;
    int index = basic && mode >= 3 ? 3 : mode;
    const char* options = "Real passes\0Sade\0Fast extrapolation\0Feedback\0Hybrid\0Edit strength\0Interleaved\0";
    if (basic)
    {
        // Keep an active advanced choice visible without offering the other advanced modes.
        switch (mode)
        {
        case 3: options = "Real passes\0Sade\0Fast extrapolation\0Feedback\0"; break;
        case 4: options = "Real passes\0Sade\0Fast extrapolation\0Hybrid\0"; break;
        case 5: options = "Real passes\0Sade\0Fast extrapolation\0Edit strength\0"; break;
        case 6: options = "Real passes\0Sade\0Fast extrapolation\0Interleaved\0"; break;
        default: options = "Real passes\0Sade\0Fast extrapolation\0"; break;
        }
    }
    if (ImGui::Combo("Passes mode", &index, options) && (!basic || index < 3))
    {
        mode = index;
        const auto selected = mode >= 3 ? uint32_t(mode - 2) : 0u;
        if (variant != selected)
            config->MochizukiRenoFastVariant = selected;
        if (extrapolate != (mode == 2))
            config->MochizukiRenoFastUseExtrapolation = (mode == 2);
        if (fast != (mode != 0))
            config->MochizukiRenoPassesMode = mode == 0 ? 0u : 1u;
        config->RestorePassStrength();
    }
    if (mode >= 3)
        HelpMarker("Feedback, Hybrid and Interleaved require motion vectors. Without them only one plain pass runs. Edit strength scales the current edit.");
    else
        HelpMarker("Real passes run in sequence. Sade alternates two stages. Extrapolation strengthens a single pass.");
    return mode;
}

// The settings of one MochizukiRenoKeys.inc group, or the key `only` alone; `skip` leaves one key out.
static void MochizukiRenoGroup(Config* config, int wanted, std::string_view only = {}, std::string_view skip = {})
{
    const bool unlock = config->MochizukiRenoUnlockPasses.value_or_default();
    if (wanted == 2 && only.empty() && skip != "MochizukiRenoPassesMode")
        PassMode217(config);
    const auto variant = config->MochizukiRenoFastUseExtrapolation.value_or_default()
                             ? 0u : config->MochizukiRenoFastVariant.value_or_default();
    // One control per setting. Frame Reuse has its own named, mode-aware controls in Model.
    const auto shown = [&](std::string_view key, int group)
    {
        if (key == "MochizukiRenoPassesMode" || key == "MochizukiRenoFastUseExtrapolation" ||
            key == "MochizukiRenoFastVariant")
            return false; // All three settings belong to the single pass-mode picker.
        if (key.ends_with("SkinEngineAuto") || key.ends_with("SkinStructureEngineAuto"))
            return false; // One slider per pass. Negative selects the engine without discarding the manual amount.
        if (!only.empty())
            return key == only;
        if (group != wanted || key == skip || key.starts_with("MochizukiFrameReuse"))
            return false;
        if (group == 2)
        {
            if (key.starts_with("MochizukiRenoFast"))
            {
                if (!config->MochizukiRenoPassesMode.value_or_default())
                    return false;
                switch (variant)
                {
                case 1: return key.starts_with("MochizukiRenoFastFeedback");
                case 2: return key.starts_with("MochizukiRenoFastHybrid");
                case 3: return key == "MochizukiRenoFastEditStrength";
                case 4: return key == "MochizukiRenoFastInterleavedPasses";
                default: return key == "MochizukiRenoFastStrength";
                }
            }
            if (config->MochizukiRenoPassesMode.value_or_default() != 0)
                return false;
        }
        if (group >= 3 && group <= 5 && !key.ends_with("Transfer") && !key.ends_with("Color") &&
            !key.ends_with("Intensity") && !key.ends_with("FollowPass1"))
        {
            if (group == 3)
                return !config->MochizukiRenoPass2FollowPass1.value_or_default();
            if (group == 4)
                return !config->MochizukiRenoPass3FollowPass1.value_or_default();
            return !config->MochizukiRenoPass4FollowPass1.value_or_default();
        }
        return true;
    };
    auto skinMode = [&](std::string_view key) -> CustomOptional<bool>*
    {
        if (key == "MochizukiRenoSkinStructure") return &config->MochizukiRenoSkinStructureEngineAuto;
        if (key == "MochizukiRenoPass2Skin") return &config->MochizukiRenoPass2SkinEngineAuto;
        if (key == "MochizukiRenoPass3Skin") return &config->MochizukiRenoPass3SkinEngineAuto;
        if (key == "MochizukiRenoPass4Skin") return &config->MochizukiRenoPass4SkinEngineAuto;
        return nullptr;
    };
    const auto rebuilds = [](std::string_view key)
    { return key == "MochizukiRenoResolutionScale" || key == "MochizukiRenoLinearUnitNits"; };
    const auto caption = [&](std::string_view key, const char* label)
    {
        if (key == "MochizukiRenoFastStrength")
            return config->MochizukiRenoFastUseExtrapolation.value_or_default() ? "Extrapolation strength"
                                                                               : "Sade strength";
        if (key == "MochizukiRenoFastEditStrength")
            return "Single-pass effect";
        if (key == "MochizukiRenoLookStrength")
            return "Look contribution";
        if (key == "MochizukiRenoIntensity")
            return "Network intensity";
        return label;
    };
#define MZR_F(name, def, lo, hi, group, label, member, help)                                                           \
    if (shown(#name, group))                                                                                           \
    {                                                                                                                  \
        if (auto* automatic = skinMode(#name))  \
        {  \
            float v = automatic->value_or_default() ? -1.f : std::clamp(config->name.value_or_default(), 0.f, 1.f);  \
            if (ImGui::SliderFloat(label, &v, -1.f, 1.f, v < 0.f ? "Auto" : "%.2f"))  \
            {  \
                *automatic = v < 0.f;  \
                if (v >= 0.f)  \
                    config->name = std::clamp(v, 0.f, 1.f);  \
            }  \
        }  \
        else if (rebuilds(#name))                                                                                           \
            DeferredSlider(label, &config->name, lo, hi, def);                                                         \
        else if (std::string_view(#name) == "MochizukiRenoFastStrength")                                               \
        {                                                                                                              \
            float strength = Config::PassStrength(config->name.value_or_default());                                    \
            if (ImGui::SliderFloat(caption(#name, label), &strength, lo, hi, "%.2f"))                                 \
                config->EditPassStrength(strength);                                                                    \
        }                                                                                                              \
        else if (std::string_view(#name).starts_with("MochizukiRenoFast"))                                             \
            FastStrengthSlider(caption(#name, label), config->name, lo, hi, def);                                      \
        else if (float v = config->name.value_or_default();                                                            \
                 ImGui::SliderFloat(caption(#name, label), &v, lo, hi, "%.2f"))                                        \
            config->name = v;                                                                                          \
        if (std::string_view(#name) == "MochizukiRenoFastStrength" &&                                                  \
            config->MochizukiRenoFastUseExtrapolation.value_or_default())                                              \
            HelpMarker("Extrapolation's strength, as the legacy pass count it stands for.");                           \
        else                                                                                                           \
            HelpMarker(help);                                                                                          \
    }
#define MZR_U(name, def, lo, hi, group, label, member, help)                                                           \
    if (shown(#name, group))                                                                                           \
    {                                                                                                                  \
        int v = int(std::clamp(config->name.value_or_default(), uint32_t(lo), uint32_t(hi)));                                          \
        const int top = std::string_view(#name) == "MochizukiRenoPasses" && !unlock ? 4 : hi;                          \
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
    // Clamp only on an explicit relock. Merely drawing a style or intensity control must not edit the profile.
    if (unlock && !config->MochizukiRenoUnlockPasses.value_or_default() &&
        config->MochizukiRenoPasses.value_or_default() > 4)
        config->MochizukiRenoPasses = 4u;
}

static void PassEditor(Config* config)
{
    const auto renoPasses = config->MochizukiRenoPasses.value_or_default();
    static int editPass = 0;
    ImGui::Combo("Edit pass", &editPass, "Pass 2\0Pass 3\0Pass 4 and later\0");
    HelpMarker("Editing a pass does not change the pass count. Following pass 1 links style, local tone,"
               "\nstructure, skin and mask. Transfer, colour and intensity remain independent.");
    if (renoPasses < uint32_t(editPass + 2))
        ImGui::TextDisabled("Saved for a later pass count.");
    ImGui::PushID(editPass);
    MochizukiRenoGroup(config, 3 + editPass);
    ImGui::PopID();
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

static void UnsetPerson(Config* c)
{
    Unset(c->NrPersonPartition, c->NrPersonModel, c->NrFaceInputSize, c->NrPersonStrength, c->NrPersonDetailGain,
          c->NrPersonDebugMask);
}

// The mochizuki runtime's network, for its page: 1 the RX 7000 one (RDNA3: FP16 matrices, compiled by the driver), 2
// the same from ACO's gfx11 code, 3 the RX 6000 one (RDNA2: the matrices emulated in ALU), 0 the FP8 one or no
// session. `off`: why the RX 7000 or RX 6000 network stays off, when the runtime said so (its self-check failed: the
// status carries the reason, "[unsupported] ..." at the start); `offCard` then names the card family.
static uint32_t MochizukiNetwork(std::string& off, const char*& offCard)
{
    static constexpr std::string_view kNoNr = " (NO NR)";
    const std::string status = DlssNr::AmdBridge::Status();
    for (const auto& [tag, card] : { std::pair<std::string_view, const char*> { "RDNA3 network off: ", "RX 7000" },
                                     std::pair<std::string_view, const char*> { "RDNA2 network off: ", "RX 6000" } })
        if (const size_t at = status.find(tag); at != std::string::npos)
        {
            off = status.substr(at + tag.size());
            offCard = card;
            if (off.ends_with(kNoNr))
                off.resize(off.size() - kNoNr.size());
        }
    MochizukiNrInfo info {};
    return DlssNr::Backend::MochizukiBackend::MochizukiInfo(info) &&
                   info.struct_size >= offsetof(MochizukiNrInfo, network) + sizeof info.network
               ? info.network
               : 0;
}

// The RX 6000 network runs its INT8 form (MochizukiRdna2Int8, and the runtime took it).
static bool MochizukiInt8()
{
    MochizukiNrInfo info {};
    return DlssNr::Backend::MochizukiBackend::MochizukiInfo(info) &&
           info.struct_size >= offsetof(MochizukiNrInfo, rdna2_int8) + sizeof info.rdna2_int8 && info.rdna2_int8;
}

// Old INIs retain the network selection. RDNA4 no longer has per-network layer presets.
static void MochizukiNetworkControls(Config* config)
{
    std::string fp16Off;
    const char* offCard = "RX 7000";
    const uint32_t running = MochizukiNetwork(fp16Off, offCard);
    const bool fp16Net = running != 0 || !fp16Off.empty();
    const bool aco = config->MochizukiAco.value_or_default();
    // Advisory UI checks only. Keep disk access off the usual draw path, but pick up a repaired install.
    // The runtime still validates each requested bundle independently before using it.
    using MenuClock = std::chrono::steady_clock;
    static thread_local MenuClock::time_point refresh = (MenuClock::time_point::min)();
    static thread_local bool smallModel = false, experimentalFiles = false, optimizedFiles = false;
    const auto now = MenuClock::now();
    if (now >= refresh)
    {
        std::error_code ec;
        const auto data = Util::DllPath().parent_path() / L"dlssnr-amd";
        smallModel = std::filesystem::exists(data / L"dlssnr-small.bin", ec);
        experimentalFiles = smallModel &&
            std::filesystem::exists(data / L"aco" / L"r4-small" / L"shaders" / L"block-routes.txt", ec);
        optimizedFiles = std::filesystem::exists(data / L"aco" / L"r4-silver" / L"shaders" / L"block-routes.txt", ec);
        refresh = now + std::chrono::seconds(1);
    }

    const bool int4 = config->MochizukiInt4.value_or_default();
    const bool original = config->MochizukiOriginalModel.value_or_default();
    const bool experimental = config->MochizukiExperimental.value_or_default();
    int current = int4 ? 3 : original ? 2 : experimental ? 1 : 0;

    struct Choice
    {
        const char* name;
        const char* why; // null: it can run here
    };
    const Choice choices[] = {
        { "CC_SMALL_FP8",
          smallModel ? nullptr : "Needs dlssnr-amd\\dlssnr-small.bin, the model of NVIDIA's 310.9.16 DLL." },
        { "CC_SMALL_FP8_OPTIMIZED", fp16Net ? "Runs FP8 matrices, which only an RX 9000 has."
                                    : !aco  ? "Needs ACO machine code (Performance and advanced)."
                                    : !experimentalFiles
                                        ? "Missing Small network files."
                                        : nullptr },
        { "CC_SILVER_AARDWOLD", nullptr },
        { "CC_SILVER_AARDWOLD_OPTIMIZED", fp16Net ? "Made for the RX 9000 only."
                                          : !aco  ? "Needs ACO machine code (Performance and advanced)."
                                          : !optimizedFiles
                                              ? "Missing Silver network files."
                                              : nullptr },
    };
    if (choices[current].why)
        current = smallModel && !original && !int4 ? 0 : 2; // what runs when the chosen one can't
    if (ImGui::BeginCombo("Network", choices[current].name))
    {
        for (int i = 0; i < 4; ++i)
        {
            if (ImGui::Selectable(choices[i].name, i == current,
                                  choices[i].why ? ImGuiSelectableFlags_Disabled : ImGuiSelectableFlags_None))
            {
                config->MochizukiInt4 = i == 3;
                config->MochizukiOriginalModel = i >= 2;
                config->MochizukiExperimental = i == 1;
            }
            if (choices[i].why && ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
                ImGui::SetTooltip("%s", choices[i].why);
        }
        ImGui::EndCombo();
    }
    HelpMarker("CC_SMALL_FP8 is the default. On RX 9000, OPTIMIZED requires ACO."
               "\nThe first use builds weights locally. Image detail may differ from the standard network.");

    static const char* const profiles[] = { "Original", "Balanced Cinema", "Full N" };
    const auto selectedProfile = config->LemmyLookProfile.value_or_default();
    int profile = selectedProfile < uint32_t(IM_ARRAYSIZE(profiles)) ? int(selectedProfile) : 0;
    if (ImGui::Combo("NR image profile", &profile, profiles, IM_ARRAYSIZE(profiles)))
        config->LemmyLookProfile = uint32_t(profile);
    HelpMarker("Original keeps your manual look. Balanced Cinema softens contrast. Full N adds colour and texture.");
    if (profile != 0)
    {
        const float raw = config->LemmyLookStrength.value_or_default();
        float strength = std::isfinite(raw) ? std::clamp(raw, 0.f, 1.f) * 100.f : 0.f;
        if (ImGui::SliderFloat("Profile strength", &strength, 0.f, 100.f, "%.0f%%"))
            config->LemmyLookStrength = std::clamp(strength, 0.f, 100.f) / 100.f;
    }
    int halo = int(config->LemmyGuardHalo.value_or_default()) | (int(config->LemmyDualHalo.value_or_default()) << 1);
    if (ImGui::Combo("Halo protection", &halo, "Off\0Bright\0Both sides\0Both sides + bright fallback\0"))
    {
        config->LemmyGuardHalo = (halo & 1) != 0;
        config->LemmyDualHalo = (halo & 2) != 0;
    }
    HelpMarker("Both sides limits bright and dark edges inside the model. With fallback, the outer bright filter"
               "\nonly runs if the model did not take over this frame. Sade keeps its own white-edge rule.");
    bool skinGuard = config->LemmySkinGuard.value_or_default();
    if (ImGui::Checkbox("Protect skin and highlights", &skinGuard))
        config->LemmySkinGuard = skinGuard;
    HelpMarker("Uses the model's skin mask and limits highlight edits. May change the model history.");
}

static void TemporalDetail(Config* config)
{
    bool autoDetail = config->LemmyAutoPostDetail.value_or_default();
    if (ImGui::Checkbox("Auto detail after upscaling", &autoDetail))
        config->LemmyAutoPostDetail = autoDetail;
    HelpMarker("Look stabilization takes priority, then manual Detail stability. Auto can engage after upscaling"
               "\nonly with confirmed motion vectors. These are independent of the Stabilizer below.");
}

static void ResetMochizuki(Config* c)
{
    // The keys the page no longer shows (no effect in the RenoDX stage) go back to their defaults too.
    Unset(c->MochizukiRenoSadeStrength, c->MochizukiRenoExtrapolationStrength);
    Unset(c->MochizukiHistoryStrength, c->MochizukiStabilizerStrength, c->MochizukiStabilizerThreshold,
          c->MochizukiInt4, c->MochizukiOptimizedLayers, c->MochizukiOriginalModel, c->MochizukiExperimental,
          c->MochizukiSmallOptimizedLayers, c->MochizukiCascadeDetail, c->MochizukiAntiHalo, c->MochizukiJitterHistory,
          c->MochizukiAntiHaloStrength, c->MochizukiPassEstimate, c->MochizukiApplyModel, c->MochizukiUseDepth,
          c->MochizukiDynamicResolution, c->MochizukiPreprocess, c->MochizukiPreprocessExposure,
          c->MochizukiPreprocessBias, c->MochizukiPreprocessCurve, c->MochizukiPreprocessContrast,
          c->MochizukiPreprocessSaturation, c->MochizukiLayerMode, c->MochizukiNoiseEveryFrame, c->MochizukiStyleGrade,
          c->MochizukiStyleGradeAcceleration, c->MochizukiHistoryPrecision, c->MochizukiPreprocessInverse);
#define MZR_F(name, def, lo, hi, group, label, member, help) Unset(c->name);
#define MZR_U MZR_F
#define MZR_B MZR_F
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
    Unset(c->MochizukiContinuity, c->MochizukiBoilFilter, c->MochizukiGhost503);
    Unset(c->LemmyLookProfile, c->LemmyLookStrength, c->LemmyDualHalo, c->LemmySkinGuard, c->LemmyAutoPostDetail);
    Unset(c->MochizukiAco, c->MochizukiRdna2Int8, c->MochizukiPlacement, c->NrFoveation, c->LemmyGuardHalo,
          c->LemmyLevelMatch, c->LemmyHudGuard, c->LemmyDither, c->LemmyGuardTemporal);
    c->LemmyMatchMigrated = false;
    UnsetPerson(c);
    // Unset, it would fall back to MochizukiTemporal; its default is on.
    c->MochizukiTemporal = true;
}

// Beside the runtime's name, asked once more before it acts.
template <class Reset> static void ResetAllButton(const char* runtime, Config* config, Reset reset)
{
    ImGui::SameLine();
    if (ImGui::SmallButton("Reset all"))
        ImGui::OpenPopup("Reset all##nr");
    if (ImGui::BeginPopup("Reset all##nr"))
    {
        ImGui::Text("Put every %s setting on this page back to its default?", runtime);
        ImGui::TextDisabled("Save Settings keeps it for the next start.");
        if (ImGui::Button("Reset"))
        {
            reset(config);
            ImGui::CloseCurrentPopup();
        }
        ImGui::SameLine();
        if (ImGui::Button("Cancel"))
            ImGui::CloseCurrentPopup();
        ImGui::EndPopup();
    }
}

// The network being built, with how far it got: a build takes from seconds to over a minute, and the frames go
// without NR (or on the previous network) meanwhile, so say so where the cost will appear.
static void MochizukiBuildProgress(Config* config, uint32_t network)
{
    MochizukiNrInfo info {};
    if (!config->DlssNrEnabled.value_or_default() || !DlssNr::Backend::MochizukiBackend::MochizukiInfo(info))
        return;
    if (info.building)
    {
        const bool fields = info.struct_size >= offsetof(MochizukiNrInfo, build_total) + sizeof info.build_total;
        const uint32_t stage = fields ? info.build_stage : 0;
        // Planning and the weights are quick; the pipelines are most of a build.
        float progress = stage <= 1 || stage == 6 ? 0.02f : stage == 2 ? 0.05f : stage == 3 ? 0.10f : 0.98f;
        if (stage == 4)
            progress = 0.12f + 0.85f * (info.build_total ? float(info.build_done) / info.build_total : 0.f);
        if (stage == 6 && network == 3)
            ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.0f, 1.0f),
                               "Checking the RX 6000 network: on a new driver every pipeline is compiled"
                               "\nonce apart from the game first. Its pipelines are large: this can take"
                               "\nhalf an hour or more; NR shows when it is ready.");
        else if (stage == 6)
            ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.0f, 1.0f),
                               "Checking the RX 7000 network: on a new driver every pipeline is compiled"
                               "\nonce apart from the game first. This takes 1 to 2 minutes; NR shows"
                               "\nwhen it is ready.");
        else
            ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.0f, 1.0f),
                               "Building the network: NR shows when it is ready. The first build in a"
                               "\ngame can take a minute; the next ones a few seconds.");
        char label[128];
        if (stage == 4 && info.build_total)
            std::snprintf(label, sizeof label, MenuLocale::Text("pipelines %u / %u"), info.build_done,
                          info.build_total);
        else
            std::snprintf(label, sizeof label, "%s",
                          MenuLocale::Text(stage == 2   ? "reading the weights"
                                           : stage == 3 ? "uploading the weights"
                                           : stage == 5 ? "finishing"
                                           : stage == 6 ? (network == 3 ? "checking the RX 6000 pipelines"
                                                                        : "checking the RX 7000 pipelines")
                                                        : "planning"));
        ImGui::ProgressBar(progress, ImVec2(-1.0f, 0.0f), label);
    }
    // The combo reflects a preference. Only a live FP8 runtime can confirm which optimized graph it built.
    // The ABI does not distinguish the two standard models. Never infer one from the requested model.
    else if (info.struct_size >= offsetof(MochizukiNrInfo, optimized) + sizeof info.optimized &&
             !info.failed && !info.network && info.model_w && info.frames)
    {
        const char* active = info.optimized      ? "CC_SILVER_AARDWOLD_OPTIMIZED"
                             : info.experimental ? "CC_SMALL_FP8_OPTIMIZED"
                                                 : MenuLocale::Text("Standard");
        ImGui::TextDisabled("(Active: %s)", active);
    }
}

// from the next frame; a change starts the new engine's history over.
static void MotionEngineControls(Config* config, bool advanced)
{
    static const char* engines[] = { "FidelityFX Optical Flow (OpenNR)", "F5 (janblade)" };
    int engine = config->LegacyFlowEngine.value_or_default() == 1 ? 1 : 0;
    if (ImGui::Combo("Motion engine", &engine, engines, IM_ARRAYSIZE(engines)))
        config->LegacyFlowEngine = (uint32_t) engine;
    HelpMarker("Where frame generation's motion comes from on NR without upscaling."
               "\nFidelityFX Optical Flow: OpenNR's default."
               "\nF5: janblade's block matching with a camera model, still-HUD and"
               "\nuncovered-background handling. If F5 cannot start, FidelityFX is used.");
    // Only a published status can identify the engine that actually supplied the last frame.
    const auto status = AmdPresentExperimental::Status();
    if (status.starts_with("NR without upscaling ("))
        ImGui::TextWrapped("%s", MenuLocale::StatusText(status).c_str());
    else
        ImGui::TextDisabled("Motion source: unconfirmed");
    if (!advanced)
        return;
    if (ImGui::SmallButton("Motion repair in FG"))
        MenuCommon::OpenFrameGenerationPage();
    if (engine != 1 || !ImGui::TreeNode("F5 (janblade)##details"))
        return;
    bool camera = config->LegacyFlowCamera.value_or_default();
    if (ImGui::Checkbox("F5 camera model", &camera))
        config->LegacyFlowCamera = camera;
    bool edges = config->LegacyFlowEdges.value_or_default();
    if (ImGui::Checkbox("F5 edge-aware matching", &edges))
        config->LegacyFlowEdges = edges;
    bool background = config->LegacyFlowBackground.value_or_default();
    if (ImGui::Checkbox("F5 uncovered background", &background))
        config->LegacyFlowBackground = background;
    HelpMarker("Camera model: the whole picture's camera motion is tried for every block."
               "\nEdge-aware matching: depth and brightness keep blocks on their own surface."
               "\nUncovered background: newly visible background takes its surface's motion.");
    ImGui::TreePop();
}

static void HudControls(Config* config)
{
    float guard = std::clamp(config->LemmyHudGuard.value_or_default(), 0.f, 1.f);
    if (ImGui::SliderFloat("HUD guard", &guard, 0.f, 1.f, "%.2f"))
        config->LemmyHudGuard = std::clamp(guard, 0.f, 1.f);
    HelpMarker("Real frames without upscaling: restore the game's HUD where edges stay still as the camera moves.");
    bool stillHud = config->LegacyFlowStillHud.value_or_default();
    if (ImGui::Checkbox("F5 still HUD", &stillHud))
        config->LegacyFlowStillHud = stillHud;
    HelpMarker("F5 only: keep zero motion on stationary HUD pixels. Does not restore colour.");
    static const bool bridge = GetModuleHandleW(L"OptiScalerDx9Host.exe") == GetModuleHandleW(nullptr);
    if (bridge && !State::Instance().openFgActive && State::Instance().activeFgOutput == FGOutput::XeFG)
    {
        auto hudVersion = LemmyHud213::session.load(std::memory_order_relaxed);
        bool restoreHud = (hudVersion & 1) != 0;
        if (ImGui::Checkbox("Restore opaque HUD on generated frames (experimental)", &restoreHud))
            LemmyHud213::session.compare_exchange_strong(hudVersion, hudVersion + 1);
        HelpMarker("This session only. Still, opaque HUD parts go to XeFG as a separate layer, so generated frames"
                   "\nkeep them sharp. Repeating world patterns (fences, tiles) can be taken for HUD.");
    }
    else
        ImGui::TextDisabled("Opaque HUD requires XeFG on the 32-bit bridge.");
    const auto saved = config->OpenFGUiRecompose.value_as_chosen();
    int value = !saved ? 0 : *saved ? 2 : 1;
    if (ImGui::Combo("OpenFG HUD recompose", &value, "Auto\0Off\0On\0"))
        config->OpenFGUiRecompose = value == 0 ? std::optional<bool>{} : std::optional<bool>{ value == 2 };
    HelpMarker("OpenFG generated frames: Auto recomposes the HUD when the game supplies a separate UI and HUD-less frame.");
}

static bool ExposureControls(Config* config)
{
    bool prep = config->MochizukiPreprocess.value_or_default();
    const bool custom = config->MochizukiPreprocessBias.value_or_default() != 0.f ||
                        config->MochizukiPreprocessCurve.value_or_default() != 3u ||
                        config->MochizukiPreprocessContrast.value_or_default() != 1.f ||
                        config->MochizukiPreprocessSaturation.value_or_default() != 1.f ||
                        !config->MochizukiPreprocessInverse.value_or_default();
    if (!prep)
        ImGui::TextWrapped(custom ? "Preprocessing off. Enabling it will also apply saved custom image settings."
                                  : "Preprocessing off. Enabling it applies the saved exposure and curve.");
    else if (custom)
        ImGui::TextDisabled("Custom preprocessing");
    if (ImGui::Checkbox("Preprocessing", &prep))
        config->MochizukiPreprocess = prep;
    HelpMarker("Changes the input to the network and reverses the transform on its result. May rebuild the network."
               "\nExposure alone leaves the curve, EV, contrast, saturation and inverse unchanged.");
    ImGui::BeginDisabled(!prep);
    int exposure = int(std::min(config->MochizukiPreprocessExposure.value_or_default(), 2u));
    if (ImGui::Combo("Exposure", &exposure, "Game\0Auto\0Fixed (bias only)\0") && prep)
        config->MochizukiPreprocessExposure = uint32_t(exposure);
    ImGui::EndDisabled();
    HelpMarker("Game uses the game's exposure. Auto measures the frame. Fixed uses the EV bias.");
    return prep;
}

// Preserve both the real pass count and all older Fast preferences on disk.
static void BasicPasses(Config* config)
{
    const int mode = PassMode217(config, true);
    if (mode == 0)
    {
        const int top = config->MochizukiRenoUnlockPasses.value_or_default() ? 30 : 4;
        int passes = int(std::clamp(config->MochizukiRenoPasses.value_or_default(), 1u, uint32_t(top)));
        if (RenoChoice("MochizukiRenoPasses", "Passes", &passes, 1, top))
            config->MochizukiRenoPasses = uint32_t(std::clamp(passes, 1, top));
        HelpMarker("How many times the network's change is applied. More passes, a stronger effect;"
                   "\nin Legacy each one costs another run of the network.");
    }
    else
    {
        static constexpr const char* primary[] = {
            "MochizukiRenoFastStrength", "MochizukiRenoFastStrength", "MochizukiRenoFastFeedbackPasses",
            "MochizukiRenoFastHybridPasses", "MochizukiRenoFastEditStrength", "MochizukiRenoFastInterleavedPasses"
        };
        MochizukiRenoGroup(config, 2, primary[mode - 1]);
    }
}

void RenderBasicMenu(Config* config)
{
    using DlssNr::Backend::Kind;
    bool enabled = config->DlssNrEnabled.value_or_default();
    if (ImGui::Checkbox("Enable NR", &enabled))
    {
        config->DlssNrEnabled = enabled;
        LOG_INFO("NR switch: source=menu-basic enabled={}", enabled);
    }
    if (!enabled)
        if (const auto note = DlssNr::AmdBridge::StandDownNote(); !note.empty())
            ImGui::TextColored(ImVec4(1.f, .45f, .35f, 1.f), "%s", MenuLocale::StatusText(note).c_str());
    bool present = config->DlssNrPresent.value_as_chosen().value_or(false);
    if (ImGui::Checkbox("NR without upscaling (D3D9/D3D11/D3D12/Vulkan/OpenGL)", &present))
        OpenFG::EditPresent(*config, State::Instance(), present, DlssNr::Backend::PresentRuntimeSupported());
    HelpMarker("Runs NR on the D3D9, D3D11, D3D12, Vulkan or OpenGL frame when the game has no upscaler."
               "\nRequires Mochizuki. The HUD is included."
               "\nFidelityFX estimates motion. D3D11 uses a bound shader-readable depth buffer when available."
               "\nVulkan shares the image with D3D12 when the driver permits; otherwise host readback adds latency."
               "\nA classic D3D9 device copies each frame through system memory; D3D9Ex shares it with D3D12."
               "\nOpenGL needs OptiScaler installed as opengl32.dll and shares the back buffer with D3D12."
               "\nScene cuts reset history; the runtime noise seed is fixed on supported versions.");
    OpenFG::Warn(*config, State::Instance(), DlssNr::Backend::PresentRuntimeSupported(),
                 strcmp(MenuLocale::ActiveCode(), "tr") == 0, [](const char* effect, const char* reason) {
        ImGui::TextWrapped("%s %s", effect, reason);
    });
    if (present)
        MotionEngineControls(config, false);

    const Kind kind = DlssNr::Backend::ActiveKindFromConfig();
    if (!enabled || kind == Kind::Off)
        return;
    if (kind == Kind::Mochizuki)
    {
        MochizukiNetworkControls(config);
        Divider222::Controls();
        std::string off;
        const char* card = "RX 7000";
        MochizukiBuildProgress(config, MochizukiNetwork(off, card));
        MochizukiRenoGroup(config, 1, "MochizukiRenoIntensity");
        MochizukiRenoGroup(config, 1, "MochizukiRenoStyle");
        BasicPasses(config);
        PassStatus217(config);
    }
    if (ImGui::TreeNode("Image##nrBasic"))
    {
        if (kind == Kind::Mochizuki)
        {
            ExposureControls(config);
            DeferredSlider("Model resolution", &config->MochizukiRenoResolutionScale, 0.33f, 1.0f, 1.0f);
        }
        ImGui::TreePop();
    }
    ImGui::Spacing();
    NeuralPassLine(config, nullptr);
    ImGui::TextDisabled("Everything else is under Advanced.");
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

        bool enabled = config->DlssNrEnabled.value_or_default();
        if (ImGui::Checkbox("Enable NR", &enabled))
        {
            config->DlssNrEnabled = enabled;
            LOG_INFO("NR switch: source=menu-advanced enabled={}", enabled);
        }
        // Shortcuts are edited together in Interface. Point to the binding without another editor.
        if (ImGui::IsItemHovered())
            ImGui::SetTooltip("%s / %s", MenuLocale::Text("Interface"), MenuLocale::Text("Toggle key"));
        if (!enabled)
            if (const auto note = DlssNr::AmdBridge::StandDownNote(); !note.empty())
            {
                ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(1.f, .45f, .35f, 1.f));
                ImGui::TextWrapped("%s", MenuLocale::StatusText(note).c_str());
                ImGui::PopStyleColor();
            }
        bool present = config->DlssNrPresent.value_as_chosen().value_or(false);
        if (ImGui::Checkbox("NR without upscaling (D3D9/D3D11/D3D12/Vulkan/OpenGL)", &present))
            OpenFG::EditPresent(*config, State::Instance(), present, DlssNr::Backend::PresentRuntimeSupported());
        HelpMarker("Runs NR on the D3D9, D3D11, D3D12, Vulkan or OpenGL frame when the game has no upscaler."
                   "\nRequires Mochizuki. The HUD is included."
                   "\nFidelityFX estimates motion. D3D11 uses a bound shader-readable depth buffer when available."
                   "\nVulkan shares the image with D3D12 when the driver permits; otherwise host readback adds latency."
                   "\nA classic D3D9 device copies each frame through system memory; D3D9Ex shares it with D3D12."
                   "\nOpenGL needs OptiScaler installed as opengl32.dll and shares the back buffer with D3D12."
                   "\nScene cuts reset history; the runtime noise seed is fixed on supported versions.");
        OpenFG::Warn(*config, State::Instance(), DlssNr::Backend::PresentRuntimeSupported(),
                     strcmp(MenuLocale::ActiveCode(), "tr") == 0, [](const char* effect, const char* reason) {
            ImGui::TextWrapped("%s %s", effect, reason);
        });
        if (present)
            MotionEngineControls(config, true);
        if (ImGui::TreeNode("HUD controls"))
        {
            HudControls(config);
            ImGui::TreePop();
        }
        if (!DlssNr::Backend::PresentRuntimeSupported())
            ImGui::TextDisabled("NrBackend=off");
        if (present && State::Instance().currentFeature != nullptr &&
            DlssNr::Backend::MochizukiPlacementNow() != DlssNr::Backend::MochizukiPlace::Present)
            ImGui::TextColored(
                ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "%s",
                "This game has an upscaler, and NR runs inside it. NR without upscaling still sets XeFG's"
                "\nmotion vector options for frame generation; turn it off for this game.");
        // Up here beside the switches people try first, not under the mochizuki page's model controls.
        if (DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
            MochizukiNetworkControls(config);
        if (enabled && DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
            Divider222::Controls();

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

        // mochizuki's Vulkan network inside upstream's RenoDX stage, with settings of its own (the Mochizuki* keys, and
        // MochizukiReno* for the stage) in place of the controls below. Passes, the NR resolution and the source
        // encoding rebuild the network, so they commit when the control is released; everything else applies on the
        // next frame.
        if (DlssNr::AmdBridge::HasFiles() &&
            DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
        {
            HGap(0.12f);
            ImGui::TextDisabled("mochizuki");
            ResetAllButton("mochizuki", config, ResetMochizuki);
            NeuralPassLine(config, "GPU time the game's queue spends on the model each frame: copying its"
                                   "\ninputs, waiting while the Vulkan network runs between the two halves of"
                                   "\nthe game's command list, and copying the result back."
                                   "\n\nThe fps is 1000 divided by that time: how many frames per second the"
                                   "\nmodel alone could keep up with. The game runs slower than that, because"
                                   "\nthe rest of the frame takes time too.");
            // The RX 7000's network (no FP8 there: mauri870's port to FP16 matrices) or the RX 6000's (no matrices
            // either: the same network, its matrices emulated in ALU), or why it stays off.
            std::string fp16Off;
            const char* offCard = "RX 7000";
            const uint32_t network = MochizukiNetwork(fp16Off, offCard);
            const bool fp16Net = network != 0 || !fp16Off.empty();
            const char* card = network == 3 || (!network && !std::strcmp(offCard, "RX 6000")) ? "RX 6000" : "RX 7000";
            if (!fp16Off.empty())
            {
                ImGui::TextColored(ImVec4(1.0f, 0.35f, 0.35f, 1.0f), "%s network off: %s", offCard, fp16Off.c_str());
                if (!std::strcmp(offCard, "RX 6000"))
                    HelpMarker("Before the RX 6000 network runs, the runtime compiles every one of its pipelines"
                               "\nonce, apart from the game. One of them failed, so NR stays off rather than crash."
                               "\nThe verdict is kept for this driver (dlssnr-amd\\rdna2-check.txt); a new driver is"
                               "\nchecked again. mochizuki_nr.log has the details.");
                else
                    HelpMarker("Before the RX 7000 network runs, the runtime checks how the driver lays out the GPU's"
                               "\nmatrices and compiles every one of its pipelines once, apart from the game. One of"
                               "\nthose failed, so NR stays off rather than draw a wrong picture or crash. The verdict"
                               "\nis kept for this driver (dlssnr-amd\\rdna3-check.txt); a new driver is checked again."
                               "\nmochizuki_nr.log has the details.");
            }
            else if (network == 3 && MochizukiInt8())
            {
                ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "RX 6000 (experimental, INT8 network)");
                HelpMarker(
                    "The RX 6000 has neither FP8 nor matrix units, so this runs the RX 7000's network"
                    "\nwith most of its matrices worked out in 8-bit integer dot products: about a tenth faster"
                    "\nthan its FP16 form, still much slower than on an RX 9000 or RX 7000. The FP16 form is"
                    "\nunder Performance and advanced."
                    "\nExperimental: if the picture looks wrong or the game stutters, turn NR off and report it.");
            }
            else if (network == 3)
            {
                ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "RX 6000 (experimental, FP16 network)");
                HelpMarker(
                    "The RX 6000 has neither FP8 nor matrix units, so this runs the RX 7000's FP16"
                    "\nnetwork with its matrices worked out in ordinary FP16 dot products: much slower"
                    "\nthan on an RX 9000 or RX 7000, and about 2 GB more VRAM at 1080p. Every pipeline"
                    "\nwas compiled once apart from the game before the first build."
                    "\nExperimental: if the picture looks wrong or the game stutters, turn NR off and report it.");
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
            MochizukiBuildProgress(config, network);

            const ImVec4 warning(0.95f, 0.70f, 0.20f, 1.0f);
            // Upstream's Placement. MochizukiPlacement alone places it, with an upscaler: without one NR without
            // upscaling, above, is upstream's Present. Read once, at the first frame: changing it needs a restart.
            {
                const std::string placementKey = config->MochizukiPlacement.value_or_default();
                int placement = !_stricmp(placementKey.c_str(), "after")     ? 1
                                : !_stricmp(placementKey.c_str(), "present") ? 2
                                                                             : 0;
                static const int startedWith = placement;
                if (ImGui::Combo("Processing point", &placement,
                                 "Before the upscaler\0After the upscaler\0At Present (finished picture)\0"))
                    config->MochizukiPlacement = placement == 1 ? "after" : placement == 2 ? "present" : "before";
                if (placement != startedWith)
                {
                    ImGui::SameLine();
                    ImGui::TextColored(ImVec4(1.f, 0.8f, 0.f, 1.f), "(save and restart)");
                }
                else if (placement &&
                         DlssNr::Backend::MochizukiPlacementNow() == DlssNr::Backend::MochizukiPlace::BeforeSr)
                    ImGui::TextColored(warning, "This route runs NR before the upscaler.");
                HelpMarker("With an upscaler, on a native D3D12 game. Without one, NR without upscaling above is At"
                           "\nPresent. The D3D11, Vulkan and D3D9 routes run before the upscaler."
                           "\nBefore: on the render resolution frame, the game's motion vectors; cheapest, the upscaler"
                           "\nthen sees NR's picture. The default."
                           "\nAfter: on the upscaler's or Ray Reconstruction's output, at display resolution, so it"
                           "\ncosts more; the game's motion vectors. Keeps the upscaler's detail."
                           "\nAt Present: on the finished picture before frame generation, HUD included, at display"
                           "\nresolution; motion from optical flow, SDR back buffers only. With frame generation's"
                           "\nHUD fix the generated frames may not carry NR."
                           "\nThe stabilizer, foveated NR and person protection need Before.");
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
            const bool temporalSet = config->MochizukiTemporal.value_or_default();
            // Each part of the page is a header of its own, the finer groups inside it as tree nodes. "##mzsection"
            // keeps a header's ID apart from a control of the same name inside it (Passes, Person protection).
            if (auto section = ScopedCollapsingHeader("Model##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoGroup(config, 1);
                bool reuse = config->MochizukiFrameReuse.value_or_default();
                if (ImGui::Checkbox("Frame Reuse (experimental)", &reuse))
                    config->MochizukiFrameReuse = reuse;
                HelpMarker("Motion vectors required. Bidirectional modes process the final image with frame generation "
                           "and the temporal stabilizer off.");
                if (reuse)
                {
                    int mode = int(std::min(config->MochizukiFrameReuseMode.value_or_default(), 3u));
                    if (ImGui::Combo("Frame Reuse mode", &mode,
                                     "Bidirectional (split)\0Unidirectional (split)\0Unidirectional (single "
                                     "frame)\0Bidirectional (single frame)\0"))
                        config->MochizukiFrameReuseMode = uint32_t(mode);
                    if (mode == 1 || mode == 2)
                    {
                        int frames = int(std::clamp(config->MochizukiFrameReuseFrames.value_or_default(), 1u, 7u));
                        if (ImGui::SliderInt("Reused frames", &frames, 1, 7))
                            config->MochizukiFrameReuseFrames = uint32_t(frames);
                    }
                    if (mode == 0 || mode == 1)
                        HelpMarker("Split modes require one NR pass.");
                }
                bool styleGrade = config->MochizukiStyleGrade.value_or_default();
                if (ImGui::Checkbox("Style grade", &styleGrade))
                    config->MochizukiStyleGrade = styleGrade;
                HelpMarker("Natural and Cinematic: the network's answer is graded afterwards, as NVIDIA's DLL"
                           "\ndoes, so the two styles look apart. Off gives the picture they had before (little"
                           "\ndifference in some games). Standard is not graded. No rebuild.");
                if (styleGrade)
                {
                    bool accel = config->MochizukiStyleGradeAcceleration.value_or_default();
                    if (ImGui::Checkbox("Faster grade", &accel))
                        config->MochizukiStyleGradeAcceleration = accel;
                    HelpMarker("The same grade worked out in one step instead of from its tables: a little less GPU"
                               "\ntime, the picture the same but for rounding. RX 9000 only. No rebuild.");
                }
                FoveationControls(config);
                if (reuse && present && !State::Instance().currentFeature && config->NrFoveation.value_or_default() > 0)
                    ImGui::TextWrapped("With NR without upscaling, Frame Reuse skips foveated frames.");
                GoruntuKorumaControls(config);
            }
            if (auto section = ScopedCollapsingHeader("Passes##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoGroup(config, 2);
                PassStatus217(config);
                if (config->MochizukiRenoSadeStrength.has_value())
                {
                    if (ImGui::SmallButton("Use shared strength again"))
                    {
                        config->MochizukiRenoSadeStrength.reset();
                        config->MochizukiRenoExtrapolationStrength.reset();
                    }
                    HelpMarker("Both methods will keep the last active strength. Save to remove the two separate values.");
                }
                if (!config->MochizukiRenoPassesMode.value_or_default())
                {
                    PassEditor(config);
                }
            }
            if (auto section = ScopedCollapsingHeader("Composition##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoGroup(config, 6, {}, "MochizukiRenoDetailStability");
                MochizukiRenoGroup(config, 8, "MochizukiRenoLookMode");
                if (ImGui::TreeNode("Look details"))
                {
                    ImGui::BeginDisabled(!config->MochizukiRenoLookMode.value_or_default());
                    MochizukiRenoGroup(config, 8, {}, "MochizukiRenoLookMode");
                    ImGui::EndDisabled();
                    ImGui::TreePop();
                }
            }
            if (auto section = ScopedCollapsingHeader("Person protection##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                const bool fast = config->MochizukiRenoPassesMode.value_or_default() != 0;
                PersonProtectionControls(config, fast ? 1u : UINT(std::clamp(renoPasses, 1u, 30u)));
            }
            if (auto section = ScopedCollapsingHeader("Encoding and exposure##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                MochizukiRenoTree(config, "Encoding", 9);
                if (ImGui::TreeNode("Preprocess"))
                {
                    const bool prep = ExposureControls(config);
                    ImGui::BeginDisabled(!prep);
                    // -3..3 here: far from 0 the network sees a frame near black or white and its answer comes back
                    // blotchy. MochizukiPreprocessBias in the INI still takes -8..8.
                    DeferredSlider("Exposure bias (EV)##prep", &config->MochizukiPreprocessBias, -3.0f, 3.0f, 0.0f);
                    int curve = int(std::min(config->MochizukiPreprocessCurve.value_or_default(), 6u));
                    if (ImGui::Combo("Curve##prep", &curve, "None\0Neutral\0Reinhard\0Filmic\0GT\0ACES\0AgX\0"))
                        config->MochizukiPreprocessCurve = uint32_t(curve);
                    DeferredSlider("Contrast##prep", &config->MochizukiPreprocessContrast, 0.5f, 2.0f, 1.0f);
                    DeferredSlider("Saturation##prep", &config->MochizukiPreprocessSaturation, 0.05f, 2.0f, 1.0f);
                    bool inverse = config->MochizukiPreprocessInverse.value_or_default();
                    if (ImGui::Checkbox("Inverse##prep", &inverse))
                        config->MochizukiPreprocessInverse = inverse;
                    HelpMarker("On, the network's change comes back through the curve's bounded inverse. Off, as"
                               "\nits ratio in the picture the network was shown. RenoDX stage, HDR frames.");
                    ImGui::EndDisabled();
                    if (ImGui::SmallButton("Reset##prep"))
                    {
                        config->MochizukiPreprocessExposure = 1u;
                        config->MochizukiPreprocessBias = 0.0f;
                        config->MochizukiPreprocessCurve = 3u;
                        config->MochizukiPreprocessContrast = 1.0f;
                        config->MochizukiPreprocessSaturation = 1.0f;
                        config->MochizukiPreprocessInverse = true;
                    }
                    ImGui::TreePop();
                }
            }
            if (auto section = ScopedCollapsingHeader("Temporal##mzsection"); section.IsHeaderOpen())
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
                           "\nNeeds Temporal history. Without an upscaler the shift is zero. Enabling this uses"
                           "\nRG32F motion vectors instead of RG16F. During an internal resolution change the"
                           "\ncurrent format can stay in use until the new resolution is ready.");
                ImGui::EndDisabled();
                MochizukiRenoGroup(config, 6, "MochizukiRenoDetailStability");
                TemporalDetail(config);
                ImGui::TextWrapped("Boiling and #503 need continuous frames and valid motion before or after upscaling."
                                   " After upscaling, motion must be confirmed. Without an upscaler the final image"
                                   " path requires SDR. HDR needs a supported upscaler path.");
                bool hist16 = config->MochizukiHistoryPrecision.value_or_default() != 32;
                if (ImGui::Checkbox("16-bit history", &hist16))
                    config->MochizukiHistoryPrecision = hist16 ? 16u : 32u;
                HelpMarker(
                    "The network's history in RGBA16F, as NVIDIA's DLL keeps it (half the memory). Off keeps"
                    "\nRGBA32F, the picture before. An RX 9000 with ACO off keeps 32-bit. Rebuilds the network.");
                bool noise = config->MochizukiNoiseEveryFrame.value_or_default();
                if (ImGui::Checkbox("Vary noise without motion vectors", &noise))
                    config->MochizukiNoiseEveryFrame = noise;
                HelpMarker("Frames without motion vectors (or with temporal history off): the network's noise seed"
                           "\nmoves every frame, as NVIDIA's DLL does. Off keeps it still, since without a history to"
                           "\naverage it a moving seed shimmers on a still picture.");
                float boil = config->MochizukiBoilFilter.value_or_default();
                ImGui::SetNextItemWidth(150.0f * menuResScale);
                if (ImGui::SliderFloat("Boiling Filter", &boil, 0.0f, 1.0f, "%.2f", ImGuiSliderFlags_AlwaysClamp) &&
                    std::bit_cast<uint32_t>(boil) <= 0x3f800000u)
                    config->MochizukiBoilFilter = boil;
                HelpMarker("Reduces flicker added by NR in still scenes. Zero turns it off. Higher values filter more."
                           "\nMoving edges may change. Without valid motion vectors the filter skips the frame."
                           "\nIt needs the current frame and may limit delayed Frame Reuse."
                           "\nUses two extra GPU passes and six textures. Save Settings keeps your choice.");
                ImGui::SameLine();
                if (ImGui::SmallButton("Reset##boil"))
                    config->MochizukiBoilFilter.reset();
                bool ghost503 = config->MochizukiGhost503.value_or_default();
                if (ImGui::Checkbox("Reduce motion trails (#503)", &ghost503))
                    config->MochizukiGhost503 = ghost503;
                HelpMarker("Only works while Silver Optimized is running. Requires current motion vectors and real"
                           "\ndepth from the game. Can be used with the Boiling Filter. The NR effect may be weaker"
                           "\nwhere the filter detects trails.");
                HelpMarker("Use depth and temporal history for newly revealed surfaces. Synthetic depth is insufficient."
                           "\nA delayed frame cannot use the current frame's guides. Keep Sade at 2.00.");
                liveSlider("Stabilizer", config->MochizukiStabilizerStrength, 0.0f, 1.0f);
                HelpMarker("Smooths small frame-to-frame changes of the neural effect along the game's motion"
                           "\nvectors before upscaling or on the SDR final image. Changes larger than the threshold"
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
                // ACO: the FP16 networks take their own bundle, read once a process (MochizukiNrRuntime.cpp Rdna3Aco,
                // Rdna2Aco); without it the key changes nothing. The installer ships aco-gfx11, aco-gfx103x only kits.
                const bool rx6000 = fp16Net && !std::strcmp(card, "RX 6000");
                const wchar_t* bundle = rx6000 ? L"aco-gfx103x" : L"aco-gfx11";
                std::error_code ec;
                const auto bundleDir = Util::DllPath().parent_path() / L"dlssnr-amd" / bundle;
                const bool acoFiles = !fp16Net || (std::filesystem::exists(bundleDir / L"records", ec) &&
                                                   std::filesystem::exists(bundleDir / L"shaders", ec));
                ImGui::BeginDisabled(!acoFiles);
                bool aco = config->MochizukiAco.value_or_default();
                if (ImGui::Checkbox("ACO machine code (restart)", &aco))
                    config->MochizukiAco = aco;
                ImGui::EndDisabled();
                const std::string acoOff = MenuLocale::Printf(
                    "Not on this install: dlssnr-amd\\%s is missing, so the driver compiles\nthe %s network.",
                    rx6000 ? "aco-gfx103x" : "aco-gfx11", card);
                HelpMarker(
                    !acoFiles ? acoOff.c_str()
                    : rx6000  ? "On the RX 6000: runs ACO's gfx10.3 machine code when dlssnr-amd\\aco-gfx103x is"
                                "\ninstalled (experimental); without it, or with this off, the driver compiles the"
                                "\nnetwork. Save Settings and start the game again to apply it."
                    : fp16Net
                        ? "On the RX 7000: ACO's machine code runs the kernels where it is faster, while the"
                          "\nnetwork is between 1152x648 and 2560x1440; the driver compiles the rest. Off: the"
                          "\ndriver compiles the whole network, slower, useful to rule ACO out when something"
                          "\nlooks wrong. Save Settings and start the game again to apply it."
                        : "Runs the network as machine code made in advance by ACO, the Linux driver's compiler,"
                          "\ninstead of compiling it with AMD's Windows one: about a fifth faster, the same picture."
                          "\nCC_SMALL_FP8_OPTIMIZED and CC_SILVER_AARDWOLD_OPTIMIZED need it. Tested by its"
                          "\nauthor on AMD Software 26.9.2 only; if the game crashes or the picture is wrong, turn"
                          "\nit off. Save Settings and start the game again to apply it.");
                if (rx6000)
                {
                    bool int8 = config->MochizukiRdna2Int8.value_or_default();
                    if (ImGui::Checkbox("INT8 network (restart)", &int8))
                        config->MochizukiRdna2Int8 = int8;
                    HelpMarker("On the RX 6000: most of the network's products as 8-bit integer dot products"
                               "\n(dlssnr-amd\\shaders-rdna2-int8), about a tenth faster than FP16. On by default. Off,"
                               "\nor without that folder, the FP16 network runs (with ACO, when it is on above)."
                               "\nSave Settings and start the game again to apply it.");
                }
                bool continuity = config->MochizukiContinuity.value_or_default();
                if (ImGui::Checkbox("Automatic NR continuity protection", &continuity))
                    config->MochizukiContinuity = continuity;
                HelpMarker("Keeps the ready network across compatible resolution changes before DX12 upscaling. "
                           "Requires Auto dynamic resolution, valid motion vectors and enough GPU time and memory. "
                           "A larger network can cost GPU time.");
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
                if (continuity)
                {
                    const auto& screen = State::Instance();
                    const bool nativeBefore = screen.currentFeature && screen.swapchainApi == API::DX12 &&
                                              screen.swapchainInteropApi == SwapchainInteropApi::None &&
                                              Backend::MochizukiPlacementNow() == Backend::MochizukiPlace::BeforeSr;
                    ContinuitySettingNotice(config, nativeBefore);
                    if (nativeBefore && DlssNr::AmdBridge::ContinuityRecent())
                        ImGui::TextDisabled("NR continuity protected a recent frame.");
                    else
                        ImGui::TextDisabled("NR continuity selected. No recent protected frame.");
                }
                else
                    ImGui::TextDisabled("NR continuity disabled.");
                bool networkOnly = !config->MochizukiApplyModel.value_or_default();
                if (ImGui::Checkbox("Network only (no effect)", &networkOnly))
                    config->MochizukiApplyModel = !networkOnly;
                HelpMarker("Runs the network at its full cost but shows the frame as the game drew it, to"
                           "\nmeasure the cost or compare with and without the effect.");
            }
            if (auto section = ScopedCollapsingHeader("Info##mzsection"); section.IsHeaderOpen())
            {
                ScopedIndent indent {};
                ImGui::TextWrapped("%s", MenuLocale::StatusText(DlssNr::AmdBridge::Status()).c_str());
                VulkanSeamLine();
                if (const auto runtimeStatus = DlssNr::AmdBridge::RuntimeStatus(); !runtimeStatus.empty())
                    ImGui::TextWrapped("%s", MenuLocale::StatusText(runtimeStatus).c_str());
                if (MochizukiNrInfo info {}; DlssNr::Backend::MochizukiBackend::MochizukiInfo(info))
                {
                    if (info.building)
                        ImGui::TextDisabled("Building the network; frames pass through until it is ready.");
                    if (info.model_w)
                        ImGui::Text(info.max_passes == 1 ? "Network %ux%u for a %ux%u frame, %u pass"
                                                         : "Network %ux%u for a %ux%u frame, %u passes",
                                    info.model_w, info.model_h, info.frame_w, info.frame_h, info.max_passes);
                    if (info.struct_size >= offsetof(MochizukiNrInfo, experimental) + sizeof info.experimental &&
                        info.experimental)
                        ImGui::Text("Running CC_SMALL_FP8_OPTIMIZED");
                    if (info.struct_size >= offsetof(MochizukiNrInfo, optimized) + sizeof info.optimized &&
                        info.optimized)
                        ImGui::Text("Running CC_SILVER_AARDWOLD_OPTIMIZED");
                    if (info.gpu_ms_median > 0)
                        ImGui::Text("Network GPU time %.2f ms median, %.2f ms p95", info.gpu_ms_median,
                                    info.gpu_ms_p95);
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
            return;
        }

        // Do not expose controls for other backends as repair settings for the installed AMD runtime.
        if (DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Mochizuki)
        {
            ImGui::TextWrapped("Mochizuki files are missing. Run KUR.bat again to repair this installation.");
            return;
        }
        HelpMarker("Synthesises detail in the upscaler's frame, before frame generation sees it."
                   "\n\nNeeds two similarly named files beside OptiScaler, one character apart:"
                   "\n  nvngx_dlssnr.dll       NVIDIA's model (~165 MB) -- you supply it"
                   "\n  nvngx.dll_dlssnr.dll   the forwarder (~13 KB) -- ships in this package"
                   "\nUndocumented and driven directly, so none of this is officially supported.");

        bool beforeSr = config->DlssNrRunBeforeSr.value_or_default();
        if (ImGui::Checkbox("Apply before Super Resolution", &beforeSr))
            config->DlssNrRunBeforeSr = beforeSr;

        HelpMarker("Runs Neural Rendering on the render-resolution colour input immediately before"
                   "\nSuper Resolution, so SR temporally accumulates and upscales the enhanced frame."
                   "\n\nRay Reconstruction is deliberately excluded: its input contract differs and"
                   "\nuses the separate Apply after Ray Reconstruction option. Origin-zero padded"
                   "\ninputs use their active render size; offset or invalid inputs fall back post-SR."
                   "\n\nThis placement control currently applies to the Direct3D 12 path and its"
                   "\nDirect3D 11/Vulkan bridges; native Vulkan keeps the post-upscale path.");

        // The AMD backend reaches this placement too: FSR-RR denoises and enlarges in one
        // dispatch, so running the model over its finished frame is the only way to follow it.
        const bool amdBackend = DlssNr::AmdBridge::HasFiles();

        bool afterRR = config->DlssNrApplyAfterRR.value_or_default();
        if (ImGui::Checkbox("Apply after Ray Reconstruction (DX12)", &afterRR))
            config->DlssNrApplyAfterRR = afterRR;
        HelpMarker(amdBackend ? "Runs the AMD neural model over the finished frame instead of over the"
                                "\nupscaler's or Ray Reconstruction's render-resolution input."
                                "\n\nWith it off the model stays pre-SR, on the render-resolution Color input"
                                "\nbefore Super Resolution or DLSS-RR. Under FSR-RR it runs between the"
                                "\ndenoise and the upscale, on the denoised colour."
                                "\n\nThe model history is rebuilt when the placement changes, so expect a few"
                                "\nframes of warm-up after toggling it."
                              : "When enabled, RR denoises and upscales first; NR then processes its output"
                                "\nbefore frame generation. When disabled with 'Run NR before Super Resolution'"
                                "\nenabled, NR processes the render-resolution Color input before RR."
                                "\nThis does not add RR to games without the required rendering buffers."
                                "\nIndependent controls below prevent inheriting the cost of the SR configuration."
                                "\nNative Vulkan does not use these DX12 controls.");
        // The AMD backend has a single pass chain whatever the placement, driven by Passes above.
        // A second count here would be a control that changes nothing.
        if (!amdBackend)
        {
            int rrPasses = (int) config->DlssNrRRPasses.value_or_default();
            if (ImGui::SliderInt("NR passes after RR", &rrPasses, 1, (int) MaxPassCount))
                config->DlssNrRRPasses = (unsigned int) rrPasses;
        }
        // Above 1.0 the model supersamples, which the AMD runtime does not do -- the slider
        // would offer a number the backend then clamps away.
        const float rrScaleMax = amdBackend ? 1.0f : 2.0f;
        float rrScale = std::min(config->DlssNrRRWorkingScale.value_or_default(), rrScaleMax);
        if (ImGui::SliderFloat("NR model scale after RR", &rrScale, 0.25f, rrScaleMax, "%.2fx"))
            config->DlssNrRRWorkingScale = rrScale;
        HelpMarker(amdBackend ? "Relative to the finished frame: 1.00x runs the model over every pixel of"
                                "\nit, 0.50x at 4K runs it at 1920x1080 and enlarges the answer back."
                                "\nCost falls with the square of this, so it is the first control to reach"
                                "\nfor when the full-size pass is too expensive."
                                "\n\nThe AMD runtime does not supersample, so this stops at 1.00x."
                              : "Relative to RR's OUTPUT resolution: 0.50x at 4K runs NR at 1920x1080."
                                "\nRR itself remains full quality. The NR edit is resized for final composition."
                                "\nPasses 2 and 3 use the same per-pass model profiles as the SR path.");

        // The toggle can be bound to a key, and nobody would think to look for it under Keybinds
        // unless told. Dimmed, because it is a note rather than a setting.
        ImGui::TextDisabled("Can be toggled with a key -- bind it under Keybinds, \"Neural Rendering\".");

        bool applyModel = config->DlssNrApplyModel.value_or_default();
        if (ImGui::Checkbox("Apply the model", &applyModel))
            config->DlssNrApplyModel = applyModel;

        HelpMarker("Whether the model's edit is applied. Off shows the clean upscaler frame while the"
                   "\npass keeps running -- so with Hold frame (under Compare) you can freeze a"
                   "\nframe and toggle this to see the same frozen frame with and without Neural"
                   "\nRendering. Leave it on for normal use.");

        // Either backend. The two keep separate state, and on a native Vulkan game the D3D12 side
        // is never touched -- so asking only that one reports "waiting for the upscaler" over a pass
        // that is demonstrably running.
        const bool vulkan = DlssNr::IsRunningVk();

        // Turning the pass off does not release the model, so the feature handle stays alive and
        // IsRunning keeps answering yes. Reporting a cost from that was wrong in the way that matters
        // most: the toggle is how anyone A/Bs this, so the one moment the number is read is the one
        // moment it describes the frame before last.
        if (!enabled)
        {
            ImGui::TextDisabled("Off. The model stays loaded, so turning this back on is immediate.");
        }
        else if (!DlssNr::IsRunning() && !vulkan)
        {
            const char* reason = DlssNr::FailureReason();

            if (reason[0] != 0)
            {
                ImGui::TextColored(ImVec4(1.0f, 0.4f, 0.35f, 1.0f), "Off for this session: %s.", reason);
                ImGui::SameLine();

                if (ImGui::SmallButton("Retry"))
                    DlssNr::RetryAfterFailure();
            }
            // The model is D3D12 and Vulkan only. A native D3D11 upscaler creates no D3D12 device,
            // so nothing ever arrives and the wait below would never end.
            else if (const auto nativeName = []() -> std::string
                     {
                         if (auto feature = State::Instance().currentFeature.TryRead();
                             feature && feature->Api() == API::DX11 && !feature->IsWithDx12())
                             return feature->Name();
                         return {};
                     }(); !nativeName.empty())
            {
                ImGui::TextColored(ImVec4(1.0f, 0.75f, 0.3f, 1.0f),
                                   "%s runs natively on D3D11, which the model has no path for.",
                                   nativeName.c_str());
                ImGui::TextDisabled("Pick an upscaler marked w/Dx12 above, or Save Settings and restart: with NR on, "
                                    "the game starts on the w/Dx12 one.");
            }
            else if (enabled)
                ImGui::TextUnformatted("Waiting for the upscaler to run.");
        }
        else
        {
            // The cost belongs here rather than only in the upscaler's breakdown: that tooltip needs
            // OptiScaler's own upscaler to have run, and with native DLSS passing through there is
            // nothing in it to hang this off.
            // Either backend's timer. They measure the same thing by different means, and only one
            // of them is running.
            const auto ms = vulkan ? DlssNr::LastGpuTimeVk() : DlssNr::LastGpuTime();

            // With "Apply the model" off the pass STILL RUNS (so Hold-frame A/B can toggle its edit on
            // a frozen frame) -- it only outputs the clean frame. So the cost is real, and saying so
            // stops the reading looking like a bug. Enable NR off is what zeroes it.
            const char* runSuffix =
                !config->DlssNrApplyModel.value_or_default() ? MenuLocale::Text("  (model running, edit hidden)") : "";

            if (ms.has_value())
                ImGui::TextColored(ImVec4(0.4f, 0.9f, 0.5f, 1.0f), "Running%s - %.2f ms per frame%s",
                                   vulkan ? MenuLocale::Text(" natively on Vulkan") : "", ms.value(), runSuffix);
            else if (vulkan)
                // Measured but not yet read: the first few frames are still in the query ring.
                ImGui::TextColored(ImVec4(0.4f, 0.9f, 0.5f, 1.0f), "Running natively on Vulkan - %llu frames%s",
                                   DlssNr::FramesVk(), runSuffix);
            else
                ImGui::TextColored(ImVec4(0.4f, 0.9f, 0.5f, 1.0f), "Running.%s", runSuffix);

            ImGui::SameLine();
            ImGui::TextDisabled("(?)");
            if (ImGui::IsItemHovered(ImGuiHoveredFlags_AllowWhenDisabled))
                ImGui::SetTooltip("The whole pass: the staging copies and the resolve as well as the"
                                  "\nmodel. Timing only the model would flatter the number."
                                  "\n\nCompare it against the frame time at the bottom of this window to"
                                  "\nsee what it is costing you.");
        }

        ImGui::Spacing();
        ImGui::PushItemWidth(220.0f * menuResScale);

        ImGui::SeparatorText("Cost");

        {
            // Coloured by what it costs, because the number alone does not say. The model is 98% of
            // this pass's expense and every run pays it again, so the scale is linear and brutal:
            // four passes is four times the model, not four percent more.
            //
            // Green at 1, what the model was trained for. Amber at 2 and 3, where it is being asked
            // to enhance its own output. Red from 4, where it usually stops looking rendered.
            //
            // Applied when the handle is let go: every distinct value is a feature to build, and the
            // build is spaced so the driver's latches survive it.
            static int pendingPasses = -1;

            int passes = pendingPasses >= 0 ? pendingPasses : (int) config->DlssNrPasses.value_or_default();

            if (passes < 1)
                passes = 1;

            const ImVec4 colour = passes <= 1                                 ? ImVec4(0.35f, 0.88f, 0.38f, 1.0f)
                                  : passes <= 3                               ? ImVec4(0.95f, 0.70f, 0.20f, 1.0f)
                                  : passes <= (int) DlssNr::kDefaultMaxPasses ? ImVec4(0.92f, 0.30f, 0.25f, 1.0f)
                                                                              : ImVec4(1.00f, 0.25f, 0.85f, 1.0f);

            ImGui::PushStyleColor(ImGuiCol_Text, colour);
            ImGui::PushStyleColor(ImGuiCol_SliderGrab, colour);

            // proxy) and holds exactly three, so three is a hard ceiling there rather than a
            // suggestion -- and the lift below, which reaches thirty, would only be silently clamped.
            const bool amdPasses = DlssNr::AmdBridge::HasFiles();

            const bool unlocked = !amdPasses && config->DlssNrUnlockPasses.value_or_default();
            const int passLimit = amdPasses ? 3 : (int) (unlocked ? DlssNr::kMaxPasses : DlssNr::kDefaultMaxPasses);

            if (ImGui::SliderInt("Passes", &passes, 1, passLimit, passes == 1 ? "%d (native)" : "%dx model cost"))
                pendingPasses = passes;

            ImGui::PopStyleColor(2);

            if (ImGui::IsItemDeactivatedAfterEdit() && pendingPasses >= 0)
            {
                config->DlssNrPasses = (uint32_t) std::clamp(pendingPasses, 1, passLimit);
                pendingPasses = -1;
            }

            if (amdPasses)
                ImGui::TextDisabled("Three is the ceiling: one runtime module per pass.");

            // The lift, its tooltip and its running-cost line all describe the NVIDIA feature
            // chain, which reaches thirty. None of it applies while the AMD backend is the one
            // running the model, so the whole group goes rather than sitting there lying.
            if (!amdPasses)
            {
                if (bool lift = unlocked; ImGui::Checkbox("Lift the pass limit", &lift))
                {
                    config->DlssNrUnlockPasses = lift;

                    // Dropping the ceiling under a larger count would leave the file asking for passes
                    // the slider can no longer show.
                    if (!lift && config->DlssNrPasses.value_or_default() > DlssNr::kDefaultMaxPasses)
                        config->DlssNrPasses = DlssNr::kDefaultMaxPasses;
                }

                const std::string liftTip = MenuLocale::Printf(
                    "Raises the slider above to %d, which is far past what this pass"
                    "\nwas built for. Expect the frame time to scale with it and the game to stop being"
                    "\nplayable well before the top."
                    "\n\nCost is exactly linear and the model is nearly all of it, so ten passes is ten"
                    "\nmodel runs in one frame. Each also holds an NGX feature with its own history,"
                    "\nsized by the driver, and they are built one at a time with a settle between --"
                    "\nreaching a large count takes a while and the frames spent building show nothing."
                    "\n\nThe ratio guard under Colour has to rise with the count or the extra passes"
                    "\nspend their contribution against the clamp.",
                    DlssNr::kMaxPasses);

                HelpMarker(liftTip.c_str());

                // The tooltip is not enough for a slider that now reaches thirty. Say the cost on screen,
                // and keep saying it while the count is past what the slider offers by default.
                if (unlocked)
                {
                    const int live = (int) config->DlssNrPasses.value_or_default();

                    if (live > (int) DlssNr::kDefaultMaxPasses)
                        ImGui::TextColored(ImVec4(1.00f, 0.25f, 0.85f, 1.0f),
                                           "%d passes: %dx the model's cost, every frame.", live, live);
                    else
                        ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f),
                                           "Unlocked. Each pass past this point is another whole model run.");
                }
            }

            // Per-pass settings, one node each, only for the passes that are running.
            //
            // Written back as the sparse "2:intensity=0.5;3:style=1" the pass reads. A pass whose
            // controls all sit at the global value contributes nothing, so the string stays empty
            // until something is actually different and the default costs nothing to carry.
            const auto liveCount = (int) config->DlssNrPasses.value_or_default();

            // The AMD backend reads the global structure/skin values, never the per-pass table.
            if (!amdPasses && liveCount > 1)
            {
                if (ImGui::TreeNode("Per pass"))
                {
                    auto overrides = DlssNr::ParsePassOverridesForMenu(config->DlssNrPassOverrides.value_or_default());

                    bool edited = false;

                    for (int pass = 0; pass < liveCount; ++pass)
                    {
                        const std::string label = MenuLocale::Printf("Pass %d##pass%d", pass + 1, pass + 1);

                        if (!ImGui::TreeNode(label.c_str()))
                            continue;

                        auto& own = overrides[pass];

                        edited |= PassOverrideSlider("Intensity", &own.Intensity,
                                                     config->DlssNrIntensity.value_or_default(), 0.0f, 4.0f, pass);
                        edited |= PassOverrideSlider("Detail strength", &own.LocalStructure,
                                                     config->DlssNrLocalStructure.value_or_default(), 0.0f, 4.0f, pass);
                        edited |= PassOverrideSlider("Local tone", &own.LocalTone,
                                                     config->DlssNrLocalTone.value_or_default(), 0.0f, 4.0f, pass);
                        edited |= PassOverrideSlider("Skin structure", &own.SkinStructure,
                                                     config->DlssNrSkinStructure.value_or_default(), -1.0f, 4.0f, pass);

                        ImGui::TreePop();
                    }

                    if (edited)
                        config->DlssNrPassOverrides = DlssNr::SerializePassOverrides(overrides);

                    HelpMarker("What each pass is told, where it should differ from the values above."
                               "\n\nA control left on \"global\" follows the setting above it, so a pass you"
                               "\nhave not touched behaves exactly as it did before this existed."
                               "\n\nThe passes compound: a later pass sees what the one before it produced."
                               "\nEasing intensity down the chain keeps the last passes refining rather than"
                               "\nre-amplifying what is already there.");

                    ImGui::TreePop();
                }
            }

            HelpMarker("How many times the model runs over the frame, each pass shown the last one's"
                       "\nanswer."
                       "\n\nThe most expensive control here. Cost is exactly linear: five passes is"
                       "\nfive model runs, and the model is nearly all of what this pass costs."
                       "\n\nWhat it buys that nothing else can is the model re-deciding where detail"
                       "\ngoes, what hue it is, and how saturated. Detail strength amplifies the map"
                       "\nthe first pass drew; it cannot redraw it."
                       "\n\nWhat it does not buy is raw magnitude. Detail strength and Intensity are"
                       "\nfree and do that. Try both, and raise Model resolution, before this."
                       "\n\nPast 3, raise the ratio guard under Colour with it. The passes compound"
                       "\nthe luminance ratio and the guard clamps it, so beyond its limit the extra"
                       "\nruns are paid for and thrown away."
                       "\n\nEach pass is its own model, with its own memory, built on a frame of its"
                       "\nown -- so raising this takes a couple of seconds to arrive, and VRAM grows"
                       "\nwith it."
                       "\n\nNo effect on native Vulkan, or with the proxy path switched on.");
        }

        // Any percentage, rather than a handful of steps somebody chose in advance. The lower bound
        // is 25%: below that the model is working on so little of the picture that its answer no
        // longer survives being enlarged onto it.
        // Applied when the handle is let go, not while it is moving.
        //
        // Every distinct value here is a different working size, and a different working size tears
        // down the scratch textures and rebuilds the model. Writing it on each pixel of a drag meant
        // dozens of rebuilds in a second, which is felt as the whole frame hitching. The slider still
        // reads live; only the commit waits.
        static int pendingScale = -1;

        int scalePercent =
            pendingScale >= 0 ? pendingScale : (int) lroundf(config->DlssNrWorkingScale.value_or_default() * 100.0f);

        if (ImGui::SliderInt("Model resolution", &scalePercent, 25, 200, "%d%%"))
            pendingScale = scalePercent;

        if (ImGui::IsItemDeactivatedAfterEdit() && pendingScale >= 0)
        {
            config->DlssNrWorkingScale = std::clamp(pendingScale, 25, 200) / 100.0f;
            pendingScale = -1;
        }

        if (scalePercent > 100)
            ImGui::TextDisabled("Supersampling %.2fx: the model runs ABOVE native, then\n"
                                "is sampled back down. Experimental, and costly -- time grows with the area.",
                                scalePercent / 100.0f);

        if (scalePercent > 100)
        {
            static const char* dsNames[] = { "FSR1",     "Bicubic", "Catmull-Rom", "Lanczos2",
                                             "Lanczos3", "Kaiser2", "Kaiser3",     "MAGIC" };
            int ds = (int) config->DlssNrScalingDownscaler.value_or_default();
            if (ds < 0 || ds >= IM_ARRAYSIZE(dsNames))
                ds = (int) Scaler::Lanczos3;

            if (ImGui::Combo("Downscaler (NR)", &ds, dsNames, IM_ARRAYSIZE(dsNames)))
                config->DlssNrScalingDownscaler = (Scaler) ds;

            HelpMarker("The filter that averages the model's above-native answer back to display size --"
                       "\nthis is what turns supersampling into LESS noise rather than more. Sharper"
                       "\nfilters (Lanczos3, Kaiser3) keep the most detail; softer ones (Bicubic,"
                       "\nCatmull-Rom) are gentler on ringing. Independent of the Output Scaling"
                       "\ndownscaler, so the two can differ and run at the same time.");
        }

        HelpMarker("What fraction of the frame the model works at. Cost falls with the square of"
                   "\nthis, so half resolution is roughly a quarter of the time."
                   "\n\nThe frame is never reduced. Only the model's contribution is computed small"
                   "\nand enlarged, so the picture underneath is untouched whatever this says."
                   "\n\nWhat it trades: the shading the model adds is broad and survives enlargement;"
                   "\nthe fine structure it synthesises does not, and softens. Worth having when the"
                   "\npass costs more than you want to pay for the detail it returns."
                   "\n\nThe frame itself stays at full detail whatever this says -- only the"
                   "\nmodel's own work is done small.");

        {
            bool dual = config->DlssNrDualFeature.value_or_default();

            if (ImGui::Checkbox("Run inside the upscaler", &dual))
                config->DlssNrDualFeature = dual;

            ImGui::SameLine();
            ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "(experimental, restart)");

            HelpMarker("Splits the upscaler in two and puts the model between the halves. The upscaler"
                       "\nwrites at render resolution, the model runs on that, and the enlargement to"
                       "\ndisplay resolution happens afterwards."
                       "\n\nWith ray reconstruction this makes the first half a denoiser and nothing else,"
                       "\nwhich is the arrangement worth having: the frame the model sees is clean, and it"
                       "\nis a quarter of the pixels at Performance."
                       "\n\nUnlike 'Run before the upscaler', the frame here has already been through"
                       "\ntemporal accumulation, so the subpixel jitter the model cannot be told about is"
                       "\nresolved before it sees anything."
                       "\n\nThe enlargement is the output scaler, not the upscaler's own. Takes effect when"
                       "\nthe upscaler is next built, so restart or change quality after ticking it."
                       "\n\nDoes nothing when render resolution already equals display resolution -- at"
                       "\nDLAA there is no smaller frame to run on.");

            if (dual)
            {
                // The same names the upscaler list uses, resolved through the same provider, so a
                // machine without DLSS is handed FSR here exactly as it is anywhere else.
                static const char* enlargerNames[] = { "Spatial (no motion vectors)", "DLSS", "FSR 2.2", "FSR 3.1",
                                                       "XeSS" };
                static const std::optional<Upscaler> enlargerValues[] = { std::nullopt, Upscaler::DLSS, Upscaler::FSR22,
                                                                          Upscaler::FFX, Upscaler::XeSS };

                const auto current = config->DlssNrDualEnlarger.value_for_config();

                int index = 0;
                for (int i = 1; i < IM_ARRAYSIZE(enlargerNames); ++i)
                {
                    if (current == enlargerValues[i])
                    {
                        index = i;
                        break;
                    }
                }

                if (ImGui::Combo("Enlarged by", &index, enlargerNames, IM_ARRAYSIZE(enlargerNames)))
                {
                    if (enlargerValues[index].has_value())
                        config->DlssNrDualEnlarger = enlargerValues[index].value();
                    else
                        config->DlssNrDualEnlarger.reset();
                }

                HelpMarker("What enlarges the frame once the model has edited it."
                           "\n\nSpatial needs no motion vectors, no depth and no jitter, so it cannot be"
                           "\nwrong about any of them -- and it is the softest, having nothing temporal to"
                           "\nwork from."
                           "\n\nThe upscalers are sharper and use the game's own per-frame data. An"
                           "\nupscaler this machine cannot run is replaced with one it can, the same way"
                           "\nthe main upscaler list behaves."
                           "\n\nTakes effect when the upscaler is next built.");
            }

            bool preUpscale = config->DlssNrPreUpscale.value_or_default();

            if (dual)
                ImGui::BeginDisabled();

            if (ImGui::Checkbox("Run before the upscaler", &preUpscale))
                config->DlssNrPreUpscale = preUpscale;

            if (dual)
                ImGui::EndDisabled();

            ImGui::SameLine();
            ImGui::TextColored(ImVec4(0.95f, 0.70f, 0.20f, 1.0f), "(experimental)");

            HelpMarker("Shows the model the frame the upscaler is about to read, instead of the one it"
                       "\nwrote. The model runs at render resolution, so at Performance it costs about a"
                       "\nquarter of what it costs after the upscaler, and it sees rendered pixels rather"
                       "\nthan reconstructed ones."
                       "\n\nUnlike Model resolution this does not soften what the model returns: the model"
                       "\nruns 1:1 on a smaller frame rather than small on a large one, and the upscaler"
                       "\nenlarges its work along with everything else."
                       "\n\nUntested territory. Colour at this point is jittered by a different subpixel"
                       "\noffset every frame and the model is given no way to know that, so its history"
                       "\nmay reproject against an offset it cannot see. Look for shimmer and swimming on"
                       "\nfine detail while the camera moves.");
        }

        // Meaningful only when the model runs BELOW the frame's size. At 100% -- and above, where
        // supersampling composites its down-legged answer at native -- the residual collapses to the
        // model's own picture and the two modes are identical, so the control says so by going grey.
        {
            const bool reduced = config->DlssNrWorkingScale.value_or_default() < 0.999f;

            if (!reduced)
                ImGui::BeginDisabled();

            static const char* enlargeNames[] = { "Classic", "Matched residual" };
            int enlarge = config->DlssNrTransfer.value_or_default() == 1 ? 1 : 0;

            if (ImGui::Combo("Enlargement", &enlarge, enlargeNames, IM_ARRAYSIZE(enlargeNames)))
                config->DlssNrTransfer = (uint32_t) enlarge;

            if (!reduced)
                ImGui::EndDisabled();

            HelpMarker("How the model's work is brought back up when it ran below the frame's size."
                       "\n\nClassic composes the model's small picture directly against the full-size"
                       "\nframe. Those two disagree by the shrink's blur as well as by the model's edit,"
                       "\nand the composition cannot tell them apart -- it reads the blur as brightness"
                       "\nthe frame has and the model never saw. The lower the model resolution the"
                       "\nlarger that error, and it is the colour shift that shows up at 50%."
                       "\n\nMatched residual carries up only the model's difference and lays it on the"
                       "\nframe's own proxy, so both pictures being compared are full size and the only"
                       "\nthing that came from the small raster is the edit itself."
                       "\n\nNo effect at 100% or above: there is no residual to carry and the two are"
                       "\nidentical (supersampling brings its answer down to frame size before this)."
                       "\n\nFrom hhkbble's multi-pass work on this fork.");
        }

        ImGui::SeparatorText("How much of it lands");

        float transfer = config->DlssNrTransferStrength.value_or_default();
        if (ImGui::SliderFloat("Detail strength", &transfer, 0.0f, 2.0f, "%.2f"))
            config->DlssNrTransferStrength = transfer;

        ImGui::SameLine();
        if (ImGui::SmallButton("Reset##detail"))
            config->DlssNrTransferStrength = 1.0f;

        HelpMarker("How far the frame moves toward the model's picture."
                   "\n\nThe model's answer is not added to the frame -- it is a complete picture of its"
                   "\nown, rescaled so its luminance sits where the original says it should. This"
                   "\nblends between the two, so both ends are real pictures and everything between"
                   "\nthem is one too."
                   "\n\n0 gives back exactly what the upscaler produced. 1 is the model's picture."
                   "\n\nAbove 1 carries on past it in the same direction, which is not something the"
                   "\nmodel asked for -- use it to see what it is doing, then come back down. This"
                   "\nis the control to push if you want more effect: Intensity belongs to the model"
                   "\nand it decides what to do with it.");

        float colour = config->DlssNrColourStrength.value_or_default();
        if (ImGui::SliderFloat("Colour strength", &colour, 0.0f, 4.0f, "%.2f"))
            config->DlssNrColourStrength = colour;

        ImGui::SameLine();
        if (ImGui::SmallButton("Reset##colour"))
            config->DlssNrColourStrength = 1.0f;

        HelpMarker("Whether the model's colour arrives with its light."
                   "\n\n0 keeps the game's own hue exactly -- every pixel is the original colour with"
                   "\nonly its brightness carrying the model's verdict. Game-accurate colour, with"
                   "\nthe detail. 1 brings the model's colour as well, in its own hue, clamped into"
                   "\nAP1 so nothing unreachable is asked for."
                   "\n\nThis cannot shift hue on its own: it interpolates between two finished"
                   "\npictures rather than adding a colour difference to one, which is what used to"
                   "\nlet a warm subject come back green."
                   "\n\nAbove 1 it OVER-SATURATES: the colour keeps its hue but grows more vivid,"
                   "\nand rolls off at the edge of what the display can show rather than clipping"
                   "\ninto a flat blown patch. 1 is the model's own colour; push past it for punch.");

        // Experimental. 0 off (soft knee), 1 Neutwo + our composition, 2 Neutwo + pure-inverse replace,
        // 3 hybrid+composed, 4 hybrid+replace (identity midtones + unclipped highlights). Always shown.
        static const char* reversibleNames[] = { "Off (soft knee)", "Neutwo proxy + composed", "Neutwo proxy + replace",
                                                 "Hybrid proxy + composed", "Hybrid proxy + replace" };
        int reversible = (int) config->DlssNrReversibleMode.value_or_default();
        if (reversible < 0 || reversible > 4)
            reversible = 0;
        if (ImGui::Combo("Reversible proxy (experimental)", &reversible, reversibleNames,
                         IM_ARRAYSIZE(reversibleNames)))
            config->DlssNrReversibleMode = (uint32_t) reversible;

        HelpMarker("What the model is shown, and how its answer comes back."
                   "\n\nOff (soft knee): the default. It rolls highlights off so hard the model"
                   "\ncannot resolve detail in them -- fine in soft-lit scenes, weak in bright ones."
                   "\n\nNeutwo composed: an unclipped curve so the model sees highlight detail, then"
                   "\neverything above (Detail/Colour strength, highlight guard, palette). It wins in"
                   "\nbright scenes, but the curve compresses MIDTONES too, so in soft-lit content it"
                   "\ncan be worse than Off. It also shifts paper white -- re-check it when you switch."
                   "\n\nHybrid composed: the best of both, and the one to use. Identity in the"
                   "\nmidtones -- as good as Off there -- and the unclipped roll only in the"
                   "\nhighlights, so it recovers the detail Off crushes without giving up the"
                   "\nmidtones Neutwo does. It barely shifts paper white."
                   "\n\nReplace: the raw model straight back through the exact inverse, none of the"
                   "\ncomposition -- no guard, no palette, no strengths. Gorgeous where there are no"
                   "\nbright lights, but they FLASH in motion. A reference, not a daily setting."
                   "\n\nHybrid replace: the raw model like Replace, but on the hybrid curve -- the"
                   "\ndecode is identity in the midtones, so the flashing is confined to genuine"
                   "\nbright highlights instead of everywhere. Most of Replace's detail, far more"
                   "\nstable. If you love the Replace look but the flicker bothers you, use this."
                   "\n\nOff is byte-identical to before.");

        ImGui::SeparatorText("Model passes");
        ImGui::TextWrapped("Each pass has its own style and model strengths. Changes apply when you release a slider.");
        static const char* styles[] = { "Standard", "Natural", "Cinematic" };
        static const char* inheritedStyles[] = { "Auto (inherit pass 1)", "Standard", "Natural", "Cinematic" };

        if (ImGui::TreeNodeEx("Pass 1", ImGuiTreeNodeFlags_DefaultOpen))
        {
            int style = (int) std::min(config->DlssNrStyle.value_or_default(), 2u);
            if (ImGui::Combo("Style", &style, styles, IM_ARRAYSIZE(styles)))
                config->DlssNrStyle = (uint32_t) style;
            DeferredSlider("Intensity", &config->DlssNrIntensity, 0.0f, 2.0f, 1.0f);
            DeferredSlider("Local structure", &config->DlssNrLocalStructure, 0.0f, 2.0f, 1.0f);
            DeferredSlider("Local tone", &config->DlssNrLocalTone, 0.0f, 2.0f, 1.0f);
            DeferredSlider("Skin structure", &config->DlssNrSkinStructure, -1.0f, 2.0f, -1.0f);
            HelpMarker(
                "-1 follows local structure; 0 reduces skin structure independently."
                "\nThis is not a skin-colour/tone off switch. Use the final skin/scene controls below for that.");
            bool mask = config->DlssNrAutoMask.value_or_default();
            if (ImGui::Checkbox("Auto skin mask", &mask))
                config->DlssNrAutoMask = mask;
            HelpMarker("NVIDIA's internal automatic mask, not the colour-based preview below."
                       "\nWith Skin structure=-1 it follows general structure, so the difference may be subtle."
                       "\nTry Skin structure=0 versus Local structure=1 to compare. Mask accuracy is model-dependent.");
            ImGui::TreePop();
        }

        if (ImGui::TreeNodeEx("Pass 2", ImGuiTreeNodeFlags_DefaultOpen))
        {
            ImGui::TextWrapped("Unset controls inherit pass 1, except local tone which defaults to 0. Reset restores "
                               "this behavior. Only active passes run.");
            InheritedProfileCombo("Style", &config->DlssNrPass2Style, inheritedStyles, IM_ARRAYSIZE(inheritedStyles));
            DeferredSlider("Intensity", &config->DlssNrPass2Intensity, 0.0f, 2.0f,
                           config->DlssNrIntensity.value_or_default(), "%.2f", true);
            DeferredSlider("Local structure", &config->DlssNrPass2LocalStructure, 0.0f, 2.0f,
                           config->DlssNrLocalStructure.value_or_default(), "%.2f", true);
            DeferredSlider("Local tone", &config->DlssNrPass2LocalTone, 0.0f, 2.0f, 0.0f, "%.2f", true);
            DeferredSlider("Skin structure", &config->DlssNrPass2SkinStructure, -1.0f, 2.0f,
                           config->DlssNrSkinStructure.value_or_default(), "%.2f", true);
            bool mask = config->DlssNrPass2AutoMask.has_value() ? config->DlssNrPass2AutoMask.value()
                                                                : config->DlssNrAutoMask.value_or_default();
            if (ImGui::Checkbox("Auto skin mask", &mask))
                config->DlssNrPass2AutoMask = mask;
            ImGui::SameLine();
            if (ImGui::SmallButton("Reset##mask"))
                config->DlssNrPass2AutoMask = std::optional<bool> {};
            ImGui::TreePop();
        }

        if (ImGui::TreeNodeEx("Pass 3", ImGuiTreeNodeFlags_DefaultOpen))
        {
            ImGui::TextWrapped("Unset controls inherit pass 1, except local tone which defaults to 0. Reset restores "
                               "this behavior. Only active passes run.");
            InheritedProfileCombo("Style", &config->DlssNrPass3Style, inheritedStyles, IM_ARRAYSIZE(inheritedStyles));
            DeferredSlider("Intensity", &config->DlssNrPass3Intensity, 0.0f, 2.0f,
                           config->DlssNrIntensity.value_or_default(), "%.2f", true);
            DeferredSlider("Local structure", &config->DlssNrPass3LocalStructure, 0.0f, 2.0f,
                           config->DlssNrLocalStructure.value_or_default(), "%.2f", true);
            DeferredSlider("Local tone", &config->DlssNrPass3LocalTone, 0.0f, 2.0f, 0.0f, "%.2f", true);
            DeferredSlider("Skin structure", &config->DlssNrPass3SkinStructure, -1.0f, 2.0f,
                           config->DlssNrSkinStructure.value_or_default(), "%.2f", true);
            bool mask = config->DlssNrPass3AutoMask.has_value() ? config->DlssNrPass3AutoMask.value()
                                                                : config->DlssNrAutoMask.value_or_default();
            if (ImGui::Checkbox("Auto skin mask", &mask))
                config->DlssNrPass3AutoMask = mask;
            ImGui::SameLine();
            if (ImGui::SmallButton("Reset##mask"))
                config->DlssNrPass3AutoMask = std::optional<bool> {};
            ImGui::TreePop();
        }

        if (ImGui::TreeNode("Advanced preset hints (effect unverified)"))
        {
            ImGui::TextWrapped("These hints are passed to NVIDIA at creation, but their visual effect is unverified. "
                               "Use Style for model profile selection. Existing INI hints are preserved.");
            static const char* presets[] = { "Default", "Preset 1", "Preset 2", "Preset 3" };
            static const char* inheritedPresets[] = { "Auto (inherit pass 1)", "Default", "Preset 1", "Preset 2",
                                                      "Preset 3" };
            int preset = (int) std::min(config->DlssNrPreset.value_or_default(), 3u);
            if (ImGui::Combo("Pass 1 preset hint", &preset, presets, IM_ARRAYSIZE(presets)))
                config->DlssNrPreset = (uint32_t) preset;
            InheritedProfileCombo("Pass 2 preset hint", &config->DlssNrPass2Preset, inheritedPresets,
                                  IM_ARRAYSIZE(inheritedPresets));
            InheritedProfileCombo("Pass 3 preset hint", &config->DlssNrPass3Preset, inheritedPresets,
                                  IM_ARRAYSIZE(inheritedPresets));
            ImGui::TreePop();
        }
        ImGui::TextWrapped("Per-pass overrides apply to the DX12 multipass path, including NR after RR. Native Vulkan "
                           "and the driver-proxy backend remain single-pass.");

        ImGui::SeparatorText("Colour");

        if (ImGui::TreeNode("Skin and environment (final edit)"))
        {
            ImGui::TextWrapped("Optional colour-based selection, NOT NVIDIA's automatic skin mask. Warm scenery can be "
                               "selected and coloured lighting can hide skin. Check the preview. These controls affect "
                               "the combined result of all passes.");
            bool filter = config->DlssNrSkinProtection.value_or_default();
            if (ImGui::Checkbox("Separate skin / environment controls", &filter))
                config->DlssNrSkinProtection = filter;
            ImGui::BeginDisabled(!filter);
            bool tone = config->DlssNrSkinToneEnabled.value_or_default();
            if (ImGui::Checkbox("Allow skin tone / colour changes", &tone))
                config->DlssNrSkinToneEnabled = tone;
            HelpMarker("Off preserves colour in selected pixels; lighting/detail can still change."
                       "\nAlso set Skin detail / lighting to 0 to suppress both.");
            const auto slider = [](const char* label, auto& option)
            {
                float v = option.value_or_default();
                if (ImGui::SliderFloat(label, &v, 0.0f, 1.0f, "%.2f"))
                    option = v;
            };
            slider("Skin detail / lighting", config->DlssNrSkinDetail);
            ImGui::BeginDisabled(!tone);
            slider("Skin colour", config->DlssNrSkinColour);
            ImGui::EndDisabled();
            slider("Environment detail / lighting", config->DlssNrEnvironmentDetail);
            slider("Environment colour", config->DlssNrEnvironmentColour);
            bool preview = config->DlssNrShowSkinMask.value_or_default();
            if (ImGui::Checkbox("Preview colour-based mask", &preview))
                config->DlssNrShowSkinMask = preview;
            ImGui::EndDisabled();
            ImGui::TreePop();
        }

        ImGui::TextDisabled("The model was trained on finished, sRGB-encoded frames. The upscaler's\n"
                            "output is not one: it is linear and open-ended. These decide how it is\n"
                            "mapped into something the model recognises. A frame the game reports as\n"
                            "already tone-mapped is passed over untouched and none of this applies.");

        {
            // Logarithmic, because the useful range is not linear. A quarter to 240: the low end because
            // a frame the game already tone mapped wants roughly 1, the high end because there is no
            // principled ceiling -- this is a divisor on an open-ended linear buffer, and how far up a
            // given game needs to go is a property of that game's exposure, not of anything we can bound.
            // One tester was still improving at 100. A linear slider over that span would spend nine
            // tenths of its travel on values nobody needs and never reach the ones they do.
            // One dropdown, because there is one answer.
            //
            // This was two checkboxes that could both be on, and every attempt to stop that was a patch
            // on a shape that should not have existed. Greying deadlocked -- each disabled the other, so
            // once both were set the only way out was a button the notice never mentioned. Clearing
            // worked but silently undid a setting somebody had made. Both were ways to stop an illegal
            // state being REACHED; a single choice cannot reach it, because there is only one value to
            // be in.
            //
            // Each option also says whether it can actually do anything in THIS game, in colour, so the
            // choice is made on what is available rather than on what sounds best.
            {
                const auto ex = DlssNr::GameExposureStatus();
                const bool vk = DlssNr::IsRunningVk();
                const bool haveExposure = vk ? DlssNr::ExposureOfferedVk() : ex.everOffered;

                const float anchorNow = DlssNr::ExposureScan::BestValue();
                const bool haveAnchor = !DlssNr::ExposureScan::Anchors().empty();

                static const char* sourceNames[] = { "Paper white only", "The game's own exposure",
                                                     "A buffer the scan found" };

                int source = (int) config->DlssNrWhitePointSource.value_or_default();

                if (source < 0 || source > 2)
                    source = 0;

                if (ImGui::Combo("White point from", &source, sourceNames, IM_ARRAYSIZE(sourceNames)))
                {
                    config->DlssNrWhitePointSource = (uint32_t) source;

                    // Nothing else to set. The scan asks the source whether it is wanted, so choosing
                    // it here is the whole of switching it on -- there is no second flag to keep in
                    // step, and so no way for the two to disagree.
                }

                HelpMarker("Where the number that divides the frame comes from."
                           "\n\nPaper white only -- the slider below and nothing else. Right for a"
                           "\ngame whose exposure never moves, wrong the moment it does: one"
                           "\nconstant cannot serve a cave and a field."
                           "\n\nThe game's own exposure -- read from the texture the game hands"
                           "\nthe upscaler. The best source there is, because it is decided"
                           "\nupstream and nothing this pass does can move it. Not every game"
                           "\nsupplies one."
                           "\n\nA buffer the scan found -- for games that compute an exposure and"
                           "\nnever pass it on. A GUESS: candidates are matched by shape, and in"
                           "\nGTA V the best one tracks the real exposure but at its own scale,"
                           "\nwhich the anchor's ratio cancels. Needs anchoring once, and checking"
                           "\nafterwards.");

                // Availability, in colour, for the option currently chosen.
                if (source == 1)
                {
                    if (!vk && ex.seenFrames == 0)
                        ImGui::TextDisabled("Waiting for a frame...");
                    else if (!haveExposure)
                        ImGui::TextColored(ImVec4(0.9f, 0.6f, 0.25f, 1.0f),
                                           "This game supplies no exposure -- paper white is in use. Try "
                                           "the scan instead.");
                    else if (vk)
                        ImGui::TextColored(ImVec4(0.45f, 0.8f, 0.45f, 1.0f),
                                           "This game supplies an exposure and it is being read.");
                    else if (ex.exposure > 1e-6f)
                    {
                        const float trim = std::clamp(config->DlssNrWhitePointTrim.value_or_default(), 0.25f, 4.0f);
                        ImGui::TextColored(ImVec4(0.45f, 0.8f, 0.45f, 1.0f),
                                           "Game exposure %.4f  ->  white point %.2f%s", ex.exposure,
                                           ex.preExposure / ex.exposure * trim,
                                           ex.offeredNow ? "" : MenuLocale::Text("  (held: absent this frame)"));
                    }
                    else
                        ImGui::TextDisabled("Reading the exposure...");
                }
                else if (source == 2)
                {
                    // "Nothing found" and "found several, none of them moving" are different states,
                    // and this said the first for both. In GTA V the log carried eight candidates while
                    // the panel claimed there were none, which reads as the scan being broken when what
                    // it actually needs is for the light to change.
                    if (anchorNow <= 0.0f)
                    {
                        const unsigned int watching = (unsigned int) DlssNr::ExposureScan::Report().size();

                        if (watching == 0)
                            ImGui::TextColored(ImVec4(0.9f, 0.6f, 0.25f, 1.0f),
                                               "Nothing in this game is shaped like an exposure.");
                        else
                            ImGui::TextColored(ImVec4(0.9f, 0.6f, 0.25f, 1.0f),
                                               "Watching %u, none moving yet -- go between light and shade.", watching);
                    }
                    else if (!haveAnchor)
                        ImGui::TextColored(ImVec4(0.9f, 0.6f, 0.25f, 1.0f),
                                           "Found one. Set paper white below until the picture looks "
                                           "right, then press Anchor here.");
                    // Once anchored, the scan -> white point readout sits above the sliders below; it is
                    // not repeated up here.
                }
                else if (haveExposure)
                {
                    ImGui::TextColored(ImVec4(0.45f, 0.8f, 0.45f, 1.0f),
                                       "This game supplies an exposure -- the option above would use it.");
                }
            }

            // A measured suggestion for paper white used to sit here and has been withdrawn.
            //
            // It took the 90th percentile of per-tile peak luminance from the untouched frame, which is a
            // statement about scene content rather than about the buffer's scale. In Nioh 3, where the
            // right answer is about 240, it offered 8 -- because most tiles are shadow and the percentile
            // sits wherever most tiles are. The guard meant to catch that compared each tile against the
            // frame's own brightest, which is scale-free and therefore passes on a black screen: the same
            // relative-threshold mistake the white point meter was removed for, made a second time.
            //
            // A wrong number offered confidently is worse than no number, so nothing is offered. What
            // replaces it has to be a measurement of the game's own exposure rather than of its scenery:
            // the exposure texture where a game supplies one, and otherwise the ratio between the
            // scene-referred buffer and the finished frame, which is that exposure by definition.

            // Two controls, not one control with two meanings.
            //
            // These are different quantities. The manual path wants an absolute divisor on an open-ended
            // linear buffer -- Nioh 3 needs about 240 -- and the exposure path wants a multiplier on a
            // number the game already supplied, where 1 is correct and anything far from it says the read
            // is wrong rather than that somebody prefers it.
            //
            // They used to share one stored value, narrowed to 0.25..4 when the toggle was on. That kept
            // a ruinous value unreachable but left two worse problems: moving the slider in one mode
            // silently destroyed the number found in the other, and there was no way back to "just take
            // the game's answer" short of knowing that the number for it was 1. Separate values fix both.
            // Switching modes is now non-destructive in both directions.
            // The trim belongs to both automatic sources, since both end in "the game's number times a
            // little". Only the manual source gets the absolute slider.
            // One slider per source, each remembering its own number.
            //
            // A trim on the game's exposure and a trim on a buffer the scan found are trims on different
            // things, and a value found against one means nothing against the other. Sharing them meant
            // changing source silently carried a number across, so a picture that had been tuned came
            // back wrong for a reason nothing on screen explained.
            //
            // The scan before it is anchored is the exception, and it has to be: anchoring captures an
            // absolute white point, so there must be an absolute slider to set. Showing a trim there
            // asked people to "set paper white below" next to a control that was not paper white.
            const int wpSource = (int) config->DlssNrWhitePointSource.value_or_default();

            // Which anchor row the paper-white slider edits, or -1 for the live unanchored point. Menu-
            // local and not persisted; the anchor block below sets it when a row is clicked. Declared
            // here because both the slider (this block) and the table (below) read it in the same frame.
            static int selectedAnchor = -1;
            auto anchors = DlssNr::ExposureScan::Anchors();
            if (selectedAnchor >= (int) anchors.size())
                selectedAnchor = -1;

            if (wpSource == 2)
            {
                const bool editingRow = selectedAnchor >= 0 && selectedAnchor < (int) anchors.size();

                // The single scan -> white point readout, above the sliders it explains.
                if (!anchors.empty())
                {
                    const float liveScan = DlssNr::ExposureScan::BestValue();

                    if (liveScan > 0.0f)
                    {
                        const float w = DlssNr::ExposureScan::AnchoredWhitePoint(
                            liveScan, config->DlssNrScanInverted.value_or_default(),
                            config->DlssNrScanTrim.value_or_default());

                        ImGui::TextColored(ImVec4(0.45f, 0.8f, 0.45f, 1.0f),
                                           anchors.size() == 1 ? "Scan %.5f  ->  white point %.2f   (%u point)"
                                                               : "Scan %.5f  ->  white point %.2f   (%u points)",
                                           liveScan, w, (unsigned) anchors.size());
                    }
                }

                // Paper white shows only when there is a point to set: before the first anchor, or when a
                // row is selected to edit. Once points exist and none is selected, the white point is fixed
                // by the anchors and only the trim adjusts the live picture -- so the trim takes the
                // slider's place, the same shape as the game-exposure source.
                const bool showPaperWhite = anchors.empty() || editingRow;

                if (showPaperWhite)
                {
                    float pw =
                        editingRow ? anchors[selectedAnchor].white : config->DlssNrWhitePointScale.value_or_default();

                    char lbl[160];
                    if (editingRow)
                        snprintf(lbl, sizeof(lbl), MenuLocale::Text("Paper white (editing point %d)"),
                                 selectedAnchor + 1);
                    else
                        snprintf(lbl, sizeof(lbl), "Paper white");

                    if (ImGui::SliderFloat(lbl, &pw, 0.25f, 2000.0f, "%.2fx", ImGuiSliderFlags_Logarithmic))
                    {
                        if (editingRow)
                        {
                            DlssNr::ExposureScan::AnchorSetWhite(selectedAnchor, pw);
                            config->DlssNrScanAnchors = DlssNr::ExposureScan::SerializeAnchors();
                        }
                        else
                            config->DlssNrWhitePointScale = pw;
                    }

                    HelpMarker("The white point for the selected calibration point, or -- with no row"
                               "\nselected -- the value the next Anchor press captures."
                               "\n\nSet it until the picture looks right here, then Anchor. Move to very"
                               "\ndifferent light and do it again: two points fix the buffer's real"
                               "\nrelationship and the white point holds between them. Click a row below"
                               "\nto come back and adjust that point; click it again to let go.");
                }

                // The trim multiplies the interpolated result, and in the steady state it is the control
                // that stands in for paper white: adjust it until the picture looks right in the current
                // light, then Anchor bakes that trimmed value into a new point and resets the trim to 1.
                if (!anchors.empty())
                {
                    float trim = config->DlssNrScanTrim.value_or_default();

                    if (ImGui::SliderFloat("Trim (x the scan)", &trim, 0.25f, 4.0f, "%.2fx",
                                           ImGuiSliderFlags_Logarithmic))
                        config->DlssNrScanTrim = std::clamp(trim, 0.25f, 4.0f);

                    ImGui::SameLine();

                    if (ImGui::SmallButton("Reset##scantrim"))
                        config->DlssNrScanTrim = 1.0f;

                    HelpMarker("A multiplier on the scan's white point, and the control you adjust between"
                               "\nanchor points: dial it until the picture looks right in the current"
                               "\nlight, then press Anchor here -- it captures the trimmed value as a new"
                               "\npoint and resets the trim to 1.");
                }
            }
            else if (wpSource == 1)
            {
                const bool ofScan = false;

                float trim = ofScan ? config->DlssNrScanTrim.value_or_default()
                                    : config->DlssNrWhitePointTrim.value_or_default();

                if (ImGui::SliderFloat(ofScan ? "Trim (x the scan)" : "Trim (x the game's exposure)", &trim, 0.25f,
                                       4.0f, "%.2fx", ImGuiSliderFlags_Logarithmic))
                {
                    if (ofScan)
                        config->DlssNrScanTrim = std::clamp(trim, 0.25f, 4.0f);
                    else
                        config->DlssNrWhitePointTrim = std::clamp(trim, 0.25f, 4.0f);
                }

                ImGui::SameLine();

                // Deliberately always present rather than greyed at 1. The point of it is that the safe
                // value is one click away without having to know what the safe value is.
                if (ImGui::SmallButton("Reset##wptrim"))
                {
                    if (ofScan)
                        config->DlssNrScanTrim = 1.0f;
                    else
                        config->DlssNrWhitePointTrim = 1.0f;
                }

                HelpMarker("A multiplier on the exposure the game supplied. 1.00x takes its number"
                           "\nexactly, and that is the right answer here."
                           "\n\nThis is not a fudge factor. If a game needs the trim far from 1 to look"
                           "\nright, that is evidence the exposure being read is wrong for that game,"
                           "\nnot that the game wants trimming. Somewhere around 0.8 to 1.25 is honest"
                           "\ntuning; reaching for 4 means something upstream is broken and the trim is"
                           "\nhiding it."
                           "\n\nYour manual paper white is kept separately and comes back untouched if"
                           "\nyou switch the option above off.");
            }
            else
            {
                // Logarithmic, because the useful range is not linear. A quarter to 2000: the low end
                // because a frame the game already tone mapped wants roughly 1, the high end because
                // there is no principled ceiling -- this is a divisor on an open-ended linear buffer, and
                // how far up a given game needs to go is a property of that game's exposure rather than
                // of anything that can be bounded here. One tester was still improving at 100.
                float wpScale = config->DlssNrWhitePointScale.value_or_default();

                if (ImGui::SliderFloat("Paper white", &wpScale, 0.25f, 2000.0f, "%.2fx", ImGuiSliderFlags_Logarithmic))
                    config->DlssNrWhitePointScale = wpScale;

                HelpMarker("What the frame is divided by before the model sees it. There is no other white"
                           "\npoint; this is the whole of it."
                           "\n\nThe model was trained on finished frames where white sits at 1. The"
                           "\nupscaler's output is linear and open-ended, so something has to say where"
                           "\nwhite is -- and where the game's DLSS buffer is linear HDR, that number is"
                           "\nrarely anywhere near 1. Measured in Monster Hunter Wilds it takes 16 or more"
                           "\nbefore the model's detail reaches the frame at all, and the value that suits"
                           "\na shaded camp is still too small for the same game out in daylight."
                           "\n\nToo low and almost every pixel trips the soft knee: the model is shown a"
                           "\nflat near-white picture, its answer is scaled away, and only its hue"
                           "\nsurvives -- which reads as a colour cast rather than as lost detail. Too"
                           "\nhigh and it is shown an underexposed one, its answer degrades, and this same"
                           "\nnumber multiplies that error on the way out."
                           "\n\nRaise it until the picture stops improving. Past that point it does not"
                           "\nplateau, it gets worse in the other direction."
                           "\n\nThis was once a multiplier on a measured white point. The measurement is"
                           "\ngone: it read scene brightness rather than where white belongs, handed the"
                           "\nmodel a picture three times too dark, and left the highlight path nothing to"
                           "\ngive back."
                           "\n\nAt strength zero the frame is still bit-identical whatever this says.");
            }

            // Highlight guard, directly under the white point / trim -- it bounds the model's edit and
            // belongs with the exposure controls it works alongside.
            float maxRatio = config->DlssNrMaxRatio.value_or_default();
            if (ImGui::SliderFloat("Highlight guard", &maxRatio, 1.0f, (float) DlssNr::kMaxPasses, "%.1fx"))
                config->DlssNrMaxRatio = maxRatio;

            ImGui::SameLine();
            if (ImGui::SmallButton("Reset##guard"))
                config->DlssNrMaxRatio = 2.0f;

            HelpMarker("The most the pass may move any pixel, as a multiple of what it already was, in"
                       "\nboth directions -- a pixel may not be brightened past this nor darkened past"
                       "\nits reciprocal. Lights are where the model has least to say and rescaling its"
                       "\nanswer does the most damage; 2x leaves detail intact while stopping a strip"
                       "\nlight turning into a string of coloured cells. Raise it only if bright areas"
                       "\nlook clipped.");

            // Directly under the white point, because that is the number it moves and the number the
            // anchor captures. It used to sit under Inspect, a whole section away from the slider it
            // reads, which left "Anchor here" looking like a control for something else entirely.
            {
                // No checkbox here any more.
                //
                // The dropdown above says whether the scan is the white point's source, and that is
                // the only reason anybody using this would want it running. A second control could
                // only agree with the dropdown or contradict it, and both were on offer: it began as
                // a redundant question and became a way to switch off the thing the chosen source
                // depended on.
                //
                // The ini key survives as a developer override for the one case a user has no reason
                // to want -- running the scan in a game that supplies a REAL exposure, so the log can
                // compare the two. That is validation, and validation does not need a widget.
                //
                // Worth keeping written down, since the panel no longer says it: the scan matches
                // buffers by SHAPE, and shape is a weak filter. In GTA V -- a game that supplies a
                // real exposure, so the right answer sat visible beside it -- the best candidate was
                // a 1x1 R32_FLOAT that climbed in a straight line for seventeen minutes while the
                // true exposure held still. Their ratio moved 14x. That is an accumulator, not an
                // eye adaptation.

                // Only where it means something. The lamp reads the scan, so offering it beside a
                // white point that comes from the game's own exposure is offering a control that
                // cannot light up.
                bool meter = config->DlssNrScanMeter.value_or_default();

                if (config->DlssNrWhitePointSource.value_or_default() == 2 &&
                    ImGui::Checkbox("Show the light meter on screen", &meter))
                    config->DlssNrScanMeter = meter;

                HelpMarker("A lamp in the corner: red for dark, green for full light, and the"
                           "\nshades between, with the reading beside it."
                           "\n\nIt is how you see at a glance that the scan is TRACKING rather"
                           "\nthan merely running. Walk into shade and it should slide toward"
                           "\nred; step out and it should go green. If it moves the wrong way,"
                           "\nthat is what the setting above is for."
                           "\n\nPurely a readout. It changes nothing.");

                // Shown when the scan is actually running, whichever way it got switched on.
                if (DlssNr::ExposureScan::Scanning())
                {
                    // Anchoring: one press, then it never needs touching again.
                    //
                    // The absolute white point cannot come out of a buffer whose units are unknown.
                    // Every value AFTER the first can: only the ratio against the anchor is used, so
                    // whatever the number means, it cancels. That is why this is a button and not a
                    // measurement -- the one thing a person can supply that no amount of cleverness
                    // can is "this looks right to me".
                    int which = 0;
                    float low = 0.0f, high = 0.0f;
                    const float live = DlssNr::ExposureScan::BestValue(&which, &low, &high);

                    const bool isSource = config->DlssNrWhitePointSource.value_or_default() == 2;

                    // Anchor captures (currentScan, currentPaperWhite) and ADDS a row -- it does not
                    // replace. One row is the old single-anchor ratio law; add a second in different
                    // light and the white point is interpolated between the points, so it holds across
                    // the whole range instead of only near one anchor. Greyed unless the scan is the
                    // chosen source and it currently has a value to capture.
                    ImGui::BeginDisabled(live <= 0.0f || !isSource);

                    if (ImGui::Button("Anchor here"))
                    {
                        // What to capture. Before the first point, the paper white above (an absolute value
                        // with the wide range a fresh game needs). After that, the EFFECTIVE white point the
                        // picture is showing right now -- the interpolated value times the Trim the user just
                        // dialed in -- so a second point in different light captures the trimmed look, not a
                        // frozen paper white (which would make two equal whites and a flat, non-tracking
                        // curve). The trim is reset afterwards: the new point, which the picture now passes
                        // through exactly, must not be multiplied by it a second time.
                        const float captureWhite =
                            anchors.empty() ? std::max(0.01f, config->DlssNrWhitePointScale.value_or_default())
                                            : std::max(0.01f, DlssNr::ExposureScan::AnchoredWhitePoint(
                                                                  live, config->DlssNrScanInverted.value_or_default(),
                                                                  config->DlssNrScanTrim.value_or_default()));

                        if (DlssNr::ExposureScan::AnchorAdd(live, captureWhite))
                        {
                            config->DlssNrScanAnchors = DlssNr::ExposureScan::SerializeAnchors();
                            config->DlssNrScanTrim = 1.0f;
                            selectedAnchor = -1;
                        }
                    }

                    ImGui::EndDisabled();

                    HelpMarker("Make the picture look right, then press this -- it captures the current look"
                               "\nas a point. For the first point use the Paper white slider above; for"
                               "\nevery point after, move to different light and use the Trim, which the"
                               "\nAnchor then bakes into a new point."
                               "\n\nThe first press calibrates one point -- the white point then"
                               "\nfollows the scan by ratio from there, as before. Walk into very"
                               "\ndifferent light, set paper white again, and press it again: the"
                               "\nsecond point pins down the buffer's real curve and everything"
                               "\nbetween the two is right, not just near one anchor. Up to eight."
                               "\n\nThe table is per game and shareable: one person calibrates a game"
                               "\nand the numbers are the same for everyone who takes the profile.");

                    if (!isSource)
                        ImGui::TextDisabled("(the scan is only watching -- the white point above comes "
                                            "from somewhere else)");

                    if (!anchors.empty())
                    {
                        // The row nearest the live scan value (in log space) is the one driving the
                        // picture right now; mark it so the user can see which calibration is in effect.
                        int active = 0;
                        float bestDist = 1e30f;
                        const float liveLog = std::log(std::max(live, 1e-6f));

                        for (size_t i = 0; i < anchors.size(); ++i)
                        {
                            const float d = std::fabs(std::log(std::max(anchors[i].scan, 1e-6f)) - liveLog);
                            if (d < bestDist)
                            {
                                bestDist = d;
                                active = (int) i;
                            }
                        }

                        for (size_t i = 0; i < anchors.size(); ++i)
                        {
                            ImGui::PushID((int) i);

                            // Delete first, so its click is never swallowed by the row-wide Selectable.
                            if (ImGui::SmallButton("x"))
                            {
                                DlssNr::ExposureScan::AnchorRemove((int) i);
                                config->DlssNrScanAnchors = DlssNr::ExposureScan::SerializeAnchors();
                                if (selectedAnchor == (int) i)
                                    selectedAnchor = -1;
                                else if (selectedAnchor > (int) i)
                                    --selectedAnchor;
                                ImGui::PopID();
                                continue;
                            }

                            ImGui::SameLine();

                            const bool sel = (int) i == selectedAnchor;
                            char row[192];
                            snprintf(row, sizeof(row), MenuLocale::Text("%s scan %.4f  ->  white %.2f%s"),
                                     ((int) i == active && isSource) ? ">" : "  ", anchors[i].scan, anchors[i].white,
                                     sel ? MenuLocale::Text("   [editing]") : "");

                            // Click selects the row (slider edits it); click again deselects (slider
                            // returns to the live unanchored point).
                            if (ImGui::Selectable(row, sel))
                                selectedAnchor = sel ? -1 : (int) i;

                            ImGui::PopID();
                        }

                        ImGui::TextDisabled("Click a row to edit it with the slider above; click it again"
                                            " to control the live point. > is the point in use now.");
                    }

                    // The direction flag only means anything with a single point; with two or more the
                    // direction the white point moves is already fixed by the data.
                    if (anchors.size() == 1)
                    {
                        bool inverted = config->DlssNrScanInverted.value_or_default();
                        if (ImGui::Checkbox("The number runs the other way", &inverted))
                            config->DlssNrScanInverted = inverted;

                        HelpMarker("Flip this if the picture gets worse in the direction it should be"
                                   "\ngetting better. Most engines store an exposure that falls as"
                                   "\nthe scene brightens; some store its reciprocal, and a buffer"
                                   "\nfound by shape does not say which. Add a second anchor point in"
                                   "\ndifferent light and this is decided for you, so it disappears.");
                    }

                    // The scan -> white point readout is shown above the sliders now, not here.

                    // Everything below is read-out rather than control: what the scan is looking at and
                    // how to tell whether it found the right thing. Folded away because the two decisions
                    // that matter -- anchor, and which way the number runs -- are above it.
                    if (ImGui::TreeNode("Advanced"))
                    {

                        const auto found = DlssNr::ExposureScan::Report();
                        const char* why = DlssNr::ExposureScan::Status();

                        if (found.empty())
                        {
                            ImGui::TextDisabled("%s", why != nullptr && why[0] != 0 ? why : "nothing matched yet.");
                        }
                        else
                        {
                            for (size_t i = 0; i < found.size(); ++i)
                            {
                                const auto& c = found[i];

                                if (c.reads == 0)
                                {
                                    ImGui::TextDisabled("%zu. %s -- not read yet", i + 1, c.shape.c_str());
                                    continue;
                                }

                                // Moving is the whole signal, so it is the thing that is coloured.
                                ImGui::TextColored(
                                    c.moves ? ImVec4(0.45f, 0.8f, 0.45f, 1.0f) : ImVec4(0.6f, 0.6f, 0.6f, 1.0f),
                                    "%zu. %s = %.5f  (seen %.5f..%.5f) %s", i + 1, c.shape.c_str(), c.latest, c.lowest,
                                    c.highest, MenuLocale::Text(c.moves ? "MOVES" : "flat so far"));
                            }

                            ImGui::TextDisabled("Walk from shade into daylight. A real exposure moves.");
                            ImGui::TextDisabled("One that only ever climbs is a counter, not an exposure.");
                        }

                        ImGui::TreePop();
                    }
                }
            }
        }

        ImGui::SeparatorText("Compare");

        // Freeze the frame the model works on, so a setting change re-renders it in place -- the only
        // clean way to A/B our own settings (a moving scene confounds every other comparison). See
        // design/frame-hold.md.
        bool held = config->DlssNrHoldFrame.value_or_default();
        if (ImGui::Checkbox("Hold frame", &held))
            config->DlssNrHoldFrame = held;

        HelpMarker("Freezes the frame the model works on. While held, change paper white, the"
                   "\nstrengths, the reversible mode, the model preset -- anything below the"
                   "\nupscaler -- and only that setting moves; the scene does not."
                   "\n\nWhat it CANNOT show: DLSS/FSR/XeSS upscaler presets or anything upstream"
                   "\n(the upscaler is not re-run on a held frame), and the game's own HUD and"
                   "\npost-processing, which run after this pass and keep updating. The white"
                   "\npoint stops being measured and holds its value while frozen, so it cannot"
                   "\ndrift and confound the comparison."
                   "\n\nHide the menu and it stays held. Untoggle to resume.");

        static const char* compareNames[] = { "Off", "Side by side", "Wipe" };
        int compare = (int) config->DlssNrCompare.value_or_default();
        if (ImGui::Combo("Compare", &compare, compareNames, IM_ARRAYSIZE(compareNames)))
            config->DlssNrCompare = (uint32_t) compare;

        HelpMarker("Shows the pass against itself, so the two can be seen at once rather than"
                   "\ntoggled and remembered."
                   "\n\nSide by side puts the whole frame in each half, untouched on the left and"
                   "\nedited on the right. Both halves are squeezed horizontally to fit, so it is"
                   "\nfor looking at rather than playing in."
                   "\n\nWipe cuts a single frame at the split and resamples nothing, so the picture"
                   "\nis the right shape and can be played normally. Drag the split below; it is a"
                   "\nstored setting and stays put once the menu is closed."
                   "\n\nNeither needs the menu open to keep working. A hairline marks the join.");

        if (compare != 0)
        {
            bool swap = config->DlssNrCompareSwap.value_or_default();
            if (ImGui::Checkbox("Swap sides", &swap))
                config->DlssNrCompareSwap = swap;

            bool tags = config->DlssNrCompareTags.value_or_default();
            if (ImGui::Checkbox("Label the sides", &tags))
                config->DlssNrCompareTags = tags;

            HelpMarker("Writes which side is which onto the frame itself, so a screenshot still"
                       "\nsays so after it has left this machine. Drawn into the picture's own"
                       "\nplane: in the wipe the split reveals and hides the label exactly as it"
                       "\ndoes the images, and there is nothing to drag. Swap sides moves the"
                       "\nlabels with their pictures.");

            if (tags)
            {
                float tagScale = config->DlssNrTagScale.value_or_default();
                if (ImGui::SliderFloat("Label size", &tagScale, 0.5f, 5.0f, "%.1fx"))
                    config->DlssNrTagScale = std::clamp(tagScale, 0.5f, 5.0f);
            }

            HelpMarker("Puts the edited frame on the other side."
                       "\n\nWorth doing once you have decided which you prefer: the eye is not"
                       "\neven-handed about left and right, and a difference can read as an"
                       "\nimprovement purely from where it sits. If the same side still wins after"
                       "\nswapping, it is the pass you are seeing and not the placement.");
        }

        if (compare == 1)
        {
            float zoom = config->DlssNrCompareZoom.value_or_default();
            if (ImGui::SliderFloat("Zoom", &zoom, 1.0f, 2.0f, "%.2f"))
                config->DlssNrCompareZoom = std::clamp(zoom, 1.0f, 2.0f);

            HelpMarker("How much of the frame each half shows."
                       "\n\nA half is half as wide as the frame and just as tall, so the frame"
                       "\ncannot fill it and keep its shape."
                       "\n\nAt 1 the whole frame is there at its right proportions, with bars above"
                       "\nand below. At 2 the half is filled and the sides are cropped away"
                       "\ninstead. Anything between trades one for the other.");
        }

        if (compare == 2)
        {
            float split = config->DlssNrCompareSplit.value_or_default();
            if (ImGui::SliderFloat("Split", &split, 0.0f, 1.0f, "%.2f"))
                config->DlssNrCompareSplit = std::clamp(split, 0.0f, 1.0f);

            HelpMarker("Where the wipe cuts. Left of it is the frame as the upscaler produced it,"
                       "\nright of it is the frame the model edited.");
        }

        static const char* debugNames[] = { "Off", "Proxy (what the model sees)", "Model output (raw)",
                                            "Difference (amplified)" };
        int debugView = (int) config->DlssNrDebugView.value_or_default();
        if (ImGui::Combo("Debug view", &debugView, debugNames, IM_ARRAYSIZE(debugNames)))
            config->DlssNrDebugView = (uint32_t) debugView;

        HelpMarker("Proxy is the picture handed to the model -- if that looks wrong, the white point"
                   "\nis wrong and nothing downstream can be judged."
                   "\n\nDifference shows what the model actually changed, amplified twenty times and"
                   "\ncentred on grey. A flat grey frame there means it is doing nothing.");

        ImGui::PopItemWidth();
    }
}

} // namespace DlssNr
