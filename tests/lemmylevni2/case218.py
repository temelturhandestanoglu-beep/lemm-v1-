#!/usr/bin/env python3
"""Compile and exercise the INI round trips and foveation history key without a Windows GPU."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile


def section(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


def function(text, signature):
    return section(text, signature, '\n}') + '\n}\n'


def generate(root):
    header = (root / 'Config.h').read_text(encoding='utf-8')
    config = (root / 'Config.cpp').read_text(encoding='utf-8')
    fov = (root / 'dlssnr/amd/Foveation.h').read_text(encoding='utf-8')
    keys = {
        'XeFG': ['InterpolationCount', 'ExtraPacing', 'DynamicMFG'],
        'DlssNr': ['NrPersonPartition', 'Foveation', 'LemmyGuardHalo', 'MochizukiTemporal',
                   'MochizukiAco', 'MochizukiInt4', 'MochizukiAntiHalo', 'MochizukiJitterHistory',
                   'MochizukiContinuity', 'MochizukiPreprocess'],
    }
    fields, load, save, tests = [], [], [], []
    for group, names in keys.items():
        for name in names:
            key = f'"{group}", "{name}"'
            read = re.search(r'(\w+)\.set_from_config\(read(?:Int|Bool)\(' + key + r'\)\);', config)
            member = read[1]
            field = re.search(r'CustomOptional<[^>]+> ' + member + r' \{ (\w+) \};', header)
            fields.append(field[0])
            load.append(read[0])
            save.append(re.search(r'ini\.SetValue\(' + key + r',\s*[^;]+;', config)[0])
            initial = field[1]
            other = {'true': 'false', 'false': 'true', '1': '2', '0': '2'}[initial]
            tests.append(f'Check("{group}.{name}", &Settings::{member}, {initial}, {other});')
    # 2.1.16: the old choices must survive a save so 2.1.15 can still read them.
    fields.append(section(header, '    CustomOptional<float> LemmyLevelMatch ', '    CustomOptional<float> LemmyHudGuard '))
    load.append(section(config, '            auto levelMatch = readFloat(', '            LemmyHudGuard.set_from_config'))
    save.append(section(config, '        ini.Delete("DlssNr", "LemmyGuardFine")',
                        '        ini.SetValue("DlssNr", "LemmyHudGuard"'))
    tests.append('ToneMigration();')
    read_string = function(config, 'std::optional<std::string> Config::readString')
    read_string = re.sub(r'    _log\.push_back\(.*\);', '', read_string)
    return '\n'.join([
        HEAD,
        section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
        section(fov, 'namespace Foveation', 'inline constexpr char Shader'), '}',
        function(config, 'std::string GetBoolValue(std::optional<bool>'),
        function(config, 'std::string GetIntValue(std::optional<int>'),
        function(config, 'std::string GetFloatValue(std::optional<float>'),
        function(config, 'static inline bool isFloat('),
        read_string.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)'),
        function(config, 'std::optional<int> Config::readInt').replace('Config::', ''),
        function(config, 'std::optional<bool> Config::readBool').replace('Config::', ''),
        function(config, 'std::optional<float> Config::readFloat').replace('Config::', ''),
        'struct Settings { Settings* Instance() { return this; }', *fields,
        'void Load() {', *load, '} void Save() {', *save, '} };',
        BODY, 'int main() {', *tests, 'Grids(); return failures > 0; }',
    ])


HEAD = r"""
#include <algorithm>
#include <cassert>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <sstream>
#include <vector>
#include "dlssnr/backend/Continuity.h"
#include "PassStrengthIni.h"
using UINT = unsigned;
struct Ini {
    std::map<std::string, std::string> values;
    std::string GetValue(std::string section, std::string key, std::string fallback) {
        const auto pos = values.find(section + "." + key);
        return pos == values.end() ? fallback : pos->second;
    }
    void Delete(std::string section, std::string key) { values.erase(section + "." + key); }
    void SetValue(std::string section, std::string key, std::string value) {
        values[section + "." + key] = value;
    }
} ini;
"""


BODY = r"""
int failures = 0;
void Expect(bool ok, const std::string& name) {
    if (!ok) { std::cerr << "FAIL " << name << '\n'; ++failures; }
}
std::string Text(bool value) { return value ? "true" : "false"; }
std::string Text(int value) { return std::to_string(value); }

