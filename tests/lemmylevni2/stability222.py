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
                        '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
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

# Compile both actual entry points and legacy dispatch. The device-specific
# implementation and providers stand in for GPU work. Inspect the real ring.
vk = (opti/'inputs/NVNGX_DLSS_Vk.cpp').read_text()
probe(r'''
#include <cassert>
#include <string>
#include "misc/Fault222.h"
#define NVSDK_NGX_API
#define LOG_INFO(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_FUNC() ((void)0)
using VkDevice = int;
using VkCommandBuffer = int;
using NVSDK_NGX_Feature = unsigned;
using NVSDK_NGX_Result = unsigned;
struct NVSDK_NGX_Parameter {};
struct NVSDK_NGX_Handle { unsigned Id; };
constexpr unsigned NVSDK_NGX_Result_Success = 1, NVSDK_NGX_Feature_FrameGeneration = 2;
constexpr unsigned NVSDK_NGX_Feature_SuperSampling = 3, NVSDK_NGX_Feature_RayReconstruction = 4;
int vkDevice, vkInstance, vkPD, vkGIPA, vkGDPA;
unsigned result = 1, route = 0;
bool proxy = true;
unsigned GetTickCount64() { return 30; }
namespace Fault222 { Journal journal; }
namespace Util { template<class F> auto RunWithStackHeadroom(F fn) { return fn(); } }
struct Config {
    struct Flag { bool value_or_default() {return true;} } DLSSEnabled;
    static Config* Instance() { static Config c; return &c; }
};
namespace Nvngx_FG {
    bool isVulkanAvailable() { return true; }
    unsigned VULKAN_CreateFeature(int,unsigned,NVSDK_NGX_Parameter*, NVSDK_NGX_Handle**) {route=1; return result;}
}
namespace NVNGXProxy {
    bool InitVulkan(int,int,int,int,int) {return proxy;}
    unsigned create(int,unsigned,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**) {route=2; return result;}
    auto VULKAN_CreateFeature() { return &create; }
}
unsigned VULKAN_CreateFeature1Impl(int,int,unsigned,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle**) {
    route=3; return result;
}
''' + body(vk, 'static NVSDK_NGX_Result FinishVulkanCreate(', 'static NVSDK_NGX_Result VULKAN_ReleaseFeatureImpl(') + r'''
int main() {
    auto& log = Fault222::journal;
    NVSDK_NGX_Handle handle{72};
    for (unsigned feature : {2u, 8u, 3u, 4u, 9u}) {
        proxy = feature != 9;
        auto create = [feature](NVSDK_NGX_Handle** out){
            return NVSDK_NGX_VULKAN_CreateFeature(1,feature,nullptr,out);
        };
        const auto before = log.last.load();
        NVSDK_NGX_Handle* out = nullptr;
        result=1;
        assert(create(nullptr)==1 && create(&out)==1 && log.last==before);
        out=&handle;
        result=5;
        assert(create(&out)==5 && log.last==before);
        result=1;
        assert(create(&out)==1 && log.last==before+1);
        assert(route==(feature==2 ? 1u : feature==8 ? 2u : 3u));
        Fault222::Line line;
        log.Format(line,false,50,1,2,0,0,0,0);
        assert(std::string(line.data,line.size).ends_with("+ api=13 id=72 feature="+std::to_string(feature)+"\r\n"));
    }
    NVSDK_NGX_Handle* out=&handle;
    assert(NVSDK_NGX_VULKAN_CreateFeature1(0,1,9,nullptr,&out)==1 && log.last==6);
}
''')
print('PASS Vulkan FG, passthrough, SR, RR, fallback and direct creation each recorded once, null and failure skipped')

