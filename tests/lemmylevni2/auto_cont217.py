"""2.1.20 clean profiles and old choices, using Config.cpp and SimpleIni. No GPU required."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from case218 import HEAD, function, section

ROOT = Path(__file__).resolve().parents[2]


def profile():
    src = (ROOT / 'OptiScaler/Config.cpp').read_text(encoding='utf-8-sig')
    header = (ROOT / 'OptiScaler/Config.h').read_text(encoding='utf-8-sig')
    read = function(src, 'std::optional<std::string> Config::readString')
    read = re.sub(r'    _log\.push_back\(.*\);', '', read)
    key = '"DlssNr", "MochizukiContinuity"'
    return '\n'.join([
        HEAD.split('struct Ini {')[0], '#include <SimpleIni.h>\nCSimpleIniA ini;',
        section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
        function(src, 'std::string GetBoolValue(std::optional<bool>'),
        read.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)'),
        function(src, 'std::optional<bool> Config::readBool').replace('Config::', ''),
        'struct Profile { Profile* Instance() { return this; }',
        re.search(r'CustomOptional<bool> MochizukiContinuity [^;]+;', header)[0],
        'void Load() {',
        re.search(r'MochizukiContinuity\.set_from_config\(readBool\(' + key + r'\)\);', src)[0],
        '} void Save() {', re.search(r'ini\.SetValue\(' + key + r',\s*[^;]+;', src)[0], '} };',
    ])


MAIN = r"""
int main() {
    int count = 0;
    for (const char* choice : {"", "auto", "true", "TRUE", "false", "FaLsE"}) {
        ini.Reset();
        assert(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\nEnabled=false\nMochizukiFrameReuse=true\n") >= 0);
        if (*choice) ini.SetValue("DlssNr", "MochizukiContinuity", choice);
        std::string saved = *choice ? choice : "auto";
        std::transform(saved.begin(), saved.end(), saved.begin(), [](unsigned char c){return std::tolower(c);});
        for (int round = 0; round < 64; ++round) {
            Profile p;
            p.Load();
            assert(p.MochizukiContinuity.value_or_default() == (saved != "false"));
            assert(p.MochizukiContinuity.has_value() == (saved != "auto"));
            if (round % 2) p.MochizukiContinuity.set_volatile_value(saved == "false");
            p.Save();
            std::string data;
            assert(ini.Save(data) >= 0);
            ini.Reset();
            assert(ini.LoadData(data) >= 0);
            assert(ini.GetValue("DlssNr", "MochizukiContinuity", "") == saved);
            assert(std::string(ini.GetValue("DlssNr", "Enabled", "")) == "false");
            assert(std::string(ini.GetValue("DlssNr", "MochizukiFrameReuse", "")) == "true");
            assert(std::string(ini.GetValue("XeFG", "InterpolationCount", "")) == "3");
            ++count;
        }
    }
    std::cout << "PASS " << count << " SimpleIni continuity round trips, absent/auto/explicit/volatile\n";
}
"""


def templates():
    for rel in ('OptiScaler.ini', 'tools/PACKAGE_RELEASE.ps1'):
        src = (ROOT / rel).read_text(encoding='utf-8-sig')
        assert re.findall(r'(?im)^\s*MochizukiContinuity\s*=\s*([^\r\n]*)', src) == ['auto'], rel
        assert 'MochizukiContinuity=auto' in src.split('\n[DlssNr]\n', 1)[1].split('\n[', 1)[0], rel
    for rel in ('lemmylevni/KUR.bat', 'lemmylevni/Kur.ps1', 'lemmylevni/OKU.md'):
        title = (ROOT / rel).read_text(encoding='utf-8-sig')
        assert 'Lemmylevni 2.1.20' in title and all('Lemmylevni ' + v not in title for v in ['2.1.18','2.1.19']), rel
    header = (ROOT / 'OptiScaler/resource.h').read_text(encoding='utf-8-sig')
    assert '#define VER_LEMMYLEVNI_VERSION "2.1.20"' in header
    assert '#define VER_FORK_TAG "-opennr+lemmylevni-2.1.20"' in header
    assert 'Hızlı 2 Geçiş' not in title and all(x in title for x in ('**Sade**', '**Ekstrapolasyon**', 'bölge bölge'))
    print('PASS clean INI and distribution templates, installer version')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simpleini', type=Path, default=ROOT / 'external/simpleini')
    args = parser.parse_args()
    templates()
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'auto-cont'
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-I', str(ROOT / 'OptiScaler'), '-isystem', str(args.simpleini),
                        '-x', 'c++', '-', '-o', str(binary)], input=profile() + MAIN, text=True, check=True)
        subprocess.run([str(binary)], check=True)
