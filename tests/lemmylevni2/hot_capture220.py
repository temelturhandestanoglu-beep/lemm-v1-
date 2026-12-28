"""Run the Present guide handoff, DX11 capture and post-evaluate gates on mock COM objects."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler'
amd = root / 'dlssnr/amd'
src = (amd / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
helper = amd / 'CaptureCopy11.h'


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def gate(text, start):
    part = cut(text, start, 'DlssNr::EvaluateAfterUpscale(')
    assert 'DlssNr::AmdBridge::Restore(InParameters);' in part
    return part[part.rindex('if (') + 4:part.rindex(')')]


ngx = (root / 'inputs/NVNGX_DLSS_Dx12.cpp').read_text(encoding='utf-8-sig')
parts = {
    'RESUME': cut(src, '        if (mochizuki && (sceneCut ||', '        AmdPreSr::Frame f {};'),
    'NATIVE': gate(ngx, 'NVNGXProxy::D3D12_EvaluateFeature()(InCmdList'),
    'OPTI': gate(ngx, 'const NVSDK_NGX_Result optiResult = TryEvaluateOptiFeature(InCmdList'),
    'COPY': cut(helper.read_text(), 'inline void CopyUnconditional11(', '} // namespace AmdPresentExperimental'),
    'FRAME': cut(src[src.index('    void FrameTexture('):], '        D3D11_TEXTURE2D_DESC desc {};',
                 '    void Frame(IDXGISwapChain* sc'),
    'DEPTH': cut(src[src.index('    bool CaptureDepth(UINT w, UINT h, DepthGuide11& depthGuide)'):], '        D3D11_TEXTURE2D_DESC desc {};',
                 '        D3D11_SHADER_RESOURCE_VIEW_DESC srvDesc'),
    'FOLLOW': cut(src, 'inline Context* context = nullptr;', 'inline std::mutex shownMutex'),
    'RENDER': cut(src, 'inline bool Render(IDXGISwapChain* sc', '// With `neural` off'),
}
for api in ('Dx11', 'Vk'):
    part = (root / f'upscalers/IFeature_{api}wDx12.cpp').read_text(encoding='utf-8-sig')
    parts[api] = gate(part, 'dx12EvalResult = dx12Feature->Evaluate(cmdList, InParameters);')

code = r"""
#include <cassert>
#include <cstdio>
#include <filesystem>
#include <stdexcept>
#include <string>
#include <vector>
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define IID_PPV_ARGS(x) (x)
using UINT=unsigned;
struct DepthGuide11 {};
using BOOL=int;
using DXGI_FORMAT=int;
enum {FALSE=0,TRUE=1,DXGI_FORMAT_R10G10B10A2_UNORM,DXGI_FORMAT_UNKNOWN,DXGI_FORMAT_R8G8B8A8_UNORM,DXGI_FORMAT_B8G8R8A8_UNORM,
    DXGI_FORMAT_R8G8B8A8_UNORM_SRGB,DXGI_FORMAT_B8G8R8A8_UNORM_SRGB,D3D12_RESOURCE_STATE_COMMON,
    D3D12_RESOURCE_STATE_PRESENT,D3D11_BIND_SHADER_RESOURCE,D3D11_DSV_DIMENSION_TEXTURE2D};
