#!/usr/bin/env python3
"""Damaged installer localization must still fail in Turkish before mutation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--pwsh',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    results=[]
    for name in ('missing-module','missing-catalog','bad-catalog','missing-key'):
        root=args.output/name;shutil.copytree(args.package/'installer',root/'installer')
        if name=='missing-module':(root/'installer/tr.ps1').unlink()
        elif name=='missing-catalog':(root/'installer/tr-TR.json').unlink()
        elif name=='bad-catalog':(root/'installer/tr-TR.json').write_text('{invalid json')
        else:(root/'installer/tr-TR.json').write_text('{}')
        result=subprocess.run([str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(root/'installer/h024/install.ps1'),'-Target',str(args.output/'olmayan çığ.exe')],capture_output=True,text=True)
        (root/'result.log').write_text(result.stdout+result.stderr,encoding='utf-8')
        passed=result.returncode!=0 and 'Türkçe kurulum arayüzü yüklenemedi' in result.stdout and not result.stderr
        results.append(dict(case=name,passed=passed))
        print(name+': '+('PASS' if passed else 'FAIL '+result.stdout+result.stderr),flush=True)
    report=dict(passed=all(x['passed'] for x in results),cases=results,windows_visual_layout_verified=False)
    (args.output/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return int(not report['passed'])


if __name__=='__main__':raise SystemExit(main())
