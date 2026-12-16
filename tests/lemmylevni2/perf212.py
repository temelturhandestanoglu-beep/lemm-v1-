"""Replay NR wall-time and existing GPU samples against the production monitor."""
import os
from pathlib import Path
import subprocess
import tempfile


root = Path(__file__).resolve().parents[2] / "OptiScaler"
test = r"""
#include <array>
#include <atomic>
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <new>
#include <string_view>
#include <thread>
#include <type_traits>

static std::atomic<unsigned> allocations = 0;
void* operator new(std::size_t bytes) {
    ++allocations;
    if (auto p = std::malloc(bytes)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

static thread_local unsigned logs = 0;
static thread_local bool failLog = false;
static thread_local std::array<unsigned long long, 36> report;
template<class... T> void capture(std::string_view fmt, T... args) {
    assert(fmt.find("NR perf") != fmt.npos);
    static_assert(sizeof...(T)==report.size());
    report = {static_cast<unsigned long long>(args)...};
    if (++logs && failLog) throw 42;
}

#include <dlssnr/Performance212.h>
using namespace DlssNr::Perf212;
using namespace std::chrono_literals;
static_assert(!std::is_copy_constructible_v<Scope>);
static_assert(std::is_nothrow_destructible_v<Scope>);

void check(Stage stage, unsigned count, unsigned avg, unsigned peak, unsigned slow) {
    auto i = 4*static_cast<unsigned>(stage);
    assert(report.at(i)==count && report.at(i+1)==avg && report.at(i+2)==peak && report.at(i+3)==slow);
}
void replay() {
    const auto start = Clock::time_point{};
    Poll(start);
    for (unsigned i=0; i<100000; ++i) {
        auto t=start+i*100us;
        Poll(t);
        Scope bridge(Stage::Bridge,t);
        Scope record(Stage::Record,t);
        record.Stop(t+32us);
        record.Stop(t+400ms);
        bridge.Stop(t+(i==14 ? 50100us : 100us));
        Gpu(i==1000 ? 12.5 : 1.75);
    }
    Scope lock(Stage::Lock,start);
    lock.Stop(start+2ms);
    Scope alloc(Stage::Allocate,start);
    alloc.Stop(start+1ms);
    Scope model(Stage::Model,start);
    model.Stop(start+95ms);
    Scope wait(Stage::Wait,start);
    wait.Stop(start+15001us);
    Scope present(Stage::Present,start);
    present.Stop(start+16ms);
    try {
        Scope dispatch(Stage::Dispatch);
        throw 17;
    } catch (int) {}
    Gpu(-1);
    Gpu(0);
    Gpu(std::numeric_limits<double>::quiet_NaN());
    Gpu(std::numeric_limits<double>::infinity());
    Gpu(1e50);
    Poll(start+15s-1us);
    assert(logs==0);
    Poll(start+15s);
    assert(logs==1);
    check(Stage::Bridge,100000,100,50100,1);
    check(Stage::Record,100000,32,32,0);
    check(Stage::Present,1,16000,16000,1);
    check(Stage::Wait,1,15001,15001,1);
    check(Stage::Lock,1,2000,2000,1);
    check(Stage::Allocate,1,1000,1000,0);
    check(Stage::Model,1,95000,95000,1);
    check(Stage::Gpu,100000,1750,12500,1);
    assert(report[4*static_cast<unsigned>(Stage::Dispatch)]==1);
    // A menu status read or a guides-only visit must not start a stream of NR summaries.
    Scope idleLock(Stage::Lock,start+16s);
    idleLock.Stop(start+16s+2us);
    Scope disabled(Stage::Count,start+17s);
    disabled.Stop(start+17s+2ms);
    Poll(start+30s);
    assert(logs==1);
    // An unavailable logger must not break a game call or cause a log retry loop.
    failLog=true;
    Gpu(8);
    Poll(start+45s);
    assert(logs==2);
    failLog=false;
    Gpu(8);
    Poll(start+45s);
    assert(logs==2);
    Poll(start+60s);
    assert(logs==3);
    check(Stage::Gpu,1,8000,8000,1);
    check(Stage::Bridge,0,0,0,0);
    check(Stage::Lock,0,0,0,0);
}
int main() {
    const auto before=allocations.load();
    replay();
    assert(before==allocations);
    std::thread a(replay), b(replay);
    a.join(); b.join();
    assert(logs==3);
    std::cout<<"NR perf: 100000 calls per thread, 3 threads, no monitor heap allocations, "
                "1 summary per 15s of activity, CPU/GPU peaks and logger failure passed\n";
}
"""

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path / "Logger.h").write_text("#define LOG_INFO(...) capture(__VA_ARGS__)\n")
    target = path / "perf"
    args = [os.getenv("CXX", "g++"), "-std=c++20", "-pthread", "-O2", "-Wall", "-Wextra", "-Werror",
            "-Wno-mismatched-new-delete", "-I", tmp, "-I", str(root), "-x", "c++", "-", "-o", str(target)]
    if os.getenv("SANITIZE") == "1":
        args.extend(["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
    subprocess.run(args, input=test.encode(), check=True)
    subprocess.run([str(target)], check=True)

for file, stages in (("dlssnr/amd/AmdBridge.cpp", ["Bridge", "Record", "Lock"]),
                     ("dlssnr/amd/PresentExperimental.h", ["Present", "Wait", "Lock", "Record", "Allocate"]),
                     ("shaders/dlssnr/DlssNr_Dx12.cpp", ["Dispatch", "Lock", "Model", "Allocate"])):
    source = (root / file).read_text(encoding="utf-8-sig")
    assert "Perf212::Poll()" in source and "Perf212::Gpu(" in source, file
    for stage in stages:
        assert f"Perf212::Stage::{stage}" in source, (file, stage)
