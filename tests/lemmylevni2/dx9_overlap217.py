"""Run the real DX9 Present/Answer ordering and Stage against a delayed host and padded D3D9 surfaces."""
from pathlib import Path
import argparse
import runpy
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--ref')
args = parser.parse_args()


def source(name):
    path = 'tools/dx9-x86/' + name
    if args.ref:
        return subprocess.check_output(['git', 'show', args.ref + ':' + path], cwd=root, text=True)
    return (root / path).read_text()


def cut(s, start, end):
    i = s.index(start)
    return s[i:s.index(end, i)]


proxy, bridge = source('proxy.cpp'), source('bridge.h')
stage = cut(proxy, '    struct Stage', '\n};\n\n// Never destroyed')
stage = (stage[:stage.index('        bool Wait9(')] +
         "bool Wait9(IDirect3DDevice9*) { ops+='W'; return true; }\n" +
         stage[stage.index('        // source and dest'):])
pack = cut(source('GpuCopy213.h'), 'inline void CopyPackedRows', '} // namespace dx9wire')
present = cut(bridge, '    bool Present(Device* game', '\n};\n\n} // namespace')
# 2.1.19: the game may begin its next frame later (Latency219.h). Older bridges have neither the members nor the header.
late = 'LetGo(' in present
members = cut(bridge, '    // 2.1.19, with the option on (StateHold)', '    // The host starts on its own thread') if late else ''
invoke = cut(proxy, '    inPresent = true;\n', '    if (!done)\n')
# Use the same plain D3D9 doubles as the standalone Stage test.
base = runpy.run_path(str(here / 'bridge_wait216.py'))['CPP'].split('@STAGE@')[0]
base = base.replace('W=8, H=6', 'W=72, H=64').replace('@PACK@', pack)
# A synthetic driver can complete work in parallel, or defer all work until LockRect.
# The clock is in arbitrary ticks. Check the critical path in both cases, never infer hardware speed.
base = base.replace('std::string ops;', '''std::string ops;
unsigned nowTick=0, gpuTicks=0, gpuReady=0, hostReady=0;
bool deferred=false;''')
base = base.replace("ops+='L';", "ops+='L'; nowTick=deferred?nowTick+gpuTicks:std::max(nowTick,gpuReady);")
base = base.replace("ops+=src==", "gpuReady=nowTick+gpuTicks; ops+=src==")
cpp = (f'#define LATE {int(late)}\n' + (f'#include "{root}/tools/dx9-x86/Latency219.h"\n' if late else '') + base + r"""
#include <mutex>
#include <utility>
#include <vector>
// A tick is a millisecond here. H: the game is held, for as long as asked.
int64_t Clock() { return int64_t(nowTick) * 1000; }
struct Rest { void For(int64_t us) { if (us > 0) { ops+='H'; nowTick += unsigned((us + 999) / 1000); } } };
constexpr unsigned StateHold=8, StateBits=0xFF, StateReady=8;
unsigned stateOnAck=0, freedOnAck=0;
using ULONGLONG = uint64_t;
struct Stage;
struct Api {
    using Stage=::Stage;
    static inline HWND hwnd = &view;
    static inline bool lost = false;
    static HWND Window(IDirect3DDevice9*,HWND&) { return hwnd; }
    static bool Lost(IDirect3DDevice9*) { return lost; }
    static bool Describe(IDirect3DSurface9* b, UINT& w, UINT& h, uint32_t& f) {
        w=b->desc.Width; h=b->desc.Height; f=b->desc.Format; return !b->failDesc;
    }
};
using D3D9=Api;
@STAGE@
struct { unsigned typed=0, state=0, menuFrames=0, bridged=0; } status;
std::mutex typedLock;
std::wstring typed;
constexpr unsigned StateMenu=1, AnswerTimeoutMs=30000;
bool menuOpen=false, alive=true, deviceLostOnAck=false;
void MenuChanged(bool open) { menuOpen=open; }
void Native(const char*,...) {}
bool IsWindow(HWND w) { return w && alive; }
bool IsWindowVisible(HWND w) { return !!w; }
ULONGLONG GetTickCount64() { return 101; }
enum class Kind { Frame };
enum class Result { Presented, Failed, DeviceLost };
namespace dx9wire {
struct Frame { uint64_t generation,id; unsigned syncInterval,textCount; wchar_t text[16]; };
}
struct Ack { Result result=Result::Presented; uint64_t frame=0; unsigned state=0,freed=0,error=0; uint64_t generation=42; };
uint64_t sent=0;
int fail=0;
Packed snapshot{};
bool Collect(int,int,Kind,Ack& a,unsigned timeout) {
    ops+='A';
    assert(timeout==30000 && view==snapshot); // Never overwrite the prior host source before ACK.
    nowTick=std::max(nowTick,hostReady);
    a.frame=sent+(fail==2);
    a.state=stateOnAck; a.freed=freedOnAck;
    if(fail==3) a.result=Result::DeviceLost;
    if(deviceLostOnAck) Api::lost=true;
    return fail!=1;
}
bool Post(int,int,Kind,dx9wire::Frame* r,size_t) {
    ops+='T';
    assert(r->id==sent+1 && r->syncInterval==1 && r->generation==42);
    sent=r->id; snapshot=view; return true;
}
struct LinkHandle { int value=0; };
struct Fixture {
    using Device=IDirect3DDevice9;
    using Back=IDirect3DSurface9;
    Stage stage;
    Device* device=nullptr;
    bool disabled=false, pipelined=true, built=true, lost=false;
    HWND window=&view, surface=&view;
    uint64_t frame=0, generation=42, pending=0, sinceStart=0, windowPresentedAt=0, retryAt=0;
@MEMBERS@
    enum class Link { Up, Down, Starting } link=Link::Up;
    struct { LinkHandle pipe,process; } host;
    unsigned faults=0;
    void Fault(const char*,bool=false){ ++faults; }
    void Restart(const char*){ ++faults; }
    bool Connect(Device*){ return true; }
    bool Surface(){return true;}
    bool Started(){return true;}
    bool Ensure(Device* d,UINT w,UINT h,uint32_t f) {
        return built && device==d && stage.width==w && stage.height==h && stage.format==f;
    }
    unsigned Interval(Device*) {return 1;}
@PRESENT@
} bridge;
struct BackRef { IDirect3DSurface9* p; IDirect3DSurface9* Get(){ return p; } };
bool inPresent=false;
bool call(IDirect3DDevice9* game,const RECT* source=nullptr,const RECT* dest=nullptr) {
    BackRef back{&game->back};
@INVOKE@
    return done;
}
int main() {
    IDirect3DDevice9 d;
    auto reset=[&](bool on=true,bool shared=false,bool direct=false) {
        bridge.stage.Release(); bridge.~Fixture(); new (&bridge) Fixture(); d={}; bridge.device=&d;
        Api::lost=deviceLostOnAck=false; alive=true; Api::hwnd=&view; fail=0; sent=0;
        overlap=on; enabled=direct; d.share=shared;
        auto& s=bridge.stage;
        assert(s.Make(&d,W,H,21,false));
        s.width=W; s.height=H; s.format=21;
    };
    unsigned serial=0;
    auto check=[&](const char* order,bool ok=true,const RECT* src=nullptr,const RECT* dst=nullptr) {
        ops.clear(); ++serial;
        for(unsigned i=0;i<Pitch*H;++i) d.back.pixels[i]=serial*2654435761u+i;
        auto prior=view;
        assert(call(&d,src,dst)==ok && !inPresent && !d.mem.locked);
        if(ops!=order) std::fprintf(stderr,"expected %s, observed %s\n",order,ops.c_str());
        assert(ops==order);
        if(!ok || bridge.stage.shared){assert(prior==view);return;}
        for(unsigned y=0;y<H;++y) for(unsigned x=0;x<W;++x) {
            if(dst && (int(y)<dst->top || int(y)>=dst->bottom || int(x)<dst->left || int(x)>=dst->right)) continue;
            prior[y*W+x]=d.back.pixels[y*Pitch+x];
        }
        assert(view==prior && bridge.pending==(bridge.pipelined?sent:0));
    };
    reset(); check("SRLUT");
    for(int i=0;i<4096;++i) check("SRALUT");
    assert(bridge.stage.transfer.received==sent-1 && bridge.stage.transfer.pending==sent);
    check("SRALUT",true,&full);
    check("APRLUT",true,&corner,&corner); check("APRLUT",true,&corner,&corner);
    check("APRLUT",true,&corner,&corner); check("SRALUT");
    reset(false); check("SRLUT"); check("ASRLUT");
    reset(); bridge.pipelined=false; check("SRLUTA"); check("SRLUTA");
    assert(bridge.stage.transfer.received==sent && !bridge.stage.transfer.pending);
    reset(true,true); check("SWT"); check("ASWT");
    reset(true,false,true); check("?DLUT"); check("ADLUT");
    for(int i=1;i<=3;++i) {
        reset(); check("SRLUT"); fail=i; check("SRA",false); assert(bridge.faults==1);
        fail=0; check("SRLUT"); // Failed ACK may never feed a later capture.
    }
    reset(); check("SRLUT"); d.failStretch=true; check("SA",false);
    reset(); check("SRLUT"); d.stagedResult=LOST; check("SRA",false);
    reset(); check("SRLUT"); d.mem.failLock=true; check("SRAL",false);
    reset(); check("SRLUT"); deviceLostOnAck=true; check("SRA",false);
    reset(); check("SRLUT"); d.back.desc.Width++; check("A",false);
    reset(); check("SRLUT"); d.back.desc.Format++; check("A",false);
    reset(); check("SRLUT"); Api::hwnd=&d; check("A",false);
    reset(); check("SRLUT"); alive=false; check("A",false);
    reset(); check("SRLUT"); Api::lost=true; check("A",false);
    reset(); check("SRLUT"); bridge.device=nullptr; check("A",false);
    reset(); check("SRLUT"); bridge.built=false; check("A",false);
    for(bool on : {false,true}) for(bool late : {false,true})
    for(unsigned gpu : {0u,1u,8u,19u}) for(unsigned host : {0u,1u,8u,19u}) {
        reset(on); check("SRLUT");
        nowTick=0; deferred=late; gpuTicks=gpu; hostReady=host;
        check(on ? "SRALUT" : "ASRLUT");
        assert(nowTick==(on&&!late ? std::max(gpu,host) : gpu+host));
    }
#if LATE
    // A game that needs `own` ticks for a frame, and a card that needs `busy` for NR on it. The host has the frame when it is
    // handed over, waits for the card, tells when it was free and how long the frame lay ready, and answers a tick later.
    // When the card took each frame, and when the game began it.
    struct Times { std::vector<unsigned> taken, began; size_t holds=0; };
    const auto session=[&](unsigned state,unsigned own,unsigned busy,int frames) {
        reset(); nowTick=100; hostReady=0; gpuTicks=0; deferred=false; stateOnAck=state; freedOnAck=0; status={};
        Times t;
        unsigned free=0;
        for(int i=0;i<frames;++i) {
            t.began.push_back(nowTick);
            nowTick+=own;
            for(unsigned k=0;k<Pitch*H;++k) d.back.pixels[k]=unsigned(i)*2654435761u+k;
            ops.clear();
            assert(call(&d));
            assert(ops.substr(0,i?6:5)==(i?"SRALUT":"SRLUT") && ops.size()<=size_t(i?7:6)); // The same order, the hold last.
            t.holds+=ops.back()=='H';
            const unsigned handed=ops.back()=='H' ? nowTick-unsigned((bridge.heldFor+999)/1000) : nowTick, got=std::max(handed,free);
            t.taken.push_back(got);
            free=got+busy; hostReady=got+1;
            stateOnAck=state|((got-handed)*1000)<<StateReady; freedOnAck=got*1000;
        }
        return t;
    };
    const auto off=session(0,2,15,4000), on=session(StateHold,2,15,4000);
    assert(!off.holds && on.holds>3800 && off.taken==on.taken);    // Not a frame reaches the card later.
    assert(on.began.back()>=off.began.back()+20);                  // What the game reads is 20 ms and more younger.
    const auto near=session(StateHold,14,15,4000), nearOff=session(0,14,15,4000);
    assert(near.taken==nearOff.taken && near.began.back()>=nearOff.began.back()+8); // Also of a game that waits for nothing itself.
    const auto slow=session(StateHold,16,15,1000), fast=session(StateHold,2,8,1000);
    assert(!slow.holds && !fast.holds);                            // Slower than NR, or fast enough already: left alone.
    // A host that tells nothing (NR off): left alone too. The next frame NR takes begins the measuring again.
    session(StateHold,2,15,400);
    assert(bridge.heldFor>0);
    freedOnAck=0; hostReady=nowTick; ops.clear(); assert(call(&d) && ops=="SRALUT" && !bridge.heldFor && !bridge.anchor);
    // The option goes off, or the host is lost: at once as before.
    session(StateHold,2,15,400);
    assert(bridge.heldFor>0);
    stateOnAck=0; hostReady=nowTick+20; ops.clear(); assert(call(&d) && ops=="SRALUT" && !bridge.heldFor && !bridge.start.After());
    session(StateHold,2,15,400);
    fail=1; ops.clear(); assert(!call(&d) && ops=="SRA" && !bridge.heldFor);
    fail=0; bridge.pipelined=false; stateOnAck=StateHold; bridge.pending=0; ops.clear(); assert(call(&d) && ops=="SRLUTA" && !bridge.heldFor);
    reset(); stateOnAck=freedOnAck=0; hostReady=0;
#endif
    std::puts("PASS DX9 overlap: 4096 fresh frames, 64 delay cases, ACK ownership, partial borders, opt-out, shared, direct, errors and transitions");
}
""")
cpp = cpp.replace('@STAGE@', stage).replace('@PRESENT@', present).replace('@INVOKE@', invoke).replace('@MEMBERS@', members)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'dx9-overlap'
    subprocess.run(['g++', '-x', 'c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-', '-o', exe],
                   input=cpp, text=True, check=True, timeout=120)
    subprocess.run([exe], check=True, timeout=60, cwd=tmp)
