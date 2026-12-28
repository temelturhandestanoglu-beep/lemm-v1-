"""Compare the 2.1.12 bridge with the candidate using CPU doubles for D3D event queries and readback."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DIR = Path('tools/dx9-x86')
BASE = 'c3ce96281a32bd9a9a12a50fd21bb0c6003599fb'
PINS = {'proxy.cpp': '113a91b387635345c1521fc67e65ec06fd635e75',
        'proxy_dxgi.cpp': '1afb3e44f0b3bfdcdfef4ed4e05693c48908d506',
        'host.cpp': '2798a3d1fab492a296450583b603e3a154140388'}


def section(src, a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


def methods(src):
    dx9, dxgi, host = (src[p] for p in PINS)
    nine = section(dx9, '        bool Wait9(', '        // source and dest')
    # 2.1.16 measures the end of the packed copy before UnlockRect. Its timer is tested in dx9_transfer216.py.
    end_copy = '            const auto copied = transfer.Stamp();'
    row9 = section(dx9, '            const UINT row = width * 4;',
                   end_copy if end_copy in dx9 else '            readback->UnlockRect();')
    drop = section(dx9, '        void Release()', '        bool Made()')
    store = section(dxgi, '        void Store(', '        // DXGI presents')
    eleven = section(dxgi, '                    context->End(done11.Get());', '\n                }')
    ten = section(dxgi, '                done10->End();', '\n            }')
    hostwait = section(host, '        // The game side writes', '        if (done != S_OK)')
    wait = section(dxgi, '        template <class Done>', '        void Store(') if 'template <class Done>' in dxgi else ''
    saved = 'ComPtr<IDirect3DQuery9> copyDone;' if 'ComPtr<IDirect3DQuery9> copyDone;' in dx9 else ''
    return '''
struct Stage {
    void* view = nullptr;
    unsigned width = 0, height = 0, format = 0;
    enum class Route { Direct, Staged };
    Route route = Route::Direct;
    bool early = true, overlap = true, packedValid = false;
    struct Dummy {
        Dummy* operator->() {return this;}
        void UnlockRect() {}
        void Reset() {}
        void reset() {}
    } readback, texture, surface, section;
    void* shared = nullptr;
    Device* context = &game;
    Token done10, done11, copied;
''' + saved + nine + drop + wait + store + '''
    bool Wait10() {
''' + ten + '''
    }
    bool Wait11() {
''' + eleven + '''
    }
    HRESULT Host() {
''' + hostwait + '''
        return done;
    }
    bool Store9(const Rect& from) {
''' + row9 + '''
        return true;
    }
};
'''


CPP = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <memory>
#include <algorithm>

using BYTE = unsigned char;
using UINT = unsigned;
using ULONGLONG = uint64_t;
using HRESULT = int;
constexpr unsigned D3DGETDATA_FLUSH = 1, D3DISSUE_END = 1, D3DQUERYTYPE_EVENT = 8;
constexpr unsigned D3D11_ASYNC_GETDATA_DONOTFLUSH = 1, D3D10_ASYNC_GETDATA_DONOTFLUSH = 1;
constexpr HRESULT S_OK = 0, S_FALSE = 1, ERROR_LOST = -1;
constexpr unsigned GpuWaitMs = 20000;
bool FAILED(HRESULT hr) { return hr < 0; }
bool SUCCEEDED(HRESULT hr) { return hr >= 0; }
void UnmapViewOfFile(void*) {}
struct Rect { const void* pBits; int Pitch; };
using LONG = int;
struct Changed { LONG left, top, right, bottom; };
constexpr const Changed* changed = nullptr;

static unsigned created, live, copies;
static void CountedCopy(void* dest, const void* src, size_t size) {
    ++copies;
    std::memcpy(dest, src, size);
}
struct Probe {
    unsigned calls = 0, permissions = 0, pauses = 0, ticks = 0, ready = 0, minPermissions = 1, end = 0;
    bool failIssue = false, failMake = false;
    HRESULT status = S_OK;
    HRESULT Get(bool allow) {
        assert(end == 1);
        if (!calls) assert(allow);
        ++calls;
        permissions += allow;
        if (calls <= ready || permissions < minPermissions) return S_FALSE;
        return status;
    }
} q;
ULONGLONG GetTickCount64() { return 1ULL + UINT32_MAX - 500 + q.ticks++; }
void YieldProcessor() { ++q.pauses; }
struct IDirect3DQuery9 {
    IDirect3DQuery9() { ++live; }
    ~IDirect3DQuery9() { --live; }
    HRESULT Issue(unsigned flag) { assert(flag == D3DISSUE_END); ++q.end; return q.failIssue ? ERROR_LOST : S_OK; }
    HRESULT GetData(void* p, unsigned n, unsigned flags) {
        assert(!p && !n && (flags == 0 || flags == D3DGETDATA_FLUSH));
        return q.Get(flags == D3DGETDATA_FLUSH);
    }
};
template<class T> struct ComPtr {
    std::unique_ptr<T> data;
    T* operator->() { return data.get(); }
    explicit operator bool() const { return data != nullptr; }
    void Reset() { data.reset(); }
};
struct Token {
    Token* Get() { return this; }
    Token* operator->() { return this; }
    void End() { ++q.end; }
    HRESULT GetData(void* p, unsigned n, unsigned flags) {
        assert(!p && !n && (flags == 0 || flags == D3D10_ASYNC_GETDATA_DONOTFLUSH));
        return q.Get(flags == 0);
    }
};
struct Device {
    HRESULT CreateQuery(unsigned type, ComPtr<IDirect3DQuery9>* out) {
        assert(type == D3DQUERYTYPE_EVENT && !out->data);
        if (q.failMake) return ERROR_LOST;
        ++created;
        out->data = std::make_unique<IDirect3DQuery9>();
        return S_OK;
    }
    void End(Token*) { ++q.end; }
    HRESULT GetData(Token*, void* p, unsigned n, unsigned flags) {
        assert(!p && !n && (flags == 0 || flags == D3D11_ASYNC_GETDATA_DONOTFLUSH));
        return q.Get(flags == 0);
    }
} game;
using IDirect3DDevice9 = Device;
@COPY@
using namespace dx9wire;
namespace old {
@OLD@
}
namespace next {
@NEXT@
}
struct Stats { uint64_t polls = 0, permissions = 0, creates = 0, copyCalls = 0; };
template<class Stage> Stats exercise() {
    Stage st;
    Stats s;
    const auto frame = [&](unsigned api) {
        switch (api) {
        case 0: return st.Wait9(&game);
        case 1: return st.Wait10();
        case 2: return st.Wait11();
        default: {
            ++q.end;
            const HRESULT hr = st.Host();
            if (q.minPermissions > GpuWaitMs) assert(hr == S_FALSE);
            else assert(hr == q.status);
            return hr == S_OK;
        }
        }
    };
    created = 0;
    for (unsigned i = 0; i < 100000; ++i) {
        for (unsigned api = 0; api < 4; ++api) {
            q = {};
            q.ready = i % 32;
            assert(frame(api));
            assert(q.calls == q.ready + 1 && q.pauses == q.ready && q.ticks == q.ready + 1);
            s.polls += q.calls;
            s.permissions += q.permissions;
        }
    }
    s.creates = created;
    st.Release();
    assert(live == 0);
    for (unsigned api = 0; api < 4; ++api) {
        for (int refuse : {ERROR_LOST, 2}) {
            q = {};
            q.ready = 7;
            q.status = refuse;
            assert(!frame(api) && q.calls == 8 && q.pauses == 7 && !live);
        }
        q = {};
        q.minPermissions = 3;
        assert(frame(api) && q.calls <= 17 && q.permissions == 3);
        q = {};
        q.minPermissions = GpuWaitMs + 1;
        assert(!frame(api) && q.calls == GpuWaitMs && q.ticks == GpuWaitMs + 1 && !live);
        q = {};
        q.ready = GpuWaitMs - 1;
        assert(frame(api) && q.calls == GpuWaitMs && q.ticks == GpuWaitMs);
        st.Release();
        assert(!live);
    }
    q = {};
    q.failMake = true;
    assert(!frame(0) && !live && q.calls == 0);
    q = {};
    assert(frame(0));
    q = {};
    q.failIssue = true;
    assert(!frame(0) && !live && q.calls == 0);
    for (int i = 0; i < 4096; ++i) {
        q = {};
        assert(frame(0) && live <= 1);
        st.Release();
        assert(!live);
    }
    for (unsigned w : {1, 13, 320, 1705, 1920, 2560, 3840})
    for (unsigned pad : {0, 4, 16, 128, 256}) {
        st.width = w;
        st.height = w == 3840 ? 2160 : 37;
        const unsigned row = 4*w, pitch = row+pad;
        std::vector<BYTE> src(st.height*pitch, 0x71), dst(st.height*row+32);
        for (unsigned y = 0; y < st.height; ++y)
            for (unsigned x = 0; x < row; ++x)
                src[y*pitch+x] = BYTE(y*17+x*19);
        for (auto nine : {true, false}) {
            std::fill(dst.begin(), dst.end(), 0xcd);
            st.view = dst.data()+16;
            copies = 0;
            if (nine) assert(st.Store9({src.data(), int(pitch)}));
            else st.Store(src.data(), pitch);
            for (unsigned x = 0; x < 16; ++x) assert(dst[x] == 0xcd && dst[dst.size()-x-1] == 0xcd);
            for (unsigned y = 0; y < st.height; ++y)
                assert(std::memcmp(src.data()+y*pitch, dst.data()+16+y*row, row) == 0);
            if (pad) assert(copies == st.height);
            if (!pad && w == 3840) s.copyCalls += copies;
            st.view = nullptr;
        }
    }
    return s;
}
int main() {
    next::Stage stage;
    stage.width=2;
    stage.height=1;
    stage.Release();
    assert(stage.route==next::Stage::Route::Staged && !stage.early && !stage.overlap);
    stage.width=2;
    assert(!stage.Store9({nullptr, 8}));
    assert(!stage.Store9({"12345678", 7}));
    const Stats a = exercise<old::Stage>(), b = exercise<next::Stage>();
    std::printf("400000 GPU-copy waits (CPU model), polls %llu/%llu, flush-permitted %llu/%llu, D3D9 query creations "
                "%llu/%llu, 2 packed 4K copies %llu/%llu calls\n",
                (unsigned long long)a.polls, (unsigned long long)b.polls,
                (unsigned long long)a.permissions, (unsigned long long)b.permissions,
                (unsigned long long)a.creates, (unsigned long long)b.creates,
                (unsigned long long)a.copyCalls, (unsigned long long)b.copyCalls);
    std::fflush(stdout);
    assert(a.polls == b.polls && a.permissions == a.polls && b.permissions == 1000000);
    assert(a.creates == 100000 && b.creates == 1 && a.copyCalls == 4320 && b.copyCalls == 2);
    std::puts("PASS bridge213: readiness, retry, loss, deadline, 4096 releases and 70 packed/padded copies");
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baseline', type=Path)
    args = ap.parse_args()
    old = {}
    for name, sha in PINS.items():
        path = DIR / name
        raw = ((args.baseline / path).read_bytes() if args.baseline else
               subprocess.check_output(['git', 'show', BASE + ':' + str(path)], cwd=ROOT)).replace(b'\r\n', b'\n')
        assert hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest() == sha
        old[name] = raw.decode()
    current = {name: (ROOT / DIR / name).read_text() for name in PINS}
    header = ROOT / DIR / 'GpuCopy213.h'
    helper = ''
    if header.exists():
        assert all('#include "GpuCopy213.h"' in text for text in current.values())
        helper = header.read_text().replace('#pragma once', '').replace('#include "dx9_wire.h"', '')
    def instrument(body):
        return body.replace('std::memcpy(', 'CountedCopy(')

    cpp = CPP.replace('@OLD@', instrument(methods(old))).replace('@NEXT@', instrument(methods(current)))
    cpp = cpp.replace('@COPY@', 'namespace dx9wire {}\n' + instrument(helper))
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'bridge'
        subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', exe],
                       input=cpp, text=True, check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=120)


if __name__ == '__main__':
    main()
