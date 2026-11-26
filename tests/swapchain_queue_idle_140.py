"""Compile the production queue-idle and retirement headers against deterministic COM doubles."""
from pathlib import Path
import subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
 p=Path(td)
 for name in ['QueueIdle.h','GpuFence.h','GpuRetirement.h','StageTiming103.h']:
  source=ROOT/'OptiScaler/misc'/name
  assert source.exists(), 'missing production queue ownership helper: '+name
  (p/name).write_text(source.read_text())
 for name in ['d3d12.h','windows.h','SysUtils.h']:(p/name).write_text('#pragma once\n#include "fake.h"\n')
 (p/'DeferredRelease.h').write_text('#pragma once\n#include "fake.h"\n')
 (p/'fake.h').write_bytes((ROOT/'tests/swapchain_queue_idle_140_fake.h').read_bytes())
 from swapchain_lifetime_140 import function
 source=(ROOT/'tests/swapchain_queue_idle_140.cpp').read_text()
 method=function('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT WrappedIDXGISwapChain4::WaitForGPUIdle(')
 extra=r'''
struct FG{int Hwnd(){return 0;}ID3D12CommandQueue* GetCommandQueue(){return nullptr;}};
struct State{void* currentWrappedSwapchain=nullptr;void* currentFGSwapchain=nullptr;FG* currentFG=nullptr;static State& Instance(){static State s;return s;}};
struct WrappedIDXGISwapChain4 { int _handle=0; bool _isD3D11=false,_retired=false; QueueIdleSet _idleQueues; HRESULT WaitForGPUIdle(DWORD milliseconds=5000); };
'''+method+r'''
void wrapper_tests(){WrappedIDXGISwapChain4 w;assert(w.WaitForGPUIdle()==E_NOINTERFACE);w._isD3D11=true;assert(w.WaitForGPUIdle()==S_OK);}
'''
 source=source.replace('#include "QueueIdle.h"','#include "QueueIdle.h"\n'+extra).replace('int main(){','int main(){wrapper_tests();')
 (p/'probe.cpp').write_text(source)
 subprocess.run(['g++','-std=c++20','-fsanitize=address,undefined','-fno-omit-frame-pointer','-g','-I'+str(p),str(p/'probe.cpp'),'-o',str(p/'probe')],check=True)
 subprocess.run([str(p/'probe')],check=True)
 print('PASS production QueueIdle: owner isolation, failure, stale-event, timeout/retry, balanced retirement')
