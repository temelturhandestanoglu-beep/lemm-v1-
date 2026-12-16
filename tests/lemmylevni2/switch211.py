"""Test the production NR switch and hot skip path, without a device."""
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[2]
source = (root / "OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp").read_text(encoding="utf-8")
body = source[source.index("void ReportSkipOnce("):].split("\n}", 1)[0] + "\n}"
header = root / "OptiScaler/dlssnr/NrActivity.h"
test = r"""
#include <atomic>
#include <new>
#include <cassert>
#include <cstdlib>
#include <set>
#include <string>
#include <iostream>
#include <thread>
#include <vector>
std::atomic<unsigned> writes = 0;
std::atomic<unsigned> allocations = 0;
void* operator new(std::size_t bytes) {
    ++allocations;
    if (auto p = std::malloc(bytes)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
#define LOG_INFO(...) (++writes)
""" + ('#include "NrActivity.h"\n' if header.exists() else '') + body + r"""
int main() {
    const char* reason = "AMD neural: this NR runtime runs before Super Resolution only";
    ReportSkipOnce(reason);
    unsigned before = allocations;
    for (unsigned i=0; i<500000; ++i) ReportSkipOnce(reason);
    unsigned repeatAllocations = allocations-before;
    std::cout << "500000 repeated seam skips: " << repeatAllocations << " allocations" << std::endl;
    assert(writes==1 && repeatAllocations==0);
#ifdef TEST_SWITCH
    using namespace DlssNr::Activity;
    SwitchWindow window;
    assert(!window.Resume() && !window.Output());
    std::atomic<unsigned> starts=0;
    std::vector<std::thread> ts;
    for (unsigned j=0; j<8; ++j)
        ts.emplace_back([&,j] {
            for (int i=0; i<20000; ++i) {
                if (window.Off(j%2==0)) ++starts;
                ReportSkipOnce(j%2 ? "no depth" : "no list");
            }
        });
    for (auto& t : ts) t.join();
    assert(starts==1 && writes==3 && !window.Output());
    auto counts=window.Resume();
    assert(counts && counts.pre==80000 && counts.post==80000);
    assert(!window.Resume() && window.Waiting() && window.Output() && !window.Output());
    for (int i=0; i<100000; ++i) {
        assert(window.Off(true) && !window.Off(false));
        counts=window.Resume();
        assert(counts.pre==1 && counts.post==1);
        assert(window.Off(false)); // disabled again before any usable result
        assert(!window.Output() && !window.Waiting());
        counts=window.Resume();
        assert(counts.post==1 && counts.pre==0 && window.Output());
    }
    std::cout<<"switch: concurrent calls, 200000 recoveries including immediate reversal passed\n";
#endif
}
"""
with tempfile.TemporaryDirectory() as folder:
    path = pathlib.Path(folder) / "switch.cpp"
    path.write_text(test, encoding="utf-8")
    flags = ["-DTEST_SWITCH"] if header.exists() else []
    subprocess.run(["g++","-std=c++20","-pthread","-O2","-Wall","-Wextra","-Werror","-Wno-mismatched-new-delete",
                    "-I",str(header.parent),*flags,str(path),"-o",str(path.with_suffix(""))],check=True)
    subprocess.run([str(path.with_suffix(""))],check=True)
assert header.exists()
assert "switchWindow.Resume()" in source and "switchWindow.Off(beforeUpscale)" in source
assert "switchWindow.Waiting() && DlssNr::AmdBridge::HasReplacement(params)" in source
assert source.count("switchWindow.Output()")==2
assert "NR switch: source=shortcut" in (root/"OptiScaler/menu/menu_common.cpp").read_text(encoding="utf-8")
assert (root/"OptiScaler/dlssnr/DlssNr_Menu.cpp").read_text(encoding="utf-8").count("NR switch: source=menu")==2
