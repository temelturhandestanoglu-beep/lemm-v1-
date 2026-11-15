#!/usr/bin/env python3
"""Replay Win32 raw mouse input on the x86 host thread with a second overlay-rendering thread."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess

from test_custom_fg_runtime import block


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    menu = root / 'OptiScaler/menu'
    files = {name: (menu / 'input' / (name + '.cpp')).read_text()
             for name in ('input_system', 'input_system_raw', 'input_system_windows_hooks')}
    core, raw, hooks = files.values()
    begin = block(core, 'static void BeginFrameLocked')
    begin = begin[begin.index('    UpdateFocusState'):begin.index('    PollInputFallbackLocked')]
    feed = block(core, 'void FeedImGui(bool')
    buttons = feed[feed.index('    io.AddMousePosEvent(static_cast'):feed.index('    AddKey(ImGuiKey_Tab')]
    boundary = block((menu / 'menu_overlay_base.cpp').read_text(), 'uint32_t OptiScalerOverlayState()')
    test = (Path(__file__).with_name('bridge_menu_mouse.cpp.in')).read_text()
    state = (menu / 'input/input_system_internal.h').read_text()
    if 'struct BridgeMouseButtons' in state:
        helper = block(state, 'struct BridgeMouseButtons') + ';'
    else:
        helper = 'struct BridgeMouseButtons {};'
    host = block(core, 'void PumpBridgeInput()') if 'void PumpBridgeInput()' in core else ''
    test = test.replace('// @BUTTON_TYPE@', helper)
    test = test.replace('// @IS_BRIDGE@', block(core, 'bool IsBridgeInputLocked()') if 'bool IsBridgeInputLocked()' in core else '')
    test = test.replace('// @BEGIN@', begin)
    test = test.replace('// @BOUNDARY@', 'PumpBridgeInput();' if 'OptiInput::PumpBridgeInput();' in boundary else '')
    test = test.replace('// @HOST@', host)
    test = test.replace('// @FEED@', buttons)
    functions = [block(core, 'bool PollMouseButtonLocked('),
                 block(raw, 'void UpdateStateFromRawMouseLocked('),
                 block(hooks, 'void UpdateExternalMouseHookLocked()'),
                 block(core, 'bool ApplyFinalImageMouseLocked(')]
    test = test.replace('// @FUNCTIONS@', '\n'.join(functions))
    args.out.mkdir(exist_ok=True, parents=True)
    cpp, exe = args.out / 'bridge_menu_mouse.cpp', args.out / 'bridge_menu_mouse'
    cpp.write_text(test)
    imgui = root / 'OptiScaler/include/imgui'
    config = args.out.resolve() / 'imconfig-test.h'
    config.write_text(f'#include "{imgui / "imconfig.h"}"\n#undef IMGUI_ENABLE_FREETYPE\n')
    subprocess.run(['c++', '-std=c++20', '-DIMGUI_USER_CONFIG="' + str(config) + '"', '-I' + str(imgui),
                    str(cpp), *(str(imgui / (name + '.cpp')) for name in
                                ('imgui', 'imgui_draw', 'imgui_tables', 'imgui_widgets')),
                    '-o', str(exe)], check=True)
    return subprocess.run([str(exe)]).returncode


if __name__ == '__main__':
    raise SystemExit(main())