unsigned failures=0;
void expect(bool ok,const char* name){if(!ok){++failures;std::printf("FAIL %s\n",name);}}
void Check(int result){if(result)throw std::runtime_error("mock failure");}
template<class T> struct ComPtr {
    T* p=nullptr;
    ComPtr(T* x=nullptr):p(x){}
    T* operator->()const{return p;}
    T* Get()const{return p;}
    T** operator&(){return &p;}
    explicit operator bool()const{return p!=nullptr;}
};
namespace AmdPreSr {struct Settings{}; int DepthReadFormat(int f){return f;}}
std::string status;
struct D3D11_TEXTURE2D_DESC {
    UINT Width=1920,Height=1080,ArraySize=1,MipLevels=1,BindFlags=D3D11_BIND_SHADER_RESOURCE;
    DXGI_FORMAT Format=DXGI_FORMAT_R8G8B8A8_UNORM;
    struct {UINT Count=1;} SampleDesc;
};
struct D3D11_DEPTH_STENCIL_VIEW_DESC {
    int ViewDimension=D3D11_DSV_DIMENSION_TEXTURE2D;
    struct {UINT MipSlice=0;} Texture2D;
};
struct Dsv { D3D11_DEPTH_STENCIL_VIEW_DESC d; void GetDesc(auto* v){*v=d;} };
struct ID3D11Texture2D {
    D3D11_TEXTURE2D_DESC d; int value=4;
    void GetDesc(auto* v){*v=d;}
};
struct ID3D11Predicate {int refs=1; void Release(){assert(refs>1);--refs;}};
struct ID3D11DeviceContext {
    ID3D11Predicate* current=nullptr;
    BOOL compare=FALSE;
    int changes=0,failAt=0,copies=0;
    std::string order;
    void GetPredication(ID3D11Predicate** p,BOOL* v){*p=current;*v=compare;if(*p)++current->refs;}
    void SetPredication(ID3D11Predicate* p,BOOL v){current=p;compare=v;++changes;}
    void CopyResource(ID3D11Texture2D* dest,ID3D11Texture2D* source){
        order+='C';
        if(++copies==failAt)throw std::runtime_error("mock copy error");
        if(!current)dest->value=source->value;
    }
    int Signal(int*,int v){assert(v==1);order+='S';return 0;}
    int Wait(int*,int v){assert(v==2);order+='W';return 0;}
    void Flush(){order+='F';}
};
@COPY@
struct Bridge {
    ID3D11DeviceContext ctx;
    ComPtr<ID3D11DeviceContext> immediate{&ctx},immediate4{&ctx};
    int token=0,fenceValue=0;
    ComPtr<int> fence11,fence12{&token},sharedDepth12;
    struct Queue{
        ID3D11DeviceContext& ctx;
        int Wait(int*,int v){assert(v==1);ctx.order+='w';return 0;}
        int Signal(int*,int v){assert(v==2);ctx.order+='s';return 0;}
    } gpu{ctx};
    Queue* queue=&gpu;
    ID3D11Texture2D shared;
    ComPtr<ID3D11Texture2D> shared11{&shared},shared12{&shared};
    struct Engine{
        ID3D11DeviceContext& ctx;
        bool stopped=false,modified=true,lastNeural=true,lastFlowValid=true,stableLast=true;
        struct N { int resets=0; void Invalidate(){++resets;} void InvalidateHistory(){++resets;} } references{},network{};
        N *mochizuki=&network, *koruma=&network, *stabilizer=&network;
        void resume(){
            bool sceneCut=false,flowJustValid=false,neural=true,gridChanged=false;
@RESUME@
        }
        bool Frame(ID3D11Texture2D* t,int,int,int,int*,bool,bool,bool,DepthGuide11){resume();ctx.order+='N';t->value+=10;return modified;}
        bool WaitForFrame(){ctx.order+='d';return true;}
        void TimedOut(const char*){assert(false);}
    } worker{ctx};
    Engine* engine=&worker;
    bool stopped=false,formatReported=false,captureDepth=false,terminal=false;
    int directory=0,settings=0;
    bool CaptureDepth(UINT,UINT,DepthGuide11&){return false;}
    bool Wait11(){ctx.order+='D';return true;}
    bool hdr=false; bool SdrBackBuffer(int f){return f!=DXGI_FORMAT_R10G10B10A2_UNORM || !hdr;}
    void EnsureShared(UINT,UINT,int){}
    void frame(ID3D11Texture2D* back){
@FRAME@
    bool depth(ID3D11Texture2D* source, Dsv* dsv){
        const UINT w=1920,h=1080;(void)dsv;
@DEPTH@
        return true;
    }
};
void copies(){
    for(bool fence:{false,true}){
        Bridge b;ID3D11Texture2D back;
        back.d.Format=DXGI_FORMAT_R10G10B10A2_UNORM;
        if(fence)b.fence11=&b.token;
        b.frame(&back);
        assert(b.ctx.copies==2&&b.worker.references.resets==0);
        b.hdr=true;
        for(int i=0;i<100;++i)b.frame(&back);
        expect(b.ctx.copies==2&&!b.worker.lastNeural&&!b.worker.lastFlowValid&&!b.worker.stableLast,
               "no prior SDR history after 100 refused RGB10 frames");
        b.hdr=false;
        for(int i=0;i<2;++i){b.fenceValue=0;b.frame(&back);}
        expect(b.ctx.copies==6&&b.worker.references.resets==1,"one history reset at SDR return");
    }
    for(bool fence:{false,true})for(bool write:{false,true})for(bool bound:{false,true})
    for(BOOL val:{FALSE,TRUE})for(int fault:{0,1,2}){
        if(fault==2&&!write)continue;
        Bridge b;ID3D11Texture2D back;ID3D11Predicate pred;
        back.value=9;b.worker.modified=write;b.ctx.failAt=fault;
        b.ctx.current=bound?&pred:nullptr;b.ctx.compare=val;
        if(fence)b.fence11=&b.token;
        try{b.frame(&back);assert(!fault);}catch(const std::runtime_error&){assert(fault);}
        expect(b.ctx.current==(bound?&pred:nullptr)&&b.ctx.compare==val&&pred.refs==1,"predicate restored");
        expect(b.ctx.changes==(bound?2*b.ctx.copies:0),"only our copies unpredicated");
        if(fault)continue;
        expect(b.shared.value==19&&back.value==(write?19:9),"no stale shared frame");
        expect(b.ctx.order==(fence?(write?"CSFwNsWC":"CSFwNsW"):(write?"CDNdCF":"CDNdF")),"GPU queue order");
    }
    for(int kind=0;kind<3;++kind){
        Bridge b;ID3D11Texture2D back;
        if(kind==0)back.d.ArraySize=2;
        if(kind==1)back.d.MipLevels=2;
        if(kind==2)back.d.SampleDesc.Count=2;
        b.frame(&back);expect(!b.ctx.copies,"incompatible full texture copy");
    }
    Bridge b;ID3D11Texture2D tex;Dsv d;
    expect(b.depth(&tex,&d),"ordinary depth");
    tex.d.ArraySize=2;expect(!b.depth(&tex,&d),"array depth");tex.d.ArraySize=1;
    tex.d.MipLevels=3;d.d.Texture2D.MipSlice=1;expect(!b.depth(&tex,&d),"different mip");
    d.d.Texture2D.MipSlice=0;expect(b.depth(&tex,&d),"mip zero");
    tex.d.Width=1919;expect(!b.depth(&tex,&d),"wrong depth grid");
}
namespace DlssNr::Events213 {struct Observer {explicit Observer(int){}};}
struct Lock {~Lock(){}};
struct ID3D12Device {};
struct ID3D12Resource {};
struct ID3D12CommandQueue {
    ID3D12Device* d;
    int GetDevice(ID3D12Device** out){*out=d;return 0;}
};
struct IDXGISwapChain {
    ID3D12Resource back;
    int QueryInterface(IDXGISwapChain** o){*o=this;return 0;}
    int GetCurrentBackBufferIndex(){return 0;}
    int GetBuffer(int,ID3D12Resource** o){*o=&back;return 0;}
};
struct PresentOutput { explicit PresentOutput(IDXGISwapChain*){} };
using IDXGISwapChain3=IDXGISwapChain;
bool runtimeLoaded=true;
struct Context {
    ComPtr<ID3D12Device> device;ComPtr<ID3D12CommandQueue> queue;
    struct {unsigned resets=0;void Invalidate(){++resets;}} boil;
    bool mochizuki=true,stopped=false,lastFlowValid=true,lastReset=true,pipelined=false,complete=true;
    UINT width=1920,height=1080,waits=0,frames=0;
    ID3D12Resource mv,z;
    ComPtr<ID3D12Resource> motion{&mv},depth{&z};
    struct {auto Of(ComPtr<ID3D12Resource> m){return m;}}fgMotion;
    Context(ID3D12Device* d,ID3D12CommandQueue* q):device(d),queue(q){}
    void BeforeResize(){}
    bool Resume(){return !stopped;}
    bool WaitForFrame(){++waits;return complete;}
    void TimedOut(const char*){stopped=true;}
    void Frame(ID3D12Resource*,int,const std::filesystem::path&,AmdPreSr::Settings,void*,bool,bool,bool){++frames;}
};
@FOLLOW@
@RENDER@
void queues(){
    ID3D12Device d;ID3D12CommandQueue a{&d},b{&d};IDXGISwapChain sc;Guides out;
    auto attempt=[&](ID3D12CommandQueue* q){return Render(&sc,q,{}, {},&out);};
    auto empty=[&](){return !out.motion&&!out.depth&&!out.width&&!out.height&&!out.reset;};
    assert(attempt(&a)&&out.motion&&out.depth&&!context->waits);
    expect(!attempt(nullptr)&&empty(),"no queue must not return old guides");
    assert(attempt(&a)&&!context->waits);
    context->lastFlowValid=false;
    expect(!attempt(&a)&&empty(),"failed flow must not return old guides");
    context->lastFlowValid=true;
    assert(attempt(&a));
    context->complete=false;
    expect(!attempt(&b)&&empty()&&context->queue.Get()==&a&&context->waits==1&&context->frames==4,
           "no publication on pending producer");
    assert(!context->boil.resets);
    context->complete=true;context->stopped=false;
    assert(attempt(&b)&&context->queue.Get()==&b&&context->waits==2);
    for(int i=0;i<1000;++i)assert(attempt(&b)&&context->waits==2);
    assert(context->boil.resets==1);
    delete context;context=nullptr;contexts.clear();
}
void evaluations(){
    constexpr int NVSDK_NGX_Result_Success=1,NVSDK_NGX_Feature_FrameGeneration=8;
    struct Config {
        static Config* Instance(){static Config cfg;return &cfg;}
        struct Flag {bool on=true;bool value_or_default(){return on;}} DlssNrEnabled;
    };
    for(int result:{0,1,-1})for(int feature:{0,8})for(bool substituted:{false,true}){
        struct {bool substituted;}preNr{substituted};
        const int optiResult=result;
        const bool ok=result==1&&feature!=8&&!substituted;
        assert((@NATIVE@)==ok && (@OPTI@)==ok);
        const bool dx12EvalResult=result==1;
        for(bool enabled:{false,true}){
            Config::Instance()->DlssNrEnabled.on=enabled;
            assert((@Dx11@)==(dx12EvalResult&&enabled) && (@Vk@)==(dx12EvalResult&&enabled));
        }
    }
}
int main(){
    copies();queues();evaluations();
    if(failures)return 1;
    puts("PASS DX11 copy/predicate, depth view bounds, post-evaluate gates, DX12 guide failure and queue changes");
}
"""
for key, value in parts.items():
    code = code.replace('@' + key + '@', value)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'hot_capture220'
    subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', str(exe)],
                   input=code, text=True, check=True)
    subprocess.run([exe], check=True, timeout=30)
