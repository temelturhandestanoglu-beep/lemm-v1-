#!/usr/bin/env python3
"""Actual nrvk header, modeled Vulkan submission/fence boundary.

No physical GPU, Windows driver or uploaded game execution is claimed. The
initial 30-second result is injected without sleeping; a real CPU worker stays
blocked at the modeled native fence until the test supplies completion/loss.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = 'third_party/mochizuki/windows/src/core/nrvk.hpp'
CASES = ['complete', 'late-completion', 'cancel-pending', 'pending-device-lost',
         'initial-device-lost', 'pending-host-error', 'cancel-before-submit',
         'unowned-timeout', 'scope-local']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--source-ref')
    p.add_argument('--cases', nargs='*', choices=CASES)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture = Path(__file__).with_name('mochizuki_pending_upload104.cpp')
    data = (subprocess.check_output(['git', 'show', f'{a.source_ref}:{SOURCE}'], cwd=repo)
            if a.source_ref else (repo / SOURCE).read_bytes())
    (out / 'nrvk_under_test.hpp').write_bytes(data)
    binary = out / 'pending-upload-test'
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Werror',
               '-Wno-missing-field-initializers', '-Wno-unused-parameter', '-Wno-misleading-indentation',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
               '-fno-pie', '-no-pie', '-pthread', '-I'+str(out),
               '-I'+str(repo / Path(SOURCE).parent), '-I'+str(repo/'external/vulkan/include'),
               str(fixture), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    rows = []
    if built.returncode:
        print(built.stderr)
    else:
        for case in a.cases or CASES:
            r = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20,
                               env={**os.environ, 'ASAN_OPTIONS':'detect_leaks=0', 'LSAN_OPTIONS':'detect_leaks=0'})
            text = r.stdout+r.stderr
            (out/(case+'.log')).write_text(text)
            rows.append(dict(case=case, exit_code=r.returncode, output=text))
            print(('PASS' if r.returncode == 0 else 'FAIL'), case, text.strip())
    header = repo/'third_party/mochizuki/windows/src/core/nr_owned_build104.hpp'
    receipt = dict(scope=__doc__, source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
                   source_ref=a.source_ref, source_sha256=hashlib.sha256(data).hexdigest(),
                   owned_header_sha256=hashlib.sha256(header.read_bytes()).hexdigest() if header.exists() else None,
                   fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                   runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   compile_command=command, compile_exit=built.returncode, cases=rows,
                   full_production_header_unchanged=True, physical_gpu=False, windows=False,
                   uploaded_game_reproduced=False, asan_ubsan=True, leak_sanitizer=False)
    (out/'results.json').write_text(json.dumps(receipt, indent=2)+'\n')
    return int(built.returncode != 0 or any(r['exit_code'] for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
