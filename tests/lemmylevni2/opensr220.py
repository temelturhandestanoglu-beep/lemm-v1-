"""CPU fault injection for the production OpenSR host. No D3D, runtime or GPU required."""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
sr = root / "OptiScaler/upscalers/opensr"
source = (sr / "OpenSrFeature_Dx12.cpp").read_text(encoding="utf-8")
header = (sr / "OpenSrFeature_Dx12.h").read_text(encoding="utf-8")
# Keep the actual policy, NGX parameter reads and OpenSR ABI. Replace the device, the
# runtime callbacks and the Windows-only feature base. No copy of the growth algorithm.
feature = header[header.index("    void* _context"):header.rindex("};")]
methods = source[source.index("void OpenSrFeatureDx12::Grow()"):]
base = (sr.parent / "IFeature.cpp").read_text(encoding="utf-8")
size_check = base[base.index("bool IFeature::PastCreateSize("):base.index("float IFeature::GetSharpness(")]
params = sorted(set(re.findall(r"NVSDK_NGX_Parameter_\w+", methods + size_check)))
defines = "".join(f'#define {p} "{p}"\n' for p in params)
mock = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <functional>
#include <map>
#include <memory>
#include <chrono>
#include <mutex>
#include <string>
#include <set>
#include <utility>
#include <vector>
#define __declspec(x)
#include "opensr_api.h"
#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
constexpr int NVSDK_NGX_Result_Success=0, NVSDK_NGX_ENGINE_TYPE_UNREAL=1;
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=1, D3D12_RESOURCE_STATE_UNORDERED_ACCESS=2;
constexpr int D3D12_RESOURCE_STATE_RENDER_TARGET=3;
constexpr unsigned D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET=1, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=4;
constexpr int DXGI_FORMAT_R16G16B16A16_FLOAT=1, DXGI_FORMAT_R11G11B10_FLOAT=2, DXGI_FORMAT_R32G32B32A32_FLOAT=3;
using D3D12_RESOURCE_STATES=int;
struct ID3D12Resource {
    struct Desc { uint64_t Width=2560; unsigned Height=1440; int Format=0; unsigned Flags=5; } d;
    Desc GetDesc() const {return d;}
};
struct ID3D12GraphicsCommandList {};
struct ID3D12Device { int status=0; int GetDeviceRemovedReason() const {return status;} } dev;
struct NVSDK_NGX_Parameter {
    std::map<std::string,unsigned> values;
    std::map<std::string,ID3D12Resource*> textures;
    template<class T> int Get(const char* key,T* v) const {
        if(!values.count(key))return -1;
        *v=static_cast<T>(values.at(key));return 0;
    }
};
void TryGetNGXVoidPointer(NVSDK_NGX_Parameter& p,const char* k,ID3D12Resource*& r){r=p.textures[k];}
int Barrier(int overrideValue,int d){return overrideValue ? overrideValue : d;}
struct Config {
    int ColorResourceBarrier=0,MVResourceBarrier=0,DepthResourceBarrier=0,ExposureResourceBarrier=0,OutputResourceBarrier=0;
    static Config* Instance(){static Config c;return &c;}
};
enum GameEngineType { Unreal=1 };enum GameQuirk { ForceUnrealEngine=1 };enum Upscaler { None,FFX };
struct State {
    int NVNGX_Engine=0,gameEngine=0,gameQuirks=0;
    Upscaler newBackend=None;
    bool changeBackend[2]{};
    bool isShuttingDown=false;
    static State& Instance(){static State state; return state;}
};
namespace DlssNr::AmdBridge { bool replaced=false; bool HasReplacement(NVSDK_NGX_Parameter*){return replaced;} }
namespace Util { void GetDeviceRemovedReason(ID3D12Device*){} }
namespace OpenSr { unsigned blocked=0;void Block(const std::string&){++blocked;} }
enum ImGuiToastType { Warning };
namespace ImGui { struct Msg{int type,ms;const char* t;}; unsigned notices=0;void InsertNotification(Msg){++notices;} }
struct ScopedSkipVulkanHooks{};struct ScopedNoReShadeLayer{};struct ScopedCreatingD3DDevice{};struct ScopedSkipSpoofingGlobal{};
std::string RuntimeError(){return "fault";}
template<typename... T> std::string format_error(const char*,T&&...){return "fault";}
std::mutex s_mutex;
int initial, replacements[4];
void* s_infoContext;
unsigned calls, evals, retired, failures, barriers;
int fault;
OsrFrame last;
OsrApi s_api;
int32_t create(const OsrCreateInfo* info,void** out){
    assert(info->max_render_width<=info->output_width&&info->max_render_height<=info->output_height);
    assert(*out==nullptr && calls<4);
    ++calls;
    if(calls<=failures)return fault;
    *out=&replacements[calls-1];
    return OSR_OK;
}
int32_t evaluate(void* context,const OsrFrame* f,void*){
    assert(context==s_infoContext);
    ++evals;last=*f;return OSR_OK;
}
struct Queue { bool pending=true; unsigned signals=0, refused=0; } queue;
using ID3D12CommandQueue=Queue;
namespace Microsoft::WRL {
template<class T> struct ComPtr{
    T* ptr=nullptr;
    void Attach(T* p){ptr=p;}
    T* Get()const{return ptr;}
    ComPtr& operator=(T* v){ptr=v;return *this;}
};}
namespace DlssNr::AmdBridge {
Queue* confirmed=&queue;
Queue* AcquireConfirmedRenderQueue(){return confirmed;}
}
namespace Dx12Retirement {
struct Marker {
    Queue* q=nullptr;
    bool Arm(ID3D12Device* d, Queue* v){
        assert(d==&dev);
        if(!v)return false;
        ++v->signals;if(v->signals<=v->refused)return false;q=v;return true;
    }
    bool Pending()const{return q&&q->pending;}
};}
uint64_t now=0;
uint64_t GetTickCount64(){return now;}
namespace DeferredRelease {
std::vector<std::function<void()>> tasks;
void Enqueue(std::function<void()> f){tasks.push_back(std::move(f));}
void tick(uint64_t ms){
    now=ms;
    std::vector<std::function<void()>> due;
    due.swap(tasks);
    for(auto& t:due)t();
}
}
struct MockThread {
    template<typename F> explicit MockThread(F f){f();}
    void detach(){}
};
void pauseFor(std::chrono::seconds s){now+=s.count()*1000;}

