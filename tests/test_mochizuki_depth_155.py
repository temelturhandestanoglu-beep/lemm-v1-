#!/usr/bin/env python3
"""Execute actual adapter guide/frame-info section against D3D recording doubles."""
from pathlib import Path
import argparse, subprocess, json, hashlib
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 source=ROOT/'OptiScaler/dlssnr/backend/LmxxfBackend.cpp';text=source.read_text()
 start=text.index('    // mochizuki has a switch of its own.')
 end=text.index('    if(ownLists && !Lmxxf()',start)
 section=text[start:end]
 fixture=Path(__file__).with_name('mochizuki_depth_155_fixture.cpp.in').read_text().replace('// @@ADAPTER@@',section)
 unit=a.out/'depth.cpp';unit.write_text(fixture);binary=a.out/'depth'
 cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(unit),'-o',str(binary)]
 build=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(build.stdout+build.stderr)
 run=subprocess.run([str(binary)],capture_output=True,text=True) if build.returncode==0 else None
 output=run.stdout+run.stderr if run else build.stdout+build.stderr;print(output,end='');(a.out/'run.log').write_text(output)
 report={'passed':build.returncode==0 and run.returncode==0,'build_command':cmd,'build_exit_code':build.returncode,'run_exit_code':run.returncode if run else None,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'production_section_sha256':hashlib.sha256(section.encode()).hexdigest(),'scope':'Production adapter guide/frame-info decisions; guide conversion and GPU boundary doubled','windows_executed':False,'gpu_executed':False}
 (a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n');return int(not report['passed'])
if __name__=='__main__':raise SystemExit(main())
