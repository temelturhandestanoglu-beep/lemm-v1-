#!/usr/bin/env python3
"""NGX CreateFeature must not write through a caller-supplied *OutHandle.

Runs the production handle-assignment blocks of NVNGX_DLSS_Dx12.cpp and
NVNGX_DLSS_Vk.cpp under ASan with a game variable that still points to a
released handle. --baseline REV takes the blocks from that revision (RED).
CPU only.
"""
import argparse, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def source(rev, path):
    if rev:
        return subprocess.check_output(['git', '-C', str(ROOT), 'show', f'{rev}:{path}']).decode('utf-8', 'surrogateescape')
    return (ROOT / path).read_text(encoding='utf-8', errors='surrogateescape')

def block(text, start, end):
    i = text.index(start); j = text.index(end, i)
    return text[i:j]

def main():
    p = argparse.ArgumentParser(); p.add_argument('--baseline'); a = p.parse_args()
    dx12 = block(source(a.baseline, 'OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp'),
                 '    if (*OutHandle == nullptr)' if a.baseline else '    // 1.1.7.1 (upstream 03ef7fe8)',
                 '    state.autoExposure.reset();')
    vk = block(source(a.baseline, 'OptiScaler/inputs/NVNGX_DLSS_Vk.cpp'),
               '    auto deviceContext = VkContexts[handleId].feature.get();',
               '    State::Instance().autoExposure.reset();')
    vk = vk.replace('    auto deviceContext = VkContexts[handleId].feature.get();', '')
    program = r'''
#include <cstdio>
#include <map>
#include <memory>
struct NVSDK_NGX_Handle { unsigned int Id; };
struct Entry { std::unique_ptr<NVSDK_NGX_Handle> ownedPublicHandle; NVSDK_NGX_Handle* borrowedPublicHandle = nullptr; };
static std::map<unsigned, Entry> Dx12Contexts;
static void Dx12(NVSDK_NGX_Handle** OutHandle, unsigned handleId) { Dx12Contexts[handleId];
@DX12@
}
static void Vk(NVSDK_NGX_Handle** OutHandle, unsigned handleId) {
@VK@
}
int main() {
    int failures = 0;
    for (int api = 0; api < 2; ++api) {
        NVSDK_NGX_Handle* fresh = nullptr;
        api ? Vk(&fresh, 7) : Dx12(&fresh, 7);
        if (!fresh || fresh->Id != 7) { std::printf("FAIL null handle api=%d\n", api); ++failures; }
        // A game keeps the variable of a handle it already released and passes it again.
        NVSDK_NGX_Handle* stale = new NVSDK_NGX_Handle { 3 };
        delete stale;
        api ? Vk(&stale, 9) : Dx12(&stale, 9);   // must not write through the released handle
        if (!stale || stale->Id != 9) { std::printf("FAIL stale handle api=%d\n", api); ++failures; }
        std::printf("api=%d done\n", api);
    }
    std::printf("failures=%d\n", failures);
    return failures ? 1 : 0;
}
'''.replace('@DX12@', dx12).replace('@VK@', vk)
    with tempfile.TemporaryDirectory() as t:
        src = Path(t) / 'outhandle.cpp'; exe = Path(t) / 'outhandle'
        src.write_text(program)
        subprocess.run(['c++', '-std=c++20', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        str(src), '-o', str(exe)], check=True)
        run = subprocess.run([str(exe)], capture_output=True, text=True, env={'ASAN_OPTIONS': 'detect_leaks=0'})
        out = run.stdout + run.stderr
        print(out[-1500:])
        uaf = 'heap-use-after-free' in out
        if a.baseline:
            print('RED reproduced (use-after-free)' if uaf else 'RED NOT reproduced')
            return 0 if uaf else 1
        return run.returncode

if __name__ == '__main__':
    sys.exit(main())
