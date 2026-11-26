#!/usr/bin/env python3
"""Exercise production DRED breadcrumb bounds and device-creation wiring."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def function(text, signature):
    start=text.index(signature); brace=text.index('{',start); depth=1; end=brace+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}'); end+=1
    return text[start:end]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    util=(ROOT/'OptiScaler/Util.cpp').read_text()
    whole=function(util,'void Util::GetDeviceRemovedReason(ID3D12Device*')
    body=whole[whole.index('std::string ops;'):whole.index('LOG_ERROR("DRED list')]
    fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
using UINT=uint32_t;
struct History {std::vector<unsigned> accesses;int operator[](uint64_t i){assert(i<65536);accesses.push_back(i);return 1;}};
struct Node {UINT BreadcrumbCount; History pCommandHistory;} nodeStorage;
void Run(UINT done,UINT count){nodeStorage={count,{}};auto* node=&nodeStorage;
BODY
}
int main(){Run(65535,70000);assert(nodeStorage.pCommandHistory.accesses.size()==7);
 assert(nodeStorage.pCommandHistory.accesses[4]==65535 && nodeStorage.pCommandHistory.accesses[5]==0);
 Run(UINT32_MAX-2,UINT32_MAX);assert(nodeStorage.pCommandHistory.accesses.size()==6);
 Run(0,2);assert(nodeStorage.pCommandHistory.accesses.size()==2);
}
'''.replace('BODY',body)
    # The production null check also works with this bounded fake history store.
    fixture=fixture.replace('struct History {','struct History {explicit operator bool()const{return true;} ')
    source=out/'dred-bounds.cpp';source.write_text(fixture);exe=out/'dred-bounds'
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(exe)],check=True)
    result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
    (out/'bounds.log').write_text(result.stdout+result.stderr)
    results=[dict(name='65536 ring and UINT_MAX counter bounds',passed=result.returncode==0,exit=result.returncode)]
    hooks=(ROOT/'OptiScaler/hooks/D3D12_Hooks.cpp').read_text()
    for signature,original in [('static HRESULT hkD3D12CreateDevice(', 'o_D3D12CreateDevice('),
                               ('static HRESULT hkCreateDevice(', 'o_CreateDevice(')]:
        hook=function(hooks,signature)
        enabled=hook.find('Util::EnableDredBeforeDeviceCreation()')
        results.append(dict(name=signature,passed=0<=enabled<hook.index(original)))
    for item in results:print(('PASS' if item['passed'] else 'FAIL')+' '+item['name'],flush=True)
    (out/'results.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in results),cases=results,
        hardware_executed=False,scope='production breadcrumb loop and before-create hook ordering'),indent=2)+'\n')
    return 0 if all(x['passed'] for x in results) else 1

if __name__=='__main__':raise SystemExit(main())
