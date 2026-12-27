"""Compile the actual profile, surface format gate and post-SR decision without a GPU."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
nr = root / 'OptiScaler/dlssnr'
backend = nr / 'backend'
runtime = backend / 'mochizuki_runtime'
host = (backend / 'MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
rt = (runtime / 'MochizukiNrRuntime.cpp').read_text(encoding='utf-8-sig')
guard = (nr / 'amd/GoruntuKoruma.h').read_text(encoding='utf-8-sig')
core = (root / 'third_party/mochizuki/windows/src/core/nr_renodx.cpp').read_text(encoding='utf-8-sig')


def run(source):
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "profile"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(nr), "-x", "c++", "-", "-o", str(exe)],
                       input=source, text=True, check=True)
        subprocess.run([str(exe)], check=True)


run((root / 'tests/profile221.cpp').read_text(encoding='utf-8'))
assert host.count('Profile221::Apply(') == 2
assert 'MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL' in host and 'MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL' in rt
bridge = (nr / 'amd/AmdBridge.cpp').read_text(encoding='utf-8-sig')
present = (nr / 'amd/PresentExperimental.h').read_text(encoding='utf-8-sig')
for route in (bridge, present):
    assert 'in.dualHaloApplied = &dualHaloApplied;' in route
assert '*frame.dualHaloApplied = api->controlsSentValid && api->dualHaloAccepted;' in host
assert 'in.fastMotionAvailable = flowValid;' in present
assert 'frame.afterUpscale && frame.fastMotionAvailable && !frame.terminalImage' in host
assert 'sf.fast_motion_available = false;' in rt
assert rt.index('sf.fast_motion_available = false;') < rt.index('sf.after_upscale =')
assert 'std::isfinite(fr.motion_scale_x * float(NW))' in core
assert 'std::isfinite(fr.motion_scale_y * float(NH))' in core
assert 'look::snapshot(s, fr.after_upscale && have_motion)' in core
assert 's.detail_stability == 2u || (s.detail_stability == 0u && auto_engages)' in core
surface = guard[guard.index('    ID3D12Resource* RecordSurface('):]
gate = surface[surface.index('        const auto usable'):surface.index('        constexpr auto read')]
post = rt[rt.index('sf.after_upscale ='):].split(';', 1)[0]
run(r"""
#include <cassert>
#include <cmath>
using UINT = unsigned;
enum : UINT { DXGI_FORMAT_R16G16B16A16_FLOAT = 10, DXGI_FORMAT_R11G11B10_FLOAT = 26,
              DXGI_FORMAT_R8G8B8A8_UNORM = 28, DXGI_FORMAT_B8G8R8A8_UNORM = 87,
              DXGI_FORMAT_R10G10B10A2_UNORM = 24, DXGI_FORMAT_R9G9B9E5_SHAREDEXP = 67,
              D3D12_RESOURCE_DIMENSION_TEXTURE2D = 3, D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE = 8 };
