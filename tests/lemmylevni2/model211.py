"""Cold NR model pack assembly. Synthetic weights only, production parser and writer."""
import hashlib
from pathlib import Path
from struct import pack
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
runtime = (root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(encoding='utf-8')
start = runtime.index('static bool MakeWeights(')
make = runtime[start:runtime.index('// Verify on the builder thread only.', start)]
# Observe byte-vector allocations and inject an I/O failure at close.
make = make.replace('std::vector<uint8_t>', 'Bytes').replace('std::fclose(f)', 'closeOutput(f)')
source = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>
namespace fs=std::filesystem;
namespace nr { void logf(const char*,...) {} }
unsigned largeAllocations=0;
template<class T> struct Count : std::allocator<T> {
    T* allocate(size_t n) {
        if (n>=4096) ++largeAllocations;
        return std::allocator<T>::allocate(n);
    }
};
using Bytes=std::vector<uint8_t, Count<uint8_t>>;
Bytes ReadWhole(const fs::path& path) {
    std::ifstream in(path,std::ios::binary);
    if (!in) return {};
    Bytes bytes(fs::file_size(path));
    in.read(reinterpret_cast<char*>(bytes.data()),bytes.size());
    return bytes;
}
FILE* _wfopen(const char* p,const wchar_t*) { return std::fopen(p,"wb"); }
bool failClose=false;
int closeOutput(FILE* f) { int code=std::fclose(f); return failClose ? EOF : code; }
// Stand in for BCrypt. Python independently checks every output byte and SHA-256.
std::string Sha256Hex(const Bytes&) { return std::string(64,'a'); }
std::string WeightFileHash(const fs::path&) { assert(false); return {}; }
""" + make + r"""
int main(int argc,char** argv) {
    assert(argc==2);
    const std::string mode=argv[1];
    const fs::path out="cache/model.nrb";
    failClose=mode=="close";
    const bool ok=MakeWeights("synthetic","model",".",L"delta",L"hash",out);
    const bool valid=(mode=="added" || mode=="inplace");
    assert(ok==valid && fs::exists(out)==valid && !fs::exists("cache/model.nrb.tmp"));
    if (valid) {
        std::printf("%s: %u tensor-sized allocations\n",mode.c_str(),largeAllocations);
        // One each for model and delta, one for the complete expanded pack if needed.
        assert(largeAllocations==(mode=="added" ? 3u : 2u));
        largeAllocations=0;
        assert(MakeWeights("cached","model",".",L"delta",L"hash",out) && !largeAllocations);
    }
}
"""


def model(items):
    offset = 16 + sum(20 + len(name) for name, _ in items)
    header = pack('<8sII', b'NRMODEL1', len(items), 0)
    for name, data in items:
        header += pack('<I', len(name)) + name + pack('<QQ', offset, len(data))
        offset += len(data)
    return header + b''.join(data for _, data in items)


def delta(items):
    return pack('<8sI', b'NRXDIFF1', len(items)) + b''.join(
        pack('<I', len(name)) + name + pack('<Q', len(data)) + data for name, data in items)


def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path/'test.cpp').write_text(source, encoding='utf-8')
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-O2', 'test.cpp', '-o', 'test'], cwd=path, check=True)
    original = bytes(range(256)) * 16
    base = [(b'x', original), (b'y', original[::-1])]
    change = [(b'x', b'\x21' * 4096)]
    inserts = [(b'performance/x', b'\x08' * 4096), (b'performance/y', b'\xab' * 4096)]
    for mode in ['added', 'inplace', 'close', 'digest', 'duplicate', 'truncated', 'overflow']:
        items = change if mode == 'inplace' else change + inserts
        m, d = model(base), delta(items)
        if mode == 'duplicate':
            d = delta(items + inserts)
        if mode == 'truncated':
            d = d[:-1]
        if mode == 'overflow':
            m = m[:21] + pack('<Q', 2**64 - 3) + m[29:]
        (path/'model').write_bytes(m)
        (path/'delta').write_bytes(d)
        (path/'hash').write_bytes((b'b' if mode == 'digest' else b'a') * 64)
        subprocess.run([str(path/'test'), mode], cwd=path, check=True)
        if mode in ('added', 'inplace'):
            expected = [(b'x', xor(original, change[0][1])), base[1]]
            if mode == 'added':
                expected.extend((name, xor(base[i][1], data)) for i, (name, data) in enumerate(inserts))
            out = path/'cache/model.nrb'
            assert hashlib.sha256(out.read_bytes()).digest() == hashlib.sha256(model(expected)).digest()
            out.unlink()
print('Model bytes identical, cache hit and cold path allocation bounds verified. Five invalid outputs rejected.')
