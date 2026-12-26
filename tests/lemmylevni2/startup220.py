"""Run the product availability checks and NR status UI with a fake clock, filesystem and runtime."""
import os
from pathlib import Path
import subprocess
import tempfile

nr = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr'
menu = (nr / 'DlssNr_Menu.cpp').read_text(encoding='utf8')
controls = menu[menu.index('static void MochizukiNetworkControls('):]
probes = controls[controls.index('    const bool aco ='):controls.index('    const bool int4 =')]
progress = menu[menu.index('static void MochizukiBuildProgress('):menu.index('// from the next frame;', menu.index('static void MochizukiBuildProgress('))]
code = r"""
#include <cassert>
#include <chrono>
#include <cstddef>
#include <cstdio>
#include <filesystem>
#include <string>
#include "MochizukiNrControls.h"
struct Flag { bool value; bool value_or_default() const { return value; } };
struct Config {
    Flag DlssNrEnabled{true}, MochizukiAco{true}, MochizukiInt4{true},
         MochizukiOriginalModel{true}, MochizukiExperimental{};
} cfg;
namespace Util { std::filesystem::path DllPath() { return "game/OptiScaler.dll"; } }
int tick, probes;
bool installed = true;
struct Clock : std::chrono::steady_clock {
    static time_point now() { return time_point(std::chrono::milliseconds(tick)); }
};
bool existsMock(const std::filesystem::path& path, std::error_code&) {
    ++probes;
    assert(path.string().starts_with("game/dlssnr-amd/"));
    return installed;
}
bool available(Config* config) {
""" + probes.replace('std::filesystem::exists', 'existsMock').replace('std::chrono::steady_clock', 'Clock') + r"""
    return aco && smallModel && experimentalFiles && optimizedFiles;
}
MochizukiNrInfo session{};
bool valid = true;
namespace DlssNr::Backend::MochizukiBackend {
    bool MochizukiInfo(MochizukiNrInfo& out) { out = session; return valid; }
}
namespace MenuLocale { const char* Text(const char* x) { return x; } }
struct ImVec4 { ImVec4(float,float,float,float) {} };
struct ImVec2 { ImVec2(float,float) {} };
namespace ImGui {
    std::string active;
    int bars;
    void TextColored(ImVec4,const char*) {}
    void TextDisabled(const char* fmt,const char* value) {
        assert(std::string(fmt) == "(Active: %s)"); active = value;
    }
    void ProgressBar(float,ImVec2,const char*) { ++bars; }
}
""" + progress + r"""
void show(const char* want = "", int bars = 0) {
    ImGui::active.clear(); ImGui::bars = 0;
    MochizukiBuildProgress(&cfg, session.network);
    assert(ImGui::active == want && ImGui::bars == bars);
}
int main() {
    for (int i=0; i<600; ++i) {
        tick = i*1000/60;
        assert(available(&cfg));
    }
    std::printf("600 draws: %d filesystem probes\n", probes);
    std::fflush(stdout);
    assert(probes == 30);
    installed = false; tick = 10000; assert(!available(&cfg));
    installed = true; tick = 11000; assert(available(&cfg));
    session.struct_size = sizeof session;
    show();
    session.model_w = 1920; session.frames = 1;
    show("Standard");
    session.optimized = 1; show("CC_SILVER_AARDWOLD_OPTIMIZED");
    session.optimized = 0; session.experimental = 1; show("CC_SMALL_FP8_OPTIMIZED");
    session.experimental = 0; session.building = 1; show("", 1);
    session.building = 0; session.failed = 1; show();
    session.failed = 0; session.network = 2; show();
    session.network = 0; session.struct_size = offsetof(MochizukiNrInfo, optimized); show();
    session.struct_size = sizeof session; valid = false; show();
    valid = true; cfg.DlssNrEnabled.value = false; show();
    std::puts("PASS menu refresh, running networks, build, failed, FP16, short ABI, missing, disabled");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path / 'test.cpp').write_text(code, encoding='utf8')
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++20', '-I', str(nr / 'backend/mochizuki_runtime'),
                    'test.cpp', '-o', 'test'], cwd=path, check=True)
    subprocess.run([str(path / 'test')], cwd=path, check=True)
