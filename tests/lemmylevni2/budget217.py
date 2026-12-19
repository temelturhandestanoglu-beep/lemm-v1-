"""Replay a real format trace and exercise the automatic cache against counted D3D12/Vulkan signals."""
from pathlib import Path
import re
import sys

from cronos216 import cpp, run_trial

# 2.1.16 Cronos. Elapsed ms between the last session's 75 frame-buffer lines.
# Initial format 10, then strictly alternating 26 and 10. No absolute times or identifiers.
intervals = [
    18631, 9879, 27, 42882, 28, 33182, 787, 2427, 8490, 3306, 351, 592, 1390, 37248, 72, 418, 1000, 7070,
    1573, 22317, 7637, 15458, 10631, 24544, 50, 192, 73, 15619, 511, 2571, 1106, 1051, 1592, 51076, 22, 2832,
    121, 6243, 1558, 391, 912, 2264, 644, 2408, 686, 7284, 238, 3640, 4250, 1728, 742, 4648, 1330, 879, 7585,
    1512, 1957, 798, 892, 10516, 1337, 468, 2192, 5831, 1722, 23441, 47, 1341, 750, 229, 708, 21, 896, 1166,
]
assert len(intervals) == 74 and sum(intervals) == 430010
if len(sys.argv) > 1:
    # Optionally compare the anonymised fixture with the locally supplied original.
    session = Path(sys.argv[1]).read_text(encoding="utf-8").rsplit("ACO: the network runs", 1)[-1]
    frames = [line for line in session.splitlines() if "frame buffers" in line]
    assert len(frames) == 75
    stamps = []
    for i, line in enumerate(frames):
        assert line.endswith("frame buffers 1708x960 for dynamic resolution, colour allocation 1708x960 "
                             f"DXGI {26 if i % 2 else 10}, motion allocation 2560x1440 DXGI 34")
        h, m, s, ms = map(int, re.split("[:.]", line[:12]))
        stamps.append(((h * 60 + m) * 60 + s) * 1000 + ms)
    assert [y - x for x, y in zip(stamps, stamps[1:])] == intervals
    print("PASS original 75 records, formats, extents and all 74 intervals", flush=True)

fixture = cpp[:cpp.index("// Independent simulation.")]
fixture = fixture.replace("namespace nr {void logf(const char*,...) {}}", r"""
#include <cstdarg>
namespace nr {
char message[512];
void logf(const char* fmt,...) __attribute__((format(printf,1,2)));
void logf(const char* fmt,...){
    va_list args;
    va_start(args,fmt);
    int n=std::vsnprintf(message,sizeof message,fmt,args);
    va_end(args);
    assert(n>0 && size_t(n)<sizeof message);
}
}
""")
fixture = fixture.replace("bool known=true;", "bool known=true; mutable UINT64 reads=0;")
fixture = fixture.replace("u=used;b=budget;", "++reads;u=used;b=budget;")

