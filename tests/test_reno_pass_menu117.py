"""Check the production RenoDX menu against existing unlocked and locked settings."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / 'OptiScaler/dlssnr/DlssNr_Menu.cpp').read_text()
start = source.index('static void MochizukiRenoGroup(')
end = source.index('\n}', start) + 2
program = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <string_view>
template<class T> struct Setting {
    T value;
    T value_or_default() const { return value; }
    Setting& operator=(T next) { value = next; return *this; }
};
struct Config {
#define MZR_U(name, def, ...) Setting<unsigned> name{def};
#define MZR_F(name, def, ...) Setting<float> name{def};
#define MZR_B(name, def, ...) Setting<bool> name{def};
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_U
#undef MZR_F
#undef MZR_B
};
struct ImVec4 { ImVec4(float, float, float, float) {} };
bool edit = false, drawn = false;
unsigned reported = 0;
namespace ImGui {
bool SliderFloat(const char*, float*, float, float, const char*) { return false; }
bool Checkbox(const char*, bool*) { assert(false); return false; }
void TextColored(ImVec4, const char*, unsigned n) { reported = n; }
}
void DeferredSlider(const char*, Setting<float>*, float, float, float) {}
void HelpMarker(const char*) {}
bool RenoChoice(std::string_view key, const char*, int* value, int lo, int hi) {
    assert(key == "MochizukiRenoPasses" && lo == 1 && hi == 4 && *value >= 1 && *value <= 4);
    drawn = true;
    if (edit) *value = 3;
    return edit;
}
''' + source[start:end] + r'''
int main() {
    Config cfg;
    cfg.MochizukiRenoUnlockPasses = true;
    cfg.MochizukiRenoPasses = 12;
    MochizukiRenoGroup(&cfg, 2, "MochizukiRenoUnlockPasses");
    assert(!drawn && reported == 0);
    MochizukiRenoGroup(&cfg, 2, "MochizukiRenoPasses");
    assert(drawn && reported == 12 && cfg.MochizukiRenoPasses.value == 12);
    edit = true;
    MochizukiRenoGroup(&cfg, 2, "MochizukiRenoPasses");
    assert(cfg.MochizukiRenoPasses.value == 3 && cfg.MochizukiRenoUnlockPasses.value);
    edit = false;
    cfg.MochizukiRenoUnlockPasses = false;
    cfg.MochizukiRenoPasses = 12;
    reported = 0;
    MochizukiRenoGroup(&cfg, 2, "MochizukiRenoPasses");
    assert(reported == 0 && cfg.MochizukiRenoPasses.value == 4);
}
'''
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder) / 'passes'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror',
                    '-I'+str(root/'OptiScaler/dlssnr'), '-x', 'c++', '-', '-o', str(exe)],
                   input=program, text=True, check=True)
    subprocess.run([exe], check=True)
print('PASS hidden unlock, unlocked INI preservation, explicit edit, locked pass cap')
