"""Run the production INI migration statements twice on an actual SimpleIni document."""
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
impl = (root / 'OptiScaler/Config.cpp').read_text()
header = (root / 'OptiScaler/Config.h').read_text()
optional = header[header.index('enum HasDefaultValue'):header.index('constexpr inline int UnboundKey')]
start = impl.index('            NrBackend.set_from_config')
read = impl[start:impl.index('            DanielNrModel.set_from_config', start)]
start = impl.index('        const auto savedBackend =')
save = impl[start:impl.index('        ini.SetValue("DlssNr", "DanielNrModel"', start)]
start = impl.index('std::optional<std::string> Config::readString')
reader = impl[start:impl.index('std::optional<std::wstring>', start)].replace('Config::', '')
program = '''
#include <algorithm>
#include <cassert>
#include <format>
#include <mutex>
#include <optional>
#include <string>
#include <vector>
#include <SimpleIni.h>
#include "dlssnr/backend/Kind.h"
int warnings = 0;
#define LOG_WARN(...) (++warnings)
''' + optional + '''
struct Config {
    CSimpleIniA ini;
    std::vector<std::string> _log;
    CustomOptional<std::string> NrBackend{"mochizuki"};
    Config* Instance() { return this; }
    ''' + reader + '''
    void load() { ''' + read + ''' }
    void write() { ''' + save + ''' }
};
int main() {
    for (const auto& entry : {std::pair{"LmXxF", "mochizuki"}, {"LMXXF", "mochizuki"},
                              {"Daniel", "daniel"}, {"off", "off"}, {"auto", "auto"}}) {
        Config cfg;
        cfg.ini.SetValue("DlssNr", "NrBackend", entry.first);
        cfg.load();
        const auto before = DlssNr::Backend::ParseKind(cfg.NrBackend.value_or_default());
        cfg.write();
        std::string saved = cfg.ini.GetValue("DlssNr", "NrBackend", "");
        assert(saved == entry.second && DlssNr::Backend::ParseKind(saved) == before);
    }
    assert(warnings == 1);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'migration'
    subprocess.run(['g++', '-std=c++20', '-I'+str(root/'external/simpleini'), '-I'+str(root/'OptiScaler'),
                    '-x', 'c++', '-', '-o', str(exe)], input=program, text=True, check=True)
    subprocess.run([exe], check=True)
print('PASS five INI round trips, one migration warning')
