#!/usr/bin/env python3
"""Exercise the production Save Settings handler with UI/storage boundary doubles.

This is a CPU integration test of save ordering and visible failure feedback;
the atomic settings fixture separately exercises the real file writer.
"""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
args.out.mkdir(parents=True, exist_ok=True)
source = (args.repo / 'OptiScaler/menu/menu_common.cpp').read_text()
begin = source.index('    static bool settingsSaveFailed = false;')
end = source.index('\n    ImGui::SameLine(0.0f, 6.0f);', begin)
fixture = r'''
#include <cassert>
#include <string>
#include <vector>
struct ImVec4 { ImVec4(float,float,float,float) {} };
bool click=false,mainSuccess=true;
std::vector<std::string> operations,text;
namespace ImGui {
bool Button(const char*) { return click; }
void SameLine() {}
void TextColored(ImVec4,const char* value) { text.push_back(value); }
}
struct Config { bool SaveIni() { operations.push_back("main");return mainSuccess; } } configObject;
void Draw() {auto* config=&configObject;
'''
main = r'''
}
void Frame(bool pressed){click=pressed;text.clear();Draw();}
int main(){
 Frame(false);assert(operations.empty()&&text.empty());
 mainSuccess=false;Frame(true);assert((operations==std::vector<std::string>{"main"}));
 assert(text.size()==1&&text[0]=="Settings were not saved. Previous file preserved.");
 operations.clear();Frame(false);assert(operations.empty()&&text.size()==1);
 mainSuccess=true;Frame(true);assert((operations==std::vector<std::string>{"main"}));assert(text.empty());
 operations.clear();Frame(false);assert(operations.empty()&&text.empty());
 mainSuccess=false;Frame(true);assert(text.size()==1&&text[0]=="Settings were not saved. Previous file preserved.");
}
'''
unit = args.out / 'save.cpp'
unit.write_text(fixture + source[begin:end] + main)
binary = args.out / 'save'
records = []
for name, cmd in [('compile', ['g++','-std=c++20','-Wall','-Wextra','-Werror',str(unit),'-o',str(binary)]), ('run',[str(binary)])]:
    run = subprocess.run(cmd, capture_output=True, text=True)
    (args.out / (name+'.log')).write_text(run.stdout+run.stderr)
    records.append({'name':name,'exit_code':run.returncode})
    print(name, run.returncode, flush=True)
    if run.returncode:
        break
(args.out/'results.json').write_text(json.dumps({'commands':records,'gpu_executed':False},indent=2)+'\n')
raise SystemExit(any(row['exit_code'] for row in records))
