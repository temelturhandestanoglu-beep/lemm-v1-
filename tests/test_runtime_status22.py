"""Compile the production view model and execute the actual persisted menu order."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = (root / 'OptiScaler/menu/menu_common.cpp').read_text()
def function(source, signature):
    start=source.index(signature)
    return source[start:source.index('\n}\n',start)+3]

def main():
    with tempfile.TemporaryDirectory() as tmp:
        def run(path, name):
            binary = Path(tmp) / name
            subprocess.run(['g++','-std=c++20','-pthread','-I',str(root),str(path),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=20)
        run(root / 'tests/runtime_status22.cpp', 'status')
        start=src.index('static constexpr const char* kTabShort')
        end=src.index('// Width of the side bar:',start)
        tab=Path(tmp)/'tab.cpp'
        tab.write_text('#include <algorithm>\n#include <array>\n#include <vector>\n#include <optional>\n#include <string>\n#include <cassert>\n#include <strings.h>\n#define _stricmp strcasecmp\n'+src[start:end]+'''
int main(){
    ReadTabOrder("ADV,FG,UP,NR,IMG,UI");
    assert(TabOrderString()=="ADV,FG,UP,NR,IMG,UI,Durum");
    ReadTabOrder("Durum,FG,FG,garbage,NR,ADV");
    assert(TabOrderString()=="Durum,FG,NR,ADV,UP,IMG,UI");
    assert(std::string(kTabName[6])=="Durum");
}''')
        run(tab, 'order')
        menu=src.split('void MenuCommon::RenderMainMenuTabs',1)[1].split('void MenuCommon::PlotLines',1)[0]
        assert 'case 6:' in menu and 'DrawRuntimeStatus' in menu.split('case 6:',1)[1].split('break;',1)[0]
        window=function(src,'void MenuCommon::RenderMainMenuWindow')
        assert 'getPrimaryGpu()' not in window
        assert window.index('RenderMainMenuSideBar(ctx)') < window.index('ReadMenuGpu(selectedTab)') < window.index('RenderMainMenuTabs(ctx)')
        gpu=Path(tmp)/'gpu.cpp'
        hardware=(root/'OptiScaler/misc/IdentifyGpu.cpp').read_text()
        gpu.write_text(r'''
#include <cassert>
#include <memory>
#include <mutex>
#include <optional>
#include <vector>
#include <thread>
#include <latch>
enum class VendorId {Invalid,AMD};
struct GpuInformation { VendorId vendorId=VendorId::Invalid; unsigned deviceId=0; };
struct ScopedSkipVulkanHooks {};
struct IdentifyGpu {
    static inline std::mutex mutex;
    static inline std::vector<GpuInformation> cache;
    static inline int probes=0;
    static std::optional<GpuInformation> tryCachedPrimaryGpu();
    static GpuInformation getPrimaryGpu(){++probes;return {VendorId::AMD,123};}
};
'''+function(hardware,'std::optional<GpuInformation> IdentifyGpu::tryCachedPrimaryGpu')+
            function(src,'static std::unique_ptr<GpuInformation> ReadMenuGpu')+r'''
int main() {
    assert(!ReadMenuGpu(6) && !IdentifyGpu::probes);
    IdentifyGpu::cache={{VendorId::Invalid,0}};
    assert(!ReadMenuGpu(6) && !IdentifyGpu::probes);
    IdentifyGpu::cache={{VendorId::AMD,42}};
    assert(ReadMenuGpu(6)->deviceId==42 && !IdentifyGpu::probes);
    std::latch held(1),done(1);
    std::thread holder([&]{std::lock_guard lock(IdentifyGpu::mutex); held.count_down(); done.wait();});
    held.wait();
    assert(!ReadMenuGpu(6) && !IdentifyGpu::probes);
    done.count_down();holder.join();
    assert(ReadMenuGpu(5)->deviceId==123 && IdentifyGpu::probes==1);
}''')
        run(gpu,'gpu')
        backend=(root/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp').read_text()
        cache=Path(tmp)/'cache.cpp'
        cache.write_text(r'''
#include <cassert>
#include <mutex>
#include "OptiScaler/dlssnr/backend/LemmylevniFastStatus.h"
using namespace DlssNr;
struct Host {};
struct LmxxfBackend : Host {
    static bool TryMochizukiInfo(MochizukiNrInfo&,uint64_t&,bool&,uintptr_t&);
    void InvalidateFastInfo(uint32_t);
};
using ULONGLONG=uint64_t;
uint64_t GetTickCount64(){return 500;}
'''+backend[backend.index('struct InfoSlot'):backend.index('\n};',backend.index('struct InfoSlot'))+3]+'\n'+
            function(backend,'InfoSlot& LastInfo()')+
            function(backend,'void LmxxfBackend::InvalidateFastInfo')+
            function(backend,'bool LmxxfBackend::TryMochizukiInfo')+r'''
int main() {
    LmxxfBackend one,two; auto& slot=LastInfo();slot.info.struct_size=sizeof(slot.info);
    slot.valid=true;slot.published=100;slot.owner=&one;slot.finalImage=true;
    slot.info.fast_real_passes=1;slot.info.fast_observed_tick=99;
    MochizukiNrInfo info{};uint64_t published=0;bool finalImage=false;uintptr_t owner=0;
    two.InvalidateFastInfo(MOCHIZUKI_NR_FAST_HOST_BYPASS);
    assert(LmxxfBackend::TryMochizukiInfo(info,published,finalImage,owner));
    assert(published==100 && finalImage && owner==reinterpret_cast<uintptr_t>(&one));
    assert(info.fast_real_passes==1 && info.fast_observed_tick==99);
    one.InvalidateFastInfo(MOCHIZUKI_NR_FAST_HOST_BYPASS);
    assert(LmxxfBackend::TryMochizukiInfo(info,published,finalImage,owner));
    assert(!info.fast_real_passes && info.fast_reason==MOCHIZUKI_NR_FAST_HOST_BYPASS && published==100);
    slot.owner=&two;slot.finalImage=false;
    assert(LmxxfBackend::TryMochizukiInfo(info,published,finalImage,owner));
    assert(!finalImage && owner==reinterpret_cast<uintptr_t>(&two));
}''')
        run(cache,'cache')
        print('PASS busy/empty adapter cache without discovery, NR owner-isolated invalidation')
        print('PASS existing tab ordering and Turkish status entry point')
if __name__=='__main__':
    main()
