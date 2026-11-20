#include <algorithm>
#include <cctype>
#include <cstdint>
#include <functional>
#include <iostream>
#include <ranges>
#include <stdexcept>
#include <string>
#include <vector>
#include <flag-set-cpp/flag_set.hpp>
#define LOG_INFO(...) ((void)0)
enum class GameQuirk : uint64_t
{
    CyberpunkHudlessState,
    FSRFGHudlessMismatchFixup, // Shader extracts UI from swapchain, alpha cut off and apply to hudless
    SkipFsr3Method,
    FastFeatureReset,
    LoadD3D12Manually,
    LoadVulkanManually,
    KernelBaseHooks,
    VulkanDLSSBarrierFixup,
    ForceUnrealEngine,
    NoFSRFGFirstSwapchain,
    FixSlSimulationMarkers,
    HitmanReflexHacks,
    SkipD3D11FeatureLevelElevation,
    CreateD3D12DeviceForLuma,
    ForceCreateD3D12Device,
    ForceDepthD32S8,
    PregmataFixDLSSModes,
    IgnoreValidUntilEvaluateForFG,
    IgnoreTagsWithoutHudlessForFG,
    ForceFGRenderSizeMVs,
    CreateSLOnThe2ndDevice,
    XeFGCameraMotionFill,      // XeFG inputs: velocity has alpha 0 where only the camera moved (The Witcher 3)
    DLSSGFrameLatencyWaitable, // Game waits on the frame latency waitable, SL must not consume it too
    UnlockPathTracingMenu,     // 007 First Light: patch the capability flags that hide Path Tracing / DLSS RR
    MochizukiGameExposureFeed, // mochizuki: feed the game's exposure instead of the content meter (RE9)
    HideFsr4FromGame,          // Leave FSR 4 out of the FFX version list the game sees (BeamNG)
    DisableXeSSInputs,         // Don't answer the game's XeSS calls (Crimson Desert)
    MochizukiPreprocessOn,     // mochizuki pre-process on by default (Crimson Desert)
    // Don't forget to add the new entry to printQuirks
    _
};






struct GameConfigContext
{
    bool isNvidia = false;
};

// A single "Setting = value" line of a game entry
struct ConfigDefault
{
    std::string text;
    std::function<bool()> apply; // Returns false when the user's config already sets this option
    bool (*condition)(const GameConfigContext&) = nullptr;
};

struct GameConfig
{
    std::vector<std::string> exes;   // Lowercase exe names
    std::vector<std::string> ueExes; // UE project names, matches <name>-win64-shipping.exe & -wingdk-shipping.exe
    std::vector<ConfigDefault> defaults;
    std::vector<GameQuirk> quirks;
};

// Applies the config defaults of every entry matching exeName and returns their quirks
flag_set<GameQuirk> ApplyGameConfigs(std::string exeName, const GameConfigContext& context);

