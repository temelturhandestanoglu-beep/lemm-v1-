"""Exercise the real RenoDX descriptor-set lookup. --bench times warm hits with prebuilt binding maps."""
import argparse
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = (root / 'third_party/mochizuki/windows/src/core/nr_renodx.cpp').read_text(encoding='utf-8')
cache = next(line for line in src.splitlines() if 'std::map<std::string, VkDescriptorSet' in line)
lookup = src[src.index('    VkImageView borrowed_w0{};'):src.index('    // The HDR frame read in place')]

code = r"""
#include <cassert>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <new>
#include <string>
#include <string_view>

static size_t allocations;
void* operator new(size_t n) {
    ++allocations;
    if (void* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }

using VkImageView = uint64_t;
using VkBuffer = uint64_t;
using VkDescriptorSet = unsigned;
using VkDescriptorPool = unsigned;
using Bindings = std::map<uint32_t, uint64_t>;
struct Stage {
    enum P { first, last = 38 };
    int programs[39]{};
    unsigned calls = 0, pool = 0;
    VkDescriptorSet set_for(int, const Bindings&, const Bindings&, VkDescriptorPool from = 0) {
        pool = from;
        return ++calls;
    }
""" + cache + '\n' + lookup + r"""
};

// Pre-optimization key, also the reference for an isolated CPU timing comparison.
std::string original(Stage::P p, const Bindings& views, const Bindings& buffers) {
    std::string key = std::to_string(int(p));
    for (const auto& [b, v] : views) key += "," + std::to_string(b) + ":" + std::to_string(uint64_t(v));
    for (const auto& [b, v] : buffers) key += ";" + std::to_string(b) + ":" + std::to_string(uint64_t(v));
    return key;
}

int main(int argc, char**) {
    Stage stage;
    for (unsigned n : {0u, 1u, 6u, 18u, 44u, 48u, 49u, 160u}) {
        Bindings views, buffers;
        for (unsigned i = 0; i < n; ++i)
            (i % 4 ? views : buffers).emplace(UINT32_MAX - i, UINT64_MAX - i);
        for (auto p : {Stage::first, Stage::last}) {
            auto before = stage.calls;
            auto set = stage.S(p, views, buffers);
            assert(set == before + 1 && !stage.pool && stage.sets.at(original(p, views, buffers)) == set);
            auto start = allocations;
            for (int i = 0; i < 100; ++i) assert(stage.S(p, views, buffers) == set);
            assert(stage.calls == set && (n > 48 || allocations == start));
        }
    }
    Bindings v{{0, 0}, {4, 123}, {17, UINT64_MAX}}, b{{12, 123}};
    auto set = stage.S(Stage::first, v, b);
    assert(stage.S(Stage::first, b, v) != set);
    auto count = stage.sets.size();
    stage.borrowed_pool = 42;
    stage.borrowed_w0 = 123;
    auto borrowed = stage.S(Stage::first, v, b);
    assert(borrowed != set && stage.S(Stage::first, v, b) != borrowed && stage.pool == 42);
    stage.borrowed_w0 = 456;
    assert(stage.S(Stage::first, v, b) == set && stage.sets.size() == count);
    stage.sets.clear();
    assert(stage.S(Stage::first, v, b) != set);
    std::puts("PASS RenoDX keys, 0 allocations on normal hits, oversized keys, borrowed views and invalidation");
    if (argc == 1) return 0;
    stage.borrowed_w0 = 0;
    for (unsigned i = 0; i < 6; ++i) v[i] = 0x7ffd10000000ull + i;
    v.erase(17);
    set = stage.S(Stage::first, v, b);
    for (bool prior : {true, false}) {
        const auto start = allocations;
        const auto t = std::chrono::steady_clock::now();
        for (int i = 0; i < 200000; ++i) {
            auto hit = prior ? stage.sets.at(original(Stage::first, v, b)) : stage.S(Stage::first, v, b);
            assert(hit == set);
        }
        auto dt = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t);
        std::printf("%s: %.1f ns/hit, %zu allocations in 200000 hits\n",
                    prior ? "before" : "after", dt.count() / 200000, allocations - start);
    }
}
"""

parser = argparse.ArgumentParser()
parser.add_argument('--bench', action='store_true')
bench = parser.parse_args().bench
flags = [] if bench else ['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie']
with tempfile.TemporaryDirectory() as td:
    exe = Path(td) / 'renodx'
    subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-mismatched-new-delete',
                    *flags, '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
    subprocess.run([exe] + (['--bench'] if bench else []), cwd=td, check=True)
