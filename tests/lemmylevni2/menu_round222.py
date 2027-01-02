"""Replay production INI readers/writers, session overrides and pass picker on Linux or MSVC."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
from case218 import HEAD, function, section
from profile218 import reader, table

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
config = (opti / 'Config.cpp').read_text(encoding='utf-8-sig')
header = (opti / 'Config.h').read_text(encoding='utf-8-sig')
menu = (opti / 'dlssnr/DlssNr_Menu.cpp').read_text(encoding='utf-8-sig')

# Check the actual Turkish controls against the guide that ships in the installer.
guide = (root / 'lemmylevni/OKU.md').read_text(encoding='utf-8-sig')
catalog = (opti / 'menu/i18n/tr.inl').read_text(encoding='utf-8-sig')
for label, translated in (('Halo protection','Hale koruması'), ('Use shared strength again','Ortak güce dön'),
                          ('Boiling Filter','Titreşim filtresi (Boiling Filter)')):
    assert label in menu and f'"{label}", "{translated}"' in catalog and translated in guide, label
assert 'Sade ile ortak güç ayarı' not in guide and 'İki ana kutuyu' not in guide
assert '2,60' in guide and 'Yedi yöntemin tamamı' in guide

bridge = (opti / 'framegen/openfg/OpenFG_Bridge.cpp').read_text(encoding='utf-8-sig')
state = (opti / 'State.h').read_text(encoding='utf-8-sig')
types = (opti/'OptiTypes.h').read_text(encoding='utf-8-sig')
fields = ['CustomOptional<bool, SoftDefault> FGEnabled { false };',
          'CustomOptional<::FGInput> FGInput { ::FGInput::NoFG };',
          'CustomOptional<::FGOutput> FGOutput { ::FGOutput::NoFG };',
          'CustomOptional<::FGNvngxReplacement> FGNvngxReplacement { ::FGNvngxReplacement::Nukems };']
load = [section(config, '            FGEnabled.set_from_config(', '            OpenFGEnabled.set_from_config('),
        section(config, '            FGInput.set_from_config(', '            if (auto forceXell')]
save = [section(config, '        ini.SetValue("FrameGen", "Enabled"', '        ini.SetValue("FrameGen", "OpenFGEnabled"'),
        section(config, '        std::string FGInputString =', '        ini.SetValue("FrameGen", "FGNvngxReplacement"') +
        '        ini.SetValue("FrameGen", "FGNvngxReplacement", FGNvngxReplacementString.c_str());']
for key in ('OpenFGUiRecompose', 'OpenFGFinalImage','OpenFGVulkan','OpenFGVulkanNative','OpenFGVulkanFinalImage','DlssNrPresent'):
    fields.append(re.search(r'CustomOptional<bool> '+key+r' [^;]+;', header)[0])
    load.append(re.search(key+r'\.set_from_config\([^;]+;', config)[0])
    if key == "DlssNrPresent":
        key = "PresentWithoutUpscaler"
    save.append(re.search(r'ini.SetValue\("(?:FrameGen|DlssNr)", "'+key+r'",[^;]+;', config)[0])
# 2.1.23 removed the two-sided halo guard: its old key moves into the one guard that is left.
fields.append(re.search(r'CustomOptional<bool> LemmyGuardHalo [^;]+;', header)[0])
load.append(section(config, '            auto guardHalo = ', '            LemmyDither.set_from_config('))
save += [re.search(r'ini.SetValue\("DlssNr", "LemmyGuardHalo",[^;]+;', config)[0],
         re.search(r'ini.Delete\("DlssNr", "LemmyDualHalo"\);', config)[0]]
assert config.count('LemmyDualHalo') == 2 and 'ualHalo' not in header + menu

src = '\n'.join((
    '#define NOMINMAX\n#include <bit>\n#include <cstring>\n#include <fstream>',
    HEAD.split('struct Ini {')[0],
    '#ifdef _WIN32\n#include <windows.h>\n#else\n#include <strings.h>\n#define lstrcmpiA strcasecmp\n#endif',
    '#include <SimpleIni.h>\nCSimpleIniA ini;',
    '#include <ranges>\n#include <string_view>',
    section(types, 'template <typename T> struct EnumConfig;', 'enum class Upscaler'),
    section(state, 'enum class FGInput :', 'enum class WorkingMode'),
    section(state, 'enum class SwapchainInteropApi :', 'enum class ColorTransfer'),
    section(types, 'template <typename T> std::string EnumToCode', 'template <typename T> T CodeToEnum'),
    function(types, 'template <typename T> T CodeToEnum'),
    '#include "framegen/openfg/OpenFG_Route.h"',
    section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    function(config, 'static inline bool isFloat('),
    function(config, 'std::string GetBoolValue(std::optional<bool>'),
    function(config, 'std::string GetIntValue(std::optional<int>'),
    function(config, 'std::string GetFloatValue(std::optional<float>'),
    reader('std::optional<std::string> Config::readString'),
    reader('std::optional<float> Config::readFloat'),
    reader('std::optional<bool> Config::readBool'),
    reader('std::optional<uint32_t> Config::readUInt'),
    'struct Config { Config* Instance() { return this; }', *fields,
    table(header, 'MochizukiPreprocessInverse'),
    'void Load() {', *load, table(config, 'MochizukiPreprocessInverse.set_from_config'), '}',
    'void Save() {', *save, table(config, 'bool Config::SaveIni()'), '} };',
    'Config* current;', function(bridge, 'uint32_t UiRecompose()').replace('Config::Instance()', 'current'),
    r"""
