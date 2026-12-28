"""WARP labs only. Source pins include both versions of the actual compiled Janblade kernels."""
from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

here = Path(__file__).resolve().parent
before = 'b63a490f342d7bd915ac0ec1bea9b9ca7b9cee4c'
after = '10308579f256f39e4fc735828cc4c8f4e40c5567'
open_nr = '4865ca776168f9d9ecab3a7151ba009a911f0a85'
sources = {'janblade/OptiScaler-F5-DLSSNR-Multipass': (before, after),
           'MatheusFerreiraS/OpenNR-OptiScaler': (open_nr,)}


def fetch(line):
    digest, rev, name = line.split('\t')
    project, = [key for key, allowed in sources.items() if rev in allowed]
    out = tmp / rev / name
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['curl', '-fsSL', '--retry', '4', '--max-time', '60', '-o', str(out),
                    f'https://raw.githubusercontent.com/{project}/{rev}/{name}'], check=True)
    if sha256(out.read_bytes()).hexdigest() != digest:
        raise ValueError(name)


def execute(exe, scene):
    # Forward each line while the process is running, even on a timeout. The
    # upstream fence timeout is 600 s per submission, not per test suite.
    started = time.monotonic()
    lines = []
    print(f"START {exe.stem} {scene}", flush=True)
    args = [exe] + ([] if scene == 'boil' else [scene])
    with subprocess.Popen(args, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors='replace') as proc:
        def forward():
            for line in proc.stdout:
                lines.append(line)
                print(f"[{time.monotonic()-started:.1f}s] {line}", end='', flush=True)

        reader = threading.Thread(target=forward)
        reader.start()
        try:
            code = proc.wait(timeout=600 if scene == 'boil' else 1800)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        finally:
            reader.join()
    print(f"END {exe.stem} {scene} rc={code} elapsed={time.monotonic()-started:.1f}s", flush=True)
    return code, ''.join(lines)


def run(rev, name, header, scene):
    exe = tmp / (rev + '.exe')
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++20', '/O2', '/MT', '/utf-8', '/bigobj',
                    '/I' + str(tmp / rev), '/I' + str(tmp / rev / header),
                    str(here / name), '/Fe:' + str(exe)], cwd=tmp, check=True)
    code, output = execute(exe, scene)
    if scene == 'upstream':
        # All 17 scenes must finish, including both 1080p runs. Never confuse
        # a debug-layer failure, crash or partial output with a negative control.
        counts = [sum(line.startswith(k + ') ') for line in output.splitlines()) for k in 'abcde']
        if counts != [3, 4, 2, 6, 2] or 'D3D12 ' in output:
            raise ValueError(f'incomplete or invalid upstream run {counts}')
        if rev == before:
            if code != 1 or 'recall >= .97f' not in output or 'check(s) failed' not in output:
                raise ValueError('the previous shader must specifically miss follow-camera recall')
            return
        if 'superior ghost field: all passed' not in output:
            raise ValueError('the patched shader must pass all scenes')
    if code:
        raise subprocess.CalledProcessError(code, [exe, scene])
    if scene == 'road':
        records = {line.split(' truth=')[0] for line in output.splitlines() if line.startswith('ROAD ')}
        expected = {f'ROAD reverse={r} z={z:.3f} step={s}'
                    for r in (0, 1) for z in (.01, .02, .03) for s in (4, 16)}
        if records != expected or output.count('ROAD ') != 12:
            raise ValueError('missing road measurements')
    if scene == 'boil' and output.count('BOIL ') != 65:
        raise ValueError('missing boil measurements')


with tempfile.TemporaryDirectory() as work:
    tmp = Path(work)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, (here / 'source.tsv').read_text().splitlines()))
    harness = 'tests/superior_ghost_field.cpp'
    if '--sources' not in sys.argv and 'boil' not in sys.argv:
        shutil.copyfile(os.environ['GHOST_WARP'], tmp / 'd3d10warp.dll')
        (tmp / 'D3D12').mkdir()
        for lib in ('D3D12Core.dll', 'd3d12SDKLayers.dll'):
            shutil.copyfile(Path(os.environ['WARP214_AGILITY_DIR']) / lib, tmp / 'D3D12' / lib)
        # Instrument only the fence in both copies of the verified harness.
        # Keep the upstream stimuli, assertions, depth tests and compiled kernels unchanged.
        path = tmp / after / harness
        code = path.read_text(encoding='utf-8')
        call = 'WaitForSingleObject(event, kWaitMs)'
        assert code.count(call) == 1
        code = code.replace(call, 'WaitGhost222(event, kWaitMs, fence.Get(), serial, device.Get())')
        path.write_text(code, encoding='utf-8')
    (tmp / before / 'tests').mkdir()
    shutil.copyfile(tmp / after / harness, tmp / before / harness)
    if '--sources' not in sys.argv:
        case = sys.argv[1] if len(sys.argv) > 1 else 'ghost503'
        if case == 'boil':
            run(open_nr, 'boil.cpp', 'OptiScaler/dlssnr/amd', 'boil')
        else:
            jobs = {f'{scene}-{version}': (rev, scene) for scene in ('upstream', 'road')
                    for version, rev in (('before', before), ('after', after))}
            for revision, scene in (jobs.values() if case == 'ghost503' else [jobs[case]]):
                run(revision, 'ghost.cpp', 'OptiScaler', scene)