struct State {
    flag_set<GameQuirk> gameQuirks; std::vector<std::string> detectedQuirks;
    static State& Instance() { static State state; return state; }
};
inline static void to_lower_in_place(std::string& string)
{
    std::transform(string.begin(), string.end(), string.begin(), ::tolower);
}
using enum GameQuirk;
const std::vector<GameConfig> gameConfigs = {
{
        .exes = { "graphadapterdesc.exe" },
        .quirks = { SkipD3D11FeatureLevelElevation },
    },
{
        .exes = { "rottr.exe" },
        .quirks = { SkipD3D11FeatureLevelElevation },
    },
{
        .exes = { "efootball.exe" },
        .quirks = { SkipD3D11FeatureLevelElevation },
    },
{
        .exes = { "masseffect1.exe", "masseffect2.exe", "masseffect3.exe" },
        .quirks = { SkipD3D11FeatureLevelElevation },
    }
};
bool MatchesExe(const GameConfig& game, const std::string& exeName)
{
    if (std::ranges::find(game.exes, exeName) != game.exes.end())
        return true;

    for (const auto& name : game.ueExes)
    {
        if (exeName == name + "-win64-shipping.exe" || exeName == name + "-wingdk-shipping.exe")
            return true;
    }

    return false;
}
flag_set<GameQuirk> ApplyGameConfigs(std::string exeName, const GameConfigContext& context)
{
    to_lower_in_place(exeName);
    flag_set<GameQuirk> quirks;

    for (const auto& game : gameConfigs)
    {
        if (!MatchesExe(game, exeName))
            continue;

        for (auto quirk : game.quirks)
            quirks |= quirk;

        for (const auto& setting : game.defaults)
        {
            if (setting.condition != nullptr && !setting.condition(context))
                continue;

            // User's config takes priority
            if (!setting.apply())
                continue;

            LOG_INFO("Game default: {}", setting.text);
            State::Instance().detectedQuirks.push_back(setting.text);
        }
    }

    return quirks;
}
using UINT=unsigned;
enum D3D_FEATURE_LEVEL { D3D_FEATURE_LEVEL_1_0_CORE=0x1000,D3D_FEATURE_LEVEL_11_0=0xb000,D3D_FEATURE_LEVEL_11_1=0xb100 };
#define ARRAYSIZE(a) (sizeof(a)/sizeof((a)[0]))
static std::vector<D3D_FEATURE_LEVEL> CreateDevice(const D3D_FEATURE_LEVEL* pFeatureLevels,UINT FeatureLevels) {
    if (!(State::Instance().gameQuirks & GameQuirk::SkipD3D11FeatureLevelElevation))
    {
        static const D3D_FEATURE_LEVEL levels[] = {
            D3D_FEATURE_LEVEL_11_1,
        };

        D3D_FEATURE_LEVEL maxLevel = D3D_FEATURE_LEVEL_1_0_CORE;

        for (UINT i = 0; i < FeatureLevels; ++i)
        {
            maxLevel = std::max(maxLevel, pFeatureLevels[i]);
        }

        if (maxLevel == D3D_FEATURE_LEVEL_11_0)
        {
            LOG_INFO("Overriding D3D_FEATURE_LEVEL, "
                     "Game requested D3D_FEATURE_LEVEL_11_0, "
                     "we need D3D_FEATURE_LEVEL_11_1!");

            pFeatureLevels = levels;
            FeatureLevels = ARRAYSIZE(levels);
        }
    }
    return {pFeatureLevels,pFeatureLevels+FeatureLevels};
}
static std::vector<D3D_FEATURE_LEVEL> CreateDeviceAndSwapChain(const D3D_FEATURE_LEVEL* pFeatureLevels,UINT FeatureLevels) {
    static const D3D_FEATURE_LEVEL levels[] = {D3D_FEATURE_LEVEL_11_1};
    if (!(State::Instance().gameQuirks & GameQuirk::SkipD3D11FeatureLevelElevation))
    {
        D3D_FEATURE_LEVEL maxLevel = D3D_FEATURE_LEVEL_1_0_CORE;

        for (UINT i = 0; i < FeatureLevels; ++i)
        {
            maxLevel = std::max(maxLevel, pFeatureLevels[i]);
        }

        if (maxLevel == D3D_FEATURE_LEVEL_11_0)
        {
            LOG_INFO("Overriding D3D_FEATURE_LEVEL, "
                     "Game requested D3D_FEATURE_LEVEL_11_0, "
                     "we need D3D_FEATURE_LEVEL_11_1!");

            pFeatureLevels = levels;
            FeatureLevels = ARRAYSIZE(levels);
        }
    }
    return {pFeatureLevels,pFeatureLevels+FeatureLevels};
}
static void Check(bool ok,const char* why) { if(!ok) throw std::runtime_error(why); }
int main(int argc,char** argv) {
    try {
        Check(argc==2,"case required"); const std::string name=argv[1];
        const bool preserve=name=="MassEffect1.exe" || name=="MASSEFFECT2.EXE" || name=="masseffect3.exe" ||
                            name=="efootball.exe" || name=="rottr.exe" || name=="graphadapterdesc.exe";
        State::Instance().gameQuirks=ApplyGameConfigs(name,{});
        const D3D_FEATURE_LEVEL requested[]={D3D_FEATURE_LEVEL_11_0};
        const auto expected=preserve?D3D_FEATURE_LEVEL_11_0:D3D_FEATURE_LEVEL_11_1;
        for(const auto& forwarded:{CreateDevice(requested,1),CreateDeviceAndSwapChain(requested,1)})
            Check(forwarded.size()==1 && forwarded[0]==expected,"game request received the wrong D3D11 feature level");
        const D3D_FEATURE_LEVEL alreadyHigh[]={D3D_FEATURE_LEVEL_11_1};
        Check(CreateDevice(alreadyHigh,1)[0]==D3D_FEATURE_LEVEL_11_1,"native 11_1 request changed");
        std::cout<<"PASS "<<name<<'\n';
    } catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
