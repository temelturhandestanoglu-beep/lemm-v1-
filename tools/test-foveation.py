#!/usr/bin/env python3
"""Odaklı NR'nin taşınabilir matematik ve sahiplik kurallarını doğrular.

Bu program Windows, GPU, oyun, FPS veya görüntü kalitesi doğrulaması yapmaz.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    compiler = shutil.which('g++') or shutil.which('clang++') or shutil.which('c++')
    if not compiler:
        raise SystemExit('C++ derleyicisi bulunamadı.')
    results = []
    with tempfile.TemporaryDirectory(prefix='lemmylevni-foveation-') as temp:
        for name in ('foveation_math', 'foveation_math_fast_fp', 'foveation_lifetime', 'gpu_timing_plan', 'foveation_status'):
            binary = Path(temp) / name
            test_name = 'foveation_math' if name.endswith('_fast_fp') else name
            command = [compiler, '-std=c++20', '-O2', '-Wall', '-Wextra', '-Werror',
                       str(root / 'tests' / (test_name + '.cpp')), '-o', str(binary)]
            if name.endswith('_fast_fp'):
                command.insert(3, '-ffast-math')
            built = subprocess.run(command, capture_output=True, text=True)
            result = {'name':name, 'compile_exit':built.returncode, 'compile_output':built.stdout + built.stderr}
            if built.returncode == 0:
                run = subprocess.run([str(binary)], capture_output=True, text=True)
                result.update(run_exit=run.returncode, output=run.stdout + run.stderr)
            results.append(result)
    report = {'kind':'CPU matematik ve kaynak ömrü', 'real_gpu_test':False,
              'passed':all(r.get('run_exit')==0 for r in results), 'results':results}
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding='utf-8')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
