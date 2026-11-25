#!/usr/bin/env python3
"""Execute actual adapter guide/frame-info section against D3D recording doubles."""
from pathlib import Path
import argparse, subprocess, json, hashlib
ROOT=Path(__file__).resolve().parents[1]
def block(text,marker):
 begin=text.index(marker);opening=text.index('{',begin);end=opening+1;depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[begin:end]
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 source=ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp';text=source.read_text()
 start=text.index('    // mochizuki has a switch of its own.')
 end=text.index('    if(ownLists && !Lmxxf()',start)
 section=text[start:end]
 guides=ROOT/'OptiScaler/dlssnr/backend/MochizukiGuides.h';guides_text=guides.read_text()
 depth_formats=block(guides_text,'    static bool RuntimeTakesDepth(')
 fixture=Path(__file__).with_name('mochizuki_depth_155_fixture.cpp.in').read_text().replace('// @@ADAPTER@@',section).replace('// @@DEPTH_FORMATS@@',depth_formats)
 unit=a.out/'depth.cpp';unit.write_text(fixture);binary=a.out/'depth'
 cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(unit),'-o',str(binary)]
 build=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(build.stdout+build.stderr)
 run=subprocess.run([str(binary)],capture_output=True,text=True) if build.returncode==0 else None
 output=run.stdout+run.stderr if run else build.stdout+build.stderr;print(output,end='');(a.out/'run.log').write_text(output)
 unchanged=text==source.read_text() and guides_text==guides.read_text()
 report={'passed':build.returncode==0 and run.returncode==0 and unchanged,'build_command':cmd,'build_exit_code':build.returncode,'run_exit_code':run.returncode if run else None,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'guides_sha256':hashlib.sha256(guides.read_bytes()).hexdigest(),'production_section_sha256':hashlib.sha256(section.encode()).hexdigest(),'depth_format_policy_sha256':hashlib.sha256(depth_formats.encode()).hexdigest(),'production_source_unchanged':unchanged,'scope':'Production adapter guide/frame-info decisions and depth format policy; guide conversion and GPU boundary doubled','windows_executed':False,'gpu_executed':False}
 (a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
