"""CPU/COFF regressions extracting production decisions; no Windows/GPU claim.
Run: python tests/upstream_137.py. CROSS_TOOLS may override the windows-cross root.
"""
import ast
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]

def source(path):
    return (ROOT / path).read_text(encoding='utf-8-sig')

def method(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

COMMON = r'''
#include <cassert>
#include <cstdint>
#include <mutex>
#include <optional>
#include <vector>
#include <string>
#include <atomic>
#include <thread>
#include <barrier>
#include <memory>
#include <functional>
#include <utility>
#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define LOG_DEBUG(...)
#define LOG_TRACE_LOWLATENCY(...)
#define __uuidof(T) IID_##T
constexpr int IID_ID3D12Device=0,IID_IUnknown=1;
using HRESULT=int; constexpr int S_OK=0;
std::vector<std::string> events;
struct GUID { uint32_t Data1; uint16_t Data2,Data3; uint8_t Data4[8]; };
inline void* reshadeModule=nullptr;
struct ID3D12Device;
struct IUnknown {
 ID3D12Device* device; bool qi=true;
 HRESULT QueryInterface(int,void**); void AddRef(); void Release();
 HRESULT QueryInterface(const GUID&,void** out){*out=nullptr;return -1;}
};
struct ID3D12Device: IUnknown {
 int refs=1; ID3D12Device():IUnknown{this}{}
 void AddRef(){++refs;}
 void Release(){assert(refs>1);--refs;events.push_back("release");}
};
void IUnknown::AddRef(){device->AddRef();}
void IUnknown::Release(){device->Release();}
HRESULT IUnknown::QueryInterface(int iid,void** out){
 *out=nullptr;if(!qi)return -1;device->AddRef();
 *out=iid==IID_IUnknown?static_cast<void*>(static_cast<IUnknown*>(device)):static_cast<void*>(device);return 0;
}
namespace Microsoft::WRL {
template<class T>struct ComPtr {
 T* p=nullptr;~ComPtr(){if(p)p->Release();}
 T* Get()const{return p;}T** GetAddressOf(){return &p;}T* operator->()const{return p;}
 T* Detach(){return std::exchange(p,nullptr);}void Attach(T* v){Reset();p=v;}
 void Reset(){if(p)p->Release();p=nullptr;}bool operator!=(std::nullptr_t)const{return p!=nullptr;}
};
}
'''

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        x = source('OptiScaler/low_latency/low_latency_tech/ll_xell.cpp')
        a = source('OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp')
        code = COMMON + r'''
using xell_context_handle_t=void*; using xell_latency_marker_type_t=int;
constexpr int XELL_RESULT_SUCCESS=0,XELL_RESULT_ERROR_NOT_IMPLEMENTED=-7;
int create_result=0, creates=0, destroys=0, markers=0, sleeps=0;
namespace InputXeLL { using xell_input_handle_t=void*;
int D3D12CreateLocalContext(ID3D12Device*, void** out){ ++creates; *out=create_result?nullptr:(void*)1; return create_result; } }
int destroy(void* c){ assert(c); ++destroys; events.push_back("destroy"); return 0; }
int marker(void* c,uint32_t,int){assert(c); ++markers; return 0;}
int sleeper(void*,uint32_t){++sleeps;return 0;}
struct XeLL {
 std::atomic_bool retirement_pending=false; std::mutex checked_mutex; bool checked_busy=false;
 bool sent_sleep_frame_ids[64]{}; bool markers_only=false,forced_mode=false,enabled=false;
 uint64_t simulation_start_last_id=0,sleep_last_id=0;
 uint32_t last_low_latency_mode=UINT32_MAX,last_minimum_interval_us=UINT32_MAX,last_low_latency_boost=UINT32_MAX;
 void* xell_context=nullptr; ID3D12Device* dx12_device=nullptr;
 decltype(&destroy) o_xellDestroyContext=destroy; decltype(&marker) o_xellAddMarkerData=marker;
 decltype(&sleeper) o_xellSleep=sleeper; bool o_xellD3D12CreateContext=true;
 bool is_enabled(){return enabled;} bool init(IUnknown*); void deinit(); bool TryDeinit();
 static bool ResolveDevice(IUnknown*,ID3D12Device**);bool MatchesDevice(IUnknown*);
 void InvalidateCheckedMode(){} // Checked evidence is exercised by xell_checked_140.py.
 void xell_sleep(uint32_t); void add_marker(uint32_t,int);
};
using HMODULE=void*; bool load_ok=true; int loads=0,frees=0,initializes=0;
HMODULE LoadLibraryA(const char*) { if(!load_ok)return nullptr; ++loads; return (void*)42; }
HMODULE GetModuleHandleA(const char*) { return (void*)99; }
void FreeLibrary(HMODULE h){ assert(h==(void*)42 && "only owned load handle may be freed"); ++frees; events.push_back("free"); }
bool api_ok=true;
namespace AMD {
namespace AntiLag2DX12 {
struct Context { void* m_pAntiLagAPI=nullptr; };
int Initialize(Context* c, ID3D12Device*) {++initializes; if(api_ok)c->m_pAntiLagAPI=(void*)1; return api_ok?0:-1;}
int Update(Context* c,bool,int){ assert(c->m_pAntiLagAPI); assert(frees<loads || !load_ok); events.push_back("update");return 0; }
int DeInitialize(Context* c){assert(c->m_pAntiLagAPI); assert(frees<loads || !load_ok); c->m_pAntiLagAPI=nullptr;events.push_back("deinit12");return 0;}
}
namespace AntiLag2DX11 {
struct Context { void* m_pAntiLagAPI=nullptr; };
int Initialize(Context* c){++initializes; if(api_ok)c->m_pAntiLagAPI=(void*)1;return api_ok?0:-1;}
int DeInitialize(Context* c){assert(c->m_pAntiLagAPI);assert(frees<loads || !load_ok);c->m_pAntiLagAPI=nullptr;events.push_back("deinit11");return 0;}
}}
struct ScopedSkipVulkanHooks {};
namespace Amdxc64Hooks {bool giveGameAl2Proxy=true;}
struct AntiLag2 {
 AMD::AntiLag2DX12::Context dx12_ctx{}; AMD::AntiLag2DX11::Context dx11_ctx{};
 ID3D12Device* dx12_device=nullptr; std::mutex amdxc64_load_mutex;
 std::mutex frame_id_mutex; std::optional<uint64_t> previous_frame_id{};
 std::atomic<uint64_t> last_present_marker_framecount=0;
 uint64_t amdxc64_load_times=0; HMODULE amdxc64_module=nullptr;
 bool init(IUnknown*); void deinit();
};
'''
        code += '\n'.join(method(x,s) for s in ['bool XeLL::init(', 'void XeLL::deinit(', 'void XeLL::add_marker(', 'void XeLL::xell_sleep('])
        for signature in ['bool XeLL::ResolveDevice(', 'bool XeLL::MatchesDevice(']:
            if signature in x: code += '\n' + method(x,signature)
        if 'bool XeLL::TryDeinit(' in x:
            code += '\n' + method(x,'bool XeLL::TryDeinit(')
        code += '\n' + '\n'.join(method(a,s) for s in ['bool AntiLag2::init(', 'void AntiLag2::deinit('])
        code += r'''
int main(int argc,char** argv){
 std::string test=argv[1]; ID3D12Device dev; IUnknown unknown{&dev};
 if(test=="xell_success") {XeLL x;assert(x.init(&unknown));assert(dev.refs==2);assert(x.init(&unknown));assert(creates==1&&dev.refs==2);events.clear();x.deinit();assert(dev.refs==1);assert(events==std::vector<std::string>({"destroy","release"}));x.deinit();assert(destroys==1);}
 if(test=="xell_fail_retry") {XeLL x;create_result=-1;assert(!x.init(&unknown));assert(dev.refs==1);x.deinit();assert(!destroys);create_result=0;assert(x.init(&unknown));x.deinit();assert(dev.refs==1);}
 if(test=="xell_invalid") {XeLL x;assert(!x.init(nullptr));unknown.qi=false;assert(!x.init(&unknown));x.deinit();assert(!destroys);assert(dev.refs==1);}
 if(test=="marker_without_sleep") {XeLL x;assert(x.init(&unknown));x.add_marker(1,0);x.add_marker(65,1);assert(markers==2);assert(!sleeps);x.forced_mode=true;x.add_marker(2,0);assert(markers==2);x.markers_only=true;x.add_marker(3,0);x.xell_sleep(3);assert(markers==3 && !sleeps);x.deinit();}
 if(test=="al2_success") {AntiLag2 a;assert(a.init(&unknown));assert(dev.refs==2);a.deinit();assert(dev.refs==1);assert(events==std::vector<std::string>({"update","deinit12","release","free"}));a.deinit();assert(loads==1 && frees==1);}
 if(test=="al2_fail_retry") {AntiLag2 a;api_ok=false;assert(!a.init(&unknown));assert(dev.refs==1);assert(loads==frees);api_ok=true;assert(a.init(&unknown));a.deinit();a.deinit();assert(loads==frees);assert(dev.refs==1);}
 if(test=="al2_load_failure") {AntiLag2 a;load_ok=false;api_ok=false;assert(!a.init(&unknown));a.deinit();assert(!loads && !frees);assert(dev.refs==1);}
 if(test=="al2_dx11") {AntiLag2 a;unknown.qi=false;assert(a.init(&unknown));a.deinit();a.deinit();assert(events==std::vector<std::string>({"deinit11","free"}));assert(dev.refs==1);}
}
'''
        cpp = cls.dir / 'lifetime.cpp'; cpp.write_text(code)
        subprocess.run(['g++','-std=c++20','-O0','-pthread',str(cpp),'-o',str(cls.dir/'lifetime')],check=True)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def run_case(self,name):
        p = subprocess.run([str(self.dir/'lifetime'),name],capture_output=True,text=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr)

for case in ['xell_success','xell_fail_retry','xell_invalid','marker_without_sleep','al2_success','al2_fail_retry','al2_load_failure','al2_dx11']:
    setattr(Native,'test_'+case,lambda self,name=case:self.run_case(name))

class Decisions(unittest.TestCase):
    def compile_run(self, code):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'test.cpp').write_text(COMMON+code)
            subprocess.run(['g++','-std=c++20','-O0','-pthread',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
            result=subprocess.run([str(p/'test')],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_start_only_marker(self):
        s=source('OptiScaler/hooks/Reflex_Hooks.cpp')
        start=s.index('    if (pSetLatencyMarkerParams->markerType == SIMULATION_START)')
        end=s.index('    static bool skip[20]',start)
        self.compile_run(r'''
constexpr int SIMULATION_START=1,SIMULATION_END=2,PRESENT_START=3;
struct Params {int markerType; uint64_t frameID;};
struct State {uint64_t fgLastFrame=19;static State& Instance(){static State s;return s;}};
struct InputCollection {uint64_t id=0;static InputCollection& getInstance(){static InputCollection i;return i;} void startCollectingForFrame(uint64_t n){id=n;}};
uint64_t _lastMarkerFrame=0;
void process(Params* pSetLatencyMarkerParams){BODY}
int main(){Params p{SIMULATION_START,42};process(&p);assert(_lastMarkerFrame==19);assert(InputCollection::getInstance().id==42);p.markerType=PRESENT_START;State::Instance().fgLastFrame=20;process(&p);assert(_lastMarkerFrame==19);p.markerType=SIMULATION_END;process(&p);assert(_lastMarkerFrame==20);}
'''.replace('BODY',s[start:end]))

    def test_nested_sleep_thread_local(self):
        s=source('OptiScaler/hooks/Reflex_Hooks.cpp');h=source('OptiScaler/hooks/Reflex_Hooks.h')
        guard=method(h,'struct ScopedOptiScalerReflex')+';'
        self.assertIn('ScopedOptiScalerReflex optiScalerCall',method(s,'bool ReflexHooks::streamlineSleep('))
        self.compile_run(r'''
using NvAPI_Status=int;constexpr int NVAPI_OK=0;
std::atomic<int> real_calls=0,stream_calls=0;std::atomic<bool> entered=false,leave=false;
int real_sleep(IUnknown*) {++real_calls;return 0;}
struct ReflexHooks {inline static thread_local bool optiScalerCall=false;inline static thread_local IUnknown* _lastSleepDev=nullptr;inline static auto o_NvAPI_D3D_Sleep=real_sleep;static bool streamlineSleep();static int hkNvAPI_D3D_Sleep(IUnknown*);};
GUARD
bool ReflexHooks::streamlineSleep(){int n=++stream_calls;ScopedOptiScalerReflex guard;if(n==1){entered=true;while(!leave)std::this_thread::yield();}return hkNvAPI_D3D_Sleep(nullptr)==0;}
BODY
int main(){ {ScopedOptiScalerReflex a;{ScopedOptiScalerReflex b;}assert(ReflexHooks::optiScalerCall);}assert(!ReflexHooks::optiScalerCall);
 std::thread a([]{ReflexHooks::hkNvAPI_D3D_Sleep(nullptr);});while(!entered)std::this_thread::yield();
 std::thread b([]{ReflexHooks::hkNvAPI_D3D_Sleep(nullptr);});b.join();leave=true;a.join();assert(stream_calls==2);assert(real_calls==2);}
'''.replace('GUARD',guard).replace('BODY',method(s,'NvAPI_Status ReflexHooks::hkNvAPI_D3D_Sleep(')))

    def test_vulkan_owner(self):
        s=source('OptiScaler/inputs/NVNGX_DLSS_Vk.cpp')
        start=s.index('        if (deviceContext == State::Instance().currentFeature)',s.index('NVSDK_NGX_VULKAN_ReleaseFeature('))
        end=s.index('        std::this_thread::sleep_for',start)
        base=source('OptiScaler/upscalers/IFeature_Vk.h');bridge=source('OptiScaler/upscalers/IFeature_VkwDx12.h')
        # Missing accessors are a regression, not a test harness compiler failure.
        self.assertIn('virtual VkDevice GetDevice() const',base)
        self.assertIn('VkDevice GetDevice() const override',bridge)
        self.compile_run(r'''
using VkDevice=void*;constexpr VkDevice VK_NULL_HANDLE=nullptr;VkDevice waited=nullptr;void vkDeviceWaitIdle(VkDevice d){assert(d);waited=d;}
struct Base {VkDevice Device=(void*)1;BASE};struct Bridge:Base {VkDevice VulkanDevice=(void*)2;int* Device=nullptr;BRIDGE};
struct State{Base* currentFeature=nullptr;static State& Instance(){static State s;return s;}};
void release(Base* deviceContext){VkDevice vkDevice=(void*)99;BODY}
int main(){Base a;Bridge b;release(&a);assert(waited==(void*)1);release(&b);assert(waited==(void*)2);a.Device=nullptr;release(&a);assert(waited==(void*)2);}
'''.replace('BASE',method(base,'virtual VkDevice GetDevice() const')).replace('BRIDGE',method(bridge,'VkDevice GetDevice() const override')).replace('BODY',s[start:end]))

    def test_output_recheck_after_lock(self):
        s=source('OptiScaler/low_latency/input/input_common.cpp')
        change=s.index('    // Beyond this point activeOutput needs changing',s.index('bool InputCommon::update_low_latency_tech('))
        start=s.index('    std::scoped_lock lock(create_tech_mutex);',change)
        end=s.index('    auto try_reinit',start)
        self.compile_run(r''' 
int activeOutput=1,desiredMode=2,api=3,output_api=3,delay_deinit=4,init_calls=0;
std::atomic<void*> currently_active_tech{(void*)1};
struct Mutex {void lock(){activeOutput=desiredMode;}void unlock(){}} create_tech_mutex;
bool init_tech(IUnknown*,int,int){++init_calls;return true;}
// This race control has a healthy installed output; retirement has its own actual-body replay.
bool retry_xell_retirement(){return true;}
bool update(IUnknown* pDevice){BODY return false;}
int main(){assert(update(nullptr));assert(init_calls==0);assert(delay_deinit==0);}
'''.replace('BODY',s[start:end]))

    def test_snapshot_mode_before_xell_cast(self):
        s=source('OptiScaler/low_latency/input/input_common.cpp')
        start=s.index('        if (activeOutput == LowLatencyMode::XeLL)',s.index('InputResult InputCommon::get_latency(')) if '        if (activeOutput == LowLatencyMode::XeLL)' in s[s.index('InputResult InputCommon::get_latency('):] else s.index('        if (auto current_tech = currently_active_tech.load();',s.index('InputResult InputCommon::get_latency('))
        end=s.index('        // Hopefully not too slow',start)
        self.compile_run(r'''
enum class LowLatencyMode {XeLL,Other}; enum class InputResult {Ok,Other};constexpr int XELL_RESULT_SUCCESS=0;
int calls=0;struct Base {virtual LowLatencyMode get_mode(){return LowLatencyMode::Other;}virtual ~Base()=default;};
struct XeLL:Base {LowLatencyMode get_mode() override{return LowLatencyMode::XeLL;}int xellGetFramesReports(void*){++calls;return 0;}};
LowLatencyMode activeOutput=LowLatencyMode::XeLL;std::atomic<std::shared_ptr<Base>> currently_active_tech;
InputResult latency(){void* reports=nullptr;BODY return InputResult::Other;}
int main(){currently_active_tech=std::make_shared<Base>();assert(latency()==InputResult::Other);assert(calls==0);currently_active_tech=std::make_shared<XeLL>();assert(latency()==InputResult::Ok);assert(calls==1);currently_active_tech=nullptr;assert(latency()==InputResult::Other);}
'''.replace('BODY',s[start:end]))

    def test_runtime_shutdown_abi(self):
        s=source('OptiScaler/proxies/NVNGX_Proxy.h')
        declarations=[]
        for api,device in [('D3D11','ID3D11Device*'),('D3D12','ID3D12Device*'),('VULKAN','VkDevice')]:
            member=re.search(r'(PFN_\w+_Shutdown1) '+api+r'_Shutdown1 = nullptr;',s).group(1)
            declaration=re.search(r'typedef NVSDK_NGX_Result \(\*'+member+r'\)\([^;]+;',s).group(0)
            self.assertIn('unsigned int*',declaration,'actual runtime pointer requires remaining-count argument')
            declarations.append(declaration)
            wrapper=source('OptiScaler/inputs/NVNGX_DLSS_'+{'D3D11':'Dx11','D3D12':'Dx12','VULKAN':'Vk'}[api]+'.cpp')
            body=method(wrapper,'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_'+api+'_Shutdown1(')
            self.assertRegex(body.split('{')[0],r'Shutdown1\([^,]*\)')
            call=re.search(r'unsigned int remaining = 0;\s*auto result = NVNGXProxy::'+api+r'_Shutdown1\(\)\(InDevice, &remaining\);',body)
            self.assertIsNotNone(call,'SDK wrapper must supply writable runtime count')
        self.compile_run('using ID3D11Device=ID3D12Device;using VkDevice=void*;using NVSDK_NGX_Result=int;\n'+'\n'.join(declarations)+r'''
int runtime(ID3D12Device*,unsigned int* remaining){assert(remaining);*remaining=7;return 0;}
int main(){PFN_Nvngx_D3D12_Shutdown1 p=runtime;unsigned int remaining=0;assert(p(nullptr,&remaining)==0);assert(remaining==7);}
''')

    def test_nvapi_concurrent_cache(self):
        body=method(source('OptiScaler/nvapi/fakenvapi.cpp'),'void* __cdecl fakenvapi::queryInterface(')
        self.compile_run(r'''
#include <unordered_map>
#include <algorithm>
#include <cstring>
#define __cdecl
#define INSERT_AND_RETURN_WHEN_EQUALS(...)
using NvU32=unsigned;
struct NVAPI_INTERFACE_TABLE {const char* func;unsigned id;};
NVAPI_INTERFACE_TABLE nvapi_interface_table_extern[]={{"placeholder",1}};
NVAPI_INTERFACE_TABLE additional_interface_table[]={{"additional",2}};
void placeholder(){}
struct fakenvapi {inline static std::unordered_map<NvU32,void*> idToFuncMapping;static void* queryInterface(NvU32);};
BODY
int main(){std::vector<std::thread> workers;std::barrier start(8);for(int t=0;t<8;++t) workers.emplace_back([&,t]{start.arrive_and_wait();for(unsigned i=0;i<2000;++i){assert(fakenvapi::queryInterface(1)==(void*)placeholder);assert(fakenvapi::queryInterface(3+i*8+t)==nullptr);}});for(auto& t:workers)t.join();assert(fakenvapi::idToFuncMapping.size()==16001);}
'''.replace('BODY',body))

    def test_streamline_resolution_and_detach(self):
        s=source('OptiScaler/hooks/Streamline_Hooks.cpp')
        resolve=re.search(r'o_slSetFeatureLoaded = reinterpret_cast<decltype\(&slSetFeatureLoaded\)>\(\s*KernelBaseProxy::GetProcAddress_\(\)\(slInterposer, "slSetFeatureLoaded"\)\);',s)
        self.assertIsNotNone(resolve,'interposer feature-loading hook must be resolved')
        unhook=method(s,'void StreamlineHooks::unhookInterposer(')
        fields=sorted(set(re.findall(r'\bo_\w+',unhook)))
        funcs=sorted(set(re.findall(r'\b(?:hksl\w+|streamlineLogCallback\w*)',unhook)))
        declarations='\n'.join('inline static void* '+v+'=nullptr;' for v in fields)
        functions='\n'.join('void '+v+'(){}' for v in funcs)
        self.compile_run(r'''
#define LOG_FUNC(...)
using PVOID=void*;constexpr int NO_ERROR=0;
int fail_commit=0;std::vector<void**> detached;
void DetourTransactionBegin(){detached.clear();}void DetourUpdateThread(int){}int GetCurrentThread(){return 0;}
int DetourTransactionCommit(){return fail_commit;}
void DetourDetach(void** ptr,void(*)()){assert(*ptr);for(auto p:detached)assert(p!=ptr && "duplicate detach invalidates transaction");detached.push_back(ptr);}
FUNCS
struct StreamlineHooks {FIELDS inline static void* hookedInterposerModule=nullptr;inline static bool slSetFeatureLoadedHooked=false;static void unhookInterposer();};
BODY
int main(){using H=StreamlineHooks;
H::o_slSetFeatureLoaded=(void*)1;H::slSetFeatureLoadedHooked=true;H::o_slSetTagForFrame=(void*)2;H::hookedInterposerModule=(void*)3;
fail_commit=1;H::unhookInterposer();assert(H::o_slSetFeatureLoaded && H::slSetFeatureLoadedHooked && H::hookedInterposerModule);
fail_commit=0;H::unhookInterposer();assert(detached.size()==2);assert(!H::o_slSetFeatureLoaded && !H::slSetFeatureLoadedHooked && !H::hookedInterposerModule);
H::unhookInterposer();assert(detached.empty());
H::o_slSetFeatureLoaded=(void*)1;H::unhookInterposer();assert(detached.empty());assert(!H::o_slSetFeatureLoaded);
}
'''.replace('FIELDS',declarations).replace('FUNCS',functions).replace('BODY',unhook))

class LinkIdentity(unittest.TestCase):
    def test_release_stub_identity(self):
        tools=Path(os.environ.get('CROSS_TOOLS',ROOT.parents[1]/'work136/toolchain/windows-cross'))
        if not tools.exists(): self.fail('Cross toolchain required: '+str(tools))
        env=os.environ.copy();env['LD_LIBRARY_PATH']=str(tools/'usr/lib/x86_64-linux-gnu')+':'+env.get('LD_LIBRARY_PATH','')
        llvm=tools/'usr/lib/llvm-20/bin'
        tree=ast.parse(source('packaging/h025/rebuild/build-optiscaler-cross.py'))
        # Evaluate the actual link command assignment, not a replica of its flag selection.
        nodes=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=='link_command' for v in n.targets)]
        xml=ET.parse(ROOT/'OptiScaler/OptiScaler.vcxproj');ns={'v':'http://schemas.microsoft.com/developer/msbuild/2003'}
        link=next(n.find('v:Link',ns) for n in xml.getroot().findall('v:ItemDefinitionGroup',ns) if "=='Release|x64'" in n.get('Condition',''))
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);context=dict(LLVM=llvm,OUT=p,PROJECT=p,dll=p/'stubs.dll',link=link,ns=ns)
            exec(compile(ast.Module(body=nodes,type_ignores=[]),'actual-link','exec'),context)
            flags=[f for f in context['link_command'] if f.upper().startswith('/OPT:')]
            (p/'stubs.cpp').write_text('extern "C" __declspec(dllexport) __declspec(noinline) int HookA(){return 7;}\nextern "C" __declspec(dllexport) __declspec(noinline) int HookB(){return 7;}\n')
            subprocess.run([str(llvm/'clang'),'--driver-mode=cl','--target=x86_64-pc-windows-msvc','/nologo','/O2','/Gy','/c',str(p/'stubs.cpp'),'/Fo'+str(p/'stubs.obj')],env=env,check=True,capture_output=True)
            def addresses(label,opts):
                dll=p/(label+'.dll')
                subprocess.run([str(llvm/'lld-link'),'/dll','/noentry','/nodefaultlib',*opts,'/out:'+str(dll),str(p/'stubs.obj')],env=env,check=True,capture_output=True)
                output=subprocess.check_output([str(llvm/'llvm-readobj'),'--coff-exports',str(dll)],env=env,text=True)
                return re.findall(r'RVA: (0x[0-9A-Fa-f]+)',output)
            control=addresses('control',['/OPT:ICF'])
            self.assertEqual(len(control),2)
            self.assertEqual(*control) # positive control folds
            actual=addresses('release',flags)
            self.assertNotEqual(*actual,'different hook targets must keep distinct entrypoints')

if __name__=='__main__': unittest.main(verbosity=2)
