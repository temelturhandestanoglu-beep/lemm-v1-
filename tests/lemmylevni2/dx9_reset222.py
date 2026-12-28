"""CoD2. Execute the production DX9 handoff, ACK validation and DXGI resize branch on a CPU stub.
The companion installed test exercises D3D9, the x86 proxy and the x64 host on Windows.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
src = parser.parse_args().root / 'tools/dx9-x86'
bridge, host, wire = [(src / f).read_text(encoding='utf-8-sig') for f in ('bridge.h', 'host.cpp', 'dx9_wire.h')]


def cut(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)]


# Only replace initial swapchain creation. Resizing, same-size rebind, stage ownership and
# error branches stay as shipped. The Windows program tests the initial creation as well.
body = cut(host, '    Result Build(', '    // Answers the frame;')
body = body[:body.index('        if (!swap)')] + '        if (!swap) return Result::Failed;\n' + \
       body[body.index('        else\n        {\n            DXGI_SWAP_CHAIN_DESC1 desc'):]

cpp = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <string>
#include <utility>
#include <vector>
using UINT=unsigned;
using DWORD=unsigned;
using HRESULT=int;
using HWND=void*;
using HANDLE=void*;
using SIZE_T=size_t;
using DXGI_FORMAT=unsigned;
constexpr unsigned DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_B8G8R8A8_UNORM=87, DXGI_FORMAT_R8G8B8A8_UNORM=28,
                   DXGI_FORMAT_R10G10B10A2_UNORM=24, D3D11_REQ_TEXTURE2D_U_OR_V_DIMENSION=16384;
constexpr unsigned AnswerTimeoutMs=30000, StateMenu=1, StateReady=8, StateBits=255;
constexpr int FILE_MAP_READ=1, FALSE=0, DUPLICATE_SAME_ACCESS=2;
bool FAILED(HRESULT hr) {return hr<0;}
template<class... T> void Log(T...){}
namespace dx9wire {
@ENUM@
@BUILD@
}
using namespace dx9wire;
struct Ack { Result result=Result::Failed; uint64_t frame=0,generation=0; unsigned state=0,freed=0,error=0; };
struct DXGI_SWAP_CHAIN_DESC1 { unsigned Width,Height,Format,Flags; };
struct D3D11_TEXTURE2D_DESC { unsigned Width=0, Height=0, Format=0, ArraySize=1, MipLevels=1;
    struct {unsigned Count=1;} SampleDesc{};
} resource;
struct Shared { void GetDesc(D3D11_TEXTURE2D_DESC* out){*out=resource;} Shared* operator->(){return this;} };
#define IID_PPV_ARGS(x) x
struct Device { int OpenSharedResource(HANDLE,Shared*) {return 0;} } game;
int resets=0, checks=0, failed=0;
std::map<std::string,unsigned> errors;
void expect(bool ok,const char* message) {
    ++checks;
    if(!ok) { ++failed; ++errors[message]; }
}
void invalidate(){ ++resets; }
struct Swap {
    DXGI_SWAP_CHAIN_DESC1 desc {1024,768,87,8};
    int changes=0;
    bool bound=false, badSize=false;
    int GetDesc1(DXGI_SWAP_CHAIN_DESC1* out){*out=desc;return 0;}
    void ClearState(){bound=false;}
    int ResizeBuffers(UINT n,UINT w,UINT h,DXGI_FORMAT next,UINT flags){
        assert(n==0 && flags==8);
        if(bound) return -1; // prior RTV still bound on the host's D3D11 context
        ++changes;
        desc.Width=w+badSize;desc.Height=h;
        if(next)desc.Format=next;
        return 0;
    }
};
struct Holder { HANDLE value=nullptr; void reset(HANDLE h=nullptr){ value=h; } };
void* MapViewOfFile(HANDLE h,int,int,int,SIZE_T size){return size ? h : nullptr;}
HWND child=reinterpret_cast<HWND>(uintptr_t(123));
struct Host {
    dx9wire::Build build{};
    Swap raw, *swap=&raw, *context=&raw;
    Device* device=&game;
    HWND surface=child;
    Shared shared;
    Holder section;
    void* view=nullptr;
    bool built=false;
    DWORD dx9Game=964;
    void (*resetHistory)() = invalidate;
    void Release(){built=false;section.reset();view=nullptr;}
@HOST@
};
Host hostSide;
HANDLE GetCurrentProcess(){return &game;}
bool DuplicateHandle(HANDLE,HANDLE h,HANDLE,HANDLE* out,int,int,int){*out=h;return true;}
bool Setting(const wchar_t*,bool fallback){return fallback;}
struct Stage {
    unsigned width=0,height=0,format=0,wire=87;
    bool live=false, texture=false;
    HANDLE shared=nullptr;
    Holder section;
    void Release(){width=height=format=0;shared=nullptr;section.reset();live=false;}
    bool Made()const{return live;}
    bool Make(Device*,unsigned w,unsigned h,unsigned,bool){
        assert(!live);
        live=true;
        if(texture)shared=child;else section.reset(child);
        resource={w,h,87};
        return true;
    }
};
struct Api { static constexpr const char* Name="D3D9"; };
struct {unsigned unhooked=0,transport=0,width=0,height=0,state=0,menuFrames=0,bridged=0;} status;
bool menuOpen=false;
void MenuChanged(bool){}
void TraceFrame(Stage*,uint64_t,uint64_t,bool){}
Ack response;
bool wrongDrop=false;
int drops=0,received=0;
bool Collect(HANDLE,HANDLE,Kind,Ack& ack,DWORD timeout) {
    assert(timeout==30000); ++received;ack=response;return true;
}
bool Request(HANDLE,HANDLE,Kind kind,const void* message,size_t,Ack& ack,DWORD=0) {
    if(kind==Kind::Drop) { ++drops;hostSide.Release();ack.result=Result::Ready; }
    else { assert(kind==Kind::Build);ack.result=hostSide.Build(*static_cast<const dx9wire::Build*>(message)); }
    ack.generation=hostSide.build.generation-(wrongDrop && kind==Kind::Drop);
    return true;
}
struct Proxy {
    Device* device=&game;
    Stage stage;
    struct {Holder pipe,process;}host;
    HWND surface=child;
    bool built=false;
    enum class Link { Up,Down } link=Link::Up;
    uint64_t pending=0, generation=0, sinceStart=0;
    unsigned faults=0,told=0,ready=0;
    void Fault(const char*,bool=false){ ++faults;built=false;link=Link::Down; }
@DROP@
@ENSURE@
@ANSWER@
};
int main(){
    Proxy bridge;
    unsigned serial=0;
    auto stage=[&](UINT w,UINT h,bool texture=false,unsigned format=21) {
        bridge.stage.texture=texture;
        const bool ok=bridge.Ensure(&game,w,h,format);
        return ok && bridge.generation==hostSide.build.generation && hostSide.raw.desc.Width==w &&
               hostSide.raw.desc.Height==h && hostSide.built && bridge.built && bridge.stage.live;
    };
    auto queue=[&] {
        response={Result::Presented,++serial,bridge.generation,0,0,0};
        bridge.pending=serial;
    };
    expect(stage(1024,768),"initial bind");
    int start=resets;
    queue(); bridge.Drop();
    expect(drops==1 && received==1 && !bridge.stage.live && !bridge.pending,"Drop drains once before release");
    expect(stage(1024,768) && resets==start+1 && !hostSide.raw.changes,"same-size reset invalidates once without resize");
    start=resets;
    expect(stage(1024,768) && resets==start,"steady frame keeps history");
    hostSide.raw.bound=true;
    expect(stage(1920,1080),"bound RTV released before ResizeBuffers");
    hostSide.raw.bound=false;
    bridge=Proxy{};hostSide=Host{};hostSide.swap=hostSide.context=&hostSide.raw;
    const std::pair<UINT,UINT> chain[]={{1024,768},{1920,1080},{2560,1440},{1920,1080},
                                      {1024,768},{1024,768},{2560,1440},{1024,768}};
    for(unsigned i=0;i<1024;++i) {
        const auto [w,h]=chain[i%8];
        const bool texture=(i/8)%2;
        const int before=hostSide.raw.changes, history=resets;
        const bool resize=hostSide.raw.desc.Width!=w || hostSide.raw.desc.Height!=h;
        bridge.Drop();
        expect(stage(w,h,texture,(i&1)?21:22),"rapid A-B-A, both transports and input formats");
        expect(hostSide.raw.changes-before==int(resize),"one DXGI resize per dimension change");
        expect(resets-history==int(!resize),"no double history invalidation");
        expect(hostSide.build.pitch==4*w && status.transport==(texture?1u:2u),"packed transport");
        queue();
        if(i%2)expect(bridge.Answer(),"synchronous ACK");
    }
    expect(!bridge.faults && received==int(serial),"all frames accounted for");
    queue();--response.generation;
    expect(!bridge.Answer() && !bridge.pending && bridge.faults==1,"retired generation ACK rejected");
    bridge=Proxy{};hostSide=Host{};hostSide.swap=hostSide.context=&hostSide.raw;
    expect(stage(1024,768),"fresh host");
    wrongDrop=true;bridge.Drop();wrongDrop=false;
    expect(!bridge.built && bridge.faults==1,"retired drop ACK rejected");
    for(unsigned i=0;i<8;++i){
        Host host;
        dx9wire::Build b{};
        b.window=123;b.generation=1;b.width=1024;b.height=768;b.pitch=4096;b.format=87;b.handle=123;
        b.transport=Transport::SharedMemory;
        if(i==0)b.width=0;
        if(i==1)b.height=0;
        if(i==2)--b.pitch;
        if(i==3)b.format=28;
        if(i==4)b.transport=static_cast<Transport>(99);
        if(i==5)b.generation=0;
        if(i==6)b.width=UINT32_MAX;
        if(i==7) { b.transport=Transport::SharedTexture;resource={1024,768,87};resource.SampleDesc.Count=2; }
        expect(host.Build(b)!=Result::Ready && !host.raw.changes,"invalid generation, geometry, pitch, format or transport");
    }
    Host host;
    dx9wire::Build request{};
    request.window=123;request.generation=7;request.width=1024;request.height=768;
    request.pitch=4096;request.format=87;request.handle=123;request.transport=Transport::SharedMemory;
    expect(host.Build(request)==Result::Ready,"fresh serial");
    expect(host.Build(request)!=Result::Ready,"duplicate build refused");
    request.generation=8;request.height=1080;host.raw.badSize=true;
    expect(host.Build(request)!=Result::Ready,"driver returned wrong buffer size");
    for(auto& [what,n] : errors) std::printf("FAIL %4u %s\n",n,what.c_str());
    std::printf("DX9 reset CPU: %d checks, %d failures\n", checks,failed);
    return failed!=0;
}
'''
for key, part in {
    'ENUM': cut(wire, 'enum class Kind', '// Ack::state'),
    'BUILD': cut(wire, 'struct Build\n', '// text:'),
    'HOST': body,
    'DROP': cut(bridge, '    void Drop()', '    bool Connect('),
    'ENSURE': cut(bridge, '    bool Ensure(Device* game', '    // True when the host presented'),
    'ANSWER': cut(bridge, '    bool Answer()', '    // Only the D3D9 memory transport'),
}.items():
    cpp = cpp.replace('@' + key + '@', part)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'reset'
    subprocess.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-fno-sanitize-recover=all',
                    '-fsanitize=address,undefined','-no-pie','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
    subprocess.run([exe],cwd=tmp,check=True,timeout=20)
