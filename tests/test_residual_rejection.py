#!/usr/bin/env python3
"""Üretim geçmiş kabul ifadesini ve ön pozlama işlevini CPU'da çalıştırır; shader/GPU testi değildir."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
text=(root/'OptiScaler/dlssnr/amd/ResidualStabilizer.h').read_text()
m=re.search(r'bool HistoryTrusted\(uint flags,float rejection\)\{[^}]*\}',text)
if not m:
    (out/'result.json').write_text(json.dumps({'passed':False,'reason':'production rejection gate absent','gpu_executed':False}))
    raise SystemExit('Üretim geçmiş güven koşulu bulunamadı')
exposure=re.search(r'^\s*([^\n]*f\.preExposure[^\n]*),\n\s*\(continuous \?',text,re.M)
if not exposure:
    raise SystemExit('Üretim ön pozlama ifadesi bulunamadı')
helper=root/'OptiScaler/dlssnr/amd/ResidualMath.h'
includes='#include "dlssnr/amd/ResidualMath.h"\nnamespace ResidualMath=AmdPreSr::ResidualMath;\n' if helper.exists() else ''
code='''#include <bit>
#include <cstdint>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>
using uint=unsigned;uint asuint(float x){return std::bit_cast<uint>(x);}
'''+includes+m.group()+'''
float ProductionPreExposure(float value){struct{float preExposure;}f{value};return '''+exposure.group(1)+''';}
bool PreExposureCases(){
 struct Case{std::uint32_t input,expected;};
 const Case cases[]={
  {0x7f800000u,0x3f800000u},{0xff800000u,0x3f800000u},
  {0x7fc00001u,0x3f800000u},{0xffc00001u,0x3f800000u},{0x7f800001u,0x3f800000u},
  {0x00000000u,0x3f800000u},{0x80000000u,0x3f800000u},{0xbf800000u,0x3f800000u},
  {0x3f800000u,0x3f800000u},{0x40200000u,0x40200000u},{0x00800000u,0x00800000u},
  {0x00000001u,0x00000001u},{0x7f7fffffu,0x7f7fffffu}};
 bool passed=true;
 for(const auto& c:cases){volatile std::uint32_t input=c.input;
  const auto actual=asuint(ProductionPreExposure(std::bit_cast<float>(std::uint32_t(input))));
  if(actual!=c.expected){std::printf("preExposure input=%08x actual=%08x expected=%08x\\n",c.input,actual,c.expected);passed=false;}}
 return passed;
}
int main(){assert(HistoryTrusted(0,1));assert(HistoryTrusted(4,0));assert(HistoryTrusted(4,.49f));
assert(!HistoryTrusted(4,.5f));assert(!HistoryTrusted(4,1));assert(!HistoryTrusted(4,-.1f));
assert(!HistoryTrusted(4,std::numeric_limits<float>::quiet_NaN()));
assert(!HistoryTrusted(4,std::numeric_limits<float>::infinity()));
assert(!HistoryTrusted(4,-std::numeric_limits<float>::infinity()));return PreExposureCases()?0:1;}
'''
(out/'test.cpp').write_text(code);rows=[]
for mode,flags in [('ubsan',['-O1','-fsanitize=undefined']),('fast',['-O2','-ffast-math'])]:
    exe=out/mode;cmd=['g++','-std=c++20',*flags,'-I'+str(root/'OptiScaler'),str(out/'test.cpp'),'-o',str(exe)]
    built=subprocess.run(cmd,capture_output=True,text=True);(out/(mode+'-compile.log')).write_text(built.stdout+built.stderr)
    row={'mode':mode,'compile_exit':built.returncode,'command':cmd}
    if not built.returncode:
        run=subprocess.run([str(exe)],capture_output=True,text=True);row['run_exit']=run.returncode;(out/(mode+'-run.log')).write_text(run.stdout+run.stderr)
    rows.append(row)
report={'passed':all(x.get('run_exit')==0 for x in rows),'gpu_executed':False,'hlsl_compiled':False,
        'windows_executed':False,'cases_per_variant':22,'rejection_cases_per_variant':9,'pre_exposure_cases_per_variant':13,
        'production_pre_exposure_expression':exposure.group(1),
        'production_helper_sha256':hashlib.sha256(helper.read_bytes()).hexdigest() if helper.exists() else None,'results':rows}
(out/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report));raise SystemExit(0 if report['passed'] else 1)