tests = r"""
constexpr auto option="LEMMY_217_ADAPTIVE_VRAM";
constexpr unsigned times[]={@intervals@};
Geometry bucket(UINT fmt,UINT w=2560,UINT h=1440,UINT mw=3840,UINT mh=2160,bool padded=false){
    auto g=shape(fmt,w,h);
    g.bucketed=true;
    g.colourWidth=padded?mw:w;
    g.colourHeight=padded?mh:h;
    g.motionWidth=mw;
    g.motionHeight=mh;
    return g;
}
const auto wide=bucket(10),packed=bucket(26);
void consistent(const Trial& t){
    auto& s=t.s;
    auto& c=s.floatCache;
    assert(c.checks==s.vram.reads && c.pressureEvictions+c.expired<=c.evictions);
    assert(c.stores==s.alternateHits+c.evictions+bool(s.alternate.result));
    assert(c.peakBytes<=(c.adaptive?256:200)*MiB && !s.drains);
    assert(c.residentBytes==(s.alternate.result?s.FrameBytes(s.alternate.geometry,s.alternate.resultDesc):0));
    assert(s.buried.empty() && s.graveyard.empty() && s.alternate.result!=s.result);
}
void replay(Geometry f, Geometry p, bool enabled, int expected, bool known=true){
    Trial t(f);
    auto& s=t.s;
    s.vram.known=known;
    assert(s.floatCache.adaptive==enabled);
    for(unsigned i=0;i<std::size(times);++i){
        now+=times[i];
        t.change(i%2?f:p);
        consistent(t);
        assert(s.alternateHits+s.floatCache.misses==i+1);
    }
    assert(t.allocated==expected && s.alternateHits==75u-expected);
    s.LogFloatCache();
    std::printf("PASS %ux%u, colour %llux%u, motion %ux%u, known %d, sets %d, %s\n",
                f.width,f.height,(unsigned long long)f.colourWidth,f.colourHeight,f.motionWidth,f.motionHeight,
                int(known),t.allocated,nr::message);
}
int main(){
    assert(!unsetenv(option) && Session{}.floatCache.adaptive);
    // Each session snapshots its own setting. Changing the environment cannot affect an active frame.
    {
        Trial automatic(wide);
        assert(!setenv(option,"0",1));
        Trial legacy(wide);
        assert(!setenv(option,"1",1));
        assert(automatic.s.floatCache.adaptive && !legacy.s.floatCache.adaptive && Session{}.floatCache.adaptive);
    }
    for(auto bad:{"","0","00","01","11","1x"," 1","1 ","true","false","-1"}){
        assert(!setenv(option,bad,1) && !Session{}.floatCache.adaptive);
    }
    assert(Session::FrameBytes(wide)==189.890625*MiB);
    assert(Session::FrameBytes(packed)==210.9375*MiB);
    const char* options[]={"0","1","1x",nullptr};
    for(auto value:options){
        if(value)assert(!setenv(option,value,1));
        else assert(!unsetenv(option));
        const bool on=!value || std::string(value)=="1";
        std::printf("Testing override %s\n",value ? value : "(unset)");

        replay(bucket(10,1708,960,2560,1440),bucket(26,1708,960,2560,1440),on,2);
        replay(wide,packed,on,on?2:38);
        replay(bucket(10,2560,1440,3840,2160,true),bucket(26,2560,1440,3840,2160,true),on,on?3:75);
        replay(bucket(10,3840,2160),bucket(26,3840,2160),on,75);
        replay(wide,packed,on,75,false);
    }
    // All remaining admission, failure and soak cases run without an override.
    assert(!std::getenv(option) && Session{}.floatCache.adaptive);
    // A padded synthetic target exactly at the 256 MiB cap, then one pixel column over.
    for(unsigned extra:{0u,1u}){
        auto f=wide,p=packed;
        f.colourWidth=p.colourWidth=6031+extra;
        f.colourHeight=p.colourHeight=2048;
        auto targetF=target(f);
        assert(Session::FrameBytes(f,ResultDesc(&targetF,f))==256*MiB+extra*2048*8);
        Trial t(f);
        t.change(p);
        assert(!t.s.alternate.result);
        t.change(f); t.change(p);
        assert(bool(t.s.alternate.result)==!extra);
        if(!extra)assert(t.s.floatCache.residentBytes==256*MiB);
        else assert(t.s.floatCache.sizeRejects>=2);
        consistent(t);
    }
    // First large departure has no proof of a round trip. Reject even with ample budget.
    {
        Trial t(packed);
        t.change(wide);
        assert(!t.s.alternate.result && t.s.floatCache.coldRejects==1 && t.s.vram.reads==0);
        t.change(packed); t.change(wide);
        assert(t.s.alternate.result && t.s.alternateHits==1 && t.allocated==3);
        consistent(t);
    }
    // Exact byte boundary, release on verified pressure or unknown budget, no extra hot-loop reads.
    for(int scenario=0;scenario<8;++scenario){
        Trial t(wide);
        auto& s=t.s; auto& c=s.floatCache;
        auto allowed=14400*MiB;
        s.vram.used=allowed-3*s.FrameBytes(packed)+int(scenario==0);
        t.change(packed); t.change(wide);
        if(!scenario){
            assert(!s.alternate.result && c.low==1 && !c.pressureEvictions);
            consistent(t); continue;
        }
        assert(s.alternate.result && c.peakBytes==s.FrameBytes(packed));
        auto reads=s.vram.reads;
        for(int frame=0;frame<999;frame++){++now;s.CheckAlternate(s.net,wide,false);}
        assert(s.alternate.result && s.vram.reads==reads);
        ++now;
        if(scenario==1)++s.vram.used;
        if(scenario==2)s.vram.known=false;
        if(scenario==3)s.vram.used=0;
        if(scenario==4)s.vram.budget=0;
        if(scenario==5)s.hooks.vramBudgetMb=15000;
        if(scenario==6)now+=59000;
        if(scenario==7){
            // Last-minute pressure, after an idle check but before restore.
            s.CheckAlternate(s.net,packed,false);
            t.retire(packed);
            auto targetP=target(packed);
            ++s.vram.used;
            assert(!s.RestoreAlternate(packed,&targetP));
            // Normal allocation may admit the smaller set after this large one is released.
        } else s.CheckAlternate(s.net,wide,false);
        assert(!s.alternate.result && c.evictions==1 && !c.residentBytes);
        assert(c.pressureEvictions==unsigned(scenario==1||scenario==5||scenario==7));
        if(scenario==7){t.create(packed);t.finish();assert(c.residentBytes==s.FrameBytes(wide));}
        assert(c.unknown==unsigned(scenario>=2&&scenario<=4) && c.expired==unsigned(scenario==6));
        consistent(t);
    }
    // No carry-over of demand through a changed model, expiry or a drain.
    for(int scenario=0;scenario<3;++scenario){
        Trial t(wide);
        t.change(packed);
        if(!scenario)now+=60000;
        if(scenario==1){
            auto changed=t.s.net;
            ++changed.model;
            t.s.CheckAlternate(changed,wide,false);
        }
        if(scenario==2)t.s.FreeBuried(true);
        t.change(wide);
        assert(!t.s.alternate.result && t.s.floatCache.coldRejects==1);
        consistent(t);
    }
    // Alternation with a pressure episode every 3,600 changes.
    {
        Trial t(wide);
        auto& s=t.s;
        for(unsigned hour=0;hour<24;++hour){
            for(unsigned i=0;i<3600;++i){
                now+=1000;
                t.change(i%2?wide:packed);
                consistent(t);
                assert(s.alternate.result);
            }
            now+=1000;
            s.vram.used=14000*MiB;
            s.CheckAlternate(s.net,wide,false);
            assert(!s.alternate.result);
            s.vram.used=11500*MiB;
            consistent(t);
        }
        auto& c=s.floatCache;
        assert(t.allocated==25 && s.alternateHits==86376 && c.misses==24 && c.pressureEvictions==24);
        s.LogFloatCache();
        assert(std::string(nr::message).find("adaptive=1 hits=86376 misses=24 stores=86400 evictions=24 "
                                             "pressure_evictions=24 expired=0")!=std::string::npos);
        std::printf("PASS simulated day, %d sets, %s\n",t.allocated,nr::message);
    }
}
"""
run_trial(fixture + tests.replace("@intervals@", ", ".join(map(str, intervals))))
