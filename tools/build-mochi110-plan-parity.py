#!/usr/bin/env python3
"""Compare actual old/new compiled network plans, without GPU execution."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

DRIVER = r'''
#include "nr_native_plan.hpp"
#include <iostream>
#include <exception>
int main() {
    unsigned w, h, model;
    while (std::cin >> w >> h >> model) {
        try {
            auto p = nr::make_native_plan(w, h, static_cast<nr::NetworkModel>(model));
            std::cout << "OK " << p.width << ' ' << p.height << ' '
                      << p.reductions_x << ' ' << p.reductions_y << ' '
                      << p.model << ' ' << p.text.size() << '\n' << p.text;
        } catch (const std::exception& e) {
            std::cout << "ERROR " << e.what() << '\n';
        }
    }
}
'''


def run_tree(root, work, cases):
    core = root / 'third_party/mochizuki/windows/src/core'
    driver, binary = work / 'driver.cpp', work / 'driver'
    work.mkdir()
    driver.write_text(DRIVER)
    subprocess.run(['c++', '-std=c++17', '-O2', '-pthread', '-I', str(core),
                    str(driver), str(core / 'nr_native_plan.cpp'), '-o', str(binary)],
                   check=True, capture_output=True, text=True, timeout=60)
    result = subprocess.run([str(binary)], input=''.join(f'{w} {h} {m}\n' for w, h, m in cases),
                            capture_output=True, text=True, timeout=120, check=True)
    data = result.stdout.encode()
    records, offset = [], 0
    for case in cases:
        end = data.index(b'\n', offset)
        header = data[offset:end].decode()
        offset = end + 1
        if header.startswith('ERROR '):
            records.append(dict(input=case, error=header[6:]))
            continue
        fields = header.split()
        assert len(fields) == 7 and fields[0] == 'OK', header
        size = int(fields[-1])
        body = data[offset:offset + size]
        assert len(body) == size
        offset += size
        records.append(dict(input=case, dimensions=list(map(int, fields[1:5])),
                            model=fields[5], bytes=size, rows=body.count(b'\n'),
                            plan_sha256=hashlib.sha256(body).hexdigest()))
    assert offset == len(data)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--current', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    extents = [(1920,1080), (2560,1440), (3840,2160), (1280,720), (3440,1440),
               (5120,1440), (7680,4320), (1,1), (319,319), (320,320), (321,321),
               (1921,1081), (1080,1920), (16384,16384), (0,1080), (1920,0),
               (16385,100), (100,16385)]
    extents += [(w, h) for w in (639,640,641,1919,1920,1921,2559,2560,2561)
                for h in (359,360,361,1079,1080,1081,1439,1440,1441)]
    rng = random.Random(110104)
    extents += [(rng.randint(1,16384), rng.randint(1,16384)) for _ in range(256)]
    cases = [(w,h,m) for w,h in extents for m in (0,1)]
    with tempfile.TemporaryDirectory(prefix='mochi110-plan-parity-') as temporary:
        before = run_tree(args.baseline.resolve(), Path(temporary) / 'before', cases)
        after = run_tree(args.current.resolve(), Path(temporary) / 'after', cases)
    differences = [dict(index=i, baseline=a, current=b)
                   for i,(a,b) in enumerate(zip(before,after)) if a != b]
    report = dict(schema=1, passed=not differences, cases=len(cases),
                  scope='Compiled make_native_plan dimensions, reduction counts, fingerprint and every descriptor row.',
                  physical_gpu_executed=False, model_inference_executed=False,
                  baseline=str(args.baseline.resolve()), current=str(args.current.resolve()),
                  cases_record=after, differences=differences)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=report['passed'], cases=len(cases), differences=len(differences))))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
