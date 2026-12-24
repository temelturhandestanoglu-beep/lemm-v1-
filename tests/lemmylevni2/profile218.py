"""Real SimpleIni, Config, pass picker, ABI controls and halo gate. Includes old and hand-edited profiles."""
from pathlib import Path
import argparse
import re
import subprocess
import tempfile

from case218 import HEAD, function, section

root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
backend = opti / 'dlssnr/backend'
config = (opti / 'Config.cpp').read_text(encoding='utf-8-sig')
header = (opti / 'Config.h').read_text(encoding='utf-8-sig')
host = (backend / 'MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
guard = (opti / 'dlssnr/amd/GoruntuKoruma.h').read_text(encoding='utf-8-sig')
menu = (opti / 'dlssnr/DlssNr_Menu.cpp').read_text(encoding='utf-8-sig')


def table(text, name):
    start = text.index('#define MZR_F', text.index(name))
    return text[start:text.index('#undef MZR_B', start) + len('#undef MZR_B')]


def reader(name):
    code = function(config, name)
    code = re.sub(r'    _log\.push_back\(.*\);', '', code)
    return code.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)')


# The only substitutes here are the two ImGui calls. No user input, no menu side effects.
src = '\n'.join((
    HEAD.split('struct Ini {')[0], '#include <SimpleIni.h>\nCSimpleIniA ini;',
    '#include "dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"',
    section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    function(config, 'static inline bool isFloat('),
    function(config, 'std::string GetBoolValue(std::optional<bool>'),
    function(config, 'std::string GetIntValue(std::optional<int>'),
    function(config, 'std::string GetFloatValue(std::optional<float>'),
    reader('std::optional<std::string> Config::readString'),
    reader('std::optional<float> Config::readFloat'),
    reader('std::optional<bool> Config::readBool'),
    reader('std::optional<uint32_t> Config::readUInt'),
    'struct Config { Config* Instance() { return this; }',
    table(header, 'MochizukiPreprocessInverse'),
    'void Load() {', table(config, 'MochizukiPreprocessInverse.set_from_config'), '}',
    'void Save() {', table(config, 'bool Config::SaveIni()'), '} };',
    section(host, 'float MzSetting(', '// What mochizuki takes with each frame'),
    'void Fill(const Config& cfg, MochizukiNrControls& c) {',
    section(host[host.index('void FillMochizukiControls('):], '#define MZR_F', '// The live mochizuki session'),
    section(guard, 'template <class Options> static bool SadeRuns', '// Separate instance from Present.'),
    'namespace ImGui { bool Combo(const char*,int*,const char*) { return false; } }',
    'void HelpMarker(const char*) {}',
    function(menu, 'static int PassMode217('),
))

test = r"""
std::string snapshot() {
    std::string data;
    assert(ini.Save(data) >= 0);
    return data;
}
int main() {
    unsigned count=0;
    for (const char* mode : {"","auto","0","1","2","garbage"})
    for (const char* extrap : {"","auto","false","TRUE"})
    for (const char* old : {"","auto","true","false"})
    for (const char* version : {"","auto","0","1","2","3","4","99"})
    for (const char* power : {"","auto","1.37","2","2.45","3"}) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nMochizukiRenoPasses=3\n")>=0);
        auto set=[](const char* key,const char* value) {
            if (*value) assert(ini.SetValue("DlssNr",key,value)>=0);
        };
        set("MochizukiRenoPassesMode",mode);
        set("MochizukiRenoFastUseExtrapolation",extrap);
        set("MochizukiRenoFastSade",old);
        set("MochizukiRenoFastSadeVersion",version);
        set("MochizukiRenoFastStrength",power);
        const bool fast=*mode=='1' || *mode=='2';
        const int expected=fast ? (*extrap=='T' ? 2 : 1) : 0;
        const float strength=(*power && *power!='a') ? std::stof(power) : 2.f;
        for (int round=0; round<2; ++round) {
            auto initial=snapshot();
            Config cfg;
            cfg.Load();
            assert(PassMode217(&cfg)==expected);
            MochizukiNrControls controls{};
            Fill(cfg,controls);
            assert(controls.reno_passes_mode==unsigned(fast));
            assert(controls.reno_passes==3u && controls.reno_fast_strength==(fast ? strength : 2.f));
            assert(cfg.MochizukiRenoFastStrength.value_or_default()==strength);
            assert(controls.reno_fast_sade==(expected==1 ? 3u : 0u));
            if (fast) assert(controls.reno_fast_method==(expected==1 ? 4u : 0u));
            assert(SadeRuns(cfg)==(expected==1));
            assert(initial==snapshot());
            if (!round) {
                cfg.Save();
                auto data=snapshot();
                ini.Reset();
                assert(ini.LoadData(data)>=0);
                assert(std::string(ini.GetValue("XeFG","InterpolationCount",""))=="3");
                if (!*old) assert(!ini.GetValue("DlssNr","MochizukiRenoFastSade",nullptr));
                if (!*version) assert(!ini.GetValue("DlssNr","MochizukiRenoFastSadeVersion",nullptr));
            }
        }
        ++count;
    }
    assert(count==4608);
    std::cout<<"PASS "<<count<<" SimpleIni profiles and explicit save/reload cycles, picker, ABI and halo rule\n";
}
"""

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simpleini', type=Path, default=root / 'external/simpleini')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'profiles'
        subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-isystem', args.simpleini,
                        '-I', opti, '-I', backend, '-x', 'c++', '-', '-o', exe],
                       input=src + test, text=True, check=True)
        subprocess.run([exe], check=True)
