#!/usr/bin/env python3
"""Compile actual OwnedMutex methods against a safe unlock spy and real mutex.

The spy records prohibited foreign unlocks without invoking C++ undefined
behaviour in the red baseline. The native build runs only legal lock sequences.
No Windows/GPU timing or game stability is measured.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HEADER = r'''
#include <atomic>
#include <cstdint>
#include <shared_mutex>
#include <thread>
#include <mutex>
#include <stdexcept>
#include <type_traits>
#include <iostream>
#include <string>
#include <vector>
#include <condition_variable>
#define LOG_WARN(...) ((void)0)
void Check(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }
struct MutexSpy {
    std::mutex gate;
    bool locked = false;
    std::thread::id thread;
    static inline std::atomic<unsigned> unlockCalls{0}, foreignUnlocks{0}, tryCalls{0};
    void lock() {
        std::lock_guard guard(gate);
        Check(!locked,"spy contention must use try_lock");
        locked=true; thread=std::this_thread::get_id();
    }
    bool try_lock() {
        std::lock_guard guard(gate); ++tryCalls;
        if (locked) return false;
        locked=true; thread=std::this_thread::get_id(); return true;
    }
    void unlock() {
        std::lock_guard guard(gate); ++unlockCalls;
        if (!locked || thread != std::this_thread::get_id()) {
            ++foreignUnlocks; return; // Never unlock a real mutex from a foreign thread.
        }
        locked=false; thread={};
    }
};
// @production@
int main(int argc,char** argv) { try {
    Check(argc==2,"one case required"); const std::string test=argv[1];
    OwnedMutex mutex;
    if(test=="foreign-same-label" || test=="foreign-different-label" || test=="try-foreign-same-label") {
        if(test=="try-foreign-same-label") Check(mutex.try_lock(4),"initial try_lock failed");
        else mutex.lock(4);
        std::thread other([&]{mutex.unlockThis(test=="foreign-different-label"?5:4);});other.join();
        Check(MutexSpy::unlockCalls==0,"foreign unlock reached underlying mutex");
        Check(mutex.getOwner()==4,"foreign unlock changed operation ownership");
        mutex.unlockThis(4);
        Check(MutexSpy::unlockCalls==1 && MutexSpy::foreignUnlocks==0,"owner release did not remain valid");
    } else if(test=="wrong-label") {
        mutex.lock(4);mutex.unlockThis(5);
        Check(MutexSpy::unlockCalls==0 && mutex.getOwner()==4,"wrong label released lock");
        mutex.unlockThis(4);Check(MutexSpy::unlockCalls==1,"correct label cannot release");
    } else if(test=="empty-unlock") {
        mutex.unlockThis(4);Check(MutexSpy::unlockCalls==0,"unowned unlock forwarded");
    } else if(test=="same-thread-try-reentry") {
        mutex.lock(4);Check(!mutex.try_lock(5),"same thread acquired recursively");
        Check(MutexSpy::tryCalls==0,"same thread reached nonrecursive native try_lock");
        Check(mutex.getOwner()==4,"failed try_lock altered label");mutex.unlockThis(4);
    } else if(test=="foreign-try") {
        mutex.lock(4); bool acquired=true;
        std::thread other([&]{acquired=mutex.try_lock(4);}); other.join();
        Check(!acquired && mutex.getOwner()==4,"contender stole operation label");mutex.unlockThis(4);
    } else if(test=="guard-not-copyable") {
        Check(!std::is_copy_constructible_v<OwnedLockGuard>,"OwnedLockGuard is copyable: two destructors could release once-owned lock");
        Check(!std::is_move_constructible_v<OwnedLockGuard>,"blocking guard can move to another owner");
        Check(!std::is_copy_constructible_v<OwnedTryLockGuard>,"try guard is copyable");
    } else if(test=="scope-exception") {
        try {OwnedLockGuard guard(mutex,6);throw 42;}catch(int){}
        Check(mutex.getOwner()==0 && MutexSpy::unlockCalls==1,"exception scope failed to release");
    } else if(test=="try-guard-refusal") {
        OwnedLockGuard held(mutex,4);
        {OwnedTryLockGuard refused(mutex,5);Check(!refused,"reentry accepted");}
        Check(mutex.getOwner()==4 && MutexSpy::unlockCalls==0,"refused guard released someone else's ownership");
    } else if(test=="native-contention") {
        std::atomic<unsigned> entries{0}; unsigned protectedCounter=0;
        std::vector<std::thread> workers;
        for(int t=0;t<4;++t)workers.emplace_back([&]{
            for(unsigned n=0;n<5000;++n) {
                OwnedLockGuard guard(mutex,4);
                Check(entries.fetch_add(1)==0,"overlapping critical sections");
                ++protectedCounter;
                Check(mutex.getOwner()==4,"operation label lost while owned");
                Check(entries.fetch_sub(1)==1,"critical section ownership mismatch");
            }
        });
        for(auto& worker:workers)worker.join();
        Check(protectedCounter==20000 && mutex.getOwner()==0,"lost work or retained owner");
    } else if(test=="native-try-handoff") {
        mutex.lock(4); bool refused=false;
        std::thread other([&]{refused=!mutex.try_lock(4);});other.join();
        Check(refused,"native foreign try acquired held lock");mutex.unlockThis(4);
        bool acquired=false;
        std::thread next([&]{for(unsigned i=0;i<1000 && !acquired;++i)acquired=mutex.try_lock(5);if(acquired)mutex.unlockThis(5);});next.join();
        Check(acquired && mutex.getOwner()==0,"native try ownership handoff failed");
    } else Check(false,"unknown case");
    std::cout<<"PASS "<<test<<'\n';return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;} }
'''

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    raw=(args.repo/'OptiScaler/OwnedMutex.h').read_text()
    production=raw[raw.index('class OwnedMutex'):]
    results={'production_sha256':hashlib.sha256(raw.encode()).hexdigest(),'scope':'CPU methods; native shared_mutex for legal contention; spy boundary for unsafe baseline release','cases':[],'builds':[]}
    groups={'spy':['foreign-same-label','foreign-different-label','try-foreign-same-label','wrong-label','empty-unlock','same-thread-try-reentry','foreign-try','guard-not-copyable','scope-exception','try-guard-refusal'],'native':['native-contention','native-try-handoff']}
    for mode,cases in groups.items():
        body=production.replace('std::shared_mutex mtx;','MutexSpy mtx;') if mode=='spy' else production
        source=args.out/(mode+'.cpp');source.write_text(HEADER.replace('// @production@',body));exe=args.out/mode
        cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread',str(source),'-o',str(exe)]
        build=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        results['builds'].append({'mode':mode,'command':cmd,'exit_code':build.returncode,'output':build.stdout})
        if build.returncode:print(build.stdout)
        else:
            for case in cases:
                run=subprocess.run([str(exe),case],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
                results['cases'].append({'case':case,'mode':mode,'exit_code':run.returncode,'output':run.stdout});print(case,run.returncode,run.stdout.strip())
    (args.out/'results.json').write_text(json.dumps(results,indent=2))
    return int(any(b['exit_code'] for b in results['builds']) or any(c['exit_code'] for c in results['cases']))
if __name__=='__main__':raise SystemExit(main())
