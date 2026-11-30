#!/usr/bin/env python3
"""Replay actual Vulkan parent retirement with no initialized FG child.

Production Bridge fields/Release/RetireD3D12, the complete child class, actual
canvas-registration/retention statements, CanvasReadyForWrite and BeforeResize
run against controlled COM, queue, fence, event and Vulkan boundaries. The whole
Context::Frame is NOT executed; its queue submission is a controlled boundary.
No driver, GPU, vendor SDK or game is executed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True


def extract(text, signature):
    begin = text.index(signature)
    opening = text.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[begin:end]


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('fixture anchor is not unique: ' + old[:100])
    return text.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root / 'tests'))
    from child_presenter_fixture import render

    directory = root / 'OptiScaler/dlssnr/amd'
    paths = {key: directory / name for key, name in {
        'SETTINGS': 'ChildFgSettings.h', 'GL': 'FgChildPresenter.h',
        'VK': 'VulkanPresentExperimental.cpp', 'PRODUCER': 'PresentExperimental.h',
        'LEASE': 'GuideReadLease.h'}.items()}
    sources = {key: path.read_text() for key, path in paths.items()}
    unit = render(root, dict(sources)).split('struct VulkanPresenter:')[0]
    unit += '\nusing FgWindow=Output;using xefg_swapchain_logging_level_t=int;\n'
    # Change only external doubles. The production bodies below remain verbatim.
    unit = replace_once(unit, 'namespace Gpu {', 'struct ID3D12Fence;\nnamespace Gpu {')
    unit = replace_once(unit, 'inline uint64_t completed=0, lastSignal=0;',
        'inline uint64_t completed=0, lastSignal=0;\n'
        'inline bool copyPending=false,failFenceCreate=false,completeDuringWait=false;\n'
        'inline int fenceCreates=0,eventArms=0,eventWaits=0,imagesFreed=0,memoryFreed=0;\n'
        'inline ID3D12Fence* armedFence=nullptr;inline uint64_t armedValue=0;\n'
        'inline std::function<void(void*)> atReset;')
    unit = replace_once(unit, 'void Reset(){ptr=nullptr;}',
        'void Reset(){if(ptr && Gpu::atReset)Gpu::atReset(ptr);ptr=nullptr;}')
    unit = replace_once(unit,
        'struct ID3D12Fence {uint64_t GetCompletedValue(){return Gpu::removed?UINT64_MAX:Gpu::completed;}'
        'int SetEventOnCompletion(uint64_t,HANDLE){return Gpu::failArm?-1:0;}};',
        'struct ID3D12Fence {uint64_t value=0;'
        'uint64_t GetCompletedValue(){return Gpu::removed?UINT64_MAX:value;}'
        'int SetEventOnCompletion(uint64_t target,HANDLE){++Gpu::eventArms;'
        'Gpu::armedFence=this;Gpu::armedValue=target;return Gpu::failArm?-1:0;}};')
    unit = replace_once(unit,
        'struct ID3D12CommandQueue {void ExecuteCommandLists(int,ID3D12CommandList**){++Gpu::executes;}\n'
        ' int Signal(ID3D12Fence*,uint64_t value){++Gpu::signals;if(fault==Fault::Signal)return -1;\n'
        ' Gpu::lastSignal=value;if(Gpu::automatic)Gpu::completed=value;return 0;}};',
        'struct ID3D12CommandQueue {void ExecuteCommandLists(int,ID3D12CommandList**)'
        '{++Gpu::executes;Gpu::copyPending=true;}\n'
        'int Signal(ID3D12Fence* target,uint64_t value){++Gpu::signals;'
        'if(fault==Fault::Signal)return -1;Gpu::lastSignal=value;'
        'if(Gpu::automatic){target->value=value;Gpu::copyPending=false;}return 0;}};')
    unit = replace_once(unit,
        'int CreateFence(int,int,int,ComPtr<ID3D12Fence>*p){Gpu::completed=0;'
        'static ID3D12Fence v;p->ptr=&v;return 0;}',
        'int CreateFence(int,int,int,ComPtr<ID3D12Fence>*p){++Gpu::fenceCreates;'
        'if(Gpu::failFenceCreate)return -1;static ID3D12Fence v;v.value=0;p->ptr=&v;return 0;}')
    unit = replace_once(unit,
        'int WaitForSingleObject(HANDLE,int){return Gpu::failWait?258:WAIT_OBJECT_0;}',
        'int WaitForSingleObject(HANDLE,int){++Gpu::eventWaits;'
        'if(Gpu::failWait)return 258;'
        'if(Gpu::completeDuringWait && Gpu::armedFence){'
        'Gpu::armedFence->value=Gpu::armedValue;Gpu::copyPending=false;}return WAIT_OBJECT_0;}')

    vk, header = sources['VK'], sources['PRODUCER']
    parent = vk[vk.index('struct Bridge'):]
    fields = parent[:parent.index('    bool RetireD3D12(')]
    presenter = vk[vk.index('struct FgPresenter'):vk.index('struct Bridge')]
    canvas_start = header.index('        CaptureBorrowedCanvas(upscaleLayout?')
    canvas = header[canvas_start:header.index(';', canvas_start) + 1]
    retain_start = header.index('        if (!pipelined', header.index('// Held only once GPU work reads it:'))
    retain = header[retain_start:header.index(';', retain_start) + 1]
    signal_start = vk.index('        const uint64_t processed = linkValue + 1;', vk.index('    bool ProcessShared('))
    signal = vk[signal_start:vk.index('        static bool loggedGuides', signal_start)]
    parts = {
        'PRESENTER': presenter,
        'BRIDGE_FIELDS': fields,
        'BRIDGE_RETIRE': extract(parent, '    bool RetireD3D12('),
        'BRIDGE_RELEASE': extract(parent, '    bool Release('),
        'CAPTURE': extract(header, '    void CaptureBorrowedCanvas('),
        'WAIT_CANVAS': extract(header, '    bool WaitForBorrowedCanvas('),
        'RELEASE_BACK': extract(header, '    void ReleaseBackBuffer('),
        'BEFORE_RESIZE': extract(header, '    void BeforeResize('),
        'READY': extract(header, 'inline bool CanvasReadyForWrite('),
        'CAPTURE_STATEMENT': canvas, 'RETAIN_STATEMENT': retain,
        'LINK_SIGNAL': signal,
    }
    fixture_path = Path(__file__).with_name('vk_parent_nr_lifetime23.cpp.in')
    fixture = fixture_path.read_text()
    for key, part in parts.items():
        fixture = replace_once(fixture, '@' + key + '@', part)
    cpp, binary = out / 'vulkan-parent-nr.cpp', out / 'vulkan-parent-nr'
    code = unit + '\n' + fixture
    for part in parts.values():
        if part not in code:
            raise RuntimeError('production extraction was changed')
    cpp.write_text(code)
    command = ['c++', '-include', str(root/'tests/present_progress_fixture.h'), '-std=c++20', '-O1', '-g', '-pthread', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', '-I' + str(root / 'OptiScaler'), str(cpp), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    result = {
        'scope': __doc__, 'compile': {'command': command, 'exit_code': compiled.returncode},
        'source_commit': subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip(),
        'source_dirty': bool(subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain=v1'])),
        'source_sha256': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in paths.values()},
        'actual_fragments_sha256': {key: hashlib.sha256(value.encode()).hexdigest() for key, value in parts.items()},
        'fixture_sha256': hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'generated_cpp_sha256': hashlib.sha256(cpp.read_bytes()).hexdigest(),
        'gpu_executed': False, 'vendor_sdk_executed': False, 'records': [], 'passed': False,
    }
    for extra in ['OptiScaler/low_latency/input/input_xell.cpp', 'tests/child_presenter_fixture.py',
                  'tests/gl_xell_adapter_fixture.cpp.in', 'tests/child_diagnostics_fixture.cpp.in']:
        result['source_sha256'][extra] = hashlib.sha256((root / extra).read_bytes()).hexdigest()
    if compiled.returncode:
        print(compiled.stdout + compiled.stderr)
    else:
        for scenario in ['parent-nr-pending', 'parent-nr-completed', 'parent-nr-completes-during-wait',
                         'parent-signal-rejected', 'parent-fence-create-rejected', 'parent-event-allocation-failed',
                         'parent-event-arm-failed', 'parent-wake-without-completion', 'parent-device-removed',
                         'parent-missing-device', 'parent-empty', 'parent-new-lifetime-pending']:
            run = subprocess.run([str(binary), scenario], capture_output=True, text=True, timeout=10)
            (out / (scenario + '.log')).write_text(run.stdout + run.stderr)
            record = {'scenario': scenario, 'exit_code': run.returncode, 'stderr': run.stderr}
            try:
                record['observations'] = json.loads(run.stdout)
            except json.JSONDecodeError:
                record['stdout'] = run.stdout
            result['records'].append(record)
            print(run.stdout.strip() or run.stderr.strip())
        result['passed'] = len(result['records']) == 12 and all(r['exit_code'] == 0 for r in result['records'])
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
