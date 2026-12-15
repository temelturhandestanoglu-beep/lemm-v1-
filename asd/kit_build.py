"""Stage only the synthetic test payload. Run from the private CI work directory."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from packages import run, soc
from shaders import chunks

SOURCE = Path(__file__).resolve().parent
OUT = Path('out')
DATA = OUT / 'Veri'
ROOTS = [f'shaders/gfx6_ext{i}.rs' for i in range(4)]
PROGRAMS = [f'shaders/{stage}6_ext{i}.bin' for stage in ('vs', 'ps') for i in range(8)]
OFFSETS = (8, 32, 40)
BANK_FILES = [*ROOTS, *PROGRAMS, '8.sodb', '128.sodb']
FILES = ['lab.exe', *(f'b{bank}/{name}' for bank in range(len(OFFSETS)) for name in BANK_FILES)]


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stage_sodb(stage, dest, count):
    # The Phase C lab reads its inputs from cwd/shaders. Leave the original
    # lab executable, its application-local runtime and C fixtures in place.
    db = stage / f'{count}.sodb'
    args = [str(Path('lab.exe').resolve()), 'states', {8: 'single', 128: 'full'}[count], db.name]
    print('KIT GENERATE', dest.name, subprocess.list2cmdline(args), flush=True)
    subprocess.run(args, cwd=stage, check=True, timeout=120)
    rc, _, _ = run(soc, 'checkpoint-db', db)
    require(not rc, 'SODB checkpoint')
    rc, desc, _ = run(soc, 'get-identity', db)
    expected = {'Name: LemmylevniASD', 'Exe Filename: lab.exe', 'Version: 1.0.0.0',
                'Engine Name: Lab', 'Engine Version: 1.0.0.0',
                'App ID: {10EE162C-3C8B-477E-9A53-548B4876BAD5}'}
    fields = {line.strip().lower() for line in desc.splitlines()}
    require(not rc and all(x.lower() in fields for x in expected), 'Unexpected SODB description')
    # Read the standalone main file only, exactly as it will be shipped.
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as con:
        require(con.execute('PRAGMA quick_check').fetchall() == [('ok',)], 'SODB integrity')
        for table, want in [('pipeline_states', count), ('groups', count), ('app_id', 1),
                            ('root_signatures', 4), ('shader_bytecode', 16)]:
            require(con.execute(f'SELECT count(*) FROM {table}').fetchone() == (want,), table)
        keys = {row[0] for row in con.execute('SELECT Key FROM pipeline_states WHERE ByteCode_CS IS NULL '
                                             'AND ByteCode_VS IS NOT NULL AND ByteCode_PS IS NOT NULL')}
        shaders = {sha256(row[0]).digest() for row in con.execute('SELECT Bytecode FROM shader_bytecode')}
        require(len(keys) == count and len(shaders) == 16, 'Unexpected graphics set')
    shutil.copyfile(db, dest / db.name)
    print(f'KIT SODB bank={dest.name} graphics={count} shaders=16 roots=4 sha256={digest(dest / db.name)}')
    return keys, shaders


def stage_banks():
    # Seed both checks with the first kit's C fixture. Keep pair indices 0..7
    # for every bank so the graphics states and partial PSO positions agree.
    programs = {chunks(Path(name))[b'DXIL'] for name in PROGRAMS}
    with closing(sqlite3.connect(Path('c-full.sodb').resolve().as_uri() + '?mode=ro&immutable=1',
                                 uri=True)) as con:
        known = {r[0] for r in con.execute('SELECT Key FROM pipeline_states')}
    require(len(programs) == 16 and len(known) == 128, 'Unexpected first kit fixture')
    roots = [chunks(Path(name))[b'RTS0'] for name in ROOTS]
    require(len(set(roots)) == 4 and all(roots), 'Invalid signatures')
    for bank, offset in enumerate(OFFSETS):
        dest = DATA / f'b{bank}'
        (dest / 'shaders').mkdir(parents=True)
        for name in ROOTS:
            shutil.copyfile(name, dest / name)
        for i, name in enumerate(PROGRAMS):
            index = offset + i % 8
            # Bit 4 means a second render target. All cases here use one.
            require(not (index & 16) and index % 4 == i % 4, 'Incompatible source index')
            src = Path(f'shaders/{Path(name).name[:2]}6_ext{index}.bin')
            shutil.copyfile(src, dest / name)
            parts = chunks(dest / name)
            require(parts.get(b'DXIL') and parts.get(b'RTS0') == roots[i % 4], name)
            require(parts[b'DXIL'] not in programs, 'Overlapping shader across banks')
            programs.add(parts[b'DXIL'])
        expected = {sha256((dest / name).read_bytes()).digest() for name in PROGRAMS}
        # Only checkpointed database files enter the artifact, never sidecars.
        with TemporaryDirectory(dir=Path.cwd()) as td:
            stage = Path(td)
            shutil.copytree(dest / 'shaders', stage / 'shaders')
            small, a = stage_sodb(stage, dest, 8)
            full, b = stage_sodb(stage, dest, 128)
        require(small < full and a == b == expected, 'Database and shipped shader mismatch')
        require(known.isdisjoint(full), 'Overlapping PSO keys across banks')
        known.update(full)
        print(f'KIT BANK b{bank} source={offset}..{offset+7} subset=8/128 shader_overlap=0 pso_overlap=0')
    require(len(programs) == 64 and len(known) == 512, 'Unexpected combined coverage')


def main():
    revision = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}', revision), 'Unexpected commit ID')
    OUT.mkdir()
    DATA.mkdir()
    shutil.copyfile('kit-native.exe', DATA / 'lab.exe')
    stage_banks()

    hashes = [digest(DATA / name) for name in FILES]
    manifest = Path('KitManifest.cs')
    def quoted(values):
        return ', '.join('"' + value + '"' for value in values)
    manifest.write_text(
        'internal static class KitManifest {\n'
        f'    public const string Revision = "{revision}";\n'
        '    public static readonly string[] Files = {' + quoted(FILES) + '};\n'
        '    public static readonly string[] Digests = {' + quoted(hashes) + '};\n'
        '}\n', encoding='ascii')
    csc = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    launcher = OUT / 'TEST-BASLAT.exe'
    subprocess.run([str(csc), '/nologo', '/platform:x64', '/optimize+', '/codepage:65001',
                    '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll',
                    '/out:' + str(launcher), str(manifest), str(SOURCE / 'kit_launcher.cs')], check=True)
    text = (SOURCE / 'kit_readme.txt').read_text(encoding='utf-8-sig')
    (OUT / 'OKU.txt').write_bytes(text.replace('\n', '\r\n').encode('utf-8-sig'))
    allowed = {DATA / name for name in FILES} | {launcher, OUT / 'OKU.txt'}
    actual = {f for f in OUT.rglob('*') if f.is_file()}
    require(len(FILES) == 67 and len(allowed) == 69 and actual == allowed and all(f.stat().st_size for f in allowed),
            'Artifact allowlist or file size')
    for exe in [launcher, DATA / 'lab.exe']:
        body = exe.read_bytes()
        offset = int.from_bytes(body[60:64], 'little')
        require(body[:2] == b'MZ' and body[offset:offset+6] == b'PE\x00\x00\x64\x86', 'Expected x64 PE')
        print(f'KIT EXE {exe.name} sha256={digest(exe)}')
    print(f'KIT BUILT revision={revision} manifest={len(FILES)} files={len(allowed)} '
          f'bytes={sum(f.stat().st_size for f in allowed)} manifest_sha256={digest(manifest)}')


if __name__ == '__main__':
    main()
