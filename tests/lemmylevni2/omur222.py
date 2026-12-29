"""Repeat the production CPU lifetime probes in new processes. No GPU, no wall-clock game claims."""
import argparse
import csv
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

here = Path(__file__).resolve().parent
opti = here.parents[1] / "OptiScaler"
flags = ["g++", "-std=c++20", "-O2", "-no-pie", "-Wall", "-Wextra", "-Werror", "-pthread",
         "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(opti)]


def cache_probe():
    # Trial.finish advances both fake timelines and retires each real buffer generation.
    body = runpy.run_path(str(here / "cronos216.py"))["cpp"].split("// Independent simulation.")[0]
    return body + r"""
int main(int argc, char** argv) {
    assert(argc==2);
    unsigned seed=std::stoul(argv[1]);
    for (unsigned width:{1920,2560,3840}) {
        unsigned height=width*9/16;
        for (unsigned mode=0;mode<3;mode++) {
            auto A=shape(10,width,height);
            auto B=shape(26,width,height);
            Trial t(A);
            uint64_t peak=0, initial=0;
            int livePeak=0, baseline=0;
            auto live=[&](){
                int n=0;
                for(auto& r:t.resources){assert(r->refs<=1);n+=r->refs;}
                return n;
            };
            for (int i=0; i<=100; ++i) {
                // Format only, resolution plus format, or budget pressure on the same path.
                if(mode==1)B=shape(26,2240,1344);
                if(mode==2)t.s.vram.used=14800*MiB;
                seed=1664525*seed+1013904223;
                now+=1+seed%1000;
                t.change(B);
                peak=std::max<uint64_t>(peak,t.s.floatCache.residentBytes);
                livePeak=std::max(livePeak,live());
                now+=1+seed%1000;
                t.change(A);
                auto bytes=t.s.floatCache.residentBytes;
                if(!i){initial=bytes;baseline=live();}
                assert(t.s.buried.empty() && t.s.graveyard.empty());
                assert(live()==baseline && bytes==initial && live()<=13);
                peak=std::max<uint64_t>(peak,bytes);
                livePeak=std::max(livePeak,live());
            }
            std::printf("%u %u %llu %llu %llu %d %d %d\n",width,mode,
                        (unsigned long long)initial,(unsigned long long)peak,
                        (unsigned long long)t.s.floatCache.residentBytes,baseline,livePeak,live());
            // Trial's destructor separately checks zero references, including the active set.
        }
    }
}
"""


def bridge_probe():
    # The original regression runs first. Reuse its stubs plus real Vulkan retirement code.
    suite = runpy.run_path(str(here / "bridge221.py"))
    prefix = suite["cpp"].split("int main(){")[0]
    dx = suite["dx"]
    start = dx.index("bool Finished()", dx.index("struct Pending"))
    finished = dx[start:dx.index("~Pending()", start)]
    return prefix + r"""
struct Held {
    struct Ref { Fence* p; Fence* Get(){return p;} Fence* operator->(){return p;} } fence;
    struct Owner { Queue* Get(){return &q;} Queue q; explicit operator bool(){return true;} } queue;
    UINT64 target;
    bool missing;
    ~Held(){++freed;}
    """ + finished + r"""
};
int main(int argc, char** argv){
    assert(argc==2);
    unsigned seed=std::stoul(argv[1]);
    Fence f;
    ContextData<IFeature_Vk> ctx;
    for(int group=0;group<100;group++) {
        s={};
        const unsigned delayed=1+(++seed%16);
        for(unsigned i=0;i<delayed;i++)
            BridgeWait221::Poll(new Held{{&f},{},2,true});
        auto& b=*ctx.pendingBridges.emplace_back(std::make_unique<IFeature_Vk>());
        b.Dx12Fence=&f; b._frameCount=2; counters[0]=4; counters[1]=6;
        const int before=freed;
        for(int i=0;i<100;i++){
            DeferredRelease::tick();
            assert(DeferredRelease::work.size()==delayed && freed==before);
            assert(!FeatureProvider_Vk::CanSwitch(ctx,1) && ctx.pendingBridges.size()==1);
        }
        s.done=2;
        DeferredRelease::tick();
        assert(DeferredRelease::work.empty() && freed==before+(int)delayed);
        assert(!FeatureProvider_Vk::CanSwitch(ctx,1));
        counters[1]=7;
        idleStatus=-1;
        assert(!FeatureProvider_Vk::CanSwitch(ctx,1));
        idleStatus=0;
        assert(FeatureProvider_Vk::CanSwitch(ctx,1) && ctx.pendingBridges.empty());
    }
    assert(idleCalls==200);
    std::printf("%d\n",freed);
}
"""


def main(out):
    if not __debug__:
        raise ValueError("Assertions required")
    os.environ.update(ASAN_OPTIONS="detect_leaks=1:halt_on_error=1", UBSAN_OPTIONS="halt_on_error=1", SANITIZE="1")
    with tempfile.TemporaryDirectory() as td, out.open("x", encoding="utf8", newline="") as f:
        csvout = csv.writer(f)
        csvout.writerow("probe seed pid seconds exit cases evidence".split())
        for name, source in (("soak", here.parent / "soak220.cpp"), ("cache", cache_probe), ("bridge", bridge_probe)):
            exe = Path(td) / name
            cmd = flags + ["-o", str(exe)]
            if isinstance(source, Path):
                subprocess.run(cmd + [str(source)], check=True, timeout=180)
            else:
                subprocess.run(cmd + ["-x", "c++", "-"], input=source(), text=True, check=True, timeout=180)
            for seed in range(1, 21):
                start = time.monotonic()
                with subprocess.Popen([exe, str(seed)], stdout=subprocess.PIPE, text=True) as proc:
                    try:
                        log, _ = proc.communicate(timeout=60)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                        csvout.writerow([name, seed, proc.pid, time.monotonic()-start, 124, 0, "timeout"])
                        raise
                lines = log.strip().splitlines()
                csvout.writerow([name, seed, proc.pid, round(time.monotonic()-start, 6),
                                 proc.returncode, len(lines), " | ".join(lines)])
                f.flush()
                if proc.returncode or len(lines) != (9 if name == "cache" else 1):
                    raise RuntimeError(f"{name} seed={seed} exit={proc.returncode}")
                if name == "soak" and "864000 simulated" not in log:
                    raise ValueError("incomplete soak")
                if name == "bridge" and not (100 <= int(log) <= 1600):
                    raise ValueError("release count")
                if name == "cache" and any(len(list(map(int, row.split()))) != 8 for row in lines):
                    raise ValueError("cache evidence")
            print(name, "20 processes completed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    main(parser.parse_args().csv)