# Exercise the production FG adapters with a provider that can reject either
# operation. A mock SDK base handle has the same layout as the published API.
fg = (opti/'framegen/nvngx/Nvngx_FG.cpp').read_text()
fg_header = (opti/'framegen/nvngx/Nvngx_FG.h').read_text()
proxy_test = r'''
#include <atomic>
#include <cassert>
#include <memory>
#include <mutex>
#include <shared_mutex>
using NVSDK_NGX_Result = unsigned;
using NVSDK_NGX_Feature = unsigned;
struct NVSDK_NGX_Parameter {};
struct NVSDK_NGX_Handle { unsigned Id; };
struct ID3D12GraphicsCommandList {};
using VkCommandBuffer = int;
using VkDevice = int;
constexpr unsigned NVSDK_NGX_Result_Success=1, NVSDK_NGX_Result_Fail=2;
constexpr unsigned NVSDK_NGX_Result_FAIL_InvalidParameter=3, NVSDK_NGX_Result_FAIL_FeatureNotFound=4;
constexpr unsigned NVNGX_PROVIDER_ID_OFFSET=2000000;
struct Provider {
    unsigned create=1, release=1;
    bool empty=false;
    NVSDK_NGX_Handle native{19};
    unsigned D3D12_CreateFeature(ID3D12GraphicsCommandList*,unsigned,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle** out) {
        if(!empty) *out=&native;
        return create;
    }
    unsigned VULKAN_CreateFeature(int,unsigned,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle** out) {
        return D3D12_CreateFeature(nullptr,0,nullptr,out);
    }
    unsigned VULKAN_CreateFeature1(int,int,unsigned,NVSDK_NGX_Parameter*,NVSDK_NGX_Handle** out) {
        return D3D12_CreateFeature(nullptr,0,nullptr,out);
    }
    unsigned D3D12_ReleaseFeature(NVSDK_NGX_Handle* in) { assert(in==&native); return release; }
    unsigned VULKAN_ReleaseFeature(NVSDK_NGX_Handle* in) { return D3D12_ReleaseFeature(in); }
} backend;
struct Nvngx_FG {
    static Provider* getProvider(){ return &backend; }
''' + body(fg_header, '    struct Nvngx_FG_Handle', '    static inline std::unique_ptr<IFGNvngx>') + \
    body(fg_header, '    static NVSDK_NGX_Result D3D12_CreateFeature(', '    static NVSDK_NGX_Result D3D12_GetFeatureRequirements(') + \
    body(fg_header, '    static NVSDK_NGX_Result VULKAN_CreateFeature(', '    static NVSDK_NGX_Result VULKAN_GetFeatureRequirements(') + \
    '};\n' + body(fg, 'NVSDK_NGX_Result Nvngx_FG::D3D12_CreateFeature(', 'NVSDK_NGX_Result Nvngx_FG::D3D12_GetFeatureRequirements(') + \
    body(fg, 'NVSDK_NGX_Result Nvngx_FG::VULKAN_CreateFeature(', 'NVSDK_NGX_Result Nvngx_FG::VULKAN_GetFeatureRequirements(') + r'''
int main() {
    for(int api=0;api<3;++api) {
        auto create = [api](NVSDK_NGX_Handle** out) {
            if(!api) return Nvngx_FG::D3D12_CreateFeature(nullptr,1,nullptr,out);
            if(api==1) return Nvngx_FG::VULKAN_CreateFeature(1,1,nullptr,out);
            return Nvngx_FG::VULKAN_CreateFeature1(1,1,1,nullptr,out);
        };
        auto release = api ? Nvngx_FG::VULKAN_ReleaseFeature : Nvngx_FG::D3D12_ReleaseFeature;
        NVSDK_NGX_Handle* handle = nullptr;
        assert(create(nullptr)==3 && release(nullptr)==3 && release(&backend.native)==4);
        for(int i=0;i<1000;++i) {
            assert(create(&handle)==1 && handle && handle->Id>=NVNGX_PROVIDER_ID_OFFSET);
            backend.release=6;
            assert(release(handle)==6);
            backend.release=1;
            assert(release(handle)==1);
            backend.create=5;
            handle=&backend.native;
            assert(create(&handle)==5 && !handle);
            backend.create=1;
            backend.empty=true;
            assert(create(&handle)!=1 && !handle);
            backend.empty=false;
        }
    }
}
'''
probe(proxy_test)
print('PASS NGX FG proxy lifetime, rejected create and release, retry, missing native handle, D3D12 and Vulkan')

