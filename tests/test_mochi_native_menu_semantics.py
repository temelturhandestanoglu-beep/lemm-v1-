#!/usr/bin/env python3
"""Compare actual menu materialization with actual upstream read_chain.

Only log and accepted-document input are supplied by the fixture. All parser
types, number parsing, RenoDX key parsing and chain parsing are production.
No ImGui event, Windows process or GPU execution is claimed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def function(text, marker):
    start=text.index(marker)
    while ';' in text[start:text.index('{',start)]:
        start=text.index(marker,start+len(marker))
    cursor=text.index('{',start)
    depth=0;state='code'
    while cursor<len(text):
        c=text[cursor];pair=text[cursor:cursor+2]
        if state=='line':
            if c=='\n':state='code'
        elif state=='block':
            if pair=='*/':state='code';cursor+=1
        elif state in ('string','char'):
            if c=='\\':cursor+=1
            elif (state=='string' and c=='"') or (state=='char' and c=="'"):state='code'
        elif pair in ('//','/*'):state='line' if pair=='//' else 'block';cursor+=1
        elif c in ('"',"'"):state='string' if c=='"' else 'char'
        elif c=='{':depth+=1
        elif c=='}':
            depth-=1
            if not depth:return text[start:cursor+1]
        cursor+=1
    raise ValueError(marker)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',default=Path(__file__).resolve().parents[1],type=Path)
    parser.add_argument('--out',required=True,type=Path)
    a=parser.parse_args();root=a.repo.resolve();out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    menu=root/'OptiScaler/dlssnr/backend/MochizukiOfficialControlsMenu.h'
    parser_path=root/'third_party/mochizuki/windows/src/pe/nr_pe_config.cpp'
    wils_path=root/'third_party/mochizuki/windows/src/core/nr_wilsjo2.cpp'
    original=menu.read_text();native=parser_path.read_text();wils=wils_path.read_text()
    snap=out/'production-menu.snapshot.h'
    snap.write_text(re.sub(r'#include\s+"([^"]+)"',lambda m:'#include "'+str((menu.parent/m.group(1)).resolve())+'"',original))
    helpers=['std::string trim(', 'std::string lower(', 'std::optional<bool> parse_bool(',
             'float number(', 'float renodx_float(', 'uint32_t renodx_enum(',
             'bool fast_method_key(', 'bool parse_renodx_key(', 'bool read_chain(']
    bodies='\n\n'.join(function(native,x) for x in helpers)
    wils_helpers=['bool finite(', 'float clampf(', 'std::string lower(',
                  'bool parse_bool(', 'bool parse_float(', 'bool parse_uint(',
                  'uint32_t pass_key(', 'bool parse_key(']
    wils_bodies='\n\n'.join(function(wils,x) for x in wils_helpers)
    code=r'''
#include "nr_pe_config.hpp"
#include "nr_config_input.hpp"
#include "nr_number.hpp"
#include "nr_wilsjo2.hpp"
#include "@MENU@"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <mutex>
#include <string>
#include <vector>
std::string accepted;
namespace nr::pe {
void log(const char*,...) {}
uint32_t g_hudfix_default=0;
std::mutex g_layer_keys_lock;
std::map<int,std::string> g_layer_key_text;
std::map<int,bool> g_layer_flipped;
@BODIES@
}
namespace nr::wilsjo2 {
@WILS@
}
int main(){
    nr::config_input::reader=[](const std::string&,std::string& text){
        text=accepted;return nr::config_input::Result::ready;
    };
    using DlssNr::LemmylevniControls::OfficialMenu::Draft;
    const std::string prefix="[Lemmylevni]\nSettingsSchema=110\nAdapter=native\n[Network]\nModel=CC_SMALL_FP8\n";
    std::vector<std::pair<std::string,std::string>> cases={
        {"duplicate-renodx-intensity-placement",prefix+
         "[RenoDX]\nEnabled=1\nNRIntensity=0.2\nNRPasses=1\nNRHookPoint=1\n"
         "[RenoDX]\nEnabled=1\nNRIntensity=0.8\nNRPasses=3\nNRHookPoint=2\n"},
        {"duplicate-renodx-processing",prefix+
         "[RenoDX]\nEnabled=0\n[RenoDX]\nEnabled=1\n"
         "[wilsjo2]\nRunBeforeSR=0\nIntensity=0.2\n"},
        {"wils-valid-auto-after-number",prefix+
         "[RenoDX]\nEnabled=0\n[wilsjo2]\nRunBeforeSR=0\n"
         "Passes=3\nPasses=auto\nIntensity=0.2\nIntensity=auto\n"},
        {"wils-valid-empty-after-number",prefix+
         "[RenoDX]\nEnabled=0\n[wilsjo2]\nRunBeforeSR=0\n"
         "Passes=3\nPasses=\nIntensity=0.2\nIntensity=\n"},
        {"wils-valid-auto-after-frame-method",prefix+
         "[RenoDX]\nEnabled=0\n[wilsjo2]\nRunBeforeSR=auto\n"
         "FrameReuse=1\nFrameReuse=auto\nPassesMode=fast\nFastMethod=feedback\nFastMethod=auto\n"},
    };
    unsigned failures=0;
    for(const auto& [name,text]:cases){
        accepted=text;nr::pe::ChainConfig before,after;
        if(!nr::pe::read_chain("owned.ini",before)||before.layers.size()!=1)return 2;
        Draft d;d.original=d.edited=text;d.loaded=true;d.Index();
        const bool menuReuseBefore=d.Reuse();const int menuMethodBefore=d.Method();
        d.AddLayer();
        accepted=d.edited;
        if(!nr::pe::read_chain("owned.ini",after)||after.layers.size()!=1)return 2;
        const auto& a=before.layers[0];const auto& b=after.layers[0];
        nr::wilsjo2::Settings wa,wb;
        if(a.processing==nr::pe::Processing::kWilsjo2)
            for(const auto& [key,value]:a.keys)nr::wilsjo2::parse_key(wa,key,value);
        if(b.processing==nr::pe::Processing::kWilsjo2)
            for(const auto& [key,value]:b.keys)nr::wilsjo2::parse_key(wb,key,value);
        const bool same=a.processing==b.processing && a.placement==b.placement &&
            a.renodx.values.intensity==b.renodx.values.intensity && a.renodx.values.passes==b.renodx.values.passes &&
            wa.passes==wb.passes && wa.intensity==wb.intensity && wa.frame_reuse==wb.frame_reuse &&
            wa.fast_method==wb.fast_method &&
            (a.processing!=nr::pe::Processing::kWilsjo2 ||
             (menuReuseBefore==wa.frame_reuse && menuMethodBefore==int(wa.fast_method)));
        failures+=!same;
        std::cout<<"{\"case\":\""<<name<<"\",\"processing_before\":"<<int(a.processing)
                 <<",\"processing_after\":"<<int(b.processing)<<",\"placement_before\":"<<int(a.placement)
                 <<",\"placement_after\":"<<int(b.placement)<<",\"intensity_before\":"<<a.renodx.values.intensity
                 <<",\"intensity_after\":"<<b.renodx.values.intensity<<",\"passes_before\":"<<a.renodx.values.passes
                 <<",\"passes_after\":"<<b.renodx.values.passes
                 <<",\"wils_passes_before\":"<<wa.passes<<",\"wils_passes_after\":"<<wb.passes
                 <<",\"wils_intensity_before\":"<<wa.intensity<<",\"wils_intensity_after\":"<<wb.intensity
                 <<",\"wils_reuse_before\":"<<wa.frame_reuse<<",\"wils_reuse_after\":"<<wb.frame_reuse
                 <<",\"wils_method_before\":"<<wa.fast_method<<",\"wils_method_after\":"<<wb.fast_method
                 <<",\"menu_reuse_before\":"<<menuReuseBefore<<",\"menu_method_before\":"<<menuMethodBefore
                 <<",\"pass\":"<<same<<"}\n";
    }
    return failures?1:0;
}
'''.replace('@MENU@',str(snap)).replace('@BODIES@',bodies).replace('@WILS@',wils_bodies)
    cpp=out/'duplicate-globals.cpp';cpp.write_text(code);exe=out/'duplicate-globals'
    cmd=['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all',
         '-DNR_EMBEDDED_OWNER=1','-I'+str(root/'OptiScaler/include'),
         '-I'+str(root/'third_party/mochizuki/windows/src/core'),
         '-I'+str(root/'third_party/mochizuki/windows/src/pe'),
         '-I'+str(root/'external/vulkan/include'),str(cpp),'-o',str(exe)]
    build=subprocess.run(cmd,capture_output=True,text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    print('compile',build.returncode)
    report={'compile_command':cmd,'compile_exit':build.returncode,
            'menu_sha256':hashlib.sha256(original.encode()).hexdigest(),
            'native_source_sha256':hashlib.sha256(native.encode()).hexdigest(),
            'wils_source_sha256':hashlib.sha256(wils.encode()).hexdigest(),
            'extracted_functions':helpers,'wils_extracted_functions':wils_helpers,
            'gpu_executed':False,'windows_executed':False}
    if not build.returncode:
        run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=20)
        (out/'result.log').write_text(run.stdout+run.stderr)
        print(run.stdout+run.stderr,end='')
        report['exit_code']=run.returncode
        report['cases']=[json.loads(x) for x in run.stdout.splitlines() if x.startswith('{')]
    else:print(build.stdout+build.stderr)
    report['source_unchanged']=menu.read_text()==original and parser_path.read_text()==native and wils_path.read_text()==wils
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return build.returncode or report.get('exit_code',1)

if __name__=='__main__':raise SystemExit(main())
