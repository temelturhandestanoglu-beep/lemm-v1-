"""Compile the actual 2.1.22 startup gates and CPU-side evidence handlers. No GPU."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'


def body(text, start, end):
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


def probe(code):
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / 'probe'
        subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
                        '-I', str(opti), '-x', 'c++', '-', '-o', str(exe)],
                       input=code, text=True, check=True, cwd=d)
        subprocess.run([exe], check=True, cwd=d, timeout=60)


dll = (opti/'dllmain.cpp').read_text(encoding='utf-8-sig')
hooks = (opti/'hooks/D3D12_Hooks.cpp').read_text(encoding='utf-8-sig')
assert 'AgilityExportsFilled()' in dll, 'null SDK path reaches D3D12 while the game is unpacking'
assert 'IsSecondCopy()' in dll, 'two proxies can install the same hooks'
assert dll.index('CheckForExcludedProcess();') < dll.index('if (!_passThruMode && IsSecondCopy())') < dll.index('PrepareLogger();')
assert 'CloseHandle(primaryProxy)' in dll
assert 'RetryDeferredAgilityUpgrade();' in body(hooks, 'static HRESULT hkD3D12CreateDevice(', 'DlssNr::Submission::Hooks::NoteDeviceCaller')
assert '*path ? *path :' in dll
probe(r'''
#include <atomic>
#include <cassert>
#include <cwchar>
#include <thread>
#include <vector>
using HANDLE = void*;
using DWORD = unsigned long;
constexpr int ERROR_ACCESS_DENIED = 5, ERROR_INVALID_HANDLE = 6;
constexpr int FALSE = 0, ERROR_ALREADY_EXISTS = 183;
int exeModule, dx12NamesW, mutexCount = 0, lastError = 0;
bool hasExport = true, mutexError = false;
const char* path = nullptr;
const char** GetProcAddress(int, const char*) { return hasExport ? &path : nullptr; }
unsigned long GetCurrentProcessId(){ return 9000; }
int GetLastError(){return lastError;}
HANDLE CreateMutexW(void*,int,const wchar_t* name) {
    assert(std::wcscmp(name, L"Local\\OptiScaler-9000")==0);
    if(mutexError) return nullptr;
    lastError = mutexCount ? ERROR_ALREADY_EXISTS : 0;
    ++mutexCount;
    return &mutexCount;
}
void CloseHandle(HANDLE h){assert(h); --mutexCount;}
std::atomic<int> calls;
void RunAgilityUpgrade(int){++calls;}
int GetDllNameWModule(int*){return 0;}
''' + body(dll, 'static HANDLE primaryProxy', 'void CheckForExcludedProcess()') +
      body(dll, 'static std::atomic<bool> deferredAgility', '// Remembers the plugin') + r'''
int main(){
    mutexError=true; lastError=ERROR_ALREADY_EXISTS;
    assert(!IsSecondCopy());
    lastError=ERROR_ACCESS_DENIED; assert(IsSecondCopy());
    lastError=ERROR_INVALID_HANDLE; assert(IsSecondCopy());
    mutexError=false;
    assert(!IsSecondCopy() && mutexCount==1);
    auto first=primaryProxy;
    assert(IsSecondCopy() && mutexCount==1);
    CloseHandle(first);
    assert(!IsSecondCopy() && mutexCount==1);
    hasExport=false; assert(AgilityExportsFilled());
    hasExport=true; assert(!AgilityExportsFilled());
    deferredAgility=true;
    RetryDeferredAgilityUpgrade(); assert(calls==0 && deferredAgility);
    path="sdk"; assert(AgilityExportsFilled());
    std::vector<std::thread> threads;
    for(int i=0;i<24;i++) threads.emplace_back(RetryDeferredAgilityUpgrade);
    for(auto& t : threads) t.join();
    assert(calls==1 && !deferredAgility);
}
''')
print('PASS primary and duplicate proxy, stale last error, missing, null and ready Agility path, 24 concurrent retries')

# Old stack layout alone exceeds the whole reserve in a 192 KiB worker.
snapshot = (opti/'dlssnr/amd/GraphicsSnapshot.h').read_text()
assert "snap = GraphicsSnapshot {}" not in snapshot, 'reset still reserves a snapshot temporary'
envelope = body((opti/'shaders/dlssnr/DlssNr_Dx12.cpp').read_text(),
                'struct ScopedNrStateEnvelope', '// Every way out of the pass')
assert 'SnapshotLease222 scratch;' in envelope and 'GraphicsSnapshot candidate {}' not in envelope
assert '*context = {};' not in (opti/'inputs/FG/FSR3_Dx12_FG.cpp').read_text()
for api,name in [('Dx11','D3D11'),('Dx12','D3D12'),('Vk','VULKAN')]:
    src = (opti/f'inputs/NVNGX_DLSS_{api}.cpp').read_text()
    for action in ['CreateFeature','ReleaseFeature','EvaluateFeature'] + (['CreateFeature1'] if api=='Vk' else []):
        fn = body(src, 'NVSDK_NGX_Result NVSDK_NGX_'+name+'_'+action+'(', '\n}')
        assert 'Util::RunWithStackHeadroom(' in fn and name+'_'+action+'Impl(' in fn
for file,count in (('dlssnr/amd/AmdBridge.cpp',1),('hooks/FG_Hooks.cpp',2),('wrapped/wrapped_swapchain.cpp',2)):
    assert (opti/file).read_text().count('Util::FrameStackHeadroom') == count
probe(r'''
#include <cassert>
#include <thread>
#include <vector>
#include <atomic>
#include "dlssnr/amd/SnapshotLease222.h"
using namespace AmdPreSr::GraphicsSnap;
int main(){
    static_assert(sizeof(GraphicsSnapshot)*2+sizeof(RestorePlan)>192*1024);
    static_assert(sizeof(SnapshotLease222)<=2*sizeof(void*));
    auto tracker = std::make_unique<ListTracker>();
    tracker->OnCreate(123, 5);
    auto owner = std::make_shared<int>(1);
    tracker->snap.om.owner = owner;
    assert(!tracker->OnReset(false) && owner.use_count()==2);
    assert(tracker->OnReset(true, 4) && owner.use_count()==1);
    tracker->snap.om.owner = owner;
    tracker->OnRelease();
    assert(owner.use_count()==1 && !tracker->generationKnown);
    std::vector<std::thread> workers;
    for(int i=0;i<8;i++) workers.emplace_back([=]{
        void *first=nullptr, *second=nullptr;
        for(int j=0;j<500;j++){
            SnapshotLease222 a;
            assert(a && (j==0 || first==a.get()));
            first=a.get();
            assert(!a->candidate.om.owner && !a->frozen.om.owner && a->plan.count==0);
            a->candidate.om.owner=owner;
            a->plan.count=i+1;
            try{
                SnapshotLease222 b;
                assert(b && (j==0 || second==b.get()) && b.get()!=a.get());
                second=b.get();
                b->frozen.om.owner=owner;
                b->plan.count=999;
                if(j%5==0) throw j;
            }catch(int n){assert(n==j);}
            assert(a->plan.count==size_t(i+1) && a->candidate.om.owner==owner);
        }
    });
    for(auto& t:workers)t.join();
    assert(owner.use_count()==1);
    std::printf("PASS: %zu bytes of NR scratch off stack, nested reuse and descriptor release\n",
                2*sizeof(GraphicsSnapshot)+sizeof(RestorePlan));
}
''')

assert 'Fault222::Start(' in dll and 'Fault222::Stop(' in dll
assert 'Fault222::Removed' in (opti/'Util.cpp').read_text()
assert '&Kernel32Proxy::CreateFileW_' in dll
assert 'L"OptiScaler.crash.log"' in (opti/'Logger.cpp').read_text()
assert 'if (lpLibrary == dllModule)' in (opti/'hooks/LibraryLoad_Hooks.cpp').read_text()
assert 'if (_passThruMode)\n        return;' in body(dll, 'static void CheckWorkingMode()', '// OpenNR-OptiScaler 95bbb')
probe(r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <thread>
#include <string>
#include <vector>
#include <mutex>
#include "misc/Fault222.h"
int main() {
    using namespace Fault222;
    Journal j;
    std::vector<std::thread> jobs;
    for (unsigned i=0;i<8;i++) jobs.emplace_back([&,i]{
        for(unsigned t=1;t<=10000;t++) {
            j.Feature(t,12,7,i,true);
            if(t%50==0) {
                Line l;
                j.Format(l, false, t, 111, 99, 0x887a0005, 0x887a0006, 0, 0);
                assert(l.size<sizeof(l.data));
            }
        }
    });
    for(auto& th:jobs)th.join();
    j.Feature(17001,12,9,33,true);
    j.Feature(18002,12,0,33,false);
    Line out;
    j.Format(out, false, 19003, 111, 99, 0x887a0005, 0x887a0006, 13000, 0);
    std::string s(out.data,out.size);
    assert(s.find("HRESULT=0x887a0005")!=s.npos && s.find("GetDeviceRemovedReason=0x887a0006")!=s.npos);
    assert(s.find("age_ms=6003")!=s.npos && s.find("17001 + api=12 id=33 feature=9")!=s.npos);
    assert(s.find("18002 - api=12 id=33")!=s.npos);
    Line exception;
    j.Format(exception, true, 900, 4, 5, 0xc0000005, 0, 1000, 17);
    s.assign(exception.data,exception.size);
    assert(s.find("exception=0xc0000005")!=s.npos && s.find("offset=0x11")!=s.npos);
    assert(s.find("age_ms=unknown")!=s.npos);
}
''')
print('PASS exception and removal records, context age, 80000 parallel feature notes')
