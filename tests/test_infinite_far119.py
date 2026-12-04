#!/usr/bin/env python3
"""1.1.9 (#392 1ef2a3c9, upstream 1e568bb3d): an infinite DLSSG.CameraFar is an infinite far plane for FSR FG.

The production depth-plane block of Nvngx_FFX::D3D12_EvaluateFeature runs on its own.
GREEN: far = +inf (and 0) with a near plane -> depthPlaneInfinite, far = near + 1 (FSR needs far > near); a finite far
is kept. RED (--source with the 1.1.8 file): an infinite far reaches FSR as is.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--mode', choices=('red', 'green'), default='green')
p.add_argument('--source', type=Path, default=ROOT / 'OptiScaler/framegen/nvngx/Nvngx_FFX.cpp')
args = p.parse_args()

src = args.source.read_text(encoding='utf-8')
start = src.index('    if (cameraNear != 0.0f && (cameraFar == 0.0f')  if args.mode == 'green' else \
        src.index('    if (cameraNear != 0.0f && cameraFar == 0.0f')
depth, i = 0, src.index('{', start)
for j in range(i, len(src)):
    depth += (src[j] == '{') - (src[j] == '}')
    if depth == 0:
        block = src[start:j + 1]
        break

driver = r'''
#include <cmath>
#include <cstdio>
#include <limits>
#include <stdexcept>
static void Require(bool v, const char* m) { if (!v) throw std::runtime_error(m); }
static void Plane(float cameraNear, float& cameraFar, bool& depthPlaneInfinite)
{
@@BLOCK@@
}
int main(int, char** argv) {
    const bool green = argv[1][0] == 'g';
    float far = std::numeric_limits<float>::infinity(); bool infinite = false;
    Plane(0.1f, far, infinite);
    if (!green) {
        Require(!infinite && std::isinf(far), "RED: 1.1.8 passes an infinite far plane to FSR");
        std::puts("RED: infinite CameraFar reaches FSR"); return 0;
    }
    Require(infinite && std::isfinite(far) && far > 0.1f, "infinite far -> infinite plane, far above near");
    far = 0.0f; infinite = false; Plane(0.1f, far, infinite);
    Require(infinite && far > 0.1f, "zero far -> infinite plane (unchanged rule)");
    far = 1000.0f; infinite = false; Plane(0.1f, far, infinite);
    Require(!infinite && far == 1000.0f, "a finite far plane is kept");
    std::puts("GREEN: an infinite CameraFar is treated as an infinite far plane");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'far.cpp'
    cpp.write_text(driver.replace('@@BLOCK@@', block))
    exe = Path(tmp) / 'far'
    subprocess.run(['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe), args.mode], check=True)
