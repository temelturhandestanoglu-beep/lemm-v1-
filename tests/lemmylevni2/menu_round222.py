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
bridge = (opti / 'framegen/openfg/OpenFG_Bridge.cpp').read_text(encoding='utf-8-sig')
state = (opti / 'State.h').read_text(encoding='utf-8-sig')
fields = ['CustomOptional<::FGNvngxReplacement> FGNvngxReplacement { ::FGNvngxReplacement::Nukems };']
load = [section(config, '            if (auto FGNvngxReplacementString', '            if (auto forceXell')]
save = [section(config, '        std::string FGNvngxReplacementString = ', '        ini.SetValue("FrameGen", "FGNvngxReplacement"') +
        '        ini.SetValue("FrameGen", "FGNvngxReplacement", FGNvngxReplacementString.c_str());']
for key in ('OpenFGUiRecompose', 'OpenFGFinalImage'):
    fields.append(re.search(r'CustomOptional<bool> '+key+r' [^;]+;', header)[0])
    load.append(re.search(key+r'\.set_from_config\([^;]+;', config)[0])
    save.append(re.search(r'ini.SetValue\("FrameGen", "'+key+r'",[^;]+;', config)[0])

src = '\n'.join((
    '#define NOMINMAX\n#include <bit>\n#include <cstring>\n#include <fstream>',
    HEAD.split('struct Ini {')[0],
    '#ifdef _WIN32\n#include <windows.h>\n#else\n#include <strings.h>\n#define lstrcmpiA strcasecmp\n#endif',
    '#include <SimpleIni.h>\nCSimpleIniA ini;',
    section(state, 'enum class FGNvngxReplacement :', '\n};')+'\n};',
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
        build=['cl','/nologo','/std:c++20','/EHsc','/utf-8','/O2','/I'+str(include),'/I'+str(opti),str(source)]
    else:
        exe=Path(tmp)/'menu'
        build=['g++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-no-pie',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all','-isystem',include,
               '-I',opti,source,'-o',exe]
    subprocess.run(build,cwd=tmp,check=True)
    subprocess.run([exe],cwd=tmp,check=True)
