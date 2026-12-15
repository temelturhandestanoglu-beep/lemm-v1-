"""Kit 3. Package two independent programs and three verified synthetic banks."""
from collections import Counter
from contextlib import closing
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from uuid import UUID

from kit_build import DATA as INPUT, OFFSETS, PROGRAMS, ROOTS, SOURCE, digest, require
from shaders import chunks

OUT = Path('out3')
DATA = OUT / 'Veri'
NATIVE = {'lab.exe': 'auto-reader.exe', 'manager.exe': 'auto-manager.exe'}
FILES = [*NATIVE, *(f'b{i}/{path}' for i in range(3) for path in (*ROOTS, *PROGRAMS, '128.sodb'))]


def verify_bank(folder, offset):
    # Check against this job's synthetic DXC output, including stage, pair and signature.
    roots = [(folder / path).read_bytes() for path in ROOTS]
    signatures = [chunks(Path(path))[b'RTS0'] for path in ROOTS]
    require(len(set(signatures)) == 4 and all(signatures) and
            roots == [Path(path).read_bytes() for path in ROOTS], 'Unexpected root signatures')
    bytecode, programs = {}, set()
    for i, name in enumerate(PROGRAMS):
        stage, pair = Path(name).name[:2], i % 8
        src = Path(f'shaders/{stage}6_ext{offset+pair}.bin')
        shader = folder / name
        require(shader.read_bytes() == src.read_bytes(), 'Unexpected shader ' + name)
        parts = chunks(shader)
        require(parts.get(b'DXIL') and parts.get(b'RTS0') == signatures[pair % 4], name)
        programs.add(parts[b'DXIL'])
        bytecode[stage, pair] = shader.read_bytes()
    require(len(programs) == 16, 'Repeated DXIL program')

    # Read only the checkpointed file. No SQLite sidecars belong in the artifact.
    path = folder / '128.sodb'
    uri = path.resolve().as_uri() + '?mode=ro&immutable=1'
    with closing(sqlite3.connect(uri, uri=True)) as con:
        require(con.execute('PRAGMA quick_check').fetchall() == [('ok',)] and
                not con.execute('PRAGMA foreign_key_check').fetchone(), 'Invalid SODB')
        app = con.execute('SELECT exe, app_name, engine_name, app_version, engine_version, app_guid '
                          'FROM app_id').fetchall()
        require(app == [('lab.exe', 'LemmylevniASD', 'Lab', 1 << 48, 1 << 48,
                         UUID('10ee162c-3c8b-477e-9a53-548b4876bad5').bytes_le)], 'Wrong identity')
        require(con.execute('SELECT count(*), count(DISTINCT PSOKey) FROM groups').fetchone()
                == (128, 128), 'Unexpected groups')
        shaders = {key: (stage, blob) for key, stage, blob in con.execute(
            'SELECT Key, Type, Bytecode FROM shader_bytecode')}
        signatures = dict(con.execute('SELECT Key, value FROM root_signatures'))
        states = con.execute('SELECT Key, ByteCode_VS, ByteCode_PS, RootSignature, ByteCode_CS '
                             'FROM pipeline_states').fetchall()
    require(len(shaders) == 16 and len(signatures) == 4 and len(states) == 128, 'SODB counts')
    expected = Counter({(('VS', bytecode['vs', i]), ('PS', bytecode['ps', i]), roots[i % 4]): 16
                        for i in range(8)})
    actual = Counter((shaders[vs], shaders[ps], signatures[root])
                     for _, vs, ps, root, cs in states if cs is None)
    require(actual == expected, 'Database shader pair or signature differs from reader input')
    keys = {row[0] for row in states}
    require(len(keys) == 128, 'Unexpected number of graphics keys')
    print(f'K3 BANK {folder.name} pairs=8 states=128 roots=4 sha256={digest(path)}')
    return programs, keys


def stage():
    OUT.mkdir()
    DATA.mkdir()
    for name in FILES:
        dest = DATA / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = Path(NATIVE[name]) if name in NATIVE else INPUT / name
        shutil.copyfile(src, dest)
    require(digest(DATA / 'lab.exe') != digest(DATA / 'manager.exe'), 'Identical native programs')
    programs, keys = set(), set()
    for bank, offset in enumerate(OFFSETS):
        code, states = verify_bank(DATA / f'b{bank}', offset)
        require(programs.isdisjoint(code) and keys.isdisjoint(states), 'Overlapping synthetic banks')
        programs.update(code)
        keys.update(states)
    require(len(programs) == 48 and len(keys) == 384, 'Incomplete bank data')
    print('K3 BANKS distinct_dxil=48 distinct_keys=384 overlap=0')


def main():
    revision = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}', revision), 'Invalid commit')
    stage()
    manifest = Path('AutoManifest.cs')
    hashes = [digest(DATA / name) for name in FILES]

    def quote(values):
        return ', '.join('"' + item + '"' for item in values)

    manifest.write_text(
        'internal static class KitManifest {\n'
        f'    public const string Revision = "{revision}";\n'
        '    public static readonly string[] Files = {' + quote(FILES) + '};\n'
        '    public static readonly string[] Digests = {' + quote(hashes) + '};\n'
        '}\n', encoding='ascii')
    csc = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    launcher = OUT / 'TEST-BASLAT.exe'
    subprocess.run([str(csc), '/nologo', '/platform:x64', '/optimize+', '/codepage:65001',
                    '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll',
                    '/out:' + str(launcher), str(manifest), str(SOURCE / 'auto_launcher.cs'),
                    str(SOURCE / 'auto_flow.cs')], check=True)
    text = (SOURCE / 'auto_readme.txt').read_text(encoding='utf-8-sig')
    (OUT / 'OKU.txt').write_bytes(text.replace('\n', '\r\n').encode('utf-8-sig'))
    allowed = {DATA / name for name in FILES} | {launcher, OUT / 'OKU.txt'}
    actual = {path for path in OUT.rglob('*') if path.is_file()}
    require(len(FILES) == 65 and len(allowed) == 67 and actual == allowed and
            all(f.stat().st_size for f in actual), 'Unexpected package contents')
    require(hashes == [digest(DATA / name) for name in FILES], 'Staged data changed')
    for exe in [launcher, *(DATA / name for name in NATIVE)]:
        body = exe.read_bytes()
        offset = int.from_bytes(body[60:64], 'little')
        require(body[:2] == b'MZ' and body[offset:offset+6] == b'PE\x00\x00\x64\x86', 'Expected x64 PE')
        print(f'K3 EXE {exe.name} sha256={digest(exe)}')
    print(f'K3 BUILT revision={revision} manifest={len(FILES)} files={len(actual)} '
          f'bytes={sum(f.stat().st_size for f in actual)} manifest_sha256={digest(manifest)}')


if __name__ == '__main__':
    main()
