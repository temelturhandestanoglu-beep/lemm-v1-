"""Exercise the actual benchmark clock, dropped samples and 1% low calculation without a GPU."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
opti = root / "OptiScaler"
ui = (opti / 'menu/menu_common.cpp').read_text()
audit = (opti / 'misc/FrameAudit221.h').read_text()
assert 'LemmyBench222::Feed' in audit, "RED: no real-frame source when the file trace is disabled"
assert audit.index("LemmyBench222::Feed") < audit.index("if (!enabled)")
assert 'RenderBenchmark222(ctx);' in ui and 'TickBenchmark222(ctx);' in ui
assert 'SetClipboardText' in ui and '90 saniye' in ui
cpp=r'''
#include <misc/Benchmark222.h>
#include <cassert>
#include <cmath>
#include <thread>
#include <string>
#include <iostream>
using namespace LemmyBench222;
int main(){
    Meter m;
    const auto t=Settle+100;
    assert(!m.Active() && Duration==90000000 && Settle==3000000);
    assert(m.Begin(Source::Xe,100));
    assert(!m.Begin(Source::Xe,200));
    for(int i=0;i<3000;++i) m.Add(Source::Xe,&m,t-3000+i,99,3);
    m.Add(Source::Xe,&m,t,2,3);
    for(int i=1;i<=4500;i++) {
        auto stamp=t+20000LL*i;
        m.Add(Source::Open,&m,stamp,5,6);
        m.Add(Source::Xe,&m,stamp,2,3);
    }
    m.Add(Source::Xe,&m,t+Duration+1,5,6);
    assert(m.Finish());
    auto r=m.result;
    assert(!m.Active() && r.count==4500 && r.generated==9000 && r.unknown==0);
    assert(r.fps==50 && r.totalFps==150 && r.low==50 && r.p99==20000);
    assert(!r.gaps && !r.dropped && !r.changed && r.longest==20000);
    assert(m.Begin(Source::Open,100));
    m.Add(Source::Open,&m,t,3,3);
    auto now=t;
    for(int i=1;i<=200;i++) {
        now+=i==45?213961:i==119?154605:i==148?50000:10000;
        m.Add(Source::Open,&m,now,i==11?-1:1,3);
    }
    assert(m.Finish());
    r=m.result;
    assert(r.count==200 && r.generated==199 && r.unknown==1 && !r.totalFps);
    assert(r.gaps==2 && r.longest==213961 && r.p99==50000);
    assert(std::abs(r.low-2000000./(213961+154605))<1e-8);
    assert(r.worst[0].us==213961 && r.worst[1].us==154605 && !r.worst[2].us);
    assert(r.worst[0].end==440000+213961);
    assert(m.Begin(Source::Xe,100));
    m.Add(Source::Xe,&m,t,1,2);
    m.Add(Source::Xe,nullptr,t+10000,1,2);
    m.Add(Source::Xe,&m,t+20000,1,2);
    m.Add(Source::Xe,&r,t+30000,1,2);
    m.Add(Source::Xe,&r,t+40000,1,3);
    m.Add(Source::Xe,&r,t+50000,2,3);
    m.Add(Source::Xe,&r,t+4000000,2,3);
    assert(m.Finish());
    assert(m.result.dropped==1 && m.result.changed && m.result.count==1 && m.result.breaks==1);
    assert(m.Begin(Source::Base,100));
    for(int i=0;i<=9000;i++) m.Add(Source::Base,&m,t+10000LL*i,0,0);
    assert(m.Finish() && m.result.fps==100 && m.result.count==9000);
    assert(m.Begin(Source::Xe,100));
    assert(m.Finish() && !m.result.count && !m.result.fps && !m.result.low);
    for(int i=0;i<8;i++) {
        assert(m.Begin(Source::Open,100));
        std::thread a([&]{for(int n=0;n<50000;n++)m.Add(Source::Open,&m,t+n*100,2,3);});
        std::thread b([&]{for(int n=0;n<50000;n++)m.Add(Source::Open,&m,t+n*100,2,3);});
        a.join(); b.join();
        assert(m.Finish());
        assert(m.result.generated==2*m.result.count);
    }
    std::cout<<"PASS 90s, warm-up, real/generated separation, 1% lows, P99, >50 ms, loss, mode and producer changes, competing callbacks\n";
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'bench'
    subprocess.run(['g++','-std=c++20','-x','c++','-O2','-Wall','-Wextra','-Werror','-pthread','-no-pie',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(opti),'-','-o',str(exe)],
                    input=cpp,text=True,check=True)
    subprocess.run([exe],check=True)
