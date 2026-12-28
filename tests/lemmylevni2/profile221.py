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
core_dir = root / 'third_party/mochizuki/windows/src/core'
core = (core_dir / 'nr_renodx.cpp').read_text(encoding='utf-8-sig')


def run(source):
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder) / "profile"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-I", str(nr), "-I", str(runtime), "-I", str(core_dir),
                        "-x", "c++", "-", "-o", str(exe)],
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
# The game may omit either scale, or expose a padded texture without declaring its active motion grid.
# Exercise the exact NGX reads and host flag decision together. Preserve manual / Sade guide availability.
motion_start = bridge.rindex('\n', 0, bridge.index('params->Get(NVSDK_NGX_Parameter_MV_Scale_X'))
motion = bridge[motion_start:bridge.index('    const bool dynamicResolution =', motion_start)]
hint_start = host.index('        if (frame.afterUpscale && frame.fastMotionAvailable')
hint = host[hint_start:host.index('        if (pair &&', hint_start)]
run(r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
using UINT = unsigned;
enum : UINT { NVSDK_NGX_Parameter_MV_Scale_X, NVSDK_NGX_Parameter_MV_Scale_Y,
              NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X, NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y };
constexpr unsigned NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=2, NVSDK_NGX_Result_Success=1,
                   MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL=1u<<22;
struct Config {
    static Config* Instance() { static Config c; return &c; }
    struct { bool value_or_default() const { return true; } } LemmyAutoPostDetail;
};
struct Trial {
    bool afterUpscale=true, mochizuki=true, haveFlags=true, displayMotionDeclared=false;
    UINT flags=2, renderWidth=1280, renderHeight=720, origin=0;
    struct Params {
        bool supplied[2]={true,true};
        float scales[2]={-1.f,1.f};
        unsigned Get(UINT k,float* value) {
            if (!supplied[k]) return 0;
            *value=scales[k];
            return NVSDK_NGX_Result_Success;
        }
    } values;
    struct Frame {
        const char* motion="vectors";
        bool frameReuseEligible=true, afterUpscale=true, fastMotionAvailable=true,
             terminalImage=false, postMotionConfirmed=false;
        UINT width=1920,height=1080,motionWidth=1280,motionHeight=720;
        float motionScaleX=1, motionScaleY=1;
    } input;
    bool test() {
        auto f=input;
        auto params=&values;
        auto guideOrigin=[&](UINT, const char*){return origin;};
        auto fits=[](int, UINT w, UINT h){return w && h && w<=2048 && h<=1152;};
        const int motion=1;
""" + motion + r"""
        assert(f.fastMotionAvailable);
        if (!f.motion) return false;
        const auto& frame=f;
        struct { unsigned flags=0; } fi;
""" + hint + r"""
        return (fi.flags & MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL) != 0;
    }
};
int main(){
    Trial low;
    assert(low.test());
    for (unsigned axis=0; axis<2; ++axis) {
        Trial t=low;
        t.values.supplied[axis]=false;
        assert(!t.test());
        t=low;
        for (float v : {0.f, NAN, INFINITY, -INFINITY}) {
            t.values.scales[axis]=v;
            assert(!t.test());
        }
    }
    Trial before=low; before.afterUpscale=before.input.afterUpscale=false; assert(!before.test());
    Trial other=low; other.mochizuki=false; assert(!other.test());
    Trial noFlags=low; noFlags.haveFlags=false; assert(!noFlags.test());
    Trial missing=low; missing.renderWidth=0; assert(!missing.test());
    Trial inferred=low; inferred.renderHeight=0; assert(!inferred.test());
    Trial wrong=low; wrong.input.motionWidth=1920; assert(!wrong.test());
    Trial cropped=low; cropped.origin=1; assert(!cropped.test());
    Trial bad=low; bad.input.motionHeight=2048; assert(!bad.test());
    Trial high=low; high.flags=0; high.input.motionWidth=1920; high.input.motionHeight=1080;
    assert(!high.test());
    high.displayMotionDeclared=true; assert(high.test());
    high.input.motionWidth=2048; assert(!high.test());
    high.input.motionWidth=1920; high.input.motionHeight=1152; assert(!high.test());
}
""")
menu = (nr / 'DlssNr_Menu.cpp').read_text(encoding='utf-8-sig')
surface_begin = bridge.index('if (replacement && mochizuki && cfg.LemmyGuardHalo')
surface_test = bridge[surface_begin+4:bridge.index(')\n    {',surface_begin)]
send = host.split('bool MochizukiBackend::SendControls()', 1)[1].split('// A slider moves them', 1)[0]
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
    Option<bool> LemmyGuardHalo{}, LemmyDualHalo{}, LemmySkinGuard{}, LemmyAutoPostDetail{};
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
bool send() """ + send + r"""
    return true;
}
void HelpMarker(const char*) {}
namespace ImGui {
int selection=-1, shown=-1, sliders=0, halo=-1,preview=-1;
bool Combo(const char* name,int* v,const char* choices) {
    constexpr char labels[]="Off\0Bright\0Both sides\0Both sides + bright fallback\0";
    assert(!strcmp(name,"Halo protection") && !memcmp(choices,labels,sizeof(labels)));
    preview=*v;
    if(halo<0) return false;
    *v=halo;
    return true;
}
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
    assert(send());
    assert(api->controlsSentValid && !api->dualHaloAccepted);
    Config::Instance()->LemmyDualHalo.value=true;
    rc=1;
    assert(!send());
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
    // In look_common.hlsli both halo terms are scaled by Detail, then by the direction and zone gains.
    // A mathematically disabled effect cannot claim the legacy bright-edge pass.
    Config::Instance()->LemmyDualHalo.value=true;
    rc=0;
    const auto manual=api->controlDefaults;
    for (int muted=0; muted<4; ++muted) {
        auto& defaults=api->controlDefaults;
        defaults=manual;
        defaults.reno_look_halo=defaults.reno_look_halo_bright=0;
        if (muted==0) defaults.reno_look_detail=0;
        if (muted==1) defaults.reno_look_strength=0;
        if (muted==2) defaults.reno_look_brighten=defaults.reno_look_darken=0;
        if (muted==3) defaults.reno_look_shadows=defaults.reno_look_midtones=defaults.reno_look_highlights=0;
        send();
        assert(!api->dualHaloAccepted && legacySurface(true,true,api->dualHaloAccepted,true,false));
        assert(!api->controlsSent.reno_look_halo && !api->controlsSent.reno_look_halo_bright);
    }
    api->controlDefaults=manual;
    send();
    assert(api->dualHaloAccepted);
    Config cfg;
    for(int old=0;old<4;++old) for(int edit=-1;edit<4;++edit) {
        Config c;
        c.LemmyGuardHalo.value=old&1;
        c.LemmyDualHalo.value=old&2;
        ImGui::halo=edit;
        show(&c);
        assert(ImGui::preview==old && c.LemmyGuardHalo.writes==int(edit>=0) && c.LemmyDualHalo.writes==int(edit>=0));
        assert(int(c.LemmyGuardHalo.value)+2*int(c.LemmyDualHalo.value)==(edit<0?old:edit));
    }
    ImGui::halo=-1;
    cfg.LemmyLookProfile.value=99;
    show(&cfg);
    assert(ImGui::shown==0 && !ImGui::sliders && !cfg.LemmyLookProfile.writes);
    cfg.LemmyLookProfile.value=1;
    cfg.LemmyLookStrength.value=NAN;
    show(&cfg);
    assert(ImGui::sliders==1 && !cfg.LemmyLookStrength.writes && !cfg.LemmyDualHalo.writes);
    ImGui::selection=2;
    ImGui::halo=2;
    show(&cfg);
    assert(!cfg.LemmyAutoPostDetail.writes);
    TemporalDetail(&cfg);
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
# Follow the runtime's actual control mapping into the RenoDX shader constants and
# the per-pass skin mask. These CPU checks don't make any claim about shader output.
settings = (core_dir / 'nr_renodx.hpp').read_text(encoding='utf-8-sig')
mapping = rt[rt.index('#define RDX_F(member, field, def, low, high) out.reno.field'):rt.index('    // validate() does not look')]
skin = rt[rt.index('            const uint32_t k = std::min(pass, 3u);'):rt.index('            // Interleaved: the history')]
run(r"""
#include <cassert>
#include "backend/Profile221.h"
#include "nr_fast_passes.hpp"
namespace nr::renodx {
""" + settings[settings.index('struct Settings {'):settings.index('inline uint32_t stack_passes')] + r"""
}
""" + core[core.index('namespace look {'):core.index('}  // namespace look')] + r"""
}
""" + rt[rt.index('float San(float v'):rt.index('// FrameInfo::model_scale:')] + r"""
nr::renodx::Settings read(const MochizukiNrControls& c) {
    struct { nr::renodx::Settings reno; } out;
""" + mapping + r"""
    return out.reno;
}
void checkMask(const nr::renodx::Settings& rs, unsigned pass) {
    struct {
        float intensity, local_tone, local_structure, skin_structure;
        int style;
        bool automatic_mask;
    } ck{};
""" + skin + r"""
    assert(ck.automatic_mask && ck.skin_structure==((pass==1) ? .1f : .8f));
}
int main() {
    for (unsigned profile : {0u,1u,2u})
    for (unsigned stability : {0u,1u,2u})
    for (unsigned custom : {0u,1u,2u})
    for (bool autoDetail : {false,true})
    for (float strength : {2.f,3.f}) {
        MochizukiNrControls c{};
#define MZR_F(name, def, lo, hi, group, label, member, help) c.member = def;
#define MZR_U MZR_F
#define MZR_B MZR_F
#define MZR_RUNTIME_FIELDS_ONLY
#include "backend/MochizukiRenoKeys.inc"
#undef MZR_RUNTIME_FIELDS_ONLY
#undef MZR_B
#undef MZR_U
#undef MZR_F
        c.reno_pass_follow_0=0;
        c.reno_pass_skin_structure_0=.1f;
        c.reno_fast_method=4;
        c.reno_fast_sade=3;
        c.reno_fast_strength=strength;
        c.reno_look_mode=1;
        c.reno_look_stabilize=custom;
        c.reno_detail_stability=stability;
        DlssNr::Profile221::Apply(c,profile,1.f,true,true);
        const auto rs=read(c);
        assert(rs.fast_method==0 && rs.fast_strength==strength && rs.fast_sade==3);
        assert(rs.style_highlight_guard==.4f);
        for (unsigned pass=0; pass<6; ++pass) checkMask(rs,pass);
        const auto actual=look::snapshot(rs,autoDetail);
        const bool automatic=!custom && (stability==2 || (!stability && autoDetail));
        assert(actual.stabilize==(custom ? custom : automatic ? 2u : 0u));
        look::Frame frame{};
        frame.nr_height=1080;
        frame.motion=true;
        const auto push=look::make_constants(actual,frame);
        assert(push.flags & look::kFlagBands);
        assert(bool(push.flags & look::kFlagMotion)==(actual.stabilize==2));
        assert(bool(push.flags & look::kFlagTemporalDetail)==automatic);
        assert(push.halo==.55f && push.halo_bright==.45f && push.highlights==.70f);
        assert(push.colour==c.reno_look_colour && push.detail==c.reno_look_detail);
    }
}
""")
print('PASS profile221: controls through RenoDX constants, skin mask, single halo owner, post-SR guides and RGB9E5')