template<class Option, class T>
void Check(std::string key, Option Settings::*member, T initial, T other) {
    for (const auto& value : {std::string("auto"), Text(initial), Text(other)}) {
        ini.values = {{key, value}};
        Settings first;
        first.Load();
        auto& option = first.*member;
        assert(option.value_or_default() == (value == Text(other) ? other : initial));
        first.Save();
        Expect(ini.values.at(key) == value, key + " round trip " + value);
        Settings next;
        next.Load();
        assert(option.value_or_default() == (next.*member).value_or_default());
        option.set_volatile_value(other);
        option.set_volatile_value(initial);
        first.Save();
        Expect(ini.values.at(key) == value, key + " temporary override " + value);
    }
    ini.values.clear();
    Settings menu;
    menu.Load();
    menu.Save();
    assert(ini.values.at(key) == "auto");
    (menu.*member) = other;
    menu.Save();
    assert(ini.values.at(key) == Text(other));
    (menu.*member) = initial;
    menu.Save();
    Expect(ini.values.at(key) == Text(initial), key + " explicit menu default");
}

void ToneMigration() {
    struct Case { std::map<std::string, std::string> ini; float expected; bool migrated = false; };
    const std::string k = "DlssNr.";
    const std::vector<Case> cases = {
        {{}, 0.f},
        {{{k + "LemmyAdaptiveBlack", "true"}}, 0.f, true},
        {{{k + "LemmyLightColour", "true"}}, 0.f, true},
        {{{k + "LemmyGuardShadow", "true"}}, 0.f, true},
        {{{k + "LemmyGuardShadow", "true"}, {k + "LemmyAdaptiveBlack", "false"}}, 0.f},
        {{{k + "LemmyGuardShadow", "true"}, {k + "LemmyAdaptiveBlack", "auto"}}, 0.f, true},
        {{{k + "LemmyToneFidelity", "0.35"}}, 0.f, true},
        {{{k + "LemmyToneFidelity", "0.3"}, {k + "LemmyColourFidelity", "0.6"}}, 0.f, true},
        {{{k + "LemmyColourFidelity", "0.6"}, {k + "LemmyLightColour", "true"}}, 0.f, true},
        {{{k + "LemmyToneFidelity", "1.7"}}, 0.f, true},
        {{{k + "LemmyAdaptiveBlack", "true"}, {k + "LemmyLevelMatch", "0.25"}}, .25f},
        {{{k + "LemmyAdaptiveBlack", "true"}, {k + "LemmyLevelMatch", "0.000000"}}, 0.f},
        {{{k + "LemmyAdaptiveBlack", "true"}, {k + "LemmyLevelMatch", "auto"}}, 0.f, true},
        {{{k + "LemmyToneFidelity", "0.1200"}, {k + "LemmyColourFidelity", "0.6500"},
          {k + "LemmyLevelMatch", "0.000000"}}, 0.f},
        {{{k + "LemmyToneFidelity", "0.12"}, {k + "LemmyColourFidelity", "0.65"},
          {k + "LemmyLevelMatch", "0.250000"}}, .25f},
        {{{k + "LemmyAdaptiveBlack", "false"}, {k + "LemmyLightColour", "true"},
          {k + "LemmyToneFidelity", "0.1500"}, {k + "LemmyColourFidelity", "0.4500"}}, 0.f, true},
        {{{k + "LemmyLevelMatch", "0.75"}}, .75f},
        {{{k + "LemmyToneFidelity", "0.35"}, {k + "LemmyLevelMatch", "0.35"}}, .35f},
        {{{k + "LemmyToneFidelity", "0.35"}, {k + "LemmyLevelMatch", "auto"}}, 0.f, true},
        {{{k + "LemmyToneFidelity", "-0.6"}, {k + "LemmyColourFidelity", "auto"}}, 0.f},
    };
    for (const auto& c : cases) {
        ini.values = c.ini;
        ini.values[k + "LemmyGuardFine"] = "true";
        auto rollback = [&]() {
            for (const auto& name : {"LemmyGuardShadow", "LemmyToneFidelity", "LemmyColourFidelity",
                                     "LemmyAdaptiveBlack", "LemmyLightColour"}) {
                const auto old = c.ini.find(k + name);
                const auto saved = ini.values.find(k + name);
                Expect(old == c.ini.end() ? saved == ini.values.end()
                                          : saved != ini.values.end() && saved->second == old->second,
                       std::string("rollback value: ") + name);
            }
            Expect(!ini.values.count(k + "LemmyGuardFine"), "retired fine key");
        };
        Settings current;
        current.Load();
        const bool migrated = c.migrated;
        Expect(current.LemmyMatchMigrated == migrated, "migration provenance");
        Expect(std::abs(current.LemmyLevelMatch.value_or_default() - c.expected) < 1e-6f, "tone migration value");
        current.Save();
        rollback();
        if (c.ini.empty()) Expect(ini.values.at(k + "LemmyLevelMatch") == "auto", "new profile remains auto");
        Settings reload;
        reload.Load();
        Expect(reload.LemmyMatchMigrated == migrated, "save must not enable new matching");
        if (migrated) Expect(ini.values.at(k + "LemmyLevelMatch") == "auto", "imported value stays automatic");
        Expect(std::abs(reload.LemmyLevelMatch.value_or_default() - c.expected) < 1e-6f, "tone migration reload");
        for (const auto* opt : {&current, &reload}) {
            auto old = [&](const std::string& name) {
                const auto it = c.ini.find(k + name);
                return it == c.ini.end() || it->second == "auto" ? 0.f : std::stof(it->second);
            };
            Expect(std::abs(opt->LemmyToneFidelity.value_or_default() - old("LemmyToneFidelity")) < 1e-6f,
                   "independent SDR10 tone");
            Expect(std::abs(opt->LemmyColourFidelity.value_or_default() - old("LemmyColourFidelity")) < 1e-6f,
                   "independent SDR10 colour");
        }
        // The menu reset unsets the optional. A saved reset must not reimport old choices on next launch.
        reload.LemmyLevelMatch.reset();
        reload.LemmyMatchMigrated = false;
        reload.Save();
        rollback();
        Settings reset;
        reset.Load();
        Expect(reset.LemmyLevelMatch.value_or_default() == 0.f && !reset.LemmyMatchMigrated, "reset survives");
        // A deliberate off must survive even when a previous version writes a different legacy choice.
        reload.ChooseLevelMatch(0.f);
        reload.Save();
        rollback();
        ini.values[k + "LemmyAdaptiveBlack"] = "true";
        Settings again;
        again.Load();
        Expect(again.LemmyLevelMatch.value_or_default() == 0.f && !again.LemmyMatchMigrated, "explicit off survives");
    }
    std::cout << "PASS " << cases.size() << " tone and colour migrations, rollback, reset and explicit off"
              << std::endl;
}

