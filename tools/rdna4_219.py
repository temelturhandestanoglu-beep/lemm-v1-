"""RDNA 4 OPTIMIZED v0.1.2-alpha. Build or audit the model-free additions.

    python tools/rdna4_219.py build|verify|test <dlssnr-amd>

rdna4_219.tsv pins the reviewed Linux glslang 16.5.0 outputs, the two XOR
differences and their target hashes, and every NRPAL001 file used by these
outputs at 561258f55ab1e220933597a01c2b7dd179d35269. Never regenerate the
list from the candidate being tested. The two motion helpers are unchanged
and shared with the standard ACO network, outside these directories.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

UP = Path(__file__).resolve().parents[1] / 'third_party/mochizuki'
NETWORKS = {'r4-small': ('CC_SMALL_FP8_OPTIMIZED', 52),
            'r4-silver': ('CC_SILVER_AARDWOLD_OPTIMIZED', 70)}
BASE = 'dlssnr-amd/aco/'
RECORDS = BASE + 'r4/records/'
PREFIXES = tuple(BASE + folder + '/' for folder in (*NETWORKS, 'r4'))


def _manifest():
    files = {}
    for line in Path(__file__).with_suffix('.tsv').read_text(encoding='ascii').splitlines():
        digest, name = line.split('\t')
        if (not re.fullmatch('[0-9a-f]{64}', digest) or not name.startswith(PREFIXES)
                or not re.fullmatch(r'[\w./-]+', name) or '..' in name or name in files):
            raise ValueError('Invalid RDNA 4 inventory line: ' + line)
        files[name] = digest
    if len(files) != 232 or len({n.casefold() for n in files}) != 232:
        raise ValueError('Expected exactly 232 reviewed RDNA 4 paths')
    return files


FILES = _manifest()


def fnv(data):
    # The offset basis is Mochizuki's, as used in nr_pal_binary.hpp.
    value = 1469598103934665603
    for b in data:
        value = ((value ^ b) * 1099511628211) & 0xffffffffffffffff
    return value


def _record(data, key, shader):
    if len(data) < 96 or data[:8] != b'NRPAL001' or any(data[76:96]):
        raise ValueError(f'{shader}: malformed gfx12 ACO record')
    spv, checksum = struct.unpack_from('<QQ', data, 8)
    _, rsrc2, _, executable, group, _, push_bytes, user = struct.unpack_from('<8I', data, 24)
    descriptor, push, grid, count, size = struct.unpack_from('<3i2I', data, 56)
    if (spv != key or count > 32 or len(data) != 96 + 8 * count + size or size % 4
            or not 0 < executable <= size or executable % 4 or not 0 < group <= 1024
            or push_bytes > 128 or user != ((rsrc2 >> 1) & 31)):
        raise ValueError(f'{shader}: SPIR-V key or ACO layout mismatch')
    slots = [descriptor]
    if push >= 0:
        slots.append(push)
    if grid >= 0:
        slots.extend(range(grid, grid + 3))
    for reg, word in struct.iter_unpack('<2i', data[96:96 + 8 * count]):
        if not 0 <= word * 4 < push_bytes:
            raise ValueError(f'{shader}: invalid push constant')
        slots.append(reg)
    if sorted(slots) != list(range(user)):
        raise ValueError(f'{shader}: unsupported SGPR layout')
    code = data[96 + 8 * count:]
    if fnv(code) != checksum:
        raise ValueError(f'{shader}: ACO code checksum mismatch')
    tail = code[executable:]
    if len(tail) == 2068:
        if (not shader.startswith(BASE + 'r4-small/') or
                not Path(shader).name.startswith(('g_fswinimagepost32', 'temporal_post_fp32')) or
                sha256(tail[20:]).hexdigest() != 'ae8fdf0538e4d4ce0d42e0f3c522751c30d0e19ee4ddecdfd484eac60fd87d71'):
            raise ValueError(f'{shader}: invalid post bias table')
        tail = tail[:20]
    if tail != struct.pack('<I', 0xbf9f0000) * (len(tail) // 4):
        raise ValueError(f'{shader}: unexpected data after ACO code')


def verify_files(names, read):
    """Audit the exact inventory in a full installer, CI ZIP or local build."""
    paths = []
    for n in names:
        lower = n.casefold()
        if 'aco-cache' in lower.split('/') or lower.endswith(('.nrb', '.nrb.tmp')):
            raise ValueError('Local cache in package: ' + n)
        if lower.startswith(PREFIXES) and not n.endswith('/'):
            paths.append(n)
    if len(paths) != len(FILES) or set(paths) != set(FILES):
        raise ValueError(f'RDNA 4 inventory mismatch: {sorted(set(paths) ^ set(FILES))[:3]}')
    records, shaders = {}, {}
    for name, expected in FILES.items():
        data = read(name)
        if sha256(data).hexdigest() != expected:
            raise ValueError('RDNA 4 SHA-256 mismatch: ' + name)
        if name.endswith('.spv'):
            shaders[name] = data
        elif name.endswith('.nrp'):
            records[name] = data
    used, counts = set(), dict.fromkeys(NETWORKS, 0)
    for name, data in shaders.items():
        if len(data) < 20 or len(data) % 4 or data[:4] != b'\x03\x02\x23\x07':
            raise ValueError('Invalid SPIR-V: ' + name)
        folder = name[len(BASE):].split('/')[0]
        counts[folder] += 1
        key = fnv(data)
        record = f'{RECORDS}{key:016x}.nrp'
        if record not in records:
            raise ValueError(f'{name}: no matching ACO record {record}')
        if record not in used:
            _record(records[record], key, name)
            used.add(record)
    if counts != {k: v[1] for k, v in NETWORKS.items()} or len(used) != 88 or used != set(records):
        raise ValueError(f'Incomplete RDNA 4 ACO coverage: {counts}, {len(used)} records')
    print('RDNA 4 OPTIMIZED: Small 52/52, Silver 70/70, 88 distinct ACO records, 232 hashes verified')


def _read(root, name):
    return (root / name.removeprefix('dlssnr-amd/')).read_bytes()


def verify(root):
    root = Path(root)
    names = ('dlssnr-amd/' + p.relative_to(root).as_posix()
             for folder in (*NETWORKS, 'r4') for p in (root / 'aco' / folder).rglob('*') if p.is_file())
    verify_files(names, lambda n: _read(root, n))


def negative_tests(root):
    """Corrupt copies in memory only. Detect a bad body even without the file pin."""
    root = Path(root)
    verify(root)
    name = next(n for n in FILES if n.startswith(RECORDS))
    record = _read(root, name)
    for position in (24, len(record) - 1):
        bad = bytearray(record)
        bad[position] ^= 1
        try:
            verify_files(FILES, lambda n: bad if n == name else _read(root, n))
        except ValueError as exc:
            if str(exc) != 'RDNA 4 SHA-256 mismatch: ' + name:
                raise
        else:
            raise ValueError(f'Accepted a modified ACO record at byte {position}')
    try:
        _record(bad, int(Path(name).stem, 16), name)
    except ValueError as exc:
        if 'ACO code checksum mismatch' not in str(exc):
            raise
    else:
        raise ValueError('Accepted a corrupt ACO body')
    print('RDNA 4: rejected one-byte header and body changes and invalid ACO code checksum')


def build(root):
    compiler = UP / 'toolchain/glslang/bin' / ('glslang.exe' if os.name == 'nt' else 'glslang')
    version = subprocess.check_output([str(compiler), '--version'], text=True).splitlines()[0]
    if not re.fullmatch(r'Glslang Version: \d+:16\.5\.0', version.strip()):
        raise ValueError('Pinned compiler required: ' + version)
    # Verify the complete temporary tree before adding anything to the package.
    with tempfile.TemporaryDirectory(prefix='r4-219-') as work:
        temp = Path(work) / 'dlssnr-amd'
        aco = temp / 'aco'
        records = aco / 'r4/records'
        records.mkdir(parents=True)
        for folder, (network, _) in NETWORKS.items():
            dst = aco / folder
            subprocess.run([sys.executable, str(UP / 'linux/build/build_network.py'), 'rdna4-012',
                            '--network', network, '--out', str(dst / 'shaders')], check=True)
            for suffix in ('.delta', '.bin.sha256'):
                src = UP / 'linux/data/rdna4-012' / (network + suffix)
                shutil.copyfile(src, dst / src.name)
            for path in [*dst.rglob('*.txt'), *dst.glob('*.sha256')]:
                path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n'))
        for name in FILES:
            if name.startswith(RECORDS):
                src = UP / 'windows/data/aco/rdna4/records' / Path(name).name
                shutil.copyfile(src, records / src.name)
        verify(temp)
        for folder in (*NETWORKS, 'r4'):
            shutil.copytree(aco / folder, root / 'aco' / folder, dirs_exist_ok=True)
    negative_tests(root)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command', choices=('build', 'verify', 'test'))
    ap.add_argument('root', type=Path)
    args = ap.parse_args()
    {'build': build, 'verify': verify, 'test': negative_tests}[args.command](args.root)
