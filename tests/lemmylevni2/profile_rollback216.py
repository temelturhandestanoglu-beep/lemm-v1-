"""Exercise 2.1.15 -> 2.1.16 -> 2.1.15 -> 2.1.16 with real SimpleIni serialization.
Pass --legacy-config /path/to/kaynak-2.1.15/OptiScaler and initialize external/simpleini.
Builds only the relevant C++ settings, load and save excerpts. No game or GPU required.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from case218 import HEAD, function, section

ROOT = Path(__file__).resolve().parents[2]


def profile(config_dir, old):
    source = (config_dir / 'Config.cpp').read_text(encoding='utf-8-sig')
    header = (config_dir / 'Config.h').read_text(encoding='utf-8-sig')
    start = 'LemmyToneFidelity' if old else 'LemmyLevelMatch'
    read = function(source, 'std::optional<std::string> Config::readString')
    read = re.sub(r'    _log\.push_back\(.*\);', '', read)  # No Windows logger.
    return '\n'.join([
        'namespace ' + ('Old' if old else 'Current') + ' {',
        section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
        function(source, 'static inline bool isFloat('),
        function(source, 'std::string GetBoolValue(std::optional<bool>'),
        function(source, 'std::string GetFloatValue(std::optional<float>'),
        read.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)'),
        function(source, 'std::optional<bool> Config::readBool').replace('Config::', ''),
        function(source, 'std::optional<float> Config::readFloat').replace('Config::', ''),
        'struct Profile { Profile* Instance() { return this; }',
        section(header, '    CustomOptional<float> ' + start, '    CustomOptional<bool> LemmyDither'),
        'void Load() {',
        section(source, '            NrFoveation.set_from_config(', '            LemmyDither.set_from_config(')
        .split('\n', 1)[1],
        '} void Save() {',
        section(source, '        ini.SetValue("DlssNr", "Foveation"', '        ini.SetValue("DlssNr", "LemmyDither"')
        .split('\n', 1)[1],
        '} }; }',
    ])


MAIN = r"""
void roundTrip() {
    std::string serialized;
    assert(ini.Save(serialized) >= 0);
    ini.Reset();
    assert(ini.LoadData(serialized) >= 0);
    assert(std::string(ini.GetValue("XeFG", "InterpolationCount", "")) == "3");
}
template<class T> auto previous(const T& p) {
    return std::make_tuple(p.LemmyToneFidelity.value_or_default(), p.LemmyColourFidelity.value_or_default(),
                           p.LemmyAdaptiveBlack.value_or_default(), p.LemmyLightColour.value_or_default(),
                           p.LemmyGuardHalo.value_or_default(), p.LemmyHudGuard.value_or_default());
}
int main() {
    unsigned n = 0;
    for (auto* tone : {"auto", "0", "0.31", "1"})
    for (auto* colour : {"auto", "0", "0.67", "1"})
    for (auto* black : {"auto", "true", "false"})
    for (auto* shadow : {"auto", "true", "false"})
    for (auto* light : {"auto", "true", "false"})
    for (int action = 0; action < 5; ++action) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nLemmyGuardHalo=true\nLemmyHudGuard=0.5\n") >= 0);
        ini.SetValue("DlssNr", "LemmyToneFidelity", tone);
        ini.SetValue("DlssNr", "LemmyColourFidelity", colour);
        ini.SetValue("DlssNr", "LemmyAdaptiveBlack", black);
        ini.SetValue("DlssNr", "LemmyGuardShadow", shadow);
        ini.SetValue("DlssNr", "LemmyLightColour", light);
        roundTrip();
        Old::Profile before;
        before.Load();
        Current::Profile upgraded;
        upgraded.Load();
        const bool prior = before.LemmyAdaptiveBlack.value_or_default() || before.LemmyLightColour.value_or_default() ||
                           before.LemmyToneFidelity.value_or_default()>0.f || before.LemmyColourFidelity.value_or_default()>0.f;
        assert(!upgraded.LemmyLevelMatch && upgraded.LemmyLevelMatch.value_or_default() == 0.f);
        assert(upgraded.LemmyMatchMigrated == prior);
        assert(previous(upgraded) == previous(before));
        if (action == 1) upgraded.ChooseLevelMatch(0.f);
        if (action == 2) { upgraded.LemmyLevelMatch.reset(); upgraded.LemmyMatchMigrated = false; }
        if (action == 3) upgraded.ChooseLevelMatch(.24f);
        if (action == 4) upgraded.ChooseLevelMatch(1.f);
        upgraded.Save();
        roundTrip();
        const bool migrated = action == 0 && prior;
        if (migrated) assert(std::string(ini.GetValue("DlssNr", "LemmyLevelMatch", "")) == "auto");
        Old::Profile reverted;
        reverted.Load();
        assert(previous(before) == previous(reverted));
        reverted.Save();
        roundTrip();
        Current::Profile final;
        final.Load();
        assert(final.LemmyMatchMigrated == migrated);
        final.Save();
        roundTrip();
        Current::Profile reopened;
        reopened.Load();
        assert(reopened.LemmyMatchMigrated == migrated);
        assert(reopened.LemmyLevelMatch.value_or_default() == upgraded.LemmyLevelMatch.value_or_default());
        assert(final.LemmyLevelMatch.value_or_default() == upgraded.LemmyLevelMatch.value_or_default());
        assert(previous(final) == previous(before));
        assert(previous(reopened) == previous(before));
        ++n;
    }
    std::cout << "PASS " << n << " SimpleIni 2.1.15 / 2.1.16 round trips\n";
}
"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-config', type=Path, required=True)
    parser.add_argument('--simpleini', type=Path, default=ROOT / 'external/simpleini')
    args = parser.parse_args()
    code = '\n'.join([HEAD.split('struct Ini {')[0], '#include <tuple>\n#include <SimpleIni.h>\nCSimpleIniA ini;',
                      profile(args.legacy_config, True), profile(ROOT / 'OptiScaler', False), MAIN])
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'rollback'
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-I', str(ROOT / 'OptiScaler'), '-isystem', str(args.simpleini),
                        '-x', 'c++', '-', '-o', str(binary)], input=code, text=True, check=True)
        subprocess.run([str(binary)], check=True)
