#!/usr/bin/env python3
"""Exercise release 2.3.8 cross-provider routing and request boundaries on native CPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_anr_routes import compose
from test_custom_fg_runtime import block


def between(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    opti = root / 'OptiScaler'
    unit, parts = compose(root)
    unit = unit[:unit.index('int main(int argc,char**argv)')]
    menu = (opti / 'menu/menu_common.cpp').read_text()
    boot = (opti / 'dllmain.cpp').read_text()
    hooks = (opti / 'hooks/FG_Hooks.cpp').read_text()
    runtime = (opti / 'framegen/nvngx/DanielRuntime.cpp').read_text()
    xefg = (opti/'framegen/xefg/XeFG_Dx12.cpp').read_text()
    dispatch = block(xefg,'bool XeFG_Dx12::Dispatch(')
    parts.update({
        'BOOT_ID': parts['BOOT_IDENTITY'],
        'X86_BOOT': block(boot,'        if (State::Instance().activeFgInput == FGInput::NvngxFG && State::Instance().activeFgOutput == FGOutput::NoFG &&'),
        'XEFG_ADMISSION': between(dispatch,'    const auto fIndex = key.ringIndex;', '    LOG_DEBUG("_frameCount:'),
        'XEFG_CAPACITY': next(line for line in dispatch.splitlines() if 'targetCount = _capacity.Target(targetCount)' in line),
        'XEFG_SDK_COUNT': block(dispatch,'        if (_framesToInterpolate != targetCount)'),
        'BOOT_FILTER': between(boot, '        // Ensure valid FG configuration', '        // XeFG input to XeFG output'),
        'NR_REQUEST': block(runtime, 'Shared::Selection Requested()'),
        'LAUNCH_MEMBER': next(line for line in runtime.splitlines() if line.startswith('std::atomic<bool> launchFgSelected')),
        'LAUNCH_SETTER': block(runtime, 'void CaptureLaunchFg('),
        'LAUNCH_CAPTURE': next(line for line in boot.splitlines() if 'DanielRuntime::CaptureLaunchFg(' in line),
        'FSR_INPUT_MENU': between(menu, '    // FSRFG inputs requirements','    if (!config->FGInput.has_value())'),
        'CHILD_MENU': between(menu, '    const bool childWindowFgApi', '    // FSR FG\'s Vulkan dll'),
        'XEFG_MENU': between(menu,'    // XeFG output requirements', '    // FSR FG output requirements'),
        'CALLBACK': between(hooks, '        if (state.activeFgInput == FGInput::FSRFG)\n            ffxPresentCallback();','        const auto bridgeDlssg = bridgeMarkers'),
    })
    fixture = (root/'tests/fg_nr_combinations238.cpp.in').read_text()
    for key, value in parts.items():
        fixture = fixture.replace('// @'+key+'@', value)
    unit = unit.replace('bool IsDx9BridgeHost() { return false; }','bool childProcess=false; bool IsDx9BridgeHost() { return childProcess; }',1)
    unit = unit.replace('struct State {', 'enum class API { DX9, DX11, DX12, Vulkan, OpenGL };\nstruct State {API swapchainApi=API::DX12;',1)
    unit = unit.replace('struct Config {','struct Config {Setting<bool> DlssNrPresent;',1)
    src = out/'combinations.cpp'
    binary = out/'combinations'
    src.write_text(unit+fixture)
    cmd = ['c++','-std=c++23','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all',
           '-fno-pie','-no-pie','-I'+str(opti),str(src),'-o',str(binary)]
    built = subprocess.run(cmd,capture_output=True,text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    if built.returncode:
        print(built.stderr)
        return built.returncode
    cases = ['stale-daniel-fg','fsr31-xefg','fsr30-xefg','fsr31-dlssg','upscaler-xefg',
             'fg-off','nr-off','mochizuki','menu-api', 'x86-daniel-bridge','daniel-dlssg', 'delayed-bootstrap']
    records = []
    for case in cases:
        run = subprocess.run([binary,case],capture_output=True,text=True,timeout=20,
                             env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
        records.append(dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr))
        print(case, run.returncode, records[-1]['output'].strip())
    (out/'results.json').write_text(json.dumps(dict(cases=records,production_body_sha256={
        k:hashlib.sha256(v.encode()).hexdigest() for k,v in parts.items()},gpu_executed=False,
        windows_executed=False,intel_sdk_executed=False,neuralhub_executed=False),indent=2)+'\n')
    return int(any(r['exit_code'] for r in records))


if __name__=='__main__':
    raise SystemExit(main())
