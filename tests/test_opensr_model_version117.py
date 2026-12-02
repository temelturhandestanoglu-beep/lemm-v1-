"""Exercise the production OpenSR version gate with a modeled PE boundary."""
from pathlib import Path
import subprocess
import tempfile
from test_daniel_pending_retirement import function

source = (Path(__file__).resolve().parents[1] /
          'OptiScaler/upscalers/opensr/OpenSrFeature_Dx12.cpp').read_text()
usable = function(source, 'bool Usable(LUID adapter)')
assert 'SupportedModelVersion(path)' in usable, 'OpenSR must enforce the 310.5.3 minimum before runtime Check'
assert usable.index('SupportedModelVersion(path)') < usable.index('s_api.Check(&adapter, path)')
body = function(source, 'bool SupportedModelVersion(')
fixture = r'''
#include <cassert>
#include <string>
#include <tuple>
struct version_t { unsigned major, minor, patch, reserved; };
namespace Util {
version_t metadata{};
bool readable = true;
bool GetFileVersion(const std::wstring&, version_t* file, version_t*) {
    *file = metadata;
    return readable;
}
}
''' + body + r'''
int main() {
    Util::metadata = {310, 5, 2, 100};
    assert(!SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {310, 5, 3, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {310, 6, 0, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::metadata = {311, 0, 0, 0};
    assert(SupportedModelVersion(L"nvngx_dlss.dll"));
    Util::readable = false;
    assert(!SupportedModelVersion(L"nvngx_dlss.dll"));
}
'''
with tempfile.TemporaryDirectory(prefix='opensr-model117-') as temp:
    path = Path(temp)
    probe, binary = path / 'probe.cpp', path / 'probe'
    probe.write_text(fixture)
    subprocess.run(['g++', '-std=c++20', '-fsanitize=address,undefined', '-fno-pie',
                    '-no-pie', str(probe), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('OpenSR model version gate: 5 cases passed under ASan/UBSan')

# Execute the production session state transitions against modeled host boundaries.
policy = function(source, 'void Block(const std::string& why)')
fallback = function(source, 'void OpenSrFeatureDx12::FallBack(')
preset = function(source, 'uint32_t PresetFromConfig()')
fixture = r"""
#include <cassert>
#include <cstdint>
#include <mutex>
#include <string>
#include <strings.h>
#define _stricmp strcasecmp
#define LOG_ERROR(...)
#define FAILED(code) ((code) < 0)
enum class Upscaler { OpenSr, FFX };
enum { OSR_PRESET_K, OSR_PRESET_L, OSR_PRESET_M };
enum class ImGuiToastType { Warning };
class Config {
public:
    struct Setting {
        std::string value = "K";
        std::string value_or_default() const { return value; }
    } OpenSrPreset;
    Upscaler Dx12Upscaler = Upscaler::OpenSr;
    static Config* Instance() { static Config config; return &config; }
};
struct State {
    Upscaler newBackend = Upscaler::OpenSr;
    bool changeBackend[2]{};
    static State& Instance() { static State value; return value; }
};
struct DeviceBoundary {
    int removed = 0;
    int GetDeviceRemovedReason() const { return removed; }
};
namespace Util {
int removals{};
void GetDeviceRemovedReason(DeviceBoundary*) { ++removals; }
}
namespace ImGui {
struct Notification { ImGuiToastType type; int duration; const char* text; };
int notifications{};
void InsertNotification(Notification) { ++notifications; }
}
class OpenSrFeatureDx12 {
public:
    struct FeatureHandle { unsigned Id = 1; } handle;
    bool _fellBack = false;
    DeviceBoundary device, *Device = &device;
    FeatureHandle* Handle() { return &handle; }
    void FallBack(const std::string&);
};
std::mutex s_mutex;
std::string s_blocked;
bool s_usable = true;
namespace OpenSr {
""" + policy + '\n' + preset + r"""
}
""" + fallback + r"""
int main() {
    auto* config = Config::Instance();
    for (const auto& [value, expected] :
         {std::pair{"K", OSR_PRESET_K}, {"l", OSR_PRESET_L}, {"M", OSR_PRESET_M},
          {"unknown", OSR_PRESET_K}}) {
        config->OpenSrPreset.value = value;
        assert(OpenSr::PresetFromConfig() == expected);
    }

    OpenSrFeatureDx12 feature;
    feature.device.removed = -1;
    feature.FallBack("device lost");
    assert(!s_usable && feature._fellBack);
    assert(s_blocked == "stopped this session: device lost");
    assert(State::Instance().newBackend == Upscaler::FFX);
    assert(State::Instance().changeBackend[1]);
    assert(config->Dx12Upscaler == Upscaler::OpenSr);
    assert(ImGui::notifications == 1 && Util::removals == 1);
    State::Instance().changeBackend[1] = false;
    feature.FallBack("repeat");
    OpenSr::Block("later init failure");
    assert(!State::Instance().changeBackend[1]);
    assert(ImGui::notifications == 1 && Util::removals == 1);
    assert(s_blocked == "stopped this session: device lost");
}
"""
with tempfile.TemporaryDirectory(prefix='opensr-session117-') as temp:
    path = Path(temp)
    probe, binary = path / 'probe.cpp', path / 'probe'
    probe.write_text(fixture)
    subprocess.run(['g++', '-std=c++20', '-fsanitize=address,undefined', '-fno-pie',
                    '-no-pie', str(probe), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('OpenSR preset and one-shot session FSR fallback passed under ASan/UBSan')
