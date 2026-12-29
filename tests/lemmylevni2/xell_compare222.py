"""Exercise the shipped XeLL event order with a recording driver. No real waits or timing claims.
The independent comparison model covers the same-thread, one-sleep-per-frame pattern in
OptiScaler 17fca3b9746a606f75f21b4c421c22468a50cd01 (ffxvi.exe and ffxvi_demo.exe only).
"""
from pathlib import Path
import os
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]/'OptiScaler/low_latency/low_latency_tech'
source=(root/'ll_xell.cpp').read_text(encoding='utf-8-sig')
header=(root/'ll_xell.h').read_text(encoding='utf-8-sig')
def section(text,start,stop):
    i=text.index(start)
    return text[i:text.index(stop,i)]

program=r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <optional>
#include <vector>
#include <utility>
#define LOG_TRACE_LOWLATENCY(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
using IUnknown=int;
enum class MarkerType {SIMULATION_START,SIMULATION_END,RENDERSUBMIT_START,RENDERSUBMIT_END,
                       PRESENT_START,PRESENT_END,OUT_OF_BAND_RENDERSUBMIT_START,OUT_OF_BAND_RENDERSUBMIT_END};
enum {XELL_SIMULATION_START,XELL_SIMULATION_END,XELL_RENDERSUBMIT_START,XELL_RENDERSUBMIT_END,
      XELL_PRESENT_START,XELL_PRESENT_END,SLEEP};
using xell_latency_marker_type_t=int;
struct MarkerParams{uint64_t frame_id;MarkerType marker_type;};
using Trace=std::vector<std::pair<int,uint32_t>>;
constexpr int XELL_RESULT_SUCCESS=0;
struct XeLL {
"""+section(header,'    std::atomic<uint64_t> sent_sleep_frame_ids','    xell_context_handle_t xell_context')+r"""
    Trace trace;
    bool markers_only=false,forced_mode=false,enabled=true,fail=false;
    int xell_context=0;
    bool is_enabled() const{return enabled;}
    int o_xellSleep(int,uint32_t id){trace.emplace_back(SLEEP,id);return fail?1:XELL_RESULT_SUCCESS;}
    void o_xellAddMarkerData(int,uint32_t id,int marker){trace.emplace_back(marker,id);}
    void xell_sleep(uint32_t);
    void add_marker(uint32_t,xell_latency_marker_type_t);
    void set_marker(IUnknown*,const MarkerParams&);
    void set_async_marker(IUnknown*,const MarkerParams&);
    void sleep(std::optional<uint32_t>);
    void marker(uint32_t i,MarkerType m){int dev=1;set_marker(&dev,{i,m});}
};
"""+section(source,'void XeLL::xell_sleep','bool XeLL::init')+section(source,'void XeLL::set_marker','xell_result_t XeLL::xellGetFramesReports')+r"""
// Oracle is a schedule, not a second copy of the implementation. Three consecutive sleeps
// between submit start and end enable deferral for the following frame in the FF16 policy.
Trace reference(bool ff16,bool markersOnly,bool inside,unsigned frames){
    Trace t;
    if(!markersOnly)t.emplace_back(SLEEP,1);
    for(unsigned i=1;i<=frames;++i){
        const bool deferred=ff16&&!markersOnly&&inside&&i>3;
        if(!deferred)t.emplace_back(XELL_RENDERSUBMIT_START,i);
        if(inside&&!markersOnly)t.emplace_back(SLEEP,i+1);
        if(deferred)t.emplace_back(XELL_RENDERSUBMIT_START,i);
        t.emplace_back(XELL_RENDERSUBMIT_END,i);
        if(!inside&&!markersOnly)t.emplace_back(SLEEP,i+1);
    }
    return t;
}
int main(){
    unsigned compared=0,differences=0;
    for(bool only:{false,true})for(bool inside:{false,true})for(unsigned count:{1u,2u,3u,4u,64u,128u}){
        XeLL current;current.markers_only=only;current.sleep(1);
        for(unsigned i=1;i<=count;++i){
            current.marker(i,MarkerType::RENDERSUBMIT_START);
            if(inside)current.sleep(i+1);
            current.marker(i,MarkerType::RENDERSUBMIT_END);
            if(!inside)current.sleep(i+1);
        }
        assert(current.trace==reference(false,only,inside,count));
        bool changed=current.trace!=reference(true,only,inside,count);
        assert(changed==(!only&&inside&&count>3));
        differences+=changed;++compared;
    }
    // Local policy also suppresses markers for failed, absent and superseded sleep IDs.
    XeLL guard;
    guard.marker(0,MarkerType::RENDERSUBMIT_START);assert(guard.trace.empty());
    guard.fail=true;guard.sleep(0);guard.marker(0,MarkerType::RENDERSUBMIT_START);
    assert(guard.trace==Trace({{SLEEP,0}}));
    guard.fail=false;
    for(unsigned i=0;i<2048;i++){
        guard.trace.clear();guard.sleep(i);guard.sleep(i+64);
        guard.set_async_marker(nullptr,{i,MarkerType::OUT_OF_BAND_RENDERSUBMIT_START});
        guard.set_async_marker(nullptr,{i+64,MarkerType::OUT_OF_BAND_RENDERSUBMIT_START});
        assert(guard.trace==Trace({{SLEEP,i},{SLEEP,i+64},{80860000,i+64}}));
    }
    guard.trace.clear();guard.sleep(UINT32_MAX);guard.marker(UINT32_MAX,MarkerType::RENDERSUBMIT_END);
    assert(guard.trace==Trace({{SLEEP,UINT32_MAX},{XELL_RENDERSUBMIT_END,UINT32_MAX}}));
    guard.forced_mode=true;guard.enabled=false;guard.trace.clear();
    guard.sleep(7);guard.marker(7,MarkerType::RENDERSUBMIT_END);assert(guard.trace.empty());
    assert(compared==24 && differences==3);
    std::printf("PASS xell_compare222 %u schedules, %u FF16 differences, 2048 slot checks\n",compared,differences);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'xell'
    subprocess.run([os.getenv('CXX','g++'),'-std=c++20','-O2','-Wall','-Wextra','-Werror',
                    '-Wno-unused-parameter','-x','c++','-','-o',exe],input=program,text=True,check=True)
    subprocess.run([exe],check=True,timeout=30)
