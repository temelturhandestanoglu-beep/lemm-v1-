#!/usr/bin/env python3
"""E3: execute production GL input waits and compare disabled raw API traces.

Reuses the B6 child_presenter_fixture renderer and its real CanWrite, Pause,
Present and Release bodies. Only the Windows/D3D/SDK boundaries are controlled.
Two independent binaries are built: the named 9ae86940 baseline and the working
tree. Baseline CanWrite() gets only a call adapter, never an E3 implementation;
running this script before E3 therefore compiles and fails behavioral asserts.
Build products are removed after the run; evidence stays below 200 KB per file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys

BASE = '9ae86940869b3f30f6a79b954d5558e576a3ef60'
GL = 'OptiScaler/dlssnr/amd/FgChildPresenter.h'
ROUTE = 'OptiScaler/dlssnr/amd/GLPresentExperimental.cpp'
VK = 'OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp'
MEASURE = 'OptiScaler/telemetry/LemmylevniMeasure.h'
CONFIG_H, CONFIG_CPP = 'OptiScaler/Config.h', 'OptiScaler/Config.cpp'
MENU = 'OptiScaler/menu/menu_common.cpp'
PRODUCTION = (GL, ROUTE, VK, MEASURE, CONFIG_H, CONFIG_CPP, MENU)
PATHS = {'GL': GL, 'VK': VK, 'SETTINGS': 'OptiScaler/dlssnr/amd/ChildFgSettings.h',
         'XELL': 'OptiScaler/low_latency/input/input_xell.cpp'}
SHARED = (VK, PATHS['SETTINGS'], PATHS['XELL'], 'OptiScaler/dlssnr/amd/PresentExperimental.h',
          'OptiScaler/dlssnr/amd/LegacyGuideSafety.h')
CLOSED = ('closed-no-fence', 'closed-idle', 'closed-one', 'closed-two', 'closed-partial',
          'closed-complete', 'closed-default', 'closed-removed', 'closed-retiring', 'closed-tagged')
OPEN = ('wait-completion-newest', 'wait-timeout-warn-once', 'wait-no-pending',
        'wait-partial-spurious', 'event-create-failed', 'event-reset-failed', 'event-arm-failed',
        'wait-api-failed', 'removed-before-wait', 'removed-after-wait',
        'event-retirement-timeout', 'event-retirement-signal-failed',
        'event-reuse-after-timeout', 'summary-every-300')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def compact(text):
    return re.sub(r'\s+', '', text)


def block(text, marker):
    begin = text.index(marker)
    opening = text.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[begin:end]


def contracts(repo, baseline):
    source = {path: (repo/path).read_text() for path in PRODUCTION}
    rows = []

    def check(name, fn):
        try:
            details = fn()
            rows.append({'case': name, 'passed': True, 'details': details})
        except (AssertionError, ValueError, AttributeError) as error:
            rows.append({'case': name, 'passed': False, 'error': str(error)})

    def config():
        header, text = compact(source[CONFIG_H]), compact(source[CONFIG_CPP])
        assert 'CustomOptional<int>GlFgInputWaitMs{0};' in header, 'Missing E3 default 0'
        assert header.index('F5AutoFfxPercent{0};') < header.index('GlFgInputWaitMs{0};')
        read = 'if(auto value=readInt("DlssNr","GlFgInputWaitMs");value.has_value()) GlFgInputWaitMs.set_from_config(std::clamp(*value,0,33));'
        save = 'ini.SetValue("DlssNr", "GlFgInputWaitMs", GetIntValue(Instance()->GlFgInputWaitMs.value_for_config()).c_str());'
        assert text.count(compact(read)) == 1, 'E3 read must clamp to 0..33 exactly once'
        assert text.count(compact(save)) == 1, 'E3 save must use value_for_config exactly once'
        return {'default': 0, 'config_clamp': [0, 33], 'read_sites': 1, 'save_sites': 1}

    def routing():
        old = git(repo, 'show', baseline+':'+ROUTE).decode()
        call = 'const bool childReady = route.fg.CanWrite();'
        replacement = 'const bool childReady = route.fg.CanWrite(static_cast<DWORD>(std::clamp(Config::Instance()->GlFgInputWaitMs.value_or_default(),0,33)));'
        assert old.count(call) == 1, 'Named baseline must have exactly one Wanted call'
        assert source[ROUTE] == old.replace(call, replacement), 'Only Wanted may gain the clamped wait argument; Process and PresentGenerated must stay identical'
        assert source[VK].encode() == git(repo, 'show', baseline+':'+VK), 'Vulkan route must be unchanged'
        return {'changed_call_sites': 1, 'wait_site': 'Wanted', 'Process_unchanged': True,
                'PresentGenerated_unchanged': True, 'Vulkan_unchanged': True}

    def menu():
        text = source[MENU]
        section = block(text, 'if (auto telemetry = ScopedCollapsingHeader("MFG telemetri ve gecikme")')
        assert section.count('##GlFgInputWait115') == 1, 'E3 menu control missing or duplicated'
        expected = 'ImGui::SliderInt("OpenGL XeFG: giriş meşgulse bekle (deneysel)##GlFgInputWait115",&glWait,0,33,"%d ms",ImGuiSliderFlags_AlwaysClamp)'
        normalized = compact(section)
        assert compact(expected) in normalized, 'Menu must expose clamped 0..33 ms'
        assert 'intglWait=std::clamp(ctx.config->GlFgInputWaitMs.value_or_default(),0,33);' in normalized
        assert 'ctx.config->GlFgInputWaitMs=glWait;' in normalized
        assert section.index('Varsayılan kapalıdır.') < section.index('##GlFgInputWait115') < section.index('bool enabled = ctx.config->MfgTelemetryEnabled')
        return {'section': 'MFG telemetri ve gecikme', 'slider': [0, 33], 'AlwaysClamp': True}

    def integration():
        assert re.search(r'bool CanWrite\(DWORD waitMs\s*=\s*0\)', source[GL]), 'E3 signature/default missing'
        assert '#include <telemetry/LemmylevniMeasure.h>' in source[GL], 'Presenter must include actual Measure declaration'
        enum = block(source[MEASURE], 'enum class Counter')
        members = [v.strip() for v in enum.split('{', 1)[1].rsplit('}', 1)[0].split(',')]
        assert members[-5:] == ['Stall', 'F5AutoFfx', 'GlInputWait', 'GlInputLate', 'Count'], 'Counter tail order must be Stall, F5AutoFfx, GlInputWait, GlInputLate, Count'
        return {'default_wait_ms': 0, 'counter_tail': members[-5:]}

    for name, fn in (('config_default_clamp_and_save', config), ('only_wanted_gets_wait_argument', routing),
                     ('menu_scope_and_clamp', menu), ('signature_and_counter_order', integration)):
        check(name, fn)
    return rows


def replace_once(text, before, after, boundary):
    if text.count(before) != 1:
        raise RuntimeError(boundary + ' boundary changed; expected one exact fixture occurrence')
    return text.replace(before, after)


def render_unit(repo, sources, helper):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo/'tests'))
    from child_presenter_fixture import render
    from child_presenter_fixture import method
    unit = render(repo, sources).split('int main(){')[0]
    support = helper.split('// @SUPPORT@\n', 1)[1].split('// @BOUNDARY@\n', 1)[0]
    boundary = helper.split('// @BOUNDARY@\n', 1)[1].split('// @DRIVER@\n', 1)[0]
    driver = helper.split('// @DRIVER@\n', 1)[1]
    # Baseline has the old no-argument method, which still compiles. The adapter
    # cannot supply waiting, completion re-read, event ownership or counters.
    feature = not re.search(r'bool CanWrite\(\s*\)', method(sources['GL'], 'bool CanWrite'))
    unit = '#include <cstdlib>\n#define E3_FEATURE '+str(int(feature))+'\n'+unit
    if '#include "telemetry/LemmylevniMeasure.h"' not in unit:
        unit = unit.replace('#include "telemetry/MfgTelemetry.h"', '#include "telemetry/LemmylevniMeasure.h"\n#include "telemetry/MfgTelemetry.h"')
    replacements = (
        ('#define LOG_WARN(...)', '#define LOG_WARN(...) RecordLog("warn", __VA_ARGS__)', 'LOG_WARN'),
        ('#define LOG_INFO(...)', '#define LOG_INFO(...) RecordLog("info", __VA_ARGS__)', 'LOG_INFO'),
        ('struct ID3D12CommandList {};', support+'\nstruct ID3D12CommandList {};', 'event observations'),
        ('struct ID3D12Fence {uint64_t GetCompletedValue(){return Gpu::removed?UINT64_MAX:Gpu::completed;}int SetEventOnCompletion(uint64_t,HANDLE){return Gpu::failArm?-1:0;}};',
         'struct ID3D12Fence {uint64_t GetCompletedValue(){return ReadFence();}int SetEventOnCompletion(uint64_t value,HANDLE handle){return ArmFence(value,handle);}};', 'D3D fence'),
        ('HANDLE CreateEventW(void*,BOOL,BOOL,void*){return Gpu::failEvent?nullptr:reinterpret_cast<void*>(1);}int WaitForSingleObject(HANDLE,int){return Gpu::failWait?258:WAIT_OBJECT_0;}void CloseHandle(HANDLE){}\nBOOL ResetEvent(HANDLE h){return h!=nullptr;}', boundary, 'Win32 events'),
        ('int Signal(ID3D12Fence*,uint64_t value){++Gpu::signals;',
         'int Signal(ID3D12Fence*,uint64_t value){++Gpu::signals;Trace("queue.signal "+std::to_string(value));', 'D3D queue signal'),
        ('int Enable(void*,bool on){if(on)', 'int Enable(void*,bool on){Trace(std::string("sdk.enabled ")+(on?"1":"0"));if(on)', 'XeFG enable'),
        ('int DestroyValue(void*){++Gpu::destroys;', 'int DestroyValue(void*){Trace("sdk.destroy");++Gpu::destroys;', 'XeFG destroy'),
        ('int Destroy(void*){++Gpu::xellDestroys;', 'int Destroy(void*){Trace("xell.destroy");++Gpu::xellDestroys;', 'XeLL destroy'),
        ('BOOL DestroyWindow(HWND){return TRUE;}', 'BOOL DestroyWindow(HWND){Trace("window.destroy");return TRUE;}', 'Win32 destroy window'),
        ('void Show(bool value){visible=value;}', 'void Show(bool value){Trace(std::string("window.show ")+(value?"1":"0"));visible=value;}', 'Win32 show window'),
    )
    for before, after, label in replacements:
        unit = replace_once(unit, before, after, label)
    # Assert the tested production method fragments are still present verbatim.
    for name in ('bool CanWrite', 'void Pause', 'bool Present', 'bool Release'):
        if method(sources['GL'], name) not in unit:
            raise RuntimeError('Production body changed while rendering: '+name)
    return unit+driver, bool(feature)


def no_core():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute(command, repo, log, timeout=120):
    run = subprocess.run(command, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         timeout=timeout, preexec_fn=no_core)
    if len(run.stdout) >= 200_000:
        raise RuntimeError('Fixture log exceeds the evidence budget: '+str(log))
    log.write_bytes(run.stdout)
    return {'exit_code': run.returncode, 'log': log.name, 'sha256': sha(run.stdout)}, run.stdout


def build_and_run(repo, out, name, sources, cases, compiler, helper):
    build = out/'build'
    source = build/(name+'.cpp')
    binary = build/name
    unit, feature = render_unit(repo, sources, helper)
    source.write_text(unit)
    command = [compiler, '-include', str(repo/'tests/host_progress_boundary_stub.h'),
               '-std=c++20', '-O1', '-g0', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I'+str(repo/'OptiScaler'), str(source), '-o', str(binary)]
    compiled, _ = execute(command, repo, out/(name+'-compile.log'))
    rows, outputs = [], {}
    if compiled['exit_code'] == 0:
        for case in cases:
            row, output = execute([str(binary), case], repo, out/(name+'-'+case+'.log'), timeout=15)
            row['case'] = case; rows.append(row); outputs[case] = output
    return {'compile': compiled, 'has_wait_signature': feature, 'cases': rows,
            'production_gl_sha256': sha(sources['GL'].encode()),
            'extracted_methods_unchanged': True}, outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--baseline', default=BASE)
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False); (out/'build').mkdir()
    before = {p: sha((repo/p).read_bytes()) for p in PRODUCTION}
    source_contracts = contracts(repo, args.baseline)
    shared = [{'path': p, 'matches': (repo/p).read_bytes() == git(repo, 'show', args.baseline+':'+p)} for p in SHARED]
    helper = Path(__file__).with_name('gl_input_wait115.cpp.in').read_text()
    current_sources = {key: (repo/path).read_text() for key, path in PATHS.items()}
    baseline_sources = {key: git(repo, 'show', args.baseline+':'+path).decode() for key, path in PATHS.items()}
    try:
        old, old_outputs = build_and_run(repo, out, 'baseline', baseline_sources, CLOSED, args.compiler, helper)
        new, new_outputs = build_and_run(repo, out, 'current', current_sources, CLOSED+OPEN, args.compiler, helper)
        comparisons = []
        for name in CLOSED:
            compared = name in old_outputs and name in new_outputs
            comparisons.append({'case': name, 'equal': compared and old_outputs[name] == new_outputs[name],
                                'baseline_sha256': sha(old_outputs[name]) if name in old_outputs else None,
                                'current_sha256': sha(new_outputs[name]) if name in new_outputs else None})
        unchanged = before == {p: sha((repo/p).read_bytes()) for p in PRODUCTION}
        runtime_pass = lambda run, count: run['compile']['exit_code'] == 0 and len(run['cases']) == count and all(r['exit_code'] == 0 for r in run['cases'])
        passed = (all(r['passed'] for r in source_contracts) and all(r['matches'] for r in shared) and
                  runtime_pass(old, len(CLOSED)) and runtime_pass(new, len(CLOSED)+len(OPEN)) and
                  all(r['equal'] for r in comparisons) and unchanged)
        result = {'passed': passed, 'baseline_commit': args.baseline,
                  'working_head': git(repo, 'rev-parse', 'HEAD').decode().strip(),
                  'source_contracts': source_contracts, 'shared_production': shared,
                  'baseline': old, 'current': new, 'closed_raw_byte_comparisons': comparisons,
                  'source_sha256': before, 'source_untouched': unchanged,
                  'real_production_bodies': ['CanWrite', 'Pause', 'Present', 'Release'],
                  'boundary_mocks': ['Win32 events and window APIs', 'D3D12 fence and queue', 'XeFG/XeLL SDK'],
                  'baseline_adapter': 'Only p.CanWrite(); no wait or state behavior supplied',
                  'compiler': args.compiler, 'undefined_behavior_sanitizer': True,
                  'windows_executed': False, 'gpu_executed': False}
        (out/'results.json').write_text(json.dumps(result, indent=2)+'\n')
        total_pass = sum(r['exit_code'] == 0 for r in new['cases'])
        print('PASS' if passed else 'FAIL',
              'contracts='+str(sum(r['passed'] for r in source_contracts))+'/'+str(len(source_contracts)),
              'runtime='+str(total_pass)+'/'+str(len(CLOSED)+len(OPEN)),
              'closed_equal='+str(sum(r['equal'] for r in comparisons))+'/'+str(len(CLOSED)),
              'compile='+str(old['compile']['exit_code'])+','+str(new['compile']['exit_code']))
        for row in new['cases']:
            if row['exit_code']:
                print('RED', row['case'], (out/row['log']).read_text().strip().splitlines()[-1])
        return int(not passed)
    finally:
        shutil.rmtree(out/'build')


if __name__ == '__main__':
    raise SystemExit(main())
