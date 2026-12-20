"""Exercise DX12 provider creation/retry and per-module preset status without a Windows driver."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler'
feature = (root / 'upscalers/ffx/FFXFeature_Dx12.cpp').read_text(encoding='utf-8-sig')
presets = (root / 'fsr4/FSR4Presets.cpp').read_text(encoding='utf-8-sig')


def extract(text, first, end):
    a = text.index(first)
    return text[a:text.index(end, a)]


code = r'''
#include <fsr4/AutoProvider.h>
#include <fsr4/PresetStatus.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdio>
#include <mutex>
#include <string>
using HMODULE = const void*;
using CreateFn = uint32_t(*)(void*, uint32_t, void*, void*);
struct HookedModule { HMODULE module; CreateFn o_CreateModel; };
std::array<HookedModule, 4> hookedModules{};
std::mutex hookMutex;
struct FSR4Presets { static bool IsModuleHooked(HMODULE); };
''' + extract(presets, "bool FSR4Presets::IsModuleHooked(", "\n}") + r'''
}
constexpr uint64_t driver = 0xf5a5ca1e81001002ull, sdk4 = 0xf5a5ca1e01001002ull, sdk3 = 0xf5a5ca1e00c01005ull;
struct Feature { int TargetWidth() { return 1920; } int RenderWidth() { return 1280; } };
struct State {
    Feature* currentFeature = nullptr;
    static State& Instance() { static State s; return s; }
};
struct Choice { int runtime = -1; void set_volatile_value(int i) { runtime = i; } };
struct Config {
    std::optional<unsigned> Fsr4Preset;
    static inline Config* current = nullptr;
    static Config* Instance() { return current; }
};
#define LOG_DEBUG(...)
''' + extract(presets, 'uint32_t CorrectedPreset(', 'template <size_t... Indices>') + r'''
FsrProvider::PresetStatus _presetStatus;
unsigned submitted, modelResult;
int dispatchResult;
uint32_t model(void*, uint32_t preset, void*, void*) {
    submitted = preset;
    return modelResult;
}
struct Versions { std::vector<uint64_t> ids; std::vector<const char*> names; };
struct Desc { unsigned flags; int header; } _contextDesc;
struct Override { uint64_t versionId; } override;
struct FfxApiProxy {
    static inline std::vector<uint64_t> calls;
    static inline bool fail, partial, failRetry;
    static int D3D12_Dispatch(HMODULE* c, int*) {
        assert(hkCreateModel<0>(c, 0, nullptr, nullptr) == modelResult);
        assert(!_presetStatus.Current()); // no speculative publication before dispatch returns
        return dispatchResult;
    }
    static int D3D12_CreateContext(HMODULE* c, int*, void*) {
        calls.push_back(override.versionId);
        bool failed = calls.size() == 1 ? fail : failRetry;
        if (!failed || partial) *c = &calls;
        return failed ? 1 : 0;
    }
    static HMODULE UpscalerModule(uint64_t id) { return id == driver ? &driver : &sdk4; }
    static int ReturnCodeToString(int r) { return r; }
};
constexpr int FFX_API_RETURN_OK = 0;
struct Ver { int major; } ver;
Ver Version() { return ver; }
void parse_version(const char* name) { ver.major = name[0] - '0'; }
std::string logText;
template<typename... T> void logMessage(const char* fmt, T...) { logText += fmt; }
#define LOG_INFO logMessage
#define LOG_WARN logMessage
#define LOG_ERROR logMessage
HMODULE _upscalerModule;
bool _customAutoExposure;
Choice choice;
bool dispatch() {
    HMODULE _context = &driver;
    Desc params{};
''' + extract(feature, '    FsrProvider::PresetStatus::Dispatch presetDispatch(', '    if (result != FFX_API_RETURN_OK)') + r'''
    return result == FFX_API_RETURN_OK;
}
bool create(Versions versions, std::optional<int> manual, Config& cfg) {
    Config::current = &cfg;
    logText.clear();
    FfxApiProxy::calls.clear();
    const int selected = FsrProvider::Select(versions.ids, driver, true, manual, 0);
    parse_version(versions.names[selected]);
    override.versionId = versions.ids[selected];
    _upscalerModule = FfxApiProxy::UpscalerModule(override.versionId);
    HMODULE _context = nullptr;
    const unsigned originalFlags = 7;
    _contextDesc.flags = 6;
    _customAutoExposure = true;
    _presetStatus.Reset();
    if (!manual) choice.set_volatile_value(selected);
    {
''' + extract(feature, '            auto ret = FfxApiProxy::D3D12_CreateContext(&_context,', '        _name = "FSR";') + r'''
    return true;
}
int main() {
    using P = FfxApiProxy;
    Config cfg{2};
    const Versions list{{driver, sdk4}, {"4.1.2 *", "4.1.2"}};
    assert(!FSR4Presets::IsModuleHooked(nullptr));
    hookedModules[0] = { &driver, model };
    assert(FSR4Presets::IsModuleHooked(&driver) && !FSR4Presets::IsModuleHooked(&sdk4));
    assert(create(list, {}, cfg));
    assert(P::calls.size() == 1 && P::calls[0] == driver && choice.runtime == 0);
    assert(logText.find("override available") != std::string::npos);
    assert(!_presetStatus.Current());
    modelResult = 42;
    assert(dispatch() && submitted == 2 && !_presetStatus.Current());
    modelResult = 0;
    dispatchResult = 1;
    assert(!dispatch() && !_presetStatus.Current());
    dispatchResult = 0;
    assert(dispatch() && _presetStatus.Current() == 2);
    assert(logText.find("confirmed") != std::string::npos);
    assert(create(list, 1, cfg));
    assert(!_presetStatus.Current() && dispatch() && !_presetStatus.Current());
    assert(P::calls.size() == 1 && P::calls[0] == sdk4);
    assert(logText.find("cannot override") != std::string::npos && cfg.Fsr4Preset == 2);
    Config automatic{};
    assert(create(list, 1, automatic));
    assert(logText.find("uses provider default") != std::string::npos);
    Feature game;
    State::Instance().currentFeature = &game;
    assert(create(list, {}, automatic));
    assert(dispatch() && _presetStatus.Current() == 1 && !automatic.Fsr4Preset);
    P::fail = true;
    assert(create(list, {}, cfg));
    assert(P::calls == list.ids && choice.runtime == 1 && _upscalerModule == &sdk4);
    assert(_customAutoExposure && _contextDesc.flags == 6 && !_presetStatus.Current());
    assert(logText.find("cannot override") != std::string::npos);
    assert(create({{driver, sdk3}, {"4.1.2 *", "3.1.5"}}, {}, cfg));
    assert(P::calls.size() == 2 && P::calls[1] == sdk3 && !_customAutoExposure && _contextDesc.flags == 7);
    assert(logText.find("preset") == std::string::npos);
    assert(!create(list, 0, cfg) && P::calls.size() == 1);
    P::partial = true;
    assert(!create(list, {}, cfg) && P::calls.size() == 1);
    P::partial = false;
    P::failRetry = true;
    assert(!create(list, {}, cfg) && P::calls.size() == 2 && cfg.Fsr4Preset == 2);
    std::puts("PASS fsr217: per-module override, driver/SDK, preset preference, exposure and single retry");
}
'''
with tempfile.TemporaryDirectory() as temp:
    src = Path(temp) / 'probe.cpp'
    src.write_text(code)
    exe = src.with_suffix('')
    subprocess.run(['g++', '-I', str(root), '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
