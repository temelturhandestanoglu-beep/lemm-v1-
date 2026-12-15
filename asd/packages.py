"""Fetch only the reviewed packages, pin before extraction, inventory tools."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
import io
import os
import platform
import shutil
import subprocess
import sys
import time

SDK = '1.621.0'
NEW = '32.0.32029.2010'
OLD = '32.0.21045.29003'
LOCK = {
    SDK: ('microsoft.direct3d.d3d12', '560fb6b1904812529fb505a71840674ec1f34bbe48fba47729170370cdaf0141'),
    NEW: ('amd.asdcompilerplugin', 'bbfd286a8da8e0dc7324224576c755ce4403d2697e8231f2222d6a99d7be71f9'),
    OLD: ('amd.asdcompilerplugin', '56629e3761625becc273702494bb52f82182ea5483b969c2d3a840edee668206'),
}


def bins(ver):
    return Path(ver, 'build/native/bin/x64').resolve()


def plugin(ver):
    return bins(ver) / 'amdxc_compiler.dll'


soc = bins(SDK) / 'D3D12StateObjectCompiler.exe'
config = bins(SDK) / 'd3dconfig.exe'


def get(ver):
    name, digest = LOCK[ver]
    url = f'https://api.nuget.org/v3-flatcontainer/{name}/{ver}/{name}.{ver}.nupkg'
    print('GET', url)
    with urlopen(url, timeout=120) as stream:
        data = stream.read()
    actual = sha256(data).hexdigest()
    print('SHA256', ver, actual, len(data))
    if actual != digest:
        raise ValueError(f'Package digest mismatch: {ver}')
    with ZipFile(io.BytesIO(data)) as z:
        for path in z.namelist():
            if path.startswith('build/native/include/') or (
                    path.startswith('build/native/bin/x64/') and path.endswith(('.dll', '.exe'))):
                z.extract(path, ver)
            if ('x64/' in path and path.endswith(('.exe', '.dll'))) or 'LICENSE' in path.upper():
                print(path, sha256(z.read(path)).hexdigest())


def run(*args, timeout=120, stdin=None):
    cmd = [str(a) for a in args]
    print('$', subprocess.list2cmdline(cmd), flush=True)
    start = time.perf_counter()
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, input=stdin, timeout=timeout)
        rc, raw = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        rc, raw = -1, (e.stdout or b'') + b'\nTIMEOUT'
    result = raw.decode('utf-16le' if b'\x00' in raw[:80] else 'utf-8', errors='replace')
    elapsed = time.perf_counter() - start
    print(result.rstrip(), flush=True)
    print(f'rc={rc} seconds={elapsed:.4f}', flush=True)
    return rc, result, elapsed


def kits():
    root = Path(os.environ['ProgramFiles(x86)'], 'Windows Kits/10/bin')
    paths = sorted((p for p in root.glob('10.*/x64') if all((p/n).exists() for n in ['dxc.exe', 'fxc.exe'])),
                   key=lambda p: tuple(map(int, p.parent.name.split('.'))))
    return [paths[-1] / n for n in ['dxc.exe', 'fxc.exe']]


if __name__ == '__main__':
    print(platform.platform(), sys.version)
    if sys.getwindowsversion().build < 26100:
        raise SystemExit('Windows build below 26100')
    for version in LOCK:
        get(version)
    Path('D3D12').mkdir()
    shutil.copy2(bins(SDK) / 'D3D12Core.dll', 'D3D12')
    run(soc, 'list', '--adapters')
    for ver in [NEW, OLD]:
        if run(soc, 'list', '--plugin', plugin(ver))[0]:
            raise SystemExit('Plugin listing failed')
    run(soc, '--help')
    run(soc, 'compile', '--help')
    run(config, 'device', '--help')
    for tool in kits():
        print(tool, sha256(tool.read_bytes()).hexdigest())
