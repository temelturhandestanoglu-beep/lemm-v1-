"""WARP labs only. Source pins include both versions of the actual compiled Janblade kernels."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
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


def run(rev, name, header):
    exe = tmp / (rev + '.exe')
    subprocess.run(['cl', '/nologo', '/EHsc', '/std:c++20', '/O2', '/MT', '/utf-8', '/bigobj',
                    '/I' + str(tmp / rev), '/I' + str(tmp / rev / header),
                    str(here / name), '/Fe:' + str(exe)], cwd=tmp, check=True)
    result = subprocess.run([exe], cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=600)
    print(rev, result.stdout, flush=True)
    if rev == before:
        if (result.returncode != 1 or 'recall >= .97f' not in result.stdout or
                'D3D12 ' in result.stdout or 'check(s) failed' not in result.stdout):
            raise ValueError('the previous shader must specifically miss follow-camera recall')
    else:
        result.check_returncode()
    return result.stdout


with tempfile.TemporaryDirectory() as work:
    tmp = Path(work)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, (here / 'source.tsv').read_text().splitlines()))
    harness = 'tests/superior_ghost_field.cpp'
    (tmp / before / 'tests').mkdir()
    shutil.copyfile(tmp / after / harness, tmp / before / harness)
    if '--sources' not in sys.argv:
        if 'boil' in sys.argv:
            lines = run(open_nr, 'boil.cpp', 'OptiScaler/dlssnr/amd')
            assert lines.count('BOIL ') == 65
        else:
            for revision in (before, after):
                lines = run(revision, 'ghost.cpp', 'OptiScaler')
                assert lines.count('ROAD ') == 12
