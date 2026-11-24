#!/usr/bin/env python3
"""Extract frozen Vulkan presenter/parent methods; replay retirement with CPU doubles.

The complete Vulkan child class and selected parent/producer bodies run against
controlled SDK/GPU boundaries. This is not Windows, driver or game execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', '--source', dest='source', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = args.source.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root / 'tests'))
    from child_presenter_fixture import method, render
    directory = root / 'OptiScaler/dlssnr/amd'
    paths = {k: directory / v for k, v in {
        'SETTINGS': 'ChildFgSettings.h', 'GL': 'FgChildPresenter.h',
        'VK': 'VulkanPresentExperimental.cpp', 'PRODUCER': 'PresentExperimental.h',
        'LEASE': 'GuideReadLease.h'}.items()}
    sources = {key: path.read_text() for key, path in paths.items()}
    compatibility = dict(sources)
    unit = render(root, compatibility).split('struct VulkanPresenter:')[0]
    unit += '\n#include \"dlssnr/amd/GuideReadLease.h\"\nusing FgWindow=Output;using xefg_swapchain_logging_level_t=int;\n'
    # Instrument doubles only. Production methods remain verbatim.
    unit = unit.replace('inline uint64_t completed=0, lastSignal=0;',
        'inline uint64_t completed=0, lastSignal=0;\n'
        'inline bool copyPending=false, sdkAlive=false;\n'
        'inline std::vector<void*> tagged;\n'
        'inline std::function<void(void*)> atReset;')
    unit = unit.replace('void Reset(){ptr=nullptr;}',
        'void Reset(){if(ptr && Gpu::atReset)Gpu::atReset(ptr);ptr=nullptr;}')
    unit = unit.replace('++Gpu::executes;', '++Gpu::executes;Gpu::copyPending=true;')
    unit = unit.replace('if(Gpu::automatic)Gpu::completed=value;',
        'if(Gpu::automatic){Gpu::completed=value;Gpu::copyPending=false;}')
    unit = unit.replace('int Present(int,int){++Gpu::presents;return fault==Fault::Present?-1:0;}',
        'int Present(int,int){++Gpu::presents;if(fault==Fault::Present)return -1;'
        'Gpu::tagged.clear();return 0;}')
    unit = unit.replace('*p=reinterpret_cast<void*>(0x1234);return 0;',
        '*p=reinterpret_cast<void*>(0x1234);Gpu::sdkAlive=true;return 0;')
    unit = unit.replace('return (fault==Fault::TagMotion&&p->type==1)||(fault==Fault::TagDepth&&p->type==2)||(fault==Fault::TagColour&&p->type==3)?-1:0;}',
        'int result=(fault==Fault::TagMotion&&p->type==1)||(fault==Fault::TagDepth&&p->type==2)||(fault==Fault::TagColour&&p->type==3)?-1:0;'
        'if(result==0)Gpu::tagged.push_back(p->pResource);return result;}')
    unit = unit.replace('return Gpu::rejectDestroy?-1:0;}auto Destroy()',
        'if(Gpu::rejectDestroy)return -1;Gpu::sdkAlive=false;Gpu::tagged.clear();return 0;}auto Destroy()')
    vk = sources['VK']
    presenter = vk[vk.index('struct FgPresenter'):vk.index('struct Bridge')]
    parent = vk[vk.index('struct Bridge'):]
    body = (Path(__file__).parent / 'vk_child_lifetime_fixture.cpp.in').read_text()
    actual = presenter.replace('struct FgPresenter', 'struct VulkanPresenter').replace('~FgPresenter', '~VulkanPresenter')
    body = body.replace('@PRESENTER@', actual)
    release_signature = 'bool Release' if '    bool Release(' in parent else 'void Release'
    body = body.replace('@BRIDGE_DRAIN@', method(parent, 'bool RetireD3D12'))
    body = body.replace('@BRIDGE_RELEASE@', method(parent, release_signature))
    cpp = out / 'vulkan-lifetime.cpp'
    binary = out / 'vulkan-lifetime'
    cpp.write_text(unit + '\n' + body)
    compile_command = ['c++', '-std=c++20', '-O1', '-g', '-pthread',
        '-fsanitize=undefined', '-fno-sanitize-recover=all',
        '-I' + str(root / 'OptiScaler'), str(cpp), '-o', str(binary)]
    compiled = subprocess.run(compile_command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    records = [{'stage': 'compile', 'command': compile_command, 'exit': compiled.returncode}]
    if compiled.returncode:
        print(compiled.stdout + compiled.stderr)
        return compiled.returncode
    cases = [('healthy', 0), ('queued-copy-drains-on-release', 0), ('fence-timeout', 0), ('signal-failure', 0),
             ('event-allocation-failure', 0), ('event-arm-failure', 0),
             ('destroy-rejected', 0), ('partial-tag-destroy-rejected', 0),
             ('off-rejected', 0), ('child-signal-retry', 0), ('child-timeout-retry', 0),
             ('two-copy-slots', 0), ('parent-vulkan-timeout', 0), ('parent-canvas-busy', 0),
             ('xell-destroy-rejected', 0), ('device-removed', 0)]
    for name, expected_exit in cases:
        command = [str(binary), name]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        log = result.stdout + result.stderr
        (out / (name + '.log')).write_text(log)
        print(log.rstrip())
        records.append({'stage': name, 'command': command, 'exit': result.returncode,
                        'expected_audit_exit': expected_exit, 'observations': json.loads(result.stdout)})
    result = {'purpose': 'Require safe Vulkan child and parent retirement, with healthy control',
              'source_commit': subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip(),
              'sources_sha256': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in paths.values()},
              'method_bodies': ['FgPresenter::Idle', 'FgPresenter::Post', 'FgPresenter::Reached',
                               'FgPresenter::Pause', 'FgPresenter::Release', 'FgPresenter::Create',
                               'FgPresenter::Copy', 'FgPresenter::Present', 'Bridge::Release'],
              'cpu_doubles': ['Windows event/wait', 'D3D12/COM', 'XeFG/XeLL', 'Vulkan cleanup',
                              'Bridge::Settle (successful Vulkan retirement only)'],
              'gpu_executed': False, 'sdk_executed': False, 'records': records}
    # The separate producer replay uses the complete actual child class, actual
    # RenderResource/Follow/resize methods and the actual Vulkan call expression.
    producer_unit = unit.replace('inline bool copyPending=false, sdkAlive=false;',
        'inline bool copyPending=false, sdkAlive=false;\n'
        'inline std::mutex presentMutex;inline std::condition_variable presentChanged;\n'
        'inline bool blockPresent=false,presentEntered=false,releasePresent=false,showEntered=false;\n'
        'inline std::function<void()> beforeShow;')
    producer_unit = producer_unit.replace('int Present(int,int){++Gpu::presents;if(fault==Fault::Present)return -1;Gpu::tagged.clear();return 0;}',
        'int Present(int,int){++Gpu::presents;std::unique_lock hold(Gpu::presentMutex);'
        'Gpu::presentEntered=true;Gpu::presentChanged.notify_all();'
        'Gpu::presentChanged.wait(hold,[]{return !Gpu::blockPresent||Gpu::releasePresent;});'
        'if(fault==Fault::Present)return -1;Gpu::tagged.clear();return 0;}')
    extras=(root/'tests/gl_child_lifetime_fixture.cpp.in').read_text().split('static HWND parent')[0]
    extras=extras.replace('Transport {OpenGL,Unknown}', 'Transport {OpenGL,Vulkan,Unknown}')
    extras=extras.replace('@PRODUCER_RESIZE@',method(sources['PRODUCER'],'void BeforeResize'))
    follow_start=sources['PRODUCER'].index('inline bool Follow(')
    follow_end=sources['PRODUCER'].index('// Called before the bridge writes',follow_start)
    extras=extras.replace('@FOLLOW@',sources['PRODUCER'][follow_start:follow_end])
    extras=extras.replace('@RENDER_RESOURCE@',sources['PRODUCER'][sources['PRODUCER'].index('inline bool RenderResource('):
        sources['PRODUCER'].index('// The D3D11 colour crossing')])
    call_start=vk.index('        if (!AmdPresentExperimental::RenderResource(')
    call_end=vk.index('        const uint64_t processed',call_start)
    producer_fixture=(Path(__file__).parent/'vk_child_producer_fixture.cpp.in').read_text()
    producer_fixture=producer_fixture.replace('@VULKAN_CALL@',vk[call_start:call_end])
    producer_cpp=out/'vulkan-producer.cpp';producer_binary=out/'vulkan-producer'
    presenter_prefix=body.split('// Model only')[0].replace('void ShowWindowAsync(HWND,int){}',
        'void ShowWindowAsync(HWND,int command){if(command==SW_SHOWNA && Gpu::beforeShow)Gpu::beforeShow();}')
    producer_cpp.write_text(producer_unit+'\n'+extras+'\n'+presenter_prefix+'\n'+producer_fixture)
    producer_command=[*compile_command]
    producer_command[producer_command.index(str(cpp))]=str(producer_cpp)
    producer_command[-1]=str(producer_binary)
    compiled=subprocess.run(producer_command,capture_output=True,text=True)
    (out/'producer-compile.log').write_text(compiled.stdout+compiled.stderr)
    result['producer_compile']={'command':producer_command,'exit':compiled.returncode}
    producer_records=[]
    producer_cases = ['vulkan-pending','vulkan-same-queue','leased-control','completed-control','skipped-present',
                      'partial-tag-retained','partial-tag-retired','xell-only-retained','worker-timeout',
                      'worker-show-race','protected-show-race','pipelined-no-fg']
    if compiled.returncode:
        print(compiled.stdout+compiled.stderr)
    else:
        for name in producer_cases:
            command=[str(producer_binary),name]
            run=subprocess.run(command,capture_output=True,text=True,timeout=20)
            (out/(name+'.log')).write_text(run.stdout+run.stderr)
            print(run.stdout.rstrip())
            record={'scenario':name,'command':command,'exit':run.returncode}
            if run.returncode==0:record['observations']=json.loads(run.stdout)
            producer_records.append(record)
    result['producer_records']=producer_records
    result['production_vulkan_call']=vk[call_start:call_end]
    result['passed']=(all(r['exit']==0 for r in records) and compiled.returncode==0 and
                      len(producer_records)==len(producer_cases) and all(r['exit']==0 for r in producer_records))
    result['source_dirty']=bool(subprocess.check_output(['git','-C',str(root),'status','--porcelain=v1']))
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
