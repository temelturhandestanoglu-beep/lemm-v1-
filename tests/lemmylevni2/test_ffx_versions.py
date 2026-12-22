"""Exercise the real FFX queries and menu selectors with a changing provider, without Windows or a GPU."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


def between(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def program():
    root = Path(__file__).resolve().parents[2] / "OptiScaler"
    feature = (root / "upscalers/ffx/FFXFeature.cpp").read_text(encoding="utf-8-sig")
    menu = (root / "menu/menu_common.cpp").read_text(encoding="utf-8-sig")
    queries = between(feature, "_lastFrameTime = currentTime;", "void FFXFeature::EnsureVersionsDx12()")
    queries = queries.split("\n}", 1)[1]
    labels = between(menu, "static State::FfxVersionList* GetFfxVersionList(", "static bool IsOn12(")
    labels += between(menu, "static std::string ShortUpscalerName(", "static feature_version UpscalerSortVersion(")
    labels += between(menu, "static int FgVersionCount(", "void MenuCommon::RenderFrameGenerationRuntimeSettings(")
    fg = between(menu, 'ScopedCard card { "FSR FG Settings" };', "// OpenFG has its own switch").split(";", 1)[1]
    replacement = between(menu, "if (activeNvngxFg == FGNvngxReplacement::FFX ||", "bool fgAsync = config->FGAsync.")
    replacement = replacement.split("{", 1)[1]
    return (HARNESS.replace("@QUERIES@", queries).replace("@LABELS@", labels)
            .replace("@FG@", fg).replace("@REPLACEMENT@", replacement))


HARNESS = r"""
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct ID3D12Device {};
constexpr int FFX_API_QUERY_DESC_TYPE_GET_VERSIONS=1, FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE=2, FFX_API_RETURN_OK=0;
struct Header { int type; };
struct ffxQueryDescGetVersions {
    Header header;
    int createDescType;
    ID3D12Device* device;
    uint64_t* outputCount;
    uint64_t* versionIds;
    const char** versionNames;
};
struct State {
    struct FfxVersionList { std::vector<const char*> names; std::vector<uint64_t> ids; };
    FfxVersionList ffxUpscalerVersionsDx12, ffxUpscalerVersionsVk;
    std::vector<const char*> ffxFGVersionNames;
    std::vector<uint64_t> ffxFGVersionIds;
    bool fgChanged=false, scChanged=false;
    static State& Instance() { static State state; return state; }
};
namespace FSR4DriverProviderDx12 { enum class Listing { Always }; }
namespace FSR4DriverProviderVk {
    bool available=false;
    bool Init() { return available; }
    uint64_t VersionId() { return 7; }
    const char* VersionName() { return "driver"; }
}
namespace FfxApiProxy {
    int result=2;
    int query(ffxQueryDescGetVersions* desc) {
        if (!desc->versionNames) {
            *desc->outputCount = 2;
            return result == -2 ? 1 : 0;
        }
        if (result == -1) return 1;
        *desc->outputCount = result == -3 ? 2 : result;
        desc->versionIds[0] = 4;
        desc->versionNames[0] = "4.1.2";
        if (result == 2) {
            desc->versionIds[1] = 3;
            desc->versionNames[1] = "3.1";
        }
        return 0;
    }
    int D3D12_QueryUpscalerVersions(ffxQueryDescGetVersions* q, FSR4DriverProviderDx12::Listing) { return query(q); }
    int vk(void*, Header* header) { return query(reinterpret_cast<ffxQueryDescGetVersions*>(header)); }
    auto VULKAN_Query() { return &vk; }
}
struct FFXFeature { bool QueryVersionsDx12(ID3D12Device*); bool QueryVersionsVulkan(); };
@QUERIES@