void Grids() {
    using namespace Foveation;
    auto p = Preset(2);
    const auto normal = MakeGrid(2560, 1440, p);
    auto edited = p;
    edited.centreWidth = .47f;
    const auto custom = MakeGrid(2560, 1440, edited);
    assert(normal.workWidth == custom.workWidth && normal.workHeight == custom.workHeight);
    assert(std::abs(Warp(.2, normal.x) - Warp(.2, custom.x)) * normal.workWidth > 15);
    Expect(!(normal == custom), "changed horizontal map retained old history");
    edited = p;
    edited.centreHeight = .599f;
    const auto vertical = MakeGrid(2560, 1440, edited);
    assert(normal.workWidth == vertical.workWidth && normal.workHeight == vertical.workHeight);
    Expect(!(normal == vertical), "changed vertical map retained old history");
    edited = p;
    edited.edge = .5001f;
    assert(normal == MakeGrid(2560, 1440, edited)); // same solved edge and extent
    for (int preset = 1; preset <= 3; ++preset) {
        auto anchor = MakeGrid(2561, 1441, Preset(preset));
        auto view = MakeGrid(2561, 1089, Preset(preset));
        assert(DlssNr::Continuity::CompatibleGrid(view, anchor));
        for (unsigned w = 1280; w <= 3840; ++w) {
            unsigned h = (w * 9 + 8) / 16;
            auto a = MakeGrid(w, h, Preset(preset));
            assert(a == MakeGrid(w, h, Preset(preset)));
        }
    }
}
"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    src = parser.parse_args().root.resolve() / 'OptiScaler'
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work) / 'choices'
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(src),
                        '-x', 'c++', '-', '-o', str(binary)], input=generate(src), text=True, check=True)
        subprocess.run([str(binary)], check=True)
    print('PASS: 13 INI keys, tone and colour migration, explicit/default/auto/volatile, custom and stable foveation, continuity')
