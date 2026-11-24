#include <strings.h>
static bool fgPanel=false,fgDisabled=false,stagedFg=false;
static std::string fgTooltip;
struct State {std::string fgNvngxCustom;static State& Instance(){static State s;return s;}};
namespace HostFgSwitch {void StageRestartSelection(bool){stagedFg=true;}}
static Config* Instance(){return Config::Instance();}
static int lstrcmpiA(const char* a,const char* b){return strcasecmp(a,b);}
// @OPTION@
// @COMBO@
static void DrawFgMenu() {
    auto* config=Config::Instance();auto& state=State::Instance();const bool danielRouteSupported=true;
    const std::vector<std::string> customFgs;const unsigned fgNvngxCustomIndex=100;
    auto isActiveCustomFg=[](const auto&){return false;};
    std::vector<MenuOption<FGNvngxReplacement>> nvngxOptions={{FGNvngxReplacement::None,"None"}};
    // @AVAILABLE@
    // @PROVIDER@
    fgDisabled=nvngxOptions.back().disabled;fgTooltip=nvngxOptions.back().tooltip;
    // @EDIT@
    nvngxCombo("FG Nvngx Replacement");
}
static void SaveFg(const std::filesystem::path& path) {
    CSimpleIniA ini;
    // @SAVE@
    Need(ini.SaveFile(path.string().c_str())==SI_OK,"save FG settings failed");
}
static void LoadFg(const std::filesystem::path& path) {
    CSimpleIniA ini;Need(ini.LoadFile(path.string().c_str())==SI_OK,"load staged FG settings failed");
    auto readString=[&](const char* section,const char* key)->std::optional<std::string>{
        if(auto v=ini.GetValue(section,key))return v;
        return {};
    };
    const bool canUseNvngxReplacement=true; // restart config uses DLSSG output with a replacement
    auto& FGNvngxReplacement=Config::Instance()->FGNvngxReplacement;
    // @LOAD@
}