struct IFeature {
    unsigned _renderWidth=1280,_renderHeight=720;
    unsigned RenderWidth()const{return _renderWidth;}
    unsigned RenderHeight()const{return _renderHeight;}
    struct JitterInfo {float x,y;};
    std::set<std::pair<float,float>> _jitterInfo;
    void GetRenderResolution(const NVSDK_NGX_Parameter*, unsigned*, unsigned*);
    static bool PastCreateSize(const NVSDK_NGX_Parameter*,uint32_t,uint32_t,uint32_t,uint32_t,uint64_t,uint32_t);
};
struct OpenSrFeatureDx12 : IFeature {
    bool IsInited() const{return true;}
    bool LowResMV() const{return low;}
    ID3D12Device* Device=&dev;
    struct ID { unsigned Id=1; } id;
    ID* Handle(){return &id;}
    bool low=true, _intermediateOutput=false;
    unsigned _frameCount=0;
    unsigned TargetWidth()const{return 2560;}
    unsigned TargetHeight()const{return 1440;}
    bool _hasColor=false,_hasDepth=false,_hasMV=false,_hasOutput=false,_hasExposure=false;
    std::map<ID3D12Resource*,std::vector<std::pair<int,int>>> moves;
    void ResourceBarrier(ID3D12GraphicsCommandList*,ID3D12Resource* r,int from,int to){
        ++barriers; moves[r].emplace_back(from,to);
    }
    ~OpenSrFeatureDx12();
    bool EvaluateInternal(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*);
"""
driver = r"""
bool OpenSrFeatureDx12::OsrAutoExposure()const{return true;}
struct Trial{
    OpenSrFeatureDx12 sr;
    ID3D12GraphicsCommandList list;
    ID3D12Resource color,depth,motion,out;
    NVSDK_NGX_Parameter p;
    Trial(unsigned fails=0,int code=OSR_FAILED){
        State::Instance()={};
        s_api.Destroy=[](void* v)->int32_t{assert(v);++retired;return OSR_OK;};
        DeferredRelease::tasks.clear();queue={};now=0;
        DlssNr::AmdBridge::confirmed=&queue;
        s_api.Create=create;s_api.Evaluate=evaluate;s_api.GetInfo=[](void*,OsrInfo*)->int32_t{return OSR_OK;};
        sr._context=s_infoContext=&initial;
        sr._maxRenderWidth=1280;sr._maxRenderHeight=720;
        sr._createInfo.output_width=2560;sr._createInfo.output_height=1440;
        sr._createInfo.max_render_width=1280;sr._createInfo.max_render_height=720;
        p.textures[NVSDK_NGX_Parameter_Color]=&color;
        p.textures[NVSDK_NGX_Parameter_MotionVectors]=&motion;
        p.textures[NVSDK_NGX_Parameter_Output]=&out;
        p.textures[NVSDK_NGX_Parameter_Depth]=&depth;
        calls=evals=retired=barriers=OpenSr::blocked=ImGui::notices=0;failures=fails;fault=code;
    }
    bool draw(unsigned w,unsigned h){
        p.values[NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width]=w;
        p.values[NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height]=h;
        const auto before=evals;
        const auto ok=sr.EvaluateInternal(&list,&p);
        if(ok){
            assert(evals==before+1);
            assert(last.render_width==w && last.render_height==h && "OpenSR cropped the valid input");
            assert(w<=sr._maxRenderWidth && h<=sr._maxRenderHeight);
        }else assert(evals==before);
        return ok;
    }
};
int main(){
    for(int unreal=0;unreal!=4;++unreal) for(unsigned flags=0;flags!=8;++flags)
    for(int replaced=0;replaced!=2;++replaced) for(int manual=0;manual!=2;++manual){
        Trial t;
        State::Instance().NVNGX_Engine=unreal==1;
        State::Instance().gameEngine=unreal==2;
        State::Instance().gameQuirks=unreal==3;
        t.color.d.Flags=t.motion.d.Flags=flags;
        DlssNr::AmdBridge::replaced=replaced;
        Config::Instance()->ColorResourceBarrier=manual?10:0;
        Config::Instance()->MVResourceBarrier=manual?12:0;
        assert(t.draw(1280,720));
        auto check=[&](ID3D12Resource& r,int from){
            auto& m=t.sr.moves[&r];
            if(from==1){assert(m.empty());return;}
            assert(m.size()==2 && m[0]==std::make_pair(from,1) && m[1]==std::make_pair(1,from));
        };
        check(t.color,replaced?1:manual?10:unreal&&(flags&1)?3:1);
        check(t.motion,manual?12:unreal&&(flags&4)?2:1);
        assert(t.sr.moves[&t.depth].empty() && t.sr.moves[&t.out].empty());
    }
    *Config::Instance()={};
    DlssNr::AmdBridge::replaced=false;
    puts("PASS OpenSR 128 Unreal flag, replacement, manual state and roundtrip combinations");
    {
        Trial t;
        queue.refused=2;
        assert(t.draw(1920,1080));
        for(unsigned n=1;n<=4;++n) {
            DeferredRelease::tick(2000*n);
            assert(!retired && "a refused queue signal is not proof of GPU completion");
        }
        assert(queue.signals==3);
        queue.pending=false;DeferredRelease::tick(11000);
        assert(retired==1 && DeferredRelease::tasks.empty());
    }
    {
        Trial t;
        assert(!t.sr.EvaluateInternal(nullptr,&t.p));
        assert(!t.sr.EvaluateInternal(&t.list,nullptr));
        t.p.textures[NVSDK_NGX_Parameter_Output]=&t.color;
        assert(!t.draw(1280,720) && !barriers && !evals && !calls);
    }
    {
        Trial t;
        t.out.d.Flags=0;
        assert(!t.draw(1280,720) && !evals && !barriers);
        t.out.d.Flags=4;
        assert(t.draw(1280,720) && last.flags==OSR_FRAME_RESET);
    }
    {
        Trial t;
        t.out.d.Width=2571;
        t.out.d.Height=1447;
        auto& x=t.p.values[NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_X];
        auto& y=t.p.values[NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y];
        x=11; y=7;
        assert(t.draw(1280,720) && last.output.x==11 && last.output.y==7);
        x=UINT32_MAX;
        assert(!t.draw(1280,720));
        x=11; y=8;
        assert(!t.draw(1280,720));
        t.sr._intermediateOutput=true;
        t.out.d.Width=2560;
        t.out.d.Height=1440;
        assert(t.draw(1280,720) && !last.output.x && !last.output.y && last.flags==OSR_FRAME_RESET);
    }
    puts("PASS OpenSR exact output subrect, overflow, intermediate origin and reset");
    puts("PASS OpenSR two signal refusals, empty inputs, output alias and missing UAV flag");
    { // Delayed GPU work, delayed release and poll. No user thread is slept.
        Trial t;
        assert(t.draw(1280,720) && t.draw(1920,1080));
        DeferredRelease::tick(2000);
        assert(retired==0 && "a two-second sleep did not complete the queue");
        DeferredRelease::tick(15000);
        assert(!retired && queue.signals==1);
        queue.pending=false;
        DeferredRelease::tick(15500);
        DeferredRelease::tick(20000);
        assert(retired==1 && DeferredRelease::tasks.empty());
    }
    {
        Trial t;
        DlssNr::AmdBridge::confirmed=nullptr;
        assert(t.draw(1920,1080));
        DeferredRelease::tick(1999);assert(!retired);
        DeferredRelease::tick(2000);assert(!retired && !queue.signals && "a missing queue is not GPU completion");
        DeferredRelease::tick(65000);assert(!retired && !queue.signals);
        DlssNr::AmdBridge::confirmed=&queue;
        DeferredRelease::tick(69000);assert(!retired && queue.signals==1);
        queue.pending=false;
        DeferredRelease::tick(71000);assert(retired==1 && DeferredRelease::tasks.empty());
    }
    {
        Trial t;
        assert(t.draw(1920,1080));
        State::Instance().isShuttingDown=true;
        DeferredRelease::tick(5000);
        assert(!retired && !queue.signals);
    }
    puts("PASS OpenSR deferred release with host mocks: pending queue, no queue and shutdown");
    for(unsigned i=0;i<100;++i){
        Trial t(1);
        assert(t.draw(1280,720) && !calls);
        assert(t.draw(1920,1080) && calls==2 && DeferredRelease::tasks.size()==1 && !OpenSr::blocked);
        assert(t.draw(1920,1080) && t.draw(1280,720));
        for(unsigned k=0;k<1000;++k)
            assert(t.draw(1920+((i+k)*11%641),1080+((i+k)*13%361)));
        assert(calls==3 && !retired && !queue.signals);
        DeferredRelease::tick(2500);assert(queue.signals==2 && !retired);
        queue.pending=false;
        DeferredRelease::tick(3500);assert(retired==2);
    }
    puts("PASS OpenSR transient fault, 100 runs, 100000 subsequent resolution changes");
    {
        Trial t;
        assert(t.draw(1280,720) && last.flags==0);
        assert(t.draw(1920,1080) && calls==1 && DeferredRelease::tasks.size()==1 && last.flags==OSR_FRAME_RESET);
        assert(t.draw(2560,1440) && calls==1 && !last.flags);
        t.p.values[NVSDK_NGX_Parameter_Reset]=1;
        assert(t.draw(1024,576) && last.flags==OSR_FRAME_RESET);
        assert(!State::Instance().changeBackend[1]);
    }
    {
        Trial t(1);
        assert(t.draw(1600,650) && calls==2);
        assert(t.sr._maxRenderWidth==1600 && t.sr._maxRenderHeight==720);
        assert(t.draw(1280,720) && calls==2 && last.flags==0);
        failures=3;
        assert(!t.draw(2560,1440) && calls==3 && DeferredRelease::tasks.size()==1);
        assert(State::Instance().changeBackend[1] && State::Instance().newBackend==FFX && !OpenSr::blocked);
    }
    for(auto code : {OSR_FAILED,OSR_UNSUPPORTED,OSR_INVALID_ARGUMENT,OSR_DEVICE_LOST,OSR_OK}){
        Trial t(4,code); // OSR_OK + null context is also an unusable response
        State::Instance().NVNGX_Engine=NVSDK_NGX_ENGINE_TYPE_UNREAL;
        for(unsigned i=0;i<1000;++i) assert(!t.draw(1920,1080));
        assert(calls==(code==OSR_FAILED?2u:1u) && !retired && !evals && !barriers);
        assert(t.sr._context==&initial && s_infoContext==&initial);
        assert(State::Instance().changeBackend[1] && State::Instance().newBackend==FFX);
        assert(OpenSr::blocked==(code==OSR_DEVICE_LOST?1u:0u));
    }
    {
        Trial t(1);
        dev.status=-1;assert(!t.draw(1920,1080) && calls==1);dev.status=0;
    }
    puts("PASS OpenSR retry limit, FSR fallback, failed device, stale context and history reset");
    {
        Trial t;
        State::Instance().NVNGX_Engine=NVSDK_NGX_ENGINE_TYPE_UNREAL;
        // A size transition may produce two bad frames. The third must request FSR
        // for this feature once and skip all GPU work until the switch.
        for(unsigned i=0;i<2;++i)
            assert(!t.draw(0,720) && !State::Instance().changeBackend[1] && !ImGui::notices);
        assert(!t.draw(0,720));
        assert(State::Instance().changeBackend[1] && State::Instance().newBackend==FFX && t.sr._fellBack);
        for(unsigned i=0;i<1000;++i) assert(!t.draw(1280,720));
        assert(!OpenSr::blocked && ImGui::notices==1 && !evals && !calls && !barriers);
        assert(t.sr.RenderWidth()==1280 && t.sr.RenderHeight()==720);
    }
    {
        Trial t;
        assert(t.draw(1280,720) && !last.flags);
        for(unsigned i=0;i<1000;++i){
            assert(!t.draw(0,720));
            if(i%2) assert(!t.draw(1280,0));
            assert(t.draw(1280,720) && last.flags==OSR_FRAME_RESET);
            assert(t.draw(1280,720) && !last.flags);
        }
        assert(!OpenSr::blocked && !ImGui::notices && !State::Instance().changeBackend[1]);
        assert(!t.draw(2561,1440) && !t.draw(1280,UINT32_MAX) && !State::Instance().changeBackend[1]);
        t.out.d.Width=2559;
        assert(!t.draw(1280,720) && State::Instance().changeBackend[1]);
        assert(State::Instance().newBackend==FFX && !OpenSr::blocked && ImGui::notices==1);
    }
    puts("PASS OpenSR third invalid extent requests FSR once, 1000 short gaps reset cleanly, no session block");
    {
        Trial t;
        State::Instance().NVNGX_Engine=NVSDK_NGX_ENGINE_TYPE_UNREAL;
        const auto recover=[&](){
            const auto seen=evals;
            assert(!calls && !t.sr._fellBack && !State::Instance().changeBackend[1]);
            assert(t.draw(1280,720) && last.flags==OSR_FRAME_RESET && evals==seen+1);
            assert(t.sr.RenderWidth()==1280 && t.sr.RenderHeight()==720);
        };
        assert(!t.draw(0,720) && !t.draw(1280,0));
        recover();
        assert(!t.draw(2561,1440) && !t.draw(1280,UINT32_MAX));
        recover();
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X]=UINT32_MAX;
        assert(!t.draw(1280,720));
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X]=641;
        assert(!t.draw(1920,1080));
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X]=640;
        recover();
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y]=UINT32_MAX;
        assert(!t.draw(1920,1080));
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y]=360;
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y]=361;
        assert(!t.draw(1920,1080));
        t.p.values[NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y]=360;
        recover();
        t.out.d.Width=2559;
        assert(!t.draw(1920,1080) && barriers==16 && evals==4 && !calls && !t.sr._fellBack);
        assert(t.sr.RenderWidth()==1280 && t.sr.RenderHeight()==720);
        t.out.d.Width=2560;
        assert(t.draw(1920,1080) && last.color.x==640 && last.depth.y==360 && last.motion.y==360);
        assert(barriers==20 && last.flags==OSR_FRAME_RESET);
        assert(t.draw(1280,720) && !last.flags);
        assert(!t.draw(0,0));
        assert(t.draw(1280,720) && last.flags==OSR_FRAME_RESET);
        assert(t.draw(1280,720) && !last.flags);
    }
    {
        Trial t;
        t.sr.low=false;
        t.motion.d.Width=2559;
        assert(!t.draw(1920,1080) && !calls);
        t.motion.d.Width=2560;
        t.p.textures[NVSDK_NGX_Parameter_Depth]=nullptr;
        assert(t.draw(1920,1080) && !last.depth.resource);
        t.p.textures[NVSDK_NGX_Parameter_Depth]=&t.depth;
        t.depth.d.Width=t.depth.d.Height=1; // unused placeholder on preset K with display MV
        assert(t.draw(1920,1080));
        t.sr._preset=OSR_PRESET_L;
        assert(!t.draw(1920,1080));
    }
    {
        Trial t;
        t.p.values[NVSDK_NGX_Parameter_Width]=1920;t.p.values[NVSDK_NGX_Parameter_Height]=1080;
        t.p.values[NVSDK_NGX_Parameter_OutWidth]=2560;t.p.values[NVSDK_NGX_Parameter_OutHeight]=1440;
        assert(t.sr.EvaluateInternal(&t.list,&t.p) && calls==1);
        assert(last.render_width==1920 && last.render_height==1080);
    }
    assert(!s_infoContext);
    assert(DeferredRelease::tasks.size()==2); // one for growth, one for release
    DeferredRelease::tick(3000);assert(!retired && queue.signals==2);
    queue.pending=false;DeferredRelease::tick(5000);assert(retired==2);
    puts("PASS OpenSR zero, overflow, offset, exact extent, display MV, optional depth, undersized output, size fallback and destruction");
}
"""
retire = source[source.index("// The game releases a feature"):source.index("bool OpenSrFeatureDx12::InitInternal(")]
retire = retire.replace("std::thread(", "MockThread(").replace("std::this_thread::sleep_for(", "pauseFor(")
cpp = defines + mock + feature + "};\n" + size_check + retire + methods.replace("std::format(", "format_error(") + driver
with tempfile.TemporaryDirectory() as td:
    exe = Path(td) / "opensr220"
    opts = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-no-pie"] if os.environ.get("SANITIZE") else []
    subprocess.run(["g++", "-std=c++20", "-O1", *opts, "-I", str(sr), "-x", "c++", "-", "-o", str(exe)],
                   input=cpp, text=True, check=True)
    subprocess.run([str(exe)], check=True)
