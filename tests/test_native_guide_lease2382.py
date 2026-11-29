#!/usr/bin/env python3
"""Execute the real native final-image lease and release blocks with OwnedMutex.

Checks the DLSSG preparation-to-Present lease, optional XeFG scope and an
already admitted nonblocking call. No graphics or provider execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    root = args.repo.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    hooks = (root / 'OptiScaler/hooks/FG_Hooks.cpp').read_text()
    mutex = (root / 'OptiScaler/OwnedMutex.h').read_text()
    lease = function(hooks, '    const auto needsNativeGuideLease =')+';\n'+function(hooks, '    if (auto* native=state.currentFG;')
    release = hooks[hooks.index('    frameLock.Release();'):hooks.index('    // End/Sleep')]
    unit = r'''
#include <cstdio>
#include <cstdint>
#include <shared_mutex>
#include <thread>
#include <string>
#define LOG_TRACE(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
// @MUTEX@
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=-14;
struct IFGFeature { OwnedMutex Mutex; };
enum class FGOutput {XeFG,DLSSG,Other};
enum class FGInput {Upscaler,Other};
enum class SwapchainInteropApi {None,Dx11wDx12};
struct Option {bool v=true;bool value_or_default()const{return v;}};
struct Config {Option DlssNrPresent,FGUseMutexForSwapchain;};
namespace DlssNr::Backend {bool requested=false;bool PresentWorkRequested(){return requested;}}
struct State {
 IFGFeature* currentFG=nullptr;void* currentFeature=nullptr;
 FGOutput activeFgOutput=FGOutput::DLSSG;FGInput activeFgInput=FGInput::Upscaler;
 SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
};
unsigned checks=0,failures=0;
void check(bool good,const char* why){++checks;if(!good){++failures;std::fprintf(stderr,"FAIL native guide lease: %s\n",why);}}
int main(){
 for(auto output:{FGOutput::DLSSG,FGOutput::XeFG,FGOutput::Other})
 for(bool enabled:{false,true})for(bool preleased:{false,true})for(bool requested:{false,true}) {
  if(preleased && output!=FGOutput::DLSSG)continue; // Only native DLSSG has the earlier nonblocking admission lease.
  IFGFeature owner,replacement;State state;state.currentFG=&owner;state.activeFgOutput=output;
  Config settings;settings.FGUseMutexForSwapchain.v=enabled;settings.DlssNrPresent.v=requested;
  auto* config=&settings;const bool willPresent=true;
  LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;
  IFGFeature* nativeSourceLease=preleased?&owner:nullptr;
  if(preleased)check(guideLock.TryLock(&owner),"setup nonblocking admission");
  // @LEASE@
  // Native FG still prepares guides when NR is off. DLSSG's safety lease is
  // mandatory there too; XeFG retains its existing optional source lease.
  const bool expected=preleased || output==FGOutput::DLSSG || (requested && output==FGOutput::XeFG && enabled);
  check((nativeSourceLease==&owner)==expected,"guide preparation and Present need the exact admitted DLSSG owner");
  check((guideLock.Owner()==&owner)==expected,"native admission records the lease it actually acquired");
  if(expected){
   bool entered=false;std::thread other([&]{entered=owner.Mutex.try_lock(555);if(entered)owner.Mutex.unlockThis(555);});other.join();
   check(!entered,"a settings/retirement thread cannot enter between guide preparation and native Present");
  }
  state.currentFG=&replacement;
  // @RELEASE@
  check(owner.Mutex.getOwner()==0 && replacement.Mutex.getOwner()==0,"release follows the retained provider instead of a replaced global owner");
 }
 for(int excluded=0;excluded<4;++excluded){
  IFGFeature owner;State state;state.currentFG=&owner;Config settings;auto* config=&settings;
  bool willPresent=excluded!=0;LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;IFGFeature* nativeSourceLease=nullptr;
  if(excluded==1)state.currentFeature=&owner;
  if(excluded==2)state.activeFgInput=FGInput::Other;
  if(excluded==3)state.swapchainInteropApi=SwapchainInteropApi::Dx11wDx12;
  // @LEASE@
  check(!guideLock.Owner()&&!frameLock.Owner()&&!nativeSourceLease,"TEST, upscaler-input and bridge routes retain their own admission");
 }
 std::printf("Native guide lease: %u checks, %u failures; actual CPU mutex and production admission blocks\n",checks,failures);
 return failures?1:0;
}
'''
    # Only the external Present/device boundaries are absent; the actual lock
    # implementation and production admission/release statements execute.
    unit = unit.replace('// @MUTEX@', mutex[mutex.index('class OwnedMutex'):])
    unit = unit.replace('// @LEASE@', lease).replace('// @RELEASE@', release)
    source = out / 'native_guide_lease.cpp'
    source.write_text(unit)
    binary = source.with_suffix('')
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-pthread',
               '-include', str(Path(__file__).resolve().parents[1] / 'OptiScaler/diagnostics/HostProgress.h'),
               '-fsanitize=undefined', '-fno-sanitize-recover=all', str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=20) if build.returncode == 0 else None
    result = build.returncode or (run.returncode if run else 1)
    output = build.stdout + build.stderr + (run.stdout + run.stderr if run else '')
    print(output, end='')
    (out / 'run.log').write_text(run.stdout + run.stderr if run else 'Compilation failed.\n')
    (out / 'results.json').write_text(json.dumps(dict(
        passed=result == 0, compile_exit=build.returncode, run_exit=run.returncode if run else None,
        command=command, gpu_executed=False,
        production_sha256={name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in
            ['OptiScaler/hooks/FG_Hooks.cpp', 'OptiScaler/OwnedMutex.h']},
        extracted_sha256={name: hashlib.sha256(text.encode()).hexdigest() for name, text in
                          [('lease', lease), ('release', release)]}), indent=2) + '\n')
    return result


if __name__ == '__main__':
    raise SystemExit(main())
