"""Exercise the real XeFG, Boiling Filter and #503 INI options, including a return to defaults."""
from pathlib import Path
import re
import subprocess
import tempfile

from case218 import HEAD, function, section

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
config = (opti / 'Config.cpp').read_text(encoding='utf-8-sig')
header = (opti / 'Config.h').read_text(encoding='utf-8-sig')
assert 'SceneChangeThreshold' not in (root / 'OptiScaler.ini').read_text(encoding='utf-8-sig')
assert 'MochizukiGhost503' not in (root / 'OptiScaler.ini').read_text(encoding='utf-8-sig')
assert 'MochizukiBoilFilter' not in (root / 'OptiScaler.ini').read_text(encoding='utf-8-sig')
reader = function(config, 'std::optional<std::string> Config::readString')
reader = re.sub(r'    _log\.push_back\(.*\);', '', reader)
src = '\n'.join((
    HEAD.split('struct Ini {')[0],
    '#include <bit>\n#include <limits>\n#include <charconv>\n#include <SimpleIni.h>\n#include <framegen/xefg/XeFG_SceneThreshold.h>',
    'static CSimpleIniA ini;',
    section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    reader.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)'),
    function(config, 'std::optional<bool> Config::readBool').replace('Config::', ''),
    function(config, 'static constexpr bool BoilEnabled('),
    function(config, 'static std::optional<float> ParseOverride('),
    function(config, 'static void SaveOverride('),
    'struct Config { Config* Instance() { return this; }',
    section(header, '    CustomOptional<float, NoDefault> XeFGScene', '    CustomOptional<bool> FGXeFGUI'),
    section(header, '    CustomOptional<float> MochizukiBoilFilter', '    CustomOptional<float> MochizukiStabilizerStrength'),
    'void Load() {',
    section(config, '            MochizukiBoilFilter.set_from_config', '            MochizukiStabilizerStrength.'),
    section(config, '            XeFGSceneChangeThreshold.set_from_config', '            FGXeFGIgnoreInitChecks.'),
    '} void Save() {',
    section(config, '        SaveOverride("DlssNr"', '        ini.SetValue("DlssNr", "MochizukiStabilizerStrength"'),
    section(config, '        SaveOverride("XeFG"', '        ini.SetValue("XeFG", "IgnoreInitChecks"'),
    '} };',
))
test = r"""
int main() {
    auto ghost = [](const char* raw, bool initial) {
        ini.Reset();
        assert(ini.LoadData("[DlssNr]\nMochizukiBoilFilter=0.2\nMochizukiRenoFastStrength=2.00\nMochizukiInt4=true\n"
                            "[XeFG]\nInterpolationCount=3\nExtraPacing=true\n")>=0);
        if(raw) assert(ini.SetValue("DlssNr","MochizukiGhost503",raw)>=0);
        Config c;
        c.Load();
        auto& option=c.MochizukiGhost503;
        assert(option.value_or_default()==initial);
        auto save = [&](bool enabled) {
            c.Save();
            std::string saved;
            assert(ini.Save(saved)>=0);
            ini.Reset();
            assert(ini.LoadData(saved)>=0);
            const char* key=ini.GetValue("DlssNr","MochizukiGhost503",nullptr);
            assert(enabled ? (key && std::string(key)=="true") : !key);
            assert(std::string(ini.GetValue("DlssNr","MochizukiRenoFastStrength",""))=="2.00");
            assert(std::string(ini.GetValue("DlssNr","MochizukiInt4",""))=="true");
            assert(std::string(ini.GetValue("XeFG","InterpolationCount",""))=="3");
            assert(std::string(ini.GetValue("XeFG","ExtraPacing",""))=="true");
            Config next;
            next.Load();
            assert(next.MochizukiGhost503.value_or_default()==enabled);
            assert(next.MochizukiBoilFilter.value_or_default()==.2f);
        };
        save(initial);
        option=true; save(true);
        option=false; save(false);
        option=true; option.reset(); save(false);
    };
    ghost(nullptr,false);
    for(const char* raw:{"false","FALSE","auto","0","1","invalid",""}) ghost(raw,false);
    for(const char* raw:{"true","TRUE","TrUe"}) ghost(raw,true);
    std::cout << "PASS #503 SimpleIni off by default, independent from Boiling Filter, save and reset\n";
    auto boil = [](const char* text, std::optional<float> expected) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nSceneChangeThreshold=0\nExtraPacing=true\nInterpolationCount=3\n"
                            "[DlssNr]\nMochizukiRenoFastStrength=2.00\nMochizukiHistoryStrength=0.8\n")>=0);
        if(text) assert(ini.SetValue("DlssNr","MochizukiBoilFilter",text)>=0);
        Config c;
        c.Load();
        auto& option=c.MochizukiBoilFilter;
        assert(option.has_value()==expected.has_value() && option.value_or_default()==expected.value_or(0.f));
        auto save = [&](std::optional<float> wanted) {
            c.Save();
            std::string saved;
            assert(ini.Save(saved)>=0);
            ini.Reset();
            assert(ini.LoadData(saved)>=0);
            assert(bool(ini.GetValue("DlssNr","MochizukiBoilFilter",nullptr))==wanted.has_value());
            assert(std::string(ini.GetValue("DlssNr","MochizukiRenoFastStrength",""))=="2.00");
            assert(std::string(ini.GetValue("DlssNr","MochizukiHistoryStrength",""))=="0.8");
            assert(std::string(ini.GetValue("XeFG","ExtraPacing",""))=="true");
            assert(std::string(ini.GetValue("XeFG","InterpolationCount",""))=="3");
            Config next;
            next.Load();
            assert(next.MochizukiBoilFilter.value_for_config()==wanted);
            assert(next.XeFGSceneChangeThreshold.value_for_config()==0.f);
        };
        save(expected);
        option=.71428573f; save(.71428573f);
        option=0.f; save({});
        option=1.f; save(1.f);
        option.reset(); save({});
        for(float bad:{-0.01f,1.01f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}) {
            option=bad; save({});
        }
    };
    boil(nullptr,{});
    for(const char* bad:{"","auto","0","-0","0,00","-0.001","1.01","nan","Inf","0.3junk","0,4.2","1e40"})
        boil(bad,{});
    boil("1",1.f);
    boil("0,70",.7f);
    boil("0.3",.3f);
    boil("1e-3",.001f);
    std::cout << "PASS Boiling Filter SimpleIni defaults, invalid inputs, exact reloads and resets\n";
    const auto key = "SceneChangeThreshold";
    unsigned cases = 0;
    auto roundtrip = [&](const char* text, std::optional<float> expected) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\nExtraPacing=true\nDynamicMFG=false\n"
                            "[DlssNr]\nMochizukiRenoFastStrength=2.00\n") >= 0);
        if (text) assert(ini.SetValue("XeFG", key, text) >= 0);
        Config first;
        first.Load();
        assert(first.XeFGSceneChangeThreshold.value_for_config() == expected);
        for (int pass=0; pass<3; ++pass) {
            if (pass==1) first.XeFGSceneChangeThreshold = expected = .71428573f;
            if (pass==2) { first.XeFGSceneChangeThreshold.reset(); expected.reset(); }
            first.Save();
            std::string saved;
            assert(ini.Save(saved) >= 0);
            ini.Reset();
            assert(ini.LoadData(saved) >= 0);
            assert(bool(ini.GetValue("XeFG", key, nullptr)) == expected.has_value());
            assert(std::string(ini.GetValue("XeFG", "InterpolationCount", "")) == "3");
            assert(std::string(ini.GetValue("XeFG", "ExtraPacing", "")) == "true");
            assert(std::string(ini.GetValue("XeFG", "DynamicMFG", "")) == "false");
            assert(std::string(ini.GetValue("DlssNr", "MochizukiRenoFastStrength", "")) == "2.00");
            Config next;
            next.Load();
            assert(next.XeFGSceneChangeThreshold.value_for_config() == expected);
            ++cases;
        }
    };
    roundtrip(nullptr, {});
    for (const char* bad : {"", "auto", "AUTO", "nAn", "nan(4)", "inf", "-Infinity", "-0.001",
                            "1.0001", "1e40", "1e-99", ".9junk", "0,4.5", "0.5 0.1", "0x1"})
        roundtrip(bad, {});
    roundtrip("0", 0.f);
    roundtrip("1", 1.f);
    roundtrip("0.70", .7f);
    roundtrip("0,70", .7f);
    roundtrip("9e-1", .9f);
    roundtrip(".000000001", .000000001f);
    std::cout << "PASS " << cases << " XeFG SimpleIni save/reload cycles, manual and automatic\n";
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'scene'
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2', '-ffast-math', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-isystem', root / 'external/simpleini',
                    '-I', opti, '-I', opti / 'dlssnr/backend', '-x', 'c++', '-', '-o', exe],
                   input=src + test, text=True, check=True)
    subprocess.run([exe], check=True)
