"""From the checked-out candidate root: python3 -IB paket-negatif.py INSTALLER.zip"""
import codecs
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path('tools').resolve()))
from yayin_kanit import package_info

package = Path(sys.argv[1]).resolve(strict=True)
baseline = package_info(package)
print('PASS original installer', baseline, flush=True)
index = 'SHA256SUMS.txt'


def reject(label, target, replacement, reason, checksum=None):
    # Keep a consistent manifest for architecture and missing-model tests.
    rows = manifest.removeprefix(codecs.BOM_UTF8).splitlines(keepends=True)
    i, = [i for i, row in enumerate(rows) if row[64:].rstrip(b'\r\n') == b' *' + target.encode()]
    if replacement is None:
        del rows[i]
    else:
        value = checksum or hashlib.sha256(replacement).hexdigest().encode()
        rows[i] = value + rows[i][64:]
    changed = {target: replacement, index: bom + b''.join(rows)}
    with ZipFile(trial, 'w') as out:
        for name in src.namelist():
            if name in changed:
                if changed[name] is not None:
                    out.writestr(name, changed[name])
            else:
                with src.open(name) as inp, out.open(name, 'w') as dst:
                    shutil.copyfileobj(inp, dst, 1024 * 1024)
    try:
        package_info(trial)
    except ValueError as error:
        if str(error) != reason:
            raise AssertionError(f'{label}: expected {reason!r}, got {error!r}') from error
        print('PASS rejected', label, target, repr(reason), flush=True)
    else:
        raise AssertionError(f'Accepted {label}: {target}')


with tempfile.TemporaryDirectory() as tmp, ZipFile(package, 'r') as src:
    trial = Path(tmp) / 'negative.zip'
    manifest = src.read(index)
    bom = codecs.BOM_UTF8 if manifest.startswith(codecs.BOM_UTF8) else b''
    for name in ('x86/d3d9.dll', 'x86/OptiScalerDx9Host.exe'):
        data = bytearray(src.read(name))
        pos = int.from_bytes(data[60:64], 'little') + 4
        data[pos:pos+2] = {b'\x4c\x01': b'\x64\x86', b'\x64\x86': b'\x4c\x01'}[bytes(data[pos:pos+2])]
        reject('PE machine', name, data, 'wrong architecture ' + name)
    for name in ('dlssnr-amd/dlssnr.bin', 'dlssnr-amd/dlssnr-small.bin'):
        reject('missing model', name, None, 'package contents')
    batch = src.read('KUR.bat')
    reject('malformed hash', 'KUR.bat', batch, 'invalid manifest row', b'X' * 64)
    reject('wrong digest', 'KUR.bat', batch, 'KUR.bat', b'0' * 64)
with package.open('rb') as stream:
    if hashlib.file_digest(stream, 'sha256').hexdigest() != baseline['zip_sha']:
        raise AssertionError('Original installer changed')
print('PASS 6 negative controls and unchanged installer', baseline['zip_sha'])