struct D3D12_RESOURCE_DESC {
    UINT Format, Width=1920, Height=1080, Flags=0, DepthOrArraySize=1, Dimension=3;
    struct { UINT Count=1; } SampleDesc{};
};
UINT ReadFormat(UINT f){return f;}
int classify(D3D12_RESOURCE_DESC src, UINT encoding) {
    D3D12_RESOURCE_DESC dst{10};
    struct { UINT width=1920, height=1080; } f;
    constexpr int result = -1;
""" + gate + r"""
    return hdr;
}
bool detail(bool request, bool valid, bool available, float x, float y){
    struct { bool postDetail; } job{request};
    struct Frame { bool after_upscale, fast_motion_available; struct { bool image; } motion;
                   float motion_scale_x, motion_scale_y; } sf{false, available, {valid}, x,y};
""" + post + r""";
    return sf.after_upscale;
}
int main(){
    assert(classify({67},0)==1 && classify({67},2)==1);
    assert(classify({67},1)==-1 && classify({67},3)==-1);
    assert(classify({24},0)==-1 && classify({24},1)==0 && classify({28},0)==0);
    assert(classify({26},0)==1 && classify({10},0)==1);
    assert(classify({67,1919},0)==-1 && classify({67,1920,1080,8},0)==-1);
    assert(classify({67,1920,1080,0,2},0)==-1 && classify({67,1920,1080,0,1,3,{4}},0)==-1);
    assert(detail(true,true,true,1,-1));
    assert(!detail(false,true,true,1,1) && !detail(true,false,true,1,1) && !detail(true,true,false,1,1));
    assert(!detail(true,true,true,0,1) && !detail(true,true,true,-1,0));
}
""")
menu = (nr / 'DlssNr_Menu.cpp').read_text(encoding='utf-8-sig')
surface_begin = bridge.index('if (replacement && mochizuki && cfg.LemmyGuardHalo')
surface_test = bridge[surface_begin+4:bridge.index(')\n    {',surface_begin)]
send = host.split('void MochizukiBackend::SendControls()', 1)[1].split('// A slider moves them', 1)[0]
widgets = menu[menu.index('    static const char* const profiles[] ='):menu.index('static void ResetMochizuki(')]
run(r"""
#include <cassert>
#include <cstring>
#include <atomic>
#include "backend/Profile221.h"
#define IM_ARRAYSIZE(a) int(sizeof(a)/sizeof(a[0]))
template <class T> struct Option {
    T value;
    int writes = 0;
    T value_or_default() const { return value; }
    void operator=(T v) { value=v; ++writes; }
};
struct Config {
    static Config* Instance() { static Config cfg; return &cfg; }
    Option<unsigned> LemmyLookProfile{0};
    Option<float> LemmyLookStrength{1.f};
    Option<bool> LemmyDualHalo{}, LemmySkinGuard{}, LemmyAutoPostDetail{};
};
using namespace DlssNr;
constexpr int MZ_NR_OK = 0;
#define LOG_ERROR(...) ((void)0)
int session=1, attempts=0, rc=0;
struct Api {
    struct { void (*GetLastError)(char*,unsigned)=nullptr; } table;
    bool controlsSentValid=false, dualHaloAccepted=false;
    MochizukiNrControls controlDefaults{}, controlsSent{};
    int (*setControls)(int, const MochizukiNrControls*)=[](int, const MochizukiNrControls*){++attempts;return rc;};
} storage, *api=&storage;
void FillMochizukiControls(Config&, MochizukiNrControls& c) {
    c.struct_size=sizeof(c);
    c.apply_model=c.renodx=c.reno_nr_enabled=1;
}
void send() """ + send + r"""
}
void HelpMarker(const char*) {}
namespace ImGui {
int selection=-1, shown=-1, sliders=0;
bool Combo(const char*, int* v, const char* const choices[], int n) {
    assert(n==3 && !std::strcmp(choices[2],"Full N"));
    shown=*v;
    if (selection < 0) return false;
    *v=selection;
    return true;
}
bool SliderFloat(const char*, float* v, float, float, const char*) {
    assert(*v>=0 && *v<=100);
    ++sliders;
    if (selection < 0) return false;
    *v=40.f;
    return true;
}
bool Checkbox(const char*, bool* value) {
    if (selection < 0) return false;
    *value=true;
    return true;
}
}
bool legacySurface(bool mochizuki, bool enabled, bool dualHaloApplied, bool replacement, bool edgeGuardFailed) {
    struct { Option<bool> LemmyGuardHalo; } cfg{{enabled}};
    return """ + surface_test + r""";
}
bool legacyPresent(bool mochizuki, bool enabled, bool dualHaloApplied, bool sdr) {
    struct { Option<bool> LemmyGuardHalo; } cfg{{enabled}};
    return """ + present.split('guard.halo = ',1)[1].split(';',1)[0] + r""";
}
void show(Config* config) {
""" + widgets + r"""
int main() {
    for (unsigned flags=0; flags<32; ++flags) {
        bool enabled=flags&1, dual=flags&2, mz=flags&4, result=flags&8, failed=flags&16;
        assert(legacySurface(mz, enabled, dual, result, failed)==(result && mz && enabled && !dual && !failed));
        assert(legacyPresent(mz, enabled, dual, result)==(result && enabled && !(mz && dual)));
    }
    send();
    assert(api->controlsSentValid && !api->dualHaloAccepted);
    Config::Instance()->LemmyDualHalo.value=true;
    rc=1;
    send();
    assert(!api->dualHaloAccepted);
    rc=0;
    send();
    assert(api->dualHaloAccepted);
    Config::Instance()->LemmyDualHalo.value=false;
    rc=1;
    send();
    assert(api->dualHaloAccepted && attempts==4);
    // Identical manual gains: changing ownership does not require another runtime call.
    api->controlDefaults=api->controlsSent;
    send();
    assert(!api->dualHaloAccepted && attempts==4);
    Config cfg;
    cfg.LemmyLookProfile.value=99;
    show(&cfg);
    assert(ImGui::shown==0 && !ImGui::sliders && !cfg.LemmyLookProfile.writes);
    cfg.LemmyLookProfile.value=1;
    cfg.LemmyLookStrength.value=NAN;
    show(&cfg);
    assert(ImGui::sliders==1 && !cfg.LemmyLookStrength.writes && !cfg.LemmyDualHalo.writes);
    ImGui::selection=2;
    show(&cfg);
    assert(cfg.LemmyLookStrength.value==.4f && cfg.LemmyLookProfile.value==2 && cfg.LemmyAutoPostDetail.value);
    MochizukiNrControls c{};
    c.struct_size=sizeof(c);
    assert(!DlssNr::Profile221::Apply(c,cfg));
    c.apply_model=c.renodx=c.reno_nr_enabled=1;
    c.struct_size=offsetof(MochizukiNrControls,reno_look_halo_bright);
    assert(!DlssNr::Profile221::Apply(c,cfg));
    c.struct_size=sizeof(c);
    assert(DlssNr::Profile221::Apply(c,cfg));
    assert(c.reno_look_detail>1 && c.reno_look_halo>0 && c.reno_look_halo_bright>0 && c.reno_auto_mask);
}
""")
print('PASS profile221: live widgets, profile blend, single halo owner and rejected updates, post-SR detail and RGB9E5 surface gate')
