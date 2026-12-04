#!/usr/bin/env python3
"""1.1.9 (#392 4ec8a30d, upstream ccf3b8c6a): the game's DLSS-G options are copied at their own size.

The production StreamlineHooks::RecordGameDlssgOptions (and CopyGameDlssgOptions it uses) runs under AddressSanitizer on
a game struct allocated at the size of an older sl_dlss_g.h (structVersion 1: 104 bytes, 2/3: 112, 4/5: 120).
GREEN: no read past the game's struct, the stored copy is a full current struct (current structVersion) with the
game's mode and frame count. RED (--source with the 1.1.8 file): the whole-struct copy reads past a 104 byte struct
(ASan: read past the 104 byte region).
"""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/hooks/Streamline_Hooks.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')


def function(sig):
    if sig not in src:
        return ''
    start = src.index(sig)
    depth, i = 0, src.index('{', start)
    for j in range(i, len(src)):
        depth += (src[j] == '{') - (src[j] == '}')
        if depth == 0:
            return src[start:j + 1]


bodies = function('static sl::DLSSGOptions CopyGameDlssgOptions(const sl::DLSSGOptions& options)') + '\n' + \
    function('void StreamlineHooks::RecordGameDlssgOptions(const sl::ViewportHandle& viewport, '
             'const sl::DLSSGOptions& options)')

driver = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <stdexcept>
#include <string_view>
#define LOG_INFO(...) ((void)0)
static void Require(bool v, const char* m) { if (!v) { std::fputs(m, stderr); std::fputc('\n', stderr); std::abort(); } }
namespace magic_enum { template <class T> std::string_view enum_name(T) { return "m"; } }
namespace sl {
enum class DLSSGMode : uint32_t { eOff, eOn, eAuto, eDynamic };
struct ViewportHandle { uint32_t v = 0; };
struct DLSSGOptions {               // 120 bytes, current structVersion 5 (the sizes the hook copies)
    void* next = nullptr; uint8_t structType[16] {}; size_t structVersion = 5;
    DLSSGMode mode = DLSSGMode::eOff; uint32_t numFramesToGenerate = 1;
    uint8_t rest[120 - 8 - 16 - 8 - 8] {};
};
static_assert(sizeof(DLSSGOptions) == 120);
}
struct StreamlineHooks {
    static void RecordGameDlssgOptions(const sl::ViewportHandle& viewport, const sl::DLSSGOptions& options);
};
static sl::ViewportHandle lastDlssgViewport;
static sl::DLSSGOptions lastDlssgOptions;
@@BODIES@@
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    const struct { size_t version, size; } games[] = { { 1, 104 }, { 2, 112 }, { 3, 112 }, { 4, 120 }, { 5, 120 } };
    for (auto g : games) {
        // The game's struct, exactly its own size (ASan poisons the bytes after it)
        auto raw = static_cast<uint8_t*>(std::malloc(g.size));
        std::memset(raw, 0xAB, g.size);
        auto opt = reinterpret_cast<sl::DLSSGOptions*>(raw);
        opt->structVersion = g.version; opt->mode = sl::DLSSGMode::eOn; opt->numFramesToGenerate = 3;
        StreamlineHooks::RecordGameDlssgOptions(sl::ViewportHandle { 7 }, *opt);
        std::free(raw);
        if (!green) { std::puts("RED: unexpected, the 1.1.8 copy did not read past the game's struct"); return 1; }
        Require(lastDlssgOptions.structVersion == 5, "the stored copy is a full current struct");
        Require(lastDlssgOptions.mode == sl::DLSSGMode::eOn && lastDlssgOptions.numFramesToGenerate == 3,
                "the game's mode and frame count are kept");
        Require(lastDlssgViewport.v == 7, "the viewport is kept");
        if (g.size < 120)
            Require(lastDlssgOptions.rest[sizeof(lastDlssgOptions.rest) - 1] == 0,
                    "fields the game's struct does not have keep their defaults");
    }
    std::puts("GREEN: the game's DLSS-G options are copied at their own size");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'opts.cpp'
    cpp.write_text(driver.replace('@@BODIES@@', bodies))
    exe = Path(tmp) / 'opts'
    subprocess.run(['g++', '-std=c++20', '-O0', '-g', '-Wall', '-Wextra', '-Wno-class-memaccess',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    env = dict(os.environ, ASAN_OPTIONS=os.environ.get('ASAN_OPTIONS', '') + ':halt_on_error=1')
    run = subprocess.run([str(exe), args.mode], env=env, capture_output=True, text=True)
    print(run.stdout, end='')
    if args.mode == 'green':
        print(run.stderr, end='')
        raise SystemExit(run.returncode)
    if run.returncode != 0 and ('heap-buffer-overflow' in run.stderr or 'after 104-byte region' in run.stderr):
        print('RED: the 1.1.8 copy reads past the game\'s smaller struct (ASan: read after the 104 byte region)')
        raise SystemExit(0)
    print(run.stderr, end='')
    raise SystemExit(1)
