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
FILES = ['lab.exe', *ROOTS, *PROGRAMS, '8.sodb', '128.sodb']


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stage_sodb(stage, source, count):
    db = stage / f'{count}.sodb'
    shutil.copyfile(source, db)
    # No writers remain after C. Carry any uncheckpointed frames into a private
    # copy, and never publish sidecars or modify the original C fixture.
    wal = Path(str(source) + '-wal')
    if wal.exists() and wal.stat().st_size:
        shutil.copyfile(wal, str(db) + '-wal')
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
    shutil.copyfile(db, DATA / db.name)
    print(f'KIT SODB graphics={count} shaders=16 roots=4 sha256={digest(DATA / db.name)}')
    return keys, shaders


def main():
    revision = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}', revision), 'Unexpected commit ID')
    OUT.mkdir()
    (DATA / 'shaders').mkdir(parents=True)
    shutil.copyfile('kit-native.exe', DATA / 'lab.exe')
    for name in ROOTS + PROGRAMS:
        shutil.copyfile(name, DATA / name)
    roots = [chunks(DATA / name)[b'RTS0'] for name in ROOTS]
    require(len(set(roots)) == 4 and all(roots), 'Invalid signatures')
    programs = set()
    for i, name in enumerate(PROGRAMS):
        parts = chunks(DATA / name)
        require(parts.get(b'DXIL') and parts.get(b'RTS0') == roots[i % 4], name)
        programs.add(parts[b'DXIL'])
    require(len(programs) == 16, 'Duplicate test program')
    with TemporaryDirectory(dir=Path.cwd()) as td:
        small, a = stage_sodb(Path(td), Path('c-single.sodb'), 8)
        full, b = stage_sodb(Path(td), Path('c-full.sodb'), 128)
        require(small < full and a == b, 'Partial and full databases disagree')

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
    require(len(allowed) == 25 and actual == allowed and all(f.stat().st_size for f in allowed),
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
