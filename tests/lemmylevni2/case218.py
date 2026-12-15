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
    fields.append(re.search(r'CustomOptional<bool> LemmyAdaptiveBlack [^;]+;', header)[0])
    load.append(section(config, '            auto adaptiveBlack = readBool(', '            LemmyLightColour.set_from_config'))
    save.append(section(config, '        ini.Delete("DlssNr", "LemmyGuardShadow")',
                        '        ini.SetValue("DlssNr", "LemmyLightColour"'))
    tests.append('ShadowMigration();')
    read_string = function(config, 'std::optional<std::string> Config::readString')
    read_string = re.sub(r'    _log\.push_back\(.*\);', '', read_string)
    return '\n'.join([
        HEAD,
        section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
        section(fov, 'namespace Foveation', 'inline constexpr char Shader'), '}',
        function(config, 'std::string GetBoolValue(std::optional<bool>'),
        function(config, 'std::string GetIntValue(std::optional<int>'),
        read_string.replace('Config::', '').replace('bool lowercase)', 'bool lowercase = false)'),
        function(config, 'std::optional<int> Config::readInt').replace('Config::', ''),
        function(config, 'std::optional<bool> Config::readBool').replace('Config::', ''),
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
#include "dlssnr/backend/Continuity.h"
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

void ShadowMigration() {
    for (auto legacy : {"auto", "false", "true"}) {
        for (auto scene : {"auto", "false", "true"}) {
            ini.values.clear();
            ini.values["DlssNr.LemmyGuardFine"] = "true";
            ini.values["DlssNr.LemmyGuardShadow"] = legacy;
            ini.values["DlssNr.LemmyAdaptiveBlack"] = scene;
            Settings current;
            current.Load();
            std::string expected = std::string(scene) == "auto" ? legacy : scene;
            assert(current.LemmyAdaptiveBlack.value_or_default() == (expected == "true"));
            current.Save();
            assert(!ini.values.count("DlssNr.LemmyGuardShadow") && !ini.values.count("DlssNr.LemmyGuardFine"));
            assert(ini.values.at("DlssNr.LemmyAdaptiveBlack") == expected);
            current.LemmyAdaptiveBlack = false;
            current.Save();
            Settings reload;
            reload.Load();
            assert(!reload.LemmyAdaptiveBlack.value_or_default());
        }
    }
    std::cout << "PASS 9 shadow profile migrations, one saved key, explicit off survives" << std::endl;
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
    print('PASS: 13 INI keys, explicit/default/auto/volatile, custom and stable foveation, continuity')
