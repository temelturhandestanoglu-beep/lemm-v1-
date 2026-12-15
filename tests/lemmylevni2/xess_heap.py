"""Exercise the real XeSS heap allocation and destructor with counting COM doubles."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "OptiScaler"
source = (root / "upscalers/xess/XeSSFeature.cpp").read_text(encoding="utf-8-sig")
macros = (root / "SysUtils.h").read_text(encoding="utf-8-sig")
release = macros[macros.index("#define SAFE_RELEASE(p)"):macros.index("#define SAFE_CLOSE_HANDLE")]
allocation = source[source.index("        if (Config::Instance()->CreateHeaps.value_or_default())"):
                    source.index("        // try to build pipelines with local pipeline object")]
start = source.index("XeSSFeature::~XeSSFeature()")
destructor = source[start:source.index("\n}", start) + 2]

test = r"""
#include <cstdio>
#include <cassert>
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define IID_PPV_ARGS(p) (p)
#define SUCCEEDED(hr) ((hr) >= 0)
using HRESULT = int;
enum { XESS_RESULT_SUCCESS, D3D12_HEAP_TYPE_DEFAULT, D3D12_CPU_PAGE_PROPERTY_UNKNOWN,
       D3D12_MEMORY_POOL_UNKNOWN, D3D12_HEAP_FLAG_ALLOW_ONLY_BUFFERS,
       D3D12_HEAP_FLAG_ALLOW_ONLY_NON_RT_DS_TEXTURES };
struct CD3DX12_HEAP_DESC { CD3DX12_HEAP_DESC(int,int,int,int) {} };
struct D3D12_HEAP_DESC { int size; int props[5]; int alignment; int flags; };
struct xess_properties_t { int tempBufferHeapSize = 16, tempTextureHeapSize = 32; };
struct ScopedSkipHeapCapture { ~ScopedSkipHeapCapture() {} };
struct Config {
    struct Option {
        bool enabled;
        bool value_or_default() const { return enabled; }
        void operator=(bool b) { enabled = b; }
    } CreateHeaps;
    static Config* Instance() { static Config c; return &c; }
};
struct State {
    bool isShuttingDown = false;
    static State& Instance() { static State s; return s; }
};
struct XeSSProxy {
    static inline bool props;
    static inline int destroys;
    static auto GetProperties() {
        return [](int*, int*, xess_properties_t*) { return props ? XESS_RESULT_SUCCESS : -1; };
    }
    static auto DestroyContext() { return [](int*) { ++destroys; }; }
};
// Stay allocated on Release so the old double release can be counted deterministically.
struct Heap {
    int releases = 0;
    void Release() { ++releases; }
};
struct Device {
    bool bufferOK, textureOK;
    int calls = 0;
    Heap buffer {}, texture {};
    HRESULT CreateHeap(CD3DX12_HEAP_DESC*, Heap** p) {
        ++calls;
        *p = bufferOK ? &buffer : nullptr;
        return bufferOK ? 0 : -1;
    }
    HRESULT CreateHeap(D3D12_HEAP_DESC*, Heap** p) {
        ++calls;
        *p = textureOK ? &texture : nullptr;
        return textureOK ? 0 : -1;
    }
};
@RELEASE@
struct XeSSFeature {
    struct Params {
        int outputResolution = 1, bufferHeapOffset = -1, textureHeapOffset = -1;
        Heap *pTempBufferHeap = nullptr, *pTempTextureHeap = nullptr;
    } xessParams;
    int token = 0;
    int* _xessContext = &token;
    Heap *_localBufferHeap = nullptr, *_localTextureHeap = nullptr, *_localPipeline = nullptr;
    ~XeSSFeature();
    void allocate(Device* device) {
        int ret;
@ALLOC@
    }
};
@DTOR@
int main() {
    int failures = 0, stale = 0, duplicate = 0, count = 0;
    for (int i = 0; i < 10000; ++i) {
        for (int scenario = 0; scenario < 6; ++scenario) {
            const bool enabled = scenario != 0, props = scenario != 1;
            Device device { bool(scenario & 1), bool(scenario & 2) };
            Config::Instance()->CreateHeaps = enabled;
            XeSSProxy::props = props;
            const bool first = enabled && props && device.bufferOK;
            const bool both = first && device.textureOK;
            const int before = XeSSProxy::destroys;
            {
                XeSSFeature feature;
                feature.allocate(&device);
                const auto& p = feature.xessParams;
                assert(device.calls == (enabled && props ? 1 + int(first) : 0));
                assert(p.pTempBufferHeap == (both ? &device.buffer : nullptr));
                assert(p.pTempTextureHeap == (both ? &device.texture : nullptr));
                assert(device.buffer.releases == int(first && !both));
                if (!both && (feature._localBufferHeap || feature._localTextureHeap)) ++stale;
            }
            assert(XeSSProxy::destroys == before + 1);
            if (device.buffer.releases > 1 || device.texture.releases > 1) ++duplicate;
            if (device.buffer.releases != int(first) || device.texture.releases != int(both)) ++failures;
            ++count;
        }
    }
    std::printf("XeSS heap cases=%d stale=%d duplicate_releases=%d incorrect_counts=%d\n",
                count, stale, duplicate, failures);
    return (stale || duplicate || failures) ? 1 : 0;
}
"""
test = test.replace("@RELEASE@", release).replace("@ALLOC@", allocation).replace("@DTOR@", destructor)
with tempfile.TemporaryDirectory() as tmp:
    binary = Path(tmp) / "xess_heap"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-O1", "-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    "-x", "c++", "-", "-o", str(binary)], input=test, text=True, check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