# The provider may free the handle on success. Run the public release wrapper
# with the actual Evaluate-side dispatch and verify the existing six-frame rule.
dx = (opti/'inputs/NVNGX_DLSS_Dx12.cpp').read_text()
evaluate = body(dx, 'static NVSDK_NGX_Result D3D12_EvaluateFeatureImpl(', '    // Neural Rendering ahead')
probe(r'''
#include <algorithm>
#include <cassert>
#include <optional>
#include <unordered_map>
#include "misc/Fault222.h"
#define NVSDK_NGX_API
using NVSDK_NGX_Result = unsigned;
enum NVSDK_NGX_Feature { NVSDK_NGX_Feature_Reserved0, SR, NVSDK_NGX_Feature_FrameGeneration, RR };
struct NVSDK_NGX_Handle { unsigned Id; };
struct Params {
    unsigned Get(const char*, int* value) { *value=3; return 1; }
    unsigned Get(const char*, float*) { return 2; }
} params;
constexpr unsigned NVSDK_NGX_Result_Success=1;
unsigned GetTickCount64() { return 32; }
namespace Fault222 { Journal journal; }
namespace Util {
    constexpr int FrameStackHeadroom=0;
    template<class F> auto RunWithStackHeadroom(F fn,int) { return fn(); }
}
namespace OpenFG { unsigned PacerOwnFrames() {return 0;} }
namespace ReflexHooks { int count=0; void setDlssgFrameCount(int frames) {count=frames;} }
struct State {
    int dlssgDetectedInterpolationCount=0;
    static State& Instance() {static State s; return s;}
};
unsigned result=1;
unsigned D3D12_ReleaseFeatureImpl(NVSDK_NGX_Handle* handle) {
    if(result==1) delete handle;
    return result;
}
''' + body(dx, 'static std::unordered_map<unsigned int, NVSDK_NGX_Feature>', 'static ID3D12Device* D3D12Device') +
      body(dx, 'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_ReleaseFeature(', '/**') + r'''
auto evaluate(unsigned handleId) {
    auto* InParameters=&params;
''' + evaluate.split('    const Config& cfg = *Config::Instance();')[-1] + r'''
    return feature;
}
int main(){
    HandleToFeature[42] = SR;
    for(unsigned i=0;i<1000;++i) {
        const unsigned id=(i%2?2000000:100)+i;
        auto* handle=new NVSDK_NGX_Handle{id};
        HandleToFeature[id]=NVSDK_NGX_Feature_FrameGeneration;
        assert(evaluate(id)==NVSDK_NGX_Feature_FrameGeneration);
        result=7;
        assert(NVSDK_NGX_D3D12_ReleaseFeature(handle)==7);
        assert(HandleToFeature.size()==2 && evaluate(id)==NVSDK_NGX_Feature_FrameGeneration);
        result=1;
        assert(NVSDK_NGX_D3D12_ReleaseFeature(handle)==1);
        assert(!HandleToFeature.contains(id) && HandleToFeature.size()==1);
        for(int n=1;n<=6;++n){
            assert(evaluate(42)==SR);
            assert(ReflexHooks::count==(n==6?0:3));
            assert(State::Instance().dlssgDetectedInterpolationCount==ReflexHooks::count);
        }
        assert(evaluate(id)==NVSDK_NGX_Feature_Reserved0 && HandleToFeature.size()==1);
    }
    assert(Fault222::journal.last==1000);
    for(unsigned id : {0u, 3000001u, 42u}) {
        if(id!=42) HandleToFeature[id]=RR;
        assert(NVSDK_NGX_D3D12_ReleaseFeature(nullptr)==1 && HandleToFeature.contains(id));
        assert(NVSDK_NGX_D3D12_ReleaseFeature(new NVSDK_NGX_Handle{id})==1);
        assert(!HandleToFeature.contains(id));
    }
    assert(HandleToFeature.empty());
}
''')
print('PASS DX12 successful release, 1000 failure retries, non-inserting lookup and six-frame FG reset')