enum class API { DX12, Vulkan, DX11 };
enum class Upscaler { FFX, FFX_on12, XeSS, XeSS_on12, FSR21, FSR21_on12, FSR22, FSR22_on12, DLSS, DLSS_on12 };
namespace device_info { enum class HwGeneration { kGfx10_3 }; }
namespace IdentifyGpu {
    struct Device { device_info::HwGeneration amdHwGeneration; };
    Device getPrimaryGpu() { return {}; }
}
std::string UpscalerDisplayName(Upscaler, API = API::DX12) { return "generic"; }
std::string StrFmt(const char*, const char* name, int = 0) {
    if (!name) throw std::runtime_error("null label");
    return name;
}
@LABELS@
namespace ImGui {
    int combos=0;
    bool BeginCombo(const char*, const char*) { ++combos; return true; }
    void PushItemWidth(float) {}
    void PopItemWidth() {}
    void EndCombo() {}
    bool Selectable(const char*, bool) { return false; }
    void SameLine(float, float) {}
    bool Button(const char*) { return false; }
}
void ShowTooltip(const char*) {}
struct Settings {
    struct Index {
        int n=1;
        int value_or_default() const { return n; }
        void operator=(int x) { n=x; }
    } FfxFGIndex;
};

int pending=-1;
void draw(bool replacement) {
    auto& state=State::Instance();
    constexpr float menuResScale=1.f;
    Settings settings;
    auto config=&settings;
    auto& _ffxFGIndex=pending;
    if (replacement) { @REPLACEMENT@ }
    else { @FG@ }
    assert(!state.fgChanged && !state.scChanged && settings.FfxFGIndex.n==1);
}

int main() {
    int errors=0;
    auto check=[&](bool ok, const char* what) {
        if (!ok) { ++errors; std::cerr << "FAIL " << what << '\n'; }
    };
    auto& state=State::Instance();
    FFXFeature feature;
    for (bool vk : {false,true}) {
        auto& list=vk ? state.ffxUpscalerVersionsVk : state.ffxUpscalerVersionsDx12;
        auto query=[&] { return vk ? feature.QueryVersionsVulkan() : feature.QueryVersionsDx12(nullptr); };
        for (int result : {-2,-1,-3,0,1,2,3}) {
            list={{"old", "stale"}, {9, 8}};
            FfxApiProxy::result=result;
            const size_t expected=result==1 || result==2 ? result : 0;
            check(query()==(expected>0), "invalid query status");
            check(list.ids.size()==expected && list.names.size()==expected, "provider list length");
            if (expected) check(list.ids.at(0)==4 && std::string(list.names.at(0))=="4.1.2", "SDK order");
        }
        for (int kind=0;kind<4;kind++) {
            list={{"4.1.2","3.1"}, {4,3}};
            if (kind==0) list.names[0]=nullptr;
            if (kind==1) list.names[1]=nullptr;
            if (kind==2) list.ids.pop_back();
            const API api=vk ? API::Vulkan : API::DX12;
            try {
                check(ShortUpscalerName(Upscaler::FFX,api,0)==(kind==3?"4.1.2":"generic"), "unsafe label");
                check(ShortUpscalerName(Upscaler::FFX,api,50)=="generic", "stale index");
                if (!vk) check(ShortUpscalerName(Upscaler::FFX_on12,API::DX11,0)==(kind==3?"4.1.2":"generic"), "on12");
            } catch (const std::exception&) { check(false,"null label in ShortUpscalerName"); }
            state.ffxFGVersionIds=list.ids;
            state.ffxFGVersionNames=list.names;
            for (bool replacement : {false,true}) {
                ImGui::combos=0;
                pending=99;
                try { draw(replacement); }
                catch (const std::exception&) { check(false, "null label in FG menu"); }
                check(ImGui::combos==(kind==3), "unusable FG version picker");
                if (kind==3) {
                    check(pending==1,"saved index fallback");
                    pending=0;
                    draw(replacement);
                    check(pending==0,"pending index preserved");
                }
            }
        }
    }
    FSR4DriverProviderVk::available=true;
    FfxApiProxy::result=-1;
    check(feature.QueryVersionsVulkan() && state.ffxUpscalerVersionsVk.ids==std::vector<uint64_t>{7},
          "Vulkan standalone driver");
    FfxApiProxy::result=1;
    check(feature.QueryVersionsVulkan() && state.ffxUpscalerVersionsVk.ids==std::vector<uint64_t>{4,7},
          "Vulkan driver after SDK");
    std::cout << "FFX failures: " << errors << std::endl;
    return errors != 0;
}
"""


class FfxVersions(unittest.TestCase):
    def test_changing_provider_and_menus(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "versions.cpp"
            exe = Path(tmp) / "versions.exe"
            src.write_text(program(), encoding="utf-8")
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra",
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