namespace ImGui {
int next=-1;
bool Combo(const char*, int* mode, const char*) {
    if (next<0 || next==*mode) return false;
    *mode=next;
    return true;
}
}
void HelpMarker(const char*){}
""",
    function(menu,'static int PassMode217('),
))
test = r"""
int errors = 0;
void check(bool ok, const char* name) {
    if (!ok && ++errors < 12) std::cerr << "FAIL " << name << "\n";
}
void reload(Config& c) {
    c.Save();
    assert(ini.SaveFile("OptiScaler.ini") >= 0);
    ini.Reset();
    assert(ini.LoadFile("OptiScaler.ini") >= 0);
    assert(std::string(ini.GetValue("XeFG","InterpolationCount","")) == "3");
}
int main() {
    for(const char* provider:{"auto","None","Nukems","Arturs","FFX","Combo","OpenFG"}) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        ini.SetValue("FrameGen","FGNvngxReplacement",provider);
        Config c;
        c.Load();
        c.FGNvngxReplacement.set_volatile_value(FGNvngxReplacement::FFX);
        reload(c);
        assert(!strcmp(provider,ini.GetValue("FrameGen","FGNvngxReplacement","")));
    }
    int kept=0, cases=0;
    const char* names[]={"OpenFGUiRecompose","OpenFGFinalImage"};
    const char* values[]={"","auto","false","true"};
    for (int h=0;h<4;++h) for (int f=0;f<4;++f) for(int session=0;session<4;++session) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        if (h) ini.SetValue("FrameGen",names[0],values[h]);
        if (f) ini.SetValue("FrameGen",names[1],values[f]);
        Config c;
        current=&c;
        c.Load();
        check(UiRecompose()==(h<2 ? 3u : unsigned(h==3)), "auto HUD input");
        if (session & 1) c.OpenFGUiRecompose.set_volatile_value(h!=3);
        if (session & 2) c.OpenFGFinalImage.set_volatile_value(f!=3);
        reload(c);
        Config again;
        again.Load();
        current=&again;
        bool goodH=UiRecompose()==(h<2 ? 3u : unsigned(h==3));
        bool goodF=again.OpenFGFinalImage.has_value()==(f>=2) && again.OpenFGFinalImage.value_or_default()==(f==3);
        check(goodH && goodF,"OpenFG automatic/off/on after disk and session override");
        if (!session && !f && h) kept+=int(goodH);
        if (!session && !h && f) kept+=int(goodF);
        ++cases;
    }
    std::cout<<"OpenFG "<<kept<<"/6 explicit selections, "<<cases<<" cross/session round trips\n";
    for (const auto* key:{"OpenFGVulkan","OpenFGVulkanNative","OpenFGVulkanFinalImage","PresentWithoutUpscaler"})
    for (int mode=0;mode<4;++mode){
        const char* group=key[0]=='P'?"DlssNr":"FrameGen";
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        if (mode) ini.SetValue(group,key,values[mode]);
        Config cfg;
        cfg.Load();
        cfg.OpenFGVulkanNative.set_volatile_value(false);
        reload(cfg);
        check(!strcmp(ini.GetValue(group,key,""),mode ? values[mode] : "auto"),key);
    }
    int moved=0;
    for (int two=0;two<4;++two) for (int one=0;one<4;++one) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\n")>=0);
        if (two) ini.SetValue("DlssNr","LemmyDualHalo",values[two]);
        if (one) ini.SetValue("DlssNr","LemmyGuardHalo",values[one]);
        const bool want=two==3 || one==3;
        Config old;
        old.Load();
        check(old.LemmyGuardHalo.value_or_default()==want,"old halo choice");
        reload(old);
        check(!ini.GetValue("DlssNr","LemmyDualHalo",nullptr),"the old halo key is gone after a save");
        check(!strcmp(ini.GetValue("DlssNr","LemmyGuardHalo",""),want?"true":one==2?"false":"auto"),"saved halo choice");
        Config next;
        next.Load();
        check(next.LemmyGuardHalo.value_or_default()==want,"halo choice after a restart");
        next.LemmyGuardHalo=false;
        reload(next);
        Config off;
        off.Load();
        check(!off.LemmyGuardHalo.value_or_default(),"switched off stays off");
        moved+=int(two==3);
    }
    std::cout<<moved<<" of 4 old two-sided choices kept halo protection, 16 profiles\n";
    int reopens=0;
    for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL})
    for(auto in:{FGInput::Upscaler,FGInput::DLSSG,FGInput::NvngxFG,FGInput::NoFG})
    for(auto out:{FGOutput::OpenFG,FGOutput::FSRFG,FGOutput::XeFG,FGOutput::NoFG})
    for(int select=0;select<4;++select){
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        Config cfg;
        cfg.Load();
        cfg.FGInput=in;cfg.FGOutput=out;cfg.OpenFGVulkanNative=true;
        if(select>1) cfg.OpenFGFinalImage=bool(select==3);
        cfg.DlssNrPresent=true;
        const auto preview=OpenFG::Resolve(OpenFG::Preview(cfg),api,SwapchainInteropApi::None,true);
        cfg.FGInput.set_volatile_value(FGInput::NoFG);cfg.FGOutput.set_volatile_value(FGOutput::NoFG);
        reload(cfg);
        Config reopened;
        reopened.Load();
        assert(reopened.FGInput.value_as_chosen()==in && reopened.FGOutput.value_as_chosen()==out);
        const auto launch=OpenFG::Resolve(OpenFG::Capture(reopened,false),api,SwapchainInteropApi::None,true);
        assert(preview.blocked==launch.blocked && preview.reason==launch.reason && preview.path==launch.path);
        assert(preview.input==launch.input && preview.output==launch.output && preview.provider==launch.provider);
        if(in==FGInput::Upscaler && out==FGOutput::OpenFG)
            assert(launch.open==(api==API::Vulkan || ((api==API::DX11 || api==API::DX12) && select==3)));
        if(in==FGInput::Upscaler && out==FGOutput::FSRFG) assert(launch.blocked && !launch.open);
        if(in==FGInput::Upscaler && out==FGOutput::XeFG) assert(!launch.blocked && launch.output==FGOutput::XeFG);
        if(in==FGInput::Upscaler && out==FGOutput::NoFG) assert(!launch.open && launch.output==FGOutput::NoFG);
        ++reopens;
    }
    std::cout<<reopens<<" additional API/input/output disk restarts passed"<<std::endl;
    struct State {
        API swapchainApi=API::DX12;
        SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
        FGInput activeFgInput=FGInput::Upscaler;
        FGOutput activeFgOutput=FGOutput::FSRFG;
        bool fgSettingsChanged=false, openFgActive=false;
        FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
    };
    for(auto output:{FGOutput::OpenFG,FGOutput::FSRFG})for(bool native:{false,true})for(bool final:{false,true}){
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        Config original;
        original.FGInput=FGInput::Upscaler;original.FGOutput=output;
        original.OpenFGFinalImage=final;original.OpenFGVulkanNative=native;
        original.DlssNrPresent=false;original.OpenFGUiRecompose=false;
        reload(original);
        State state;
        if(native)state.swapchainApi=API::Vulkan;
        Config live;live.Load();
        const auto old=OpenFG::Capture(live,false);
        assert(!OpenFG::Resolve(old,state.swapchainApi,state.swapchainInteropApi,true).blocked);
        OpenFG::EditPresent(live,state,true,true);
        assert(state.fgSettingsChanged && !live.DlssNrPresent.value_or_default());
        const auto next=OpenFG::Pending(live,state,true);
        reload(live);
        Config restarted;restarted.Load();
        const auto actual=OpenFG::Resolve(OpenFG::Capture(restarted,false),state.swapchainApi,state.swapchainInteropApi,true);
        assert(restarted.DlssNrPresent.value_as_chosen()==true && restarted.OpenFGUiRecompose.value_as_chosen()==false);
        assert(actual.path==next.path && actual.reason==next.reason && actual.blocked==next.blocked);
        assert(actual.blocked==(output==FGOutput::FSRFG || (!final && !native)));
    }
    for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL}) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\n")>=0);
        Config base;
        base.FGInput=FGInput::NoFG;base.FGOutput=FGOutput::XeFG;base.DlssNrPresent=true;
        reload(base);
        for(bool on:{false,true,false,true}){
            Config live;live.Load();
            const auto old=OpenFG::Resolve(OpenFG::Capture(live,false),api,SwapchainInteropApi::None,true);
            State s{api,SwapchainInteropApi::None,old.input,old.output};
            if(old.input==FGInput::Upscaler)live.FGInput.set_volatile_value(FGInput::Upscaler);
            OpenFG::EditPresent(live,s,on,true);
            const auto pending=OpenFG::Pending(live,s,true);
            check(s.fgSettingsChanged && pending.blocked!=on, "XeFG automatic input preview");
            reload(live);
            Config next; next.Load();
            check(next.DlssNrPresent.value_as_chosen()==on && next.FGInput.value_as_chosen()==FGInput::NoFG &&
                  next.FGOutput.value_as_chosen()==FGOutput::XeFG,"XeFG saved preferences");
            auto init=OpenFG::Resolve(OpenFG::Capture(next,false),API::NotSelected,SwapchainInteropApi::None,true);
            auto session=OpenFG::Session(next,s,api,true);
            check(init.blocked!=on && session.blocked!=on && pending.reason==session.reason &&
                  init.input==(on?FGInput::Upscaler:FGInput::NoFG) && init.output==(on?FGOutput::XeFG:FGOutput::NoFG),
                  "XeFG automatic input restart");
        }
    }
    std::cout<<"20 XeFG automatic input disk edits, errors="<<errors<<std::endl;
    // Explicit OptiFG needs the same final-image guides as automatic input on child and D3D9 routes.
    for(auto api:{API::Vulkan,API::OpenGL,API::DX9,API::DX12})
    for(auto interop:{SwapchainInteropApi::None,SwapchainInteropApi::Dx9wDx12}){
        if(interop!=SwapchainInteropApi::None && api!=API::DX12) continue;
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\nEnabled=true\nFGInput=Upscaler\n"
                            "FGOutput=XeFG\n[DlssNr]\nPresentWithoutUpscaler=true\n")>=0);
        Config live;live.Load();
        State s{api,interop};
        const auto init=OpenFG::Resolve(OpenFG::Capture(live,false),API::NotSelected,interop,true);
        s.activeFgInput=init.input;s.activeFgOutput=init.output;
        const auto session=OpenFG::Confirm(live,s,api,true);
        const bool required=api!=API::DX12 || interop==SwapchainInteropApi::Dx9wDx12;
        assert(session.input==FGInput::Upscaler && session.output==FGOutput::XeFG && !session.blocked);
        for(bool on:{false,true,false}){
            OpenFG::EditPresent(live,s,on,true);
            check(live.DlssNrPresent.value_or_default()==(required || on),"XeFG live guide state");
            assert(live.DlssNrPresent.value_as_chosen()==on && s.fgSettingsChanged==!on);
            assert(OpenFG::Pending(live,s,true).blocked==(required && !on));
            assert(OpenFG::Session(live,s,api,true).path==session.path && live.FGEnabled.value_or_default());
        }
        reload(live);
        Config next;next.Load();
        assert(!next.DlssNrPresent.value_or_default() && next.FGInput.value_as_chosen()==FGInput::Upscaler);
        OpenFG::Capture(next,false);
        assert(OpenFG::Confirm(next,s,api,true).blocked==required);
        assert(next.FGOutput.value_as_chosen()==FGOutput::XeFG && next.FGEnabled.value_as_chosen()==true);
    }
    std::cout<<"5 explicit XeFG guide transitions, errors="<<errors<<std::endl;
    int oldProfiles=0;
    for(auto api:{API::DX9,API::DX11,API::Vulkan,API::OpenGL})
    for(auto in:{FGInput::FSRFG,FGInput::FSRFG30,FGInput::XeFG})
    for(auto out:{FGOutput::XeFG,FGOutput::FSRFG}) {
        if(in==FGInput::XeFG && out==FGOutput::XeFG)continue; // native pass-through
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[FrameGen]\nEnabled=true\n")>=0);
        Config initial;
        initial.Load(); initial.FGInput=in;initial.FGOutput=out;
        reload(initial);
        Config old;old.Load();State state{api};
        const auto before=OpenFG::Resolve(OpenFG::Capture(old,false),API::NotSelected,SwapchainInteropApi::None,true);
        state.activeFgInput=before.input;state.activeFgOutput=before.output;state.activeFgNvngx=before.provider;
        check(!before.blocked && old.FGEnabled.value_or_default(),"profile accepted before API known");
        const auto live=OpenFG::Confirm(old,state,api,true);
        check(live.blocked && state.activeFgInput==FGInput::NoFG && state.activeFgOutput==FGOutput::NoFG &&
              !old.FGEnabled.value_or_default(),"legacy input disabled only for this API");
        reload(old);
        Config next;next.Load();
        const auto back=OpenFG::Resolve(OpenFG::Capture(next,false),API::DX12,SwapchainInteropApi::None,true);
        check(next.FGEnabled.value_or_default() && !back.blocked && back.input==in && back.output==out,
              "legacy profile preserved for DX12");
        ++oldProfiles;
    }
    std::cout<<"Legacy API changes with DX12 recovery "<<oldProfiles<<" errors="<<errors<<std::endl;
    for (unsigned fast=0;fast<2;++fast) for(unsigned extrap=0;extrap<2;++extrap)
    for (unsigned variant=0;variant<5;++variant) for(unsigned old=0;old<5;++old)
    for (int target=0;target<7;++target) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nMochizukiRenoFastStrength=2.00\n")>=0);
        auto set=[](const char* key,unsigned x){ini.SetValue("DlssNr",key,std::to_string(x).c_str());};
        set("MochizukiRenoPassesMode",fast);
        set("MochizukiRenoFastVariant",variant);
        set("MochizukiRenoFastMethod",old);
        ini.SetValue("DlssNr","MochizukiRenoFastUseExtrapolation",extrap ? "true":"false");
        Config c;
        c.Load();
        ImGui::next=-1;
        const int before=!fast ? 0 : extrap ? 2 : variant ? int(variant)+2 : 1;
        assert(PassMode217(&c)==before);
        ImGui::next=target;
        assert(PassMode217(&c)==target);
        reload(c);
        Config d;
        d.Load();
        ImGui::next=-1;
        assert(PassMode217(&d)==target);
        assert(d.MochizukiRenoFastMethod.value_or_default()==old);
        assert(!ini.GetValue("DlssNr","MochizukiRenoSadeStrength",nullptr));
        assert(!ini.GetValue("DlssNr","MochizukiRenoExtrapolationStrength",nullptr));
    }
    std::cout<<"100 original mode combinations, 700 selections with save and reload\n";
    ini.Reset();
    assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nMochizukiRenoPassesMode=1\nMochizukiRenoFastStrength=2.00\n")>=0);
    Config c;
    c.Load();
    ImGui::next=2;
    assert(PassMode217(&c)==2);
    c.EditPassStrength(2.6f);
    reload(c);
    Config d;
    d.Load();
    assert(d.MochizukiRenoFastStrength.value_or_default()==2.6f);
    ImGui::next=1;
    assert(PassMode217(&d)==1);
    check(d.MochizukiRenoFastStrength.value_or_default()==2.f,"Sade must restore its own strength");
    reload(d);
    Config e;
    e.Load();
    check(e.MochizukiRenoFastStrength.value_or_default()==2.f,"legacy Sade key");
    ImGui::next=2;
    assert(PassMode217(&e)==2);
    check(e.MochizukiRenoFastStrength.value_or_default()==2.6f,"restore extrapolation");
    e.MochizukiRenoSadeStrength.reset();
    e.MochizukiRenoExtrapolationStrength.reset();
    reload(e);
    assert(!ini.GetValue("DlssNr","MochizukiRenoSadeStrength",nullptr));
    assert(!ini.GetValue("DlssNr","MochizukiRenoExtrapolationStrength",nullptr));
    Config shared;
    shared.Load();
    ImGui::next=1;
    assert(PassMode217(&shared)==1 && shared.MochizukiRenoFastStrength.value_or_default()==2.6f);
    int fields=0;
    ini.Reset();
    assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nMochizukiRenoPasses=1\n")>=0);
    for(int pass=2;pass<=4;++pass) {
        auto set=[&](const char* key,const std::string& value){
            const std::string name="MochizukiRenoPass"+std::to_string(pass)+key;
            ini.SetValue("DlssNr",name.c_str(),value.c_str());
            ++fields;
        };
        for(auto key:{"Transfer","Color","Intensity","LocalTone","Structure","Skin"}) set(key,"0."+std::to_string(pass));
        set("Style",std::to_string(pass-2));
        set("FollowPass1",pass==3?"true":"false");
        set("AutoMask",pass==3?"false":"true");
    }
    assert(fields==27);
    for(int cycle=0;cycle<3;++cycle) {
        Config panel;
        panel.Load();
        assert(panel.MochizukiRenoPasses.value_or_default()==1);
#define MZR_CHECK(name,def,lo,hi,group,label,member,help) \
        if constexpr(group>=3 && group<=5) { \
            const std::string key=#name; \
            const auto value=panel.name.value_or_default(); \
            if(key.ends_with("Style")) assert(unsigned(value)==unsigned(group-3)); \
            else if(key.ends_with("FollowPass1")) assert(bool(value)==(group==4)); \
            else if(key.ends_with("AutoMask")) assert(bool(value)==(group!=4)); \
            else if(!key.ends_with("EngineAuto")) assert(float(value)==float(group-1)/10.f); \
        }
#define MZR_F MZR_CHECK
#define MZR_U MZR_CHECK
#define MZR_B MZR_CHECK
#include "dlssnr/backend/MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
#undef MZR_CHECK
        reload(panel);
    }
    std::cout<<"Seven provider overrides, independent pass values, three save cycles and shared strength rollback passed\n";
    return errors ? 1 : 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    source=Path(tmp)/'menu.cpp'
    source.write_text(src+test,encoding='utf-8')
    include=root/'external/simpleini'
    if os.name=='nt':
        exe=Path(tmp)/'menu.exe'
        build=['cl','/nologo','/std:c++latest','/EHsc','/utf-8','/O2','/I'+str(include),'/I'+str(opti),str(source)]
    else:
        exe=Path(tmp)/'menu'
        build=['g++','-std=c++23','-Wall','-Wextra','-Werror','-O1','-no-pie',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all','-isystem',include,
               '-I',opti,source,'-o',exe]
    subprocess.run(build,cwd=tmp,check=True)
    subprocess.run([exe],cwd=tmp,check=True)
