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
start = source('Latency219.h').replace('#pragma once', '') if late else ''
# (the first one, reckoned from the last answer, could only be asked for its time)
held = 'bridge.start.' + ('Held()' if 'bool Held()' in start else 'After()')
cpp = (f'#define LATE {int(late)}\n#define HELD {held}\n' + start + base + r"""
#include <array>
#include <mutex>
#include <utility>
#include <vector>
// A tick is a millisecond here. H: the game is held, for as long as asked (however often it is asked in a row).
int64_t Clock() { return int64_t(nowTick) * 1000; }
struct Rest {
    bool Able() { return true; }
    void For(int64_t us) { if (us > 0) { if (ops.empty() || ops.back()!='H') ops+='H'; nowTick += unsigned((us + 999) / 1000); } }
};
constexpr unsigned StateHold=8, StateBits=0xFF, StateReady=8;
unsigned stateOnAck=0, freedOnAck=0;
using ULONGLONG = uint64_t;
struct Stage;
struct Api {
    using Stage=::Stage;
    static inline HWND hwnd = &view;
    static inline bool lost = false;
    static inline unsigned failAt=0;
    static HWND Window(IDirect3DDevice9*,HWND&) { return hwnd; }
    static bool Lost(IDirect3DDevice9*) { return lost || (failAt && !--failAt); }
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
    if(fail==4) --a.generation; // A real serial on a retired surface is not our answer.
    a.state=stateOnAck; a.freed=freedOnAck;
    if(fail==3) a.result=Result::DeviceLost;
    if(deviceLostOnAck) Api::lost=true;
    return fail!=1;
}
// A host with a card that needs `busy` for NR on a frame: it has the frame when it is handed over, waits for the card, tells when
// that was free (at once: the beat; and with the answer a tick later) and how long the frame had lain ready.
struct Card {
    bool on=false, mute=false;
    unsigned state=0, busy=0, free=0, beat=~0u, answer=~0u;
    std::vector<unsigned> taken;
} card;
bool Post(int,int,Kind,dx9wire::Frame* r,size_t) {
    ops+='T';
    assert(r->id==sent+1 && r->syncInterval==1 && r->generation==42);
    sent=r->id; snapshot=view;
    if(card.on) {
        const unsigned got=std::max(nowTick,card.free);
        card.taken.push_back(got); card.free=got+card.busy;
        card.beat=card.mute ? ~0u : got; card.answer=hostReady=got+1;
        stateOnAck=card.state|((got-nowTick)*1000)<<StateReady; freedOnAck=card.mute ? 0 : got*1000;
    }
    return true;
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
    struct {
        LinkHandle pipe,process;
        bool tells=true;
        bool Tells() const { return tells; }
        uint32_t Began(uint64_t id) const { assert(id==sent); return nowTick>=card.beat ? card.beat*1000 : 0; }
        bool Answered() const { return nowTick>=card.answer; }
    } host;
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
        if(!ok || bridge.stage.shared || !d.back.desc.Width){assert(prior==view);return;}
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
    for(int i=1;i<=4;++i) {
        reset(); check("SRLUT"); fail=i; check("SRA",false); assert(bridge.faults==1);
        fail=0; check("SRLUT"); // Failed ACK may never feed a later capture.
    }
    reset(); check("SRLUT"); d.failStretch=true; check("SA",false);
    reset(); check("SRLUT"); d.stagedResult=LOST; check("SRA",false);
    // Device lost during a capture, after the first two cooperative checks.
    reset(); check("SRLUT"); d.stagedResult=LOST; Api::failAt=3; check("SRA",false);
    assert(bridge.lost && !bridge.faults && !bridge.pending && !Api::failAt);
    d.stagedResult=0; check("SRLUT");
    assert(!bridge.lost && !bridge.faults);
    reset(); check("SRLUT"); d.mem.failLock=true; check("SRAL",false);
    reset(); check("SRLUT"); deviceLostOnAck=true; check("SRA",false);
    reset(); check("SRLUT"); d.back.desc.Width++; check("A",false);
    reset(); check("SRLUT"); d.back.desc.Format++; check("A",false);
    reset(); check("SRLUT"); Api::hwnd=&d; check("A",false);
    reset(); check("SRLUT"); alive=false; check("A",false);
    reset(); check("SRLUT"); Api::lost=true; check("A",false);
    assert(bridge.lost && !bridge.faults && !bridge.pending);
    // First valid input after a reset. No speculative read while the device is lost.
    Api::lost=false;
    check("SRLUT");
    assert(!bridge.lost && !bridge.faults);
    bridge.stage.Release();
    assert(!bridge.stage.packedValid && !bridge.stage.overlap && !bridge.stage.early.ready);
    reset(); check("SRLUT"); d.back.desc.Width=0; check("",true);
    assert(!bridge.faults && bridge.pending==sent); // provisional buffer cannot post a frame
    d.back.desc.Width=W; check("SRALUT");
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
    // A game that needs `own` ticks for a frame, and lets the card draw until `drawn` after it began it. When the card took each
    // frame, when the game began it, and how many it was held before. From frame `at` on NR needs `then`, after a pause of the
    // game, with no beat told for so many frames.
    struct Times { std::vector<unsigned> taken, began; size_t holds=0; };
    struct Turn { int at=1<<30; unsigned then=0, pause=0; int mute=0; };
    const auto session=[&](unsigned state,unsigned own,unsigned busy,int frames,Turn turn={},unsigned drawn=0,bool keep=false) {
        if(!keep) {
            reset(); nowTick=100; hostReady=0; status={}; stateOnAck=state; freedOnAck=0; card={}; card.on=true;
            card.state=state; card.busy=busy;
        }
        Times t;
        for(int i=0;i<frames;++i) {
            if(i==turn.at && turn.then) card.busy=turn.then;
            card.mute=i>=turn.at && i<turn.at+turn.mute;
            t.began.push_back(nowTick);
            nowTick+=own+(i==turn.at+1 ? turn.pause : 0);
            // (the copy is behind the drawing: read back that much after it was asked for)
            deferred=false; gpuTicks=drawn>own ? drawn-own : 0;
            for(unsigned k=0;k<Pitch*H;++k) d.back.pixels[k]=unsigned(i)*2654435761u+k;
            ops.clear();
            const bool first=bridge.pending==0;
            assert(call(&d));
            assert(ops.substr(0,first?5:6)==(first?"SRLUT":"SRALUT") && ops.size()<=size_t(first?6:7)); // The same order, the hold last.
            t.holds+=ops.back()=='H';
        }
        gpuTicks=0;
        t.taken=card.taken;
        return t;
    };
    const auto off=session(0,2,15,4000), on=session(StateHold,2,15,4000);
    assert(!off.holds && on.holds>3800 && off.taken==on.taken);    // Not a frame reaches the card later.
    assert(on.began.back()>=off.began.back()+20);                  // What the game reads is 20 ms and more younger.
    // Every frame is begun with NR on the one before it, not a beat sooner: the card draws one frame beside every NR.
    for(size_t i=1000;i<on.began.size();++i) assert(on.began[i]>=on.taken[i-1] && on.began[i]+2<=on.taken[i]);
    // Slower than NR, nearly as slow, or fast enough already: left alone. So is one the card draws for as long as it waits.
    for(const auto& [own,busy,drawn] : { std::array<unsigned,3>{16,15,0}, {14,15,0}, {2,8,0}, {2,15,15} }) {
        const auto was=session(0,own,busy,1000,{},drawn), is=session(StateHold,own,busy,1000,{},drawn);
        assert(is.taken==was.taken && is.holds<=(drawn ? 12u : 0u) && !HELD);
    }
    // A loading screen, a beat or many of them lost, a scene that is suddenly light or heavy: no frame after it is held by what was
    // measured before. The frame that was begun before the turn could be seen may be late, and the next two (Lost).
    const auto change=[&](unsigned from,Turn turn) {
        turn.at=1000;
        const auto was=session(0,8,from,1200,turn), is=session(StateHold,8,from,1200,turn);
        int late=0; unsigned most=0;
        for(size_t i=1002;i<was.taken.size();++i) {
            const int a=int(was.taken[i]-was.taken[i-1]), b=int(is.taken[i]-is.taken[i-1]);
            if(b>a+1) { ++late; most=std::max(most,unsigned(b-a)); }
        }
        std::printf("%u to %u ticks, a pause of %u, %d beats lost: %d frames late, %u ticks at most\n",from,turn.then?turn.then:from,turn.pause,turn.mute,late,most);
        return std::pair(late,most);
    };
    assert(session(StateHold,8,33,1000).holds>800);                // (held until then)
    assert(!change(33,{0,16,600,0}).first);
    assert(!change(16,{0,33,600,0}).first);
    assert(!change(33,{0,16,0,1}).first);
    assert(!change(33,{0,16,0,60}).first);
    assert(!change(16,{0,33,0,0}).first);
    const auto light=change(33,{0,16,0,0});
    assert(light.first<=3 && light.second<=12);
    // A host that tells nothing any more (NR off): not a tick is waited beyond its answer. The hold comes back with the beat.
    session(StateHold,2,15,400);
    assert(HELD && bridge.heldFor>0);
    const auto mute=session(StateHold,2,15,300,{0,0,0,300},0,true);
    assert(mute.holds<=2 && !HELD && !bridge.heldFor && mute.taken.back()-mute.taken[mute.taken.size()-300]<=300*15+1);
    session(StateHold,2,15,300,{},0,true);
    assert(HELD && bridge.heldFor>0);
    // One that does not write the beat down (an older host): nothing is ever held.
    reset(); bridge.host.tells=false; nowTick=100; hostReady=0; status={}; stateOnAck=StateHold; freedOnAck=0; card={}; card.on=true;
    card.state=StateHold; card.busy=15;
    assert(!session(StateHold,2,15,400,{},0,true).holds);
    // The option goes off, or the host is lost: at once as before.
    session(StateHold,2,15,400);
    assert(bridge.heldFor>0);
    card.state=0; ops.clear(); assert(call(&d)); ops.clear(); assert(call(&d) && ops=="SRALUT" && !bridge.heldFor && !HELD);
    session(StateHold,2,15,400);
    card.on=false; fail=1; ops.clear(); assert(!call(&d) && ops=="SRA" && !bridge.heldFor);
    fail=0; bridge.pipelined=false; stateOnAck=StateHold; bridge.pending=0; ops.clear(); assert(call(&d) && ops=="SRLUTA" && !bridge.heldFor);
    card={};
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
