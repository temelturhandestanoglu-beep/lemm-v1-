#!/usr/bin/env python3
"""1.1.6 G5: frame generation waiting for an upscaler that never comes is told to the user once.

Runs the production notification block of MenuCommon::UpdateVersionAndStartupNotifications with the production
header OptiScaler/menu/NoUpscalerHint116.h against fake State/Config/ImGui, frame by frame, and checks the FG and NR
menu lines in the production sources. No setting is changed by this item."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MENU = ROOT / 'OptiScaler/menu/menu_common.cpp'
NR_MENU = ROOT / 'OptiScaler/dlssnr/DlssNr_Menu.cpp'
TEXT = ("Bu oyunda yükseltici çalışmıyor. Ara kare ve NR için ya oyunun ayarlarında DLSS'i açın ya da NR "
        "menüsünde 'Ölçekleme olmadan NR' seçeneğini açın.")


def notification_block():
    menu = MENU.read_text()
    start = menu.index('    // G5: FG waits for an upscaler')
    open_brace = menu.index('    {\n', start)
    end = menu.index('\n    }\n', open_brace) + len('\n    }\n')
    return menu[start:end]


def source_test():
    menu = MENU.read_text()
    assert menu.count('Lemmylevni::NoUpscalerHint::Instance().Update(') == 1
    fg = menu[menu.index('        SectionTitle("Frame Generation");'):]
    fg = fg[:fg.index('if (ImGui::BeginTable("fgSelection"')]
    assert 'if (Lemmylevni::NoUpscalerHint::Active())' in fg and 'StatusWarn()' in fg
    assert 'ImGui::TextWrapped("%s", Lemmylevni::NoUpscalerHint::Text);' in fg
    nr = NR_MENU.read_text()
    nr = nr[nr.index('ScopedCollapsingHeader("DLSS Neural Rendering"'):]
    nr = nr[:nr.index('DrawFrameLifecycle103();')]
    assert 'if (Lemmylevni::NoUpscalerHint::Active())' in nr
    assert 'ImGui::TextWrapped("%s", Lemmylevni::NoUpscalerHint::Text);' in nr
    print('PASS menu lines', flush=True)


PROGRAM = r'''#include "OptiScaler/menu/NoUpscalerHint116.h"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
enum class FGOutput { NoFG, XeFG, DLSSG };
enum class FGInput { NoFG, Upscaler, ForceXeLL };
struct Feature {};
struct State { Feature* currentFeature = nullptr; FGOutput activeFgOutput = FGOutput::XeFG; FGInput activeFgInput = FGInput::Upscaler; };
template <class T> struct Value { T v; T value_or_default() const { return v; } };
struct Config { Value<bool> FGEnabled { true }; Value<bool> DlssNrPresent { false }; };
namespace Lemmylevni::Stall { inline std::atomic<unsigned long long> presents { 0 }; }
enum class ImGuiToastType { Warning };
struct ImGuiToast { ImGuiToastType type; int duration; std::string content; };
std::vector<ImGuiToast> toasts;
namespace ImGui { void InsertNotification(ImGuiToast toast) { toasts.push_back(std::move(toast)); } }
void Frame(State& state, Config* config)
{
    Lemmylevni::Stall::presents.fetch_add(1);
// @BLOCK@
}
int main()
{
    namespace H = Lemmylevni::NoUpscalerHint;
    State state; Config cfg; Config* config = &cfg;
    // DoW4: FG XeFG, FGInput=Upscaler, no upscaler, NR present profile off.
    for (int i = 0; i < 299; ++i) Frame(state, config);
    assert(toasts.empty() && !H::Active());
    Frame(state, config);
    assert(toasts.size() == 1 && H::Active());
    assert(toasts[0].type == ImGuiToastType::Warning && toasts[0].duration == 20000 && toasts[0].content == H::Text);
    for (int i = 0; i < 2000; ++i) Frame(state, config);
    assert(toasts.size() == 1 && H::Active());
    // Turning NR without upscaling on removes the line; turning it off again shows the line, no second toast.
    cfg.DlssNrPresent.v = true; Frame(state, config); assert(!H::Active());
    cfg.DlssNrPresent.v = false; Frame(state, config); assert(H::Active() && toasts.size() == 1);
    // FG off or another FG input: no line.
    cfg.FGEnabled.v = false; Frame(state, config); assert(!H::Active());
    cfg.FGEnabled.v = true; state.activeFgOutput = FGOutput::NoFG; Frame(state, config); assert(!H::Active());
    state.activeFgOutput = FGOutput::XeFG; state.activeFgInput = FGInput::ForceXeLL; Frame(state, config); assert(!H::Active());
    state.activeFgInput = FGInput::Upscaler; Frame(state, config); assert(H::Active());
    // The upscaler arrives: the line goes and stays gone, even if the feature is released later.
    Feature feature; state.currentFeature = &feature; Frame(state, config); assert(!H::Active());
    state.currentFeature = nullptr; for (int i = 0; i < 1000; ++i) Frame(state, config);
    assert(!H::Active() && toasts.size() == 1);
    // With the NR present profile on from the start, no notification at all.
    H::Tracker fresh;
    for (unsigned long long p = 1; p <= 2000; ++p) assert(!fresh.Update(p, false, true, true, true));
    assert(!fresh.Active());
    // And no line before 300 presents.
    H::Tracker early; assert(!early.Update(299, false, true, true, false) && early.Update(300, false, true, true, false));
    assert(std::string(H::Text).find('%') == std::string::npos);
    std::puts("PASS notification block");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source_test()
    from_text = PROGRAM.replace('// @BLOCK@', notification_block())
    assert TEXT in (ROOT / 'OptiScaler/menu/NoUpscalerHint116.h').read_text().replace('"\n                               "', '')
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'hint.cpp').write_text(from_text)
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-I', str(ROOT), str(out / 'hint.cpp'), '-o', str(out / 'hint')],
                       check=True)
        subprocess.run([str(out / 'hint')], check=True, timeout=60)
    print('PASS test_no_upscaler_hint116')


if __name__ == '__main__':
    sys.exit(main())
