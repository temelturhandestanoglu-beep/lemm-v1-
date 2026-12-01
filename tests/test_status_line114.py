#!/usr/bin/env python3
"""Execute C3's real formatter, Config statements and extracted menu call sites.

The actual inline Measure counters supply events. Config uses the production
CustomOptional/readString/readBool/GetBoolValue and SimpleIni. Overlay insertion
and checkbox statements are copied byte-for-byte from menu_common.cpp; platform
snapshot, clock and ImGui checkbox boundaries are controlled by the fixture.
Declaration-only syntax checking never counts as behavioral acceptance.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

FORMAT_CASES = ('disabled', 'motion_precedence', 'mfg_snapshot_required', 'initial_baseline',
                'interval_and_multiple_ticks', 'raw_differences_not_normalized', 'off_on_reset')
CONFIG_CASES = ('missing', 'false', 'true', 'auto', 'invalid', 'uppercase', 'roundtrip')
MENU_CASES = ('overlay_disabled', 'overlay_after_line1', 'overlay_detailed',
              'overlay_motion_snapshot', 'overlay_tick_reset', 'checkbox')
PATHS = ('OptiScaler/menu/LemmylevniStatusLine.h', 'OptiScaler/telemetry/LemmylevniMeasure.h',
         'OptiScaler/Config.h', 'OptiScaler/Config.cpp', 'OptiScaler/menu/menu_common.cpp',
         'OptiScaler/dlssnr/amd/LegacyGuideSafety.h', 'OptiScaler/dlssnr/backend/LegacyFrameHistory.h',
         'OptiScaler/framegen/lifecycle/FrameBundle.h', 'external/simpleini/SimpleIni.h')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def block(text, marker):
    start = text.index(marker)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def match(pattern, text, name):
    found = re.search(pattern, text, re.S)
    if found is None:
        raise ValueError('Actual production fragment missing: ' + name)
    return found.group()


def render(template, parts):
    for key, value in parts.items():
        template = template.replace('// @@' + key + '@@', value)
    if '// @@' in template:
        raise ValueError('Unfilled fixture fragment')
    return template


CONFIG = r'''
#include <algorithm>
#include <cctype>
#include <concepts>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <optional>
#include <ranges>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#define SI_NO_CONVERSION
#include "SimpleIni.h"
#define FMT_HEADER_ONLY
#include "format.h"
// std::format is only the Config read-log formatting boundary on this host.
namespace std {using fmt::format;}
// @@OPTIONAL@@
// @@GET_BOOL@@
struct Config{
    // @@DECLARATION@@
    CSimpleIniA ini;
    std::vector<std::string> _log;
    static Config* Instance(){static Config value;return &value;}
    std::optional<std::string> readString(std::string,std::string,bool);
    std::optional<bool> readBool(std::string,std::string);
    void Load(const std::string& text){
        ini.Reset();ini.LoadData(text.c_str());
        // @@READ@@
    }
    std::string Save(){
        // @@SAVE@@
        std::string text;ini.Save(text);return text;
    }
};
// @@READ_STRING@@
// @@READ_BOOL@@
static void require(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
int main(int argc,char** argv){
    const std::string name=argc>1?argv[1]:"";
    auto& config=*Config::Instance();
    try{
        require(!config.LemmylevniStatusLine.value_or_default(),"Actual Config default is not false");
        std::string value;bool expected=false;
        if(name=="missing"){}
        else if(name=="false")value="false";
        else if(name=="true"){value="true";expected=true;}
        else if(name=="auto")value="auto";
        else if(name=="invalid")value="not-a-bool";
        else if(name=="uppercase"){value="TRUE";expected=true;}
        else if(name=="roundtrip"){value="true";expected=true;}
        else throw std::runtime_error("Unknown Config case");
        config.Load("[Menu]\n"+(value.empty()?std::string{}:"LemmylevniStatusLine="+value+"\n"));
        require(config.LemmylevniStatusLine.value_or_default()==expected,"Actual Config read differs");
        const std::string saved=config.Save();CSimpleIniA parsed;parsed.LoadData(saved.c_str());
        const char* result=parsed.GetValue("Menu","LemmylevniStatusLine",nullptr);
        require(result!=nullptr,"Actual Config save omitted Menu.LemmylevniStatusLine");
        require(std::string(result)==(expected?"true":"auto"),"Actual Config serialization differs");
        config.LemmylevniStatusLine.reset();config.Load(saved);
        require(config.LemmylevniStatusLine.value_or_default()==expected,"Actual Config roundtrip differs");
        if(name=="roundtrip"){
            config.LemmylevniStatusLine=false;const std::string second=config.Save();
            config.LemmylevniStatusLine.reset();config.Load(second);
            require(!config.LemmylevniStatusLine.value_or_default(),"Runtime false did not survive save/reload");
        }
        std::cout<<"{\"passed\":true,\"case\":"<<std::quoted(name)<<",\"effective\":"<<(expected?"true":"false")<<",\"saved_value\":"<<std::quoted(result)<<"}\n";return 0;
    }catch(const std::exception& error){
        std::cout<<"{\"passed\":false,\"case\":"<<std::quoted(name)<<",\"error\":"<<std::quoted(error.what())<<"}\n";return 1;
    }
}
'''

MENU = r'''
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <concepts>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include "menu/LemmylevniStatusLine.h"
#include "dlssnr/amd/LegacyGuideSafety.h"
// @@OPTIONAL@@
struct Config{
    // @@DECLARATION@@
    // @@LEGACY_DECLARATION@@
    CustomOptional<bool> DlssNrEnabled{false};
    static Config* Instance(){static Config value;return &value;}
};
static double fixtureNow=0;
namespace Util{double MillisecondsNow(){return fixtureNow;}}
static AmdPresentExperimental::LegacyGuideSafety::Snapshot fixtureSnapshot{};
namespace DlssNr::AmdBridge{
auto LegacyGuideStatus(){return fixtureSnapshot;}
std::string MochizukiMemoryWarning(){throw std::logic_error("Overlay queried NR status while NR is off");}
}
struct OverlayLine{std::string text;};
enum{FpsOverlay_JustFPS=0,FpsOverlay_Simple=1};
static std::string StrFmt(const char* pattern,...){
    char text[1024];va_list args;va_start(args,pattern);std::vsnprintf(text,sizeof(text),pattern,args);va_end(args);return text;
}
static std::vector<OverlayLine> Overlay(bool detailed=false){
    auto* config=Config::Instance();
    const int overlayType=detailed?FpsOverlay_Simple:FpsOverlay_JustFPS;
    const double now=fixtureNow;
    const std::string api="API",fpsPart="FPS",fgText=" FG",featurePart=" FEATURE",neuralPart=" NR",dlssgRatePart="DLSSG RATE";
    std::vector<OverlayLine> lines;
    // @@OVERLAY@@
    return lines;
}
namespace ImGui{
    static bool changed=false;static unsigned calls=0;static std::string label;
    bool Checkbox(const char* text,bool* value){++calls;label=text;if(changed)*value=!*value;return changed;}
}
static void Checkbox(){
    struct Context{Config* config;}ctx{Config::Instance()};
    // @@CHECKBOX@@
}
static void require(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
static void text(const std::vector<OverlayLine>& lines,std::size_t index,const std::string& expected){
    require(index<lines.size(),"Actual overlay omitted expected line");
    if(lines[index].text!=expected)throw std::runtime_error("Unexpected actual overlay text: "+lines[index].text);
}
int main(int argc,char** argv){
    const std::string name=argc>1?argv[1]:"";
    auto& config=*Config::Instance();
    for(auto& counter:Lemmylevni::Measure::Totals)counter.store(0);
    try{
        if(name=="overlay_disabled"){
            fixtureSnapshot.context=1;fixtureSnapshot.usingF5=true;fixtureSnapshot.mfgEligible=true;
            const auto lines=Overlay();require(lines.size()==2,"Disabled C3 added overlay text");text(lines,0,"FPS");text(lines,1,"DLSSG RATE");
        }else if(name=="overlay_after_line1"||name=="overlay_detailed"){
            config.LemmylevniStatusLine=true;fixtureSnapshot.context=1;fixtureSnapshot.usingF5=true;fixtureSnapshot.mfgEligible=true;
            const auto lines=Overlay(name=="overlay_detailed");require(lines.size()==3,"Enabled C3 line count differs");
            text(lines,0,name=="overlay_detailed"?"API | FPS FG FEATURE NR":"FPS");
            text(lines,1,"Hareket: F5 | MFG uygun: evet | Geç kesme/sn: 0 | NR atlanan/sn: 0");text(lines,2,"DLSSG RATE");
        }else if(name=="overlay_motion_snapshot"){
            config.LemmylevniStatusLine=true;config.LegacyFlowEngine=0u;fixtureSnapshot.context=1;
            text(Overlay(),1,"Hareket: Legacy | MFG uygun: hayır | Geç kesme/sn: 0 | NR atlanan/sn: 0");
            config.LegacyFlowEngine=1u;
            text(Overlay(),1,"Hareket: Oyun | MFG uygun: hayır | Geç kesme/sn: 0 | NR atlanan/sn: 0");
            fixtureSnapshot.usingF5=true;fixtureSnapshot.mfgEligible=true;
            text(Overlay(),1,"Hareket: F5 | MFG uygun: evet | Geç kesme/sn: 0 | NR atlanan/sn: 0");
            fixtureSnapshot.context=0;
            text(Overlay(),1,"Hareket: Oyun | MFG uygun: hayır | Geç kesme/sn: 0 | NR atlanan/sn: 0");
        }else if(name=="overlay_tick_reset"){
            using namespace Lemmylevni::Measure;
            config.LemmylevniStatusLine=true;fixtureSnapshot.context=1;fixtureSnapshot.usingF5=true;
            (void)Overlay();Count(Counter::F5CutLate,3);Count(Counter::NrQueueBusy,2);Count(Counter::NrCapSkip,2);
            fixtureNow=1000;text(Overlay(),1,"Hareket: F5 | MFG uygun: hayır | Geç kesme/sn: 3 | NR atlanan/sn: 4");
            config.LemmylevniStatusLine=false;fixtureNow=1100;require(Overlay().size()==2,"Disabled actual overlay retained status line");
            Count(Counter::F5CutLate,100);Count(Counter::NrQueueBusy,100);
            config.LemmylevniStatusLine=true;fixtureNow=5000;
            text(Overlay(),1,"Hareket: F5 | MFG uygun: hayır | Geç kesme/sn: 0 | NR atlanan/sn: 0");
            Count(Counter::F5CutLate,1);Count(Counter::NrCapSkip,2);fixtureNow=6000;
            text(Overlay(),1,"Hareket: F5 | MFG uygun: hayır | Geç kesme/sn: 1 | NR atlanan/sn: 2");
        }else if(name=="checkbox"){
            Checkbox();require(ImGui::calls==1&&!config.LemmylevniStatusLine.value_or_default(),"Unchanged checkbox altered Config");
            require(ImGui::label=="FPS katmanında Lemmylevni durum satırı##StatusLine114","Actual checkbox label differs");
            ImGui::changed=true;Checkbox();require(config.LemmylevniStatusLine.value_or_default(),"Checked menu value was not assigned to Config");
            ImGui::changed=false;Checkbox();require(config.LemmylevniStatusLine.value_or_default(),"No-change menu value lost Config");
            ImGui::changed=true;Checkbox();require(!config.LemmylevniStatusLine.value_or_default(),"Unchecked menu value was not assigned to Config");
        }else throw std::runtime_error("Unknown menu case");
        std::cout<<"{\"passed\":true,\"case\":"<<std::quoted(name)<<"}\n";return 0;
    }catch(const std::exception& error){
        std::cout<<"{\"passed\":false,\"case\":"<<std::quoted(name)<<",\"error\":"<<std::quoted(error.what())<<"}\n";return 1;
    }
}
'''


def fragments(repo):
    header = (repo / 'OptiScaler/Config.h').read_text()
    config = (repo / 'OptiScaler/Config.cpp').read_text()
    menu = (repo / 'OptiScaler/menu/menu_common.cpp').read_text()
    optional = block(header, 'enum HasDefaultValue') + ';\n' + block(header, 'template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional') + ';'
    declaration = match(r'CustomOptional<bool>\s+LemmylevniStatusLine\s*\{[^;]+;', header, 'Config declaration')
    config_parts = {
        'OPTIONAL': optional, 'DECLARATION': declaration,
        'READ': match(r'LemmylevniStatusLine\.set_from_config\([^;]+;', config, 'Config read'),
        'SAVE': match(r'ini\.SetValue\("Menu",\s*"LemmylevniStatusLine",[^;]+;', config, 'Config save'),
        'GET_BOOL': block(config, 'std::string GetBoolValue('),
        'READ_STRING': block(config, 'std::optional<std::string> Config::readString('),
        'READ_BOOL': block(config, 'std::optional<bool> Config::readBool('),
    }
    start = menu.index('if (overlayType == FpsOverlay_JustFPS)', menu.index('std::vector<OverlayLine> lines;'))
    end = menu.index('if (overlayType >= FpsOverlay_Simple', start)
    overlay = menu[start:end]
    if 'LemmylevniStatusLine' not in overlay or 'StatusLine::Format' not in overlay:
        raise ValueError('Actual C3 overlay integration missing immediately after Line1')
    telemetry = block(menu, 'if (auto telemetry = ScopedCollapsingHeader("MFG telemetri ve gecikme")')
    declaration_match = re.search(r'bool\s+(\w+)\s*=\s*ctx\.config->LemmylevniStatusLine\.value_or_default\(\)\s*;', telemetry)
    if declaration_match is None:
        raise ValueError('Actual C3 checkbox Config read missing from MFG section')
    if_start = telemetry.index('if', declaration_match.end())
    opening = telemetry.index('(', if_start)
    pos, depth = opening + 1, 1
    while depth:
        depth += (telemetry[pos] == '(') - (telemetry[pos] == ')')
        pos += 1
    condition = telemetry[if_start:pos]
    if 'ImGui::Checkbox' not in condition or 'FPS katmanında Lemmylevni durum satırı##StatusLine114' not in condition:
        raise ValueError('Actual C3 checkbox label/call missing')
    while telemetry[pos].isspace():
        pos += 1
    if telemetry[pos] == '{':
        close, depth = pos + 1, 1
        while depth:
            depth += (telemetry[close] == '{') - (telemetry[close] == '}')
            close += 1
    else:
        close = telemetry.index(';', pos) + 1
    checkbox = telemetry[declaration_match.start():close]
    if not re.search(r'ctx\.config->LemmylevniStatusLine\s*=', checkbox):
        raise ValueError('Actual C3 checkbox Config assignment missing')
    menu_parts = {'OPTIONAL': optional, 'DECLARATION': declaration,
                  'LEGACY_DECLARATION': match(r'CustomOptional<uint32_t>\s+LegacyFlowEngine\s*\{[^;]+;', header, 'LegacyFlowEngine declaration'),
                  'OVERLAY': overlay, 'CHECKBOX': checkbox}
    return config_parts, menu_parts


def execute(command, cwd, logfile):
    completed = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    logfile.write_text(completed.stdout)
    return {'command': [str(item) for item in command], 'cwd': str(cwd), 'exit_code': completed.returncode,
            'log': str(logfile), 'log_sha256': sha(logfile)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--compiler', default='c++')
    args = parser.parse_args();repo = args.repo.resolve();out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sources = {name: sha(repo / name) if (repo / name).exists() else None for name in PATHS}
    owned = ('tests/test_status_line114.py', 'tests/status_line114.cpp.in')
    frozen = {name: sha(repo / name) for name in owned}
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    report = {'schema': 'lemmylevni-c3-status-line-114-v1', 'head': head, 'source_sha256': sources,
              'test_sha256': frozen, 'cases_expected': len(FORMAT_CASES)+len(CONFIG_CASES)+len(MENU_CASES),
              'actual_production': True, 'executed': [], 'compiles': {}, 'errors': [], 'fragments': {}}
    (out / 'frozen-tests.json').write_text(json.dumps({'head': head, 'test_sha256': frozen}, indent=2)+'\n')
    formatter = out / 'formatter.cpp';formatter.write_text((repo / 'tests/status_line114.cpp.in').read_text())
    syntax_header = out / 'declarations-only.h'
    syntax_header.write_text('#pragma once\n#include <string>\nnamespace Lemmylevni::StatusLine {struct State {}; std::string Format(State&,bool,double,bool,bool,bool,bool);}\n')
    base = [args.compiler, '-std=c++20', '-O0', '-pthread', '-I'+str(repo / 'OptiScaler'),
            '-I'+str(repo / 'external/simpleini'), '-I'+str(repo / 'external/spdlog/include/spdlog/fmt/bundled')]
    syntax = execute(base+['-DC3_STATUS_HEADER="'+str(syntax_header)+'"', '-fsyntax-only', str(formatter)], repo, out / 'fixture-syntax.log')
    report['declaration_only_syntax'] = syntax
    if syntax['exit_code'] != 0:
        report['errors'].append('Declaration-only fixture syntax failed; this is not product RED')
    units = [('formatter', formatter, FORMAT_CASES)]
    try:
        config_parts, menu_parts = fragments(repo)
        for group, parts in (('config', config_parts), ('menu', menu_parts)):
            for name, source in parts.items():
                target = out / ('actual-'+group+'-'+name.lower()+'.txt');target.write_text(source)
                report['fragments'][group+'.'+name] = {'path': str(target), 'sha256': sha(target)}
        config_source = out / 'config.cpp';config_source.write_text(render(CONFIG, config_parts))
        menu_code = render(MENU, menu_parts)
        if 'XeFgFallback116::' in menu_parts['OVERLAY']:
            menu_code = '#include "diagnostics/XeFgFallback116.h"\n' + menu_code
        if 'FinalImageRetire::' in menu_parts['OVERLAY']:  # 1.1.6 G3
            menu_code = '#include "framegen/xefg/XeFGFinalImageRetire.h"\n' + menu_code
        menu_source = out / 'menu.cpp';menu_source.write_text(menu_code)
        units += [('config', config_source, CONFIG_CASES), ('menu', menu_source, MENU_CASES)]
    except (ValueError, IndexError) as error:
        report['errors'].append(str(error))
    for name, source, cases in units:
        executable = out / name
        compiled = execute(base+[str(source), '-o', str(executable)], repo, out / (name+'-compile.log'))
        report['compiles'][name] = compiled
        if compiled['exit_code'] != 0:
            report['errors'].append('Actual production '+name+' compile failed')
            continue
        for case in cases:
            result = execute([str(executable), case], repo, out / (name+'-'+case+'.log'))
            result.update({'group': name, 'case': case, 'passed': result['exit_code']==0})
            report['executed'].append(result)
    after = {name: sha(repo / name) if (repo / name).exists() else None for name in PATHS}
    report['source_unchanged'] = sources == after
    report['passed_cases'] = sum(item['passed'] for item in report['executed'])
    report['passed'] = (report['source_unchanged'] and not report['errors'] and
                        report['passed_cases'] == report['cases_expected'])
    (out / 'result.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print(json.dumps({'passed': report['passed'], 'expected': report['cases_expected'],
                      'executed': len(report['executed']), 'passed_cases': report['passed_cases'],
                      'source_unchanged': report['source_unchanged'], 'errors': report['errors'],
                      'result': str(out / 'result.json')}, ensure_ascii=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
