#!/usr/bin/env python3
"""Exercise production FSR recording, cache and owner recovery with injected CPU boundary failures."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

from test_present_guide_safety import block

ROOT = Path(__file__).resolve().parents[1]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
SDK = ROOT / 'OptiScaler/upscalers/legacy_fsr'


def span(source, start, end):
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    stage = (AMD / 'LegacyFsrStage.cpp').read_text()
    present = (AMD / 'PresentExperimental.h').read_text()
    guides = block(stage, '    bool GuideResources(')
    resources = block(stage, '    bool Resources(const Inputs& in)')
    ensure = block(stage, '    bool EnsureDraw(')
    frame = present[present.index("    bool Frame(ID3D12Resource* back,"):]
    sections = {
        # Keep the FSR off observation before the wait gate. NR owner retirement
        # follows it in production and has its own live-owner adapter fixture.
        "frame_entry": frame[frame.index(")\n    {") + len(")\n    {"):frame.index("        PollNrRetirement();")],
        "frame_wait": span(frame, "        const auto frameGrant=", "        const bool useLayers=neural"),
        'bypass': block(present, 'inline void BypassSourceUnlocked(', present.index('inline Bridge11* bridge11 = nullptr;')),
        'disabled': (block(stage, '    void ObserveDisabled()') if '    void ObserveDisabled()' in stage else ''),
        'inputs': block((AMD / 'LegacyFsrStage.h').read_text(), 'struct Inputs') + ';',
        'resources_prefix': resources[resources.index('{')+1:resources.index('        D3D12_HEAP_PROPERTIES')],
        'resources_tail': resources[resources.index('            return false;', resources.index('IID_PPV_ARGS(&converted)'))+len('            return false;'):],
        'ensure_prefix': ensure[:ensure.index('            D3D12_DESCRIPTOR_RANGE range')],
        'ensure_tail': ensure[ensure.index('            pipelineFormat = f;'):],
        'output_views': block(stage, '    bool EnsureOutputViews(') if '    bool EnsureOutputViews(' in stage else '',
        'stretch': block(stage, '    bool Stretch('),
        'record': block(stage, '    bool Record(const Inputs& in)'),
        'finish': block(stage, '    void Finish(bool submitted)'),
        'guides_cache': span(guides, '        if (', '        D3D12_HEAP_PROPERTIES'),
        'guides_heap': guides[guides.index('        if (FAILED(in.device->CreateDescriptorHeap'):],
        'post_read': span(present, '        const auto read=D3D12_RESOURCE_STATE_NON_PIXEL', '        bool guidesReady='),
        'main_discard': span(present, '            fsrApplied=upscaleSource.nrFirst?', '            if(fsrApplied!=legacyFsrApplied)'),
    }
    unit = (ROOT / 'tests/legacy_fsr/stage237.cpp.in').read_text()
    for name, source in sections.items():
        unit = unit.replace('// @' + name + '@', source)
    cpp = out / 'stage237.cpp'
    cpp.write_text(unit)
    binary = out / 'stage237'
    cxx = ['g++', '-include', str(ROOT/'tests/present_progress_fixture.h'), '-std=c++20', '-O1', '-g', '-fsanitize=address,undefined',
           '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-no-pie',
           '-D__declspec(x)=', '-I' + str(ROOT), '-I' + str(ROOT / 'OptiScaler'),
           str(cpp), *(str(SDK / (s + '.cpp')) for s in ('sdk_dispatch141', 'native_guard', 'policy')),
           '-o', str(binary)]
    build = subprocess.run(cxx, capture_output=True, text=True)
    (out / 'build.log').write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stderr)
        return build.returncode
    cases = ('query-only', 'partial-dispatch', 'stale-post', 'post-colour', 'inline-colour', 'inline-combined',
             'incomplete-guides', 'format-retry', 'option-retry', 'same-failure-cached', 'partial-close-error', 'bypassed-off', 'unrelated-bypass',
             'busy-off', 'busy-enabled', 'draw-format-flip', 'draw-partial-stretch',
             'draw-restore-fail', 'draw-replace-outputs')
    # LeakSanitizer cannot enumerate threads in the ptraced CI sandbox.
    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0")
    reports = []
    for case in cases:
        run = subprocess.run([str(binary), case], capture_output=True, text=True, env=env)
        reports.append(dict(case=case, exit=run.returncode, output=run.stdout + run.stderr))
        print(case, run.returncode, reports[-1]['output'].strip())
    (out / 'results.json').write_text(json.dumps(dict(cases=reports, build=cxx,
        sections={k: hashlib.sha256(v.encode()).hexdigest() for k,v in sections.items()},
        sanitizers=['address', 'undefined'], leak_detection=False,
        boundaries='CPU-only. SDK callbacks and D3D allocation, transitions and queue submission are doubles. No driver or GPU.',
        ), indent=2) + '\n')
    return int(any(row['exit'] for row in reports))


if __name__ == '__main__':
    raise SystemExit(main())
