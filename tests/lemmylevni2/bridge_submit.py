#!/usr/bin/env python3
"""Check 100k real ExecuteBatch traces with simulated queues. --bench prints CPU-only timings; no speed gate."""
import argparse
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

BASE = 'ed962934148018c21f9771b69a51f67b641fc7a6'
BRIDGE = 'OptiScaler/dlssnr/amd/AmdBridge.cpp'
TRACKER = 'OptiScaler/dlssnr/amd/AwaitingListTracker.h'
TRACKER_SHA = '0582ce0c9e0b7a16f305562354f94d9f6413393f'
BRIDGE_SHA = '0fa2278c913ac3bb13fff240273633e74a01c25a'


def blob(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()


def section(text, start, stop):
    begin = text.index(start)
    return text[begin:text.index(stop, begin)].rstrip()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--baseline', type=Path, help='local 2.1.8 subset instead of full git history')
    parser.add_argument('--tracker', type=Path, help='reviewed current AwaitingListTracker.h for a partial checkout')
    parser.add_argument('--bench', action='store_true')
    parser.add_argument('--san', action='store_true')
    args = parser.parse_args()
    if args.baseline:
        old = (args.baseline / BRIDGE).read_bytes()
        print('Local baseline subset. Full repository reference scan runs in CI.', flush=True)
    else:
        old = git(args.root, 'show', BASE + ':' + BRIDGE)
        # These objects are private to a single translation unit. Reject even lexical references
        # elsewhere in the pinned full repository, not just the subset used in this harness.
        references = git(args.root, 'grep', '-I', '-l', '-w', '-E', 'observedMutex|observedLists', BASE, '--')
        files = references.decode().splitlines()
        if files != [BASE + ':' + BRIDGE]:
            raise SystemExit('Review unexpected references in base tree: ' + str(files))
        print('PASS: 2.1.8 full-tree search found observation references only in ' + BRIDGE, flush=True)

    first = old.replace(b'\r\n', b'\n')
    tracker = (args.tracker or args.root / TRACKER).read_bytes().replace(b'\r\n', b'\n')
    review = runpy.run_path(str(Path(__file__).with_name('timing_review217.py')))
    # Check both sides of the exact delta. Compile the recovered baseline only with the old bridge.
    original = review['undo'](TRACKER, tracker, review['REVIEW_COMPAT222'][TRACKER])
    if blob(first) != BRIDGE_SHA or blob(original) != TRACKER_SHA:
        raise SystemExit('Unexpected baseline bridge or command-list tracker')
    source = first.decode()
    candidate = (args.root / BRIDGE).read_text(encoding='utf-8')
    if re.search(r'\b(?:observedMutex|observedLists)\b', candidate):
        raise SystemExit('Unexpected legacy observation bookkeeping')
    cpp = CPP
    for impl, code, header in [('old', source, original), ('new', candidate, tracker)]:
        body = section(header.decode(), 'class AwaitingListTracker', '} // namespace DlssNr::AmdBridge')
        cpp = cpp.replace('@' + impl + '_tracker@', body)
        legacy = section(code, 'std::mutex observedMutex;', 'void Message(') if impl == 'old' else ''
        batch = section(code, 'void ExecuteBatch(', 'void STDMETHODCALLTYPE Execute(')
        cpp = cpp.replace('@' + impl + '@', legacy + '\n' + batch)

    flags = ['-O3'] if not args.san else ['-O2', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie']
    if not args.bench:
        flags.append('-DVERIFY')
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / 'test'
        subprocess.run(['g++', '-std=c++20', '-pthread', '-Wall', '-Wextra', '-Werror', *flags,
                        '-x', 'c++', '-', '-o', str(exe)], check=True, input=cpp, text=True, timeout=120)
        subprocess.run([str(exe)], check=True, timeout=120)


CPP = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <barrier>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <mutex>
#include <numeric>
#include <random>
#include <thread>
#include <unordered_set>
#include <vector>
using namespace std;
using UINT = unsigned;
struct ID3D12CommandList;
namespace DlssNr::Submission {
struct ILogicalCommandList {
    ID3D12CommandList* native = nullptr;
    ID3D12CommandList* UnsplitNativeList(){return native;}
    void Release() {}
};
}
struct ID3D12CommandList {
    DlssNr::Submission::ILogicalCommandList proxy{};
    int QueryInterface(int,void** out){if (!proxy.native) return -1; *out=&proxy; return 0;}
};
using ID3D12GraphicsCommandList = ID3D12CommandList;
#define SUCCEEDED(hr) ((hr)>=0)
#define __uuidof(T) 1
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0;
struct ID3D12CommandQueue {
    int Type=0;
    ID3D12CommandQueue GetDesc() const {return *this;}
};
using Q = ID3D12CommandQueue*;
using L = ID3D12CommandList* const*;
using Fn = void(*)(Q,UINT,L);
struct Event {
    char phase; Q q; UINT n; L c;
    bool operator==(const Event&) const =default;
};
thread_local vector<Event> trace;
thread_local bool checking=true;
thread_local uint64_t value=0;
thread_local bool expanded=false, exiting=false;
void emit(char phase,Q q,UINT n,L c) {
    if (checking) trace.push_back({phase,q,n,c});
    value=value*131u+phase+n;
}
struct Host {
    void Submitting(Q q,UINT n,L c){emit('B',q,n,c);}
    void Submitted(Q q,UINT n,L c){emit('A',q,n,c);}
} h;
struct Person {
    void Submitted(Q q,UINT n,L c){emit('P',q,n,c);}
} p;
atomic<Host*> backend{&h};
Person* person=&p;
struct BoilPass {
    bool published=false;
    void Submitted(Q q,UINT n,L c){if(published)emit('F',q,n,c);}
} pass, *boil=&pass;
struct Confirmed {
    void Set(Q q){emit('Q',q,0,nullptr);}
} s_confirmedRenderQueue;
#define LOG_INFO(...) ((void)0)
static void run(Q q,UINT n,L c){emit('R',q,n,c);}
Fn executeOriginal=run;
bool Exiting(){return exiting;}
namespace DlssNr::Submission::Hooks {
    struct BetweenState {Fn fn=nullptr;void* ctx=nullptr;};
    bool ExpandEnabled(){return expanded;}
    void middle(Q q,UINT n,L c){emit('M',q,n,c);}
    BetweenState GetBetween(){return {middle,&h};}
    void ExecuteExpanded(Q q,UINT n,L c,Fn fn,void* ctx,Fn execute){
        emit('X',q,n,c);
        assert(fn==(exiting ? nullptr:middle));
        assert(ctx==(exiting ? nullptr:&h));
        if(fn)fn(q,n,c);
        execute(q,n,c);
    }
}
namespace old_impl {
@old_tracker@
AwaitingListTracker s_awaitingTracker;
@old@
}
namespace new_impl {
@new_tracker@
AwaitingListTracker s_awaitingTracker;
@new@
}
static array<ID3D12CommandList,8192> pool;
static array<ID3D12CommandList*,8192> lists;
void verify(){
    mt19937 gen(219);
    vector<Event> expected,baseline;
    size_t matched=0,proxy=0;
    int trials=0;
    for(int i=0;i<100000;++i){
        ID3D12CommandQueue queue{int(i%3)};
        auto q=i%19 ? &queue: nullptr;
        UINT n=i%103==0 ? 300:gen()%19;
        L c=n? lists.data()+gen()%7300 : nullptr;
        expanded=(i&1); exiting=(i&2); backend=(i&4)?&h:nullptr; person=(i&8)?&p:nullptr;
        auto* t=n?(i&16)? c[n-1] : &pool.back() : &pool.back();
        if(n && i%5==0) c[n-1]->proxy.native=t=&pool[7900];
        bool match=q && !q->Type && n && (t==c[n-1] || c[n-1]->proxy.native==t);
        matched+=match;
        proxy+=match && t!=c[n-1];
        expected.clear();
        auto want=[&](char phase){expected.push_back({phase,q,n,c});};
        if(match)expected.push_back({'Q',q,0,nullptr});
        if(backend)want('B');
        if(expanded){want('X');if(!exiting)want('M');}
        want('R');
        if(backend&&person)want('P');
        if(backend)want('A');
        auto exercise = [&](Fn f, auto& tracker){
            trace.clear();
            tracker.Clear();
            tracker.Add(t);
            tracker.Add(t);
            f(q,n,c);
            assert(trace==expected && tracker.Count()==!match);
            if(f==old_impl::ExecuteBatch)baseline=trace;else assert(trace==baseline);
        };
        exercise(old_impl::ExecuteBatch, old_impl::s_awaitingTracker);
        exercise(new_impl::ExecuteBatch, new_impl::s_awaitingTracker);
        if(n)c[n-1]->proxy.native=nullptr;
        ++trials;
    }
    old_impl::s_awaitingTracker.Clear();
    new_impl::s_awaitingTracker.Clear();
    // Off preserves every baseline event above. When enabled the tracked pass sees precisely
    // the list batch that ran, after person capture and before model retirement.
    ID3D12CommandQueue submitted;
    backend=&h; person=&p; expanded=false; exiting=false; pass.published=true;
    trace.clear();
    new_impl::ExecuteBatch(&submitted,2,lists.data());
    const vector<Event> active{{'B',&submitted,2,lists.data()},{'R',&submitted,2,lists.data()},
        {'P',&submitted,2,lists.data()},{'F',&submitted,2,lists.data()},{'A',&submitted,2,lists.data()}};
    assert(trace == active);
    pass.published=false;
    printf("PASS %d exact event traces, %zu queue confirmations including %zu via proxy\n",trials,matched,proxy);
}
#ifndef VERIFY
using Clock=chrono::steady_clock;
struct Sample {
    double ns;
    uint64_t hash;
};
Sample bench(Fn f, unsigned threads, unsigned size, unsigned mask, unsigned loops) {
    vector<thread> workers;
    array<uint64_t,8> sums{};
    barrier start(threads+1), finish(threads+1);
    for(unsigned th=0;th<threads;++th)
        workers.emplace_back([&,th]{
            checking=false;
            auto base=lists.data()+th*1024;
            ID3D12CommandQueue q{};
            start.arrive_and_wait();
            for(unsigned i=0;i<loops;++i)
                f(&q,size,base+((i*size)&mask));
            sums[th]=value;
            finish.arrive_and_wait();
        });
    auto t=Clock::now();
    start.arrive_and_wait();finish.arrive_and_wait();
    auto elapsed=chrono::duration<double,nano>(Clock::now()-t).count();
    for(auto& w:workers)w.join();
    return {elapsed/(threads*loops),accumulate(sums.begin(),sums.end(),uint64_t(0))};
}
#endif
int main(){
    for(size_t i=0;i<pool.size();++i) lists[i]=&pool[i];
    verify();
#ifndef VERIFY
    backend=&h; person=&p;
    puts("threads lists pool calls/run rounds old_ns/submit new_ns/submit delta_ns paired_checksum");
    for(unsigned threads:{1u,4u})for(unsigned size:{1u,4u})for(unsigned mask:{31u,1023u}) {
        const auto loops=threads>1?25000u:180000u;
        vector<double> x,y,d;
        for(int r=0;r<10;++r) {
            Sample a{},b{};
            auto old=[&](){a=bench(old_impl::ExecuteBatch,threads,size,mask,loops);};
            auto optimized=[&](){b=bench(new_impl::ExecuteBatch,threads,size,mask,loops);};
            if(r%2){optimized();old();}else{old();optimized();}
            assert(a.hash==b.hash && a.hash!=0);
            if(r>0){x.push_back(a.ns);y.push_back(b.ns);d.push_back(a.ns-b.ns);}
        }
        sort(x.begin(),x.end()); sort(y.begin(),y.end());sort(d.begin(),d.end());
        printf("%u %u %u %u %zu %.2f %.2f %.2f PASS\n",threads,size,mask+1,threads*loops,d.size(),x[4],y[4],d[4]);
        fflush(stdout);
    }
#endif
}
"""


if __name__ == '__main__':
    main()
