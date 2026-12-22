"""Exercise the actual Release scope and OwnedMutex implementation on a CPU."""
from pathlib import Path
import os
import subprocess
import tempfile


def run_release(main):
    opti = Path(__file__).resolve().parents[1] / "OptiScaler"
    cpp = (opti / "wrapped/wrapped_swapchain.cpp").read_text(encoding="utf-8-sig")
    header = (opti / "wrapped/wrapped_swapchain.h").read_text(encoding="utf-8-sig")
    mutex = (opti / "OwnedMutex.h").read_text(encoding="utf-8-sig")
    assert "#define USE_LOCAL_MUTEX" in header and "OwnedMutex _localMutex;" in header
    start = cpp.index("ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::Release()")
    method = cpp[start:cpp.index("\n}", start) + 2]
    # The GPU diagnostics and fence code require Windows. Keep the actual
    # reference, teardown, state, lock and object lifetime code on both sides.
    method = (method[:method.index("        // What keeps a released swapchain")] +
              method[method.index("        auto refCount = _foreignOwner"):])
    prelude = r"""
#include <cassert>
#include <cstdint>
#include <string>
#define USE_LOCAL_MUTEX
#define STDMETHODCALLTYPE
#define LOG_TRACE(...)
#define LOG_WARN(...)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
using ULONG = unsigned;
ULONG InterlockedDecrement(ULONG* x) { return --*x; }
"""
    fixtures = r"""
struct Chain {
    unsigned releases = 0;
    unsigned Release() { ++releases; return 0; }
};
struct Generator {
    OwnedMutex Mutex;
    void* SwapchainContext() { return nullptr; }
    void Deactivate() {}
    void ReleaseSwapchain(int) {}
};
struct State {
    Chain *currentSwapchain{}, *currentRealSwapchain{}, *currentWrappedSwapchain{}, *currentFGSwapchain{};
    Generator* currentFG{};
    static State& Instance() { static State state; return state; }
};
void BufferReferences(Chain*, std::string&) {}
void CleanupMenu(Chain*, int) {}
int destroyed = 0;
struct WrappedIDXGISwapChain4 : Chain {
    ULONG _refcount = 2;
    int _handle = 1;
    OwnedMutex _localMutex;
    Chain *_real, *_foreignOwner;
    WrappedIDXGISwapChain4(Chain* real, Chain* foreign) : _real(real), _foreignOwner(foreign) {}
    ~WrappedIDXGISwapChain4() { ++destroyed; }
    ULONG Release();
};
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "release"
        code = prelude + mutex[mutex.index("#include <atomic>"):] + fixtures + method + main
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-g", "-O1", "-fno-omit-frame-pointer",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-pthread", "-no-pie",
                        "-x", "c++", "-", "-o", exe], input=code, text=True, check=True)
        subprocess.run([exe], check=True, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})


if __name__ == "__main__":
    run_release(r"""
int main() {
    for (int i = 0; i < 2048; ++i) {
        Chain real, foreign;
        auto* p = new WrappedIDXGISwapChain4(&real, i % 2 ? &foreign : nullptr);
        assert(p->Release() == 1 && destroyed == i);
        assert(real.releases == 0 && foreign.releases == 0);
        assert(p->Release() == 0 && destroyed == i + 1);
        assert(real.releases == (i % 2 == 0) && foreign.releases == (i % 2 != 0));
    }
}
""")
    print("PASS 2048 DXGI wrapper lifetimes, ASan/UBSan")
