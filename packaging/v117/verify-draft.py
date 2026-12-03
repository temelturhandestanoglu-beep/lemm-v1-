"""Verify all five downloaded 1.1.7.x draft release assets."""
import argparse
import hashlib
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import assemble

ROOT = assemble.ROOT
VERSION = assemble.VERSION
PACKAGE = assemble.package
require = PACKAGE.require
sys.path.insert(0, str(ROOT / 'tools'))
import pe_version


def verify_source(path, revision, prefix):
    expected = {}
    for entry in subprocess.check_output(['git', '-C', str(ROOT), 'ls-tree', '-rz', revision]).split(b'\0'):
        if entry:
            metadata, name = entry.split(b'\t', 1)
            _, kind, digest = metadata.split()
            require(kind == b'blob', 'unexpected source tree entry: ' + repr(name))
            expected[prefix + name.decode('utf-8')] = digest.decode('ascii')
    with ZipFile(path) as archive:
        require(archive.comment == revision.encode('ascii'), 'source archive revision differs')
        rows = [row for row in archive.infolist() if not row.is_dir()]
        require(len(rows) == len(expected) and {row.filename for row in rows} == set(expected),
                'source archive inventory differs')
        for row in rows:
            digest = hashlib.sha1(f'blob {row.file_size}\0'.encode('ascii'))
            with archive.open(row) as member:
                for chunk in iter(lambda: member.read(1024 * 1024), b''):
                    digest.update(chunk)
            require(digest.hexdigest() == expected[row.filename], 'source blob differs: ' + row.filename)
    return len(expected)


def verify_full(path, revision, tree, inventory, oku, prefix):
    with tempfile.TemporaryDirectory(dir=path.parent) as temporary:
        stage = Path(temporary) / prefix.rstrip('/')
        with ZipFile(path) as archive:
            rows = archive.infolist()
            require(len({row.filename.casefold() for row in rows}) == len(rows), 'full ZIP path collision')
            for row in rows:
                require(row.filename.startswith(prefix) and not row.is_dir()
                        and not stat.S_ISLNK(row.external_attr >> 16), 'unexpected full ZIP member: ' + row.filename)
                PACKAGE.common.safe_relative(row.filename.removeprefix(prefix))
            archive.extractall(temporary)
        manifest = PACKAGE.verify_seal(stage)
        info_path = stage / 'BUILD-INFO.json'
        require(info_path.read_bytes() == (stage / 'installer/h024/payload.json').read_bytes(),
                'BUILD-INFO and payload differ')
        info = PACKAGE.read(info_path)
        require(info['product_version'] == VERSION and info['source_revision'] == revision
                and info['source_tree'] == tree and '401258c2' not in info['binary_source_revision_scope']
                and manifest['source_revision'] == revision
                and (stage / 'SOURCE_REVISION.txt').read_text().strip() == revision,
                'package version or source identity differs')
        expected_pe = pe_version.read_version(ROOT)
        for role in ('core', 'host', *PACKAGE.PROXIES):
            binary = stage / PACKAGE.ROUTES[role]
            build = info['builds'][role]
            require(build['passed'] and build['source_revision'] == revision
                    and build['sha256'] == PACKAGE.sha(binary) and build['bytes'] == binary.stat().st_size,
                    'binary build identity differs: ' + role)
            pe_version.verify_pe(binary, expected_pe)
        require((stage / oku.name).read_bytes() == oku.read_bytes(), 'bundled OKU differs')
        transaction = stage / 'installer/h024/transaction.ps1'
        require(rb'^dlssnr-amd/[A-Za-z0-9_.-]+\.bin$' in transaction.read_bytes()
                and PACKAGE.sha(transaction) == info['installer_user_preservation']['packaged_sha256'],
                'installer model preservation differs')
        mfg, ffx = assemble.mfg173, assemble.ffx240
        require(PACKAGE.sha(stage / mfg.DLL) == mfg.PIN['dll_sha256'], 'MFG pin differs')
        for name, pin in ffx.FILES.items():
            require(PACKAGE.sha(stage / ffx.ROOT_DIR / name) == pin['sha256'], 'FidelityFX pin differs: ' + name)
        replay = Path(temporary) / 'inventory.tsv'
        summary = assemble.write_inventory(stage, replay)
        require(replay.read_bytes() == inventory.read_bytes(), 'release inventory differs')
    return len(manifest['files']), summary['files']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assets', type=Path)
    parser.add_argument('revision')
    args = parser.parse_args()
    revision = args.revision
    head, tree = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD', 'HEAD^{tree}'],
                                         text=True).splitlines()
    require(head == revision, 'checkout is not the release source')
    label = 'Lemmylevni-' + VERSION
    full, source, oku, inventory = [args.assets / name for name in (
        label + '-Tam.zip', label + '-Kaynak.zip', VERSION + '-OKU.md', label + '-DOSYA-LISTESI.tsv')]
    sums = args.assets / 'SHA256SUMS.txt'
    require({p.name for p in args.assets.iterdir()} == {p.name for p in (full, source, oku, inventory, sums)},
            'unexpected release asset set')
    expected_sums = [PACKAGE.sha(p) + '  ' + p.name for p in (full, source, oku, inventory)]
    require(sums.read_text().splitlines() == expected_sums, 'SHA256SUMS differs')
    require(oku.read_bytes() == (ROOT / 'packaging/v117' / oku.name).read_bytes(), 'release OKU differs')
    source_files = verify_source(source, revision, label + '-Kaynak/')
    manifest_files, package_files = verify_full(full, revision, tree, inventory, oku, label + '/')
    print(f'DRAFT_VERIFIED commit={revision} tree={tree} source_files={source_files} '
          f'package_files={package_files} manifest_files={manifest_files} pe_files=5')
    print(sums.read_text(), end='')
    print(f'{PACKAGE.sha(sums)}  {sums.name}')


if __name__ == '__main__':
    main()
