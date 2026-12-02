#!/usr/bin/env python3
"""Assemble a sealed 1.1.7 candidate from an unpacked, sealed 1.1.6 base."""
import argparse
import csv
import copy
from collections import Counter
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'packaging/v164'))
import build as package

VERSION = '1.1.7'
BASE_MANIFEST = '3339385a9ff0926c9ebdc3457ad57a19f9a0ac277a290ab89cab0e2d1d931f37'


def installer_sources(stage):
    """Return package paths that the shipped installer can copy to a game."""
    sources = set()
    catalog = package.read(stage / 'installer/components.json')
    for component in catalog['components']:
        for row in component['files']:
            sources.add(row['source'])
    runtime = stage / 'installer/runtime-files.txt'
    for line in runtime.read_text(encoding='utf-8-sig').splitlines():
        if not line or line.startswith('#'):
            continue
        columns = line.split('\t')
        package.require(len(columns) == 3, 'invalid runtime-files row: ' + line)
        sources.add(columns[2])
    return sources


def write_inventory(stage, report):
    """Write R6's full package inventory without changing package bytes."""
    records = []
    for path in sorted(stage.rglob('*')):
        if path.is_file():
            records.append((path.relative_to(stage).as_posix(), path.stat().st_size, package.sha(path)))
    copied = installer_sources(stage)
    package_paths = {row[0] for row in records}
    package.require(copied <= package_paths, 'installer inventory refers to a missing package file')
    duplicate_counts = Counter(row[2] for row in records)
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8', newline='') as stream:
        out = csv.writer(stream, dialect='excel-tab', lineterminator='\n')
        out.writerow(('yol', 'boyut', 'sha256', 'kurucu_kopyalar', 'yinelenen'))
        for path, size, digest in records:
            out.writerow((path, size, digest, 'evet' if path in copied else 'hayir',
                          'yinelenen' if duplicate_counts[digest] > 1 else ''))
    return {'files': len(records), 'installer_copies': len(copied),
            'duplicate_files': sum(count for count in duplicate_counts.values() if count > 1),
            'duplicate_excess': sum(count - 1 for count in duplicate_counts.values() if count > 1)}


def assemble(base, core, bridge, output):
    require = package.require
    package.VERSION = VERSION
    require(package.sha(base / 'installer/release-manifest.json') == BASE_MANIFEST, '1.1.6 manifest differs')
    baseline = package.verify_seal(base)
    require(not output.exists() and not output.is_symlink(), 'output must be new')
    inputs = {'core': core, **{role: bridge / role for role in ('host', *package.PROXIES)}}
    replacements = {}
    revision = package.read(core / 'build-result.json')['source_revision']
    require(re.fullmatch('[0-9a-f]{40}', revision), 'full build revision required')
    tree = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', revision + '^{tree}'], text=True).strip()
    prior_files = {row['path']: row for row in baseline['files']}
    for role, folder in inputs.items():
        relative = package.ROUTES[role]
        candidate = folder / Path(relative).name
        report = package.read(folder / 'build-result.json')
        identity = package.common.file_identity(candidate)
        require(report.get('passed') is True and report.get('source_revision') == revision
                and report['sha256'] == identity['sha256'] and report['bytes'] == identity['bytes'],
                'unverified binary or mixed build revision: ' + role)
        require(identity['architecture'] == prior_files[relative]['architecture'],
                'binary architecture differs: ' + role)
        require(report['pe_version']['file_version'] == [1, 1, 7, 0], 'PE version differs: ' + role)
        replacements[role] = candidate, report, identity

    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / output.name
        shutil.copytree(base, stage)
        payload = stage / 'installer/h024/payload.json'
        info_path = stage / 'BUILD-INFO.json'
        info = package.read(info_path)
        require(info == package.read(payload), 'base payload differs')
        catalog_path = stage / 'installer/components.json'
        catalog = package.read(catalog_path)
        package.replace_binaries(stage, catalog, info, replacements, revision, keep_nr_runtime=True)
        for role, (_, report, identity) in replacements.items():
            info['payload_roles'][role].update(identity, source_revision=revision, rebuilt=True,
                                               inherited_pinned_binary=False, build=report)
            info['builds'][role] = report
        release = 'release-' + VERSION
        scope = {'status': 'CANDIDATE', 'rebuilt_binaries': [package.ROUTES[role] for role in inputs],
                 'base': '1.1.6', 'physical_gpu_executed': False, 'game_executed': False}
        catalog.update(product_version=VERSION, release_build=release, release_scope=scope)
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION, release_build=release,
                    release_channel=release, release_title='Lemmylevni ' + VERSION + ' RC2',
                    source_revision=revision, source_tree=tree, binary_source_revision=revision,
                    package_metadata_source_revision=revision, installer_source_revision=revision,
                    core_product_version=VERSION, all_owned_pe_product_version=None,
                    owned_pe_product_versions={package.ROUTES[role]: VERSION for role in inputs},
                    runtime_rebuilt_in_this_release=False, mochi_runtime_rebuilt=False,
                    mochi_runtime_inherited_pinned_binary=True,
                    rebuilt_components=list(inputs), release_scope=scope,
                    stable_release_accepted=False, installer_validation='Mühür ve kurucu ön denetimleri ayrı kaydedilir.')
        for name in ('transaction', 'components', 'v156-metadata', 'diagnostics'):
            path = stage / 'installer/h024' / (name + '.ps1')
            data = path.read_bytes()
            require(data.count(b"'1.1.6'") == 1, 'version anchor differs: ' + name)
            data = data.replace(b"'1.1.6'", b"'1.1.7'", 1)
            if name == 'transaction':
                anchor = b"  @('DlssNr','GlFgInputWaitMs','0')"
                require(data.count(anchor) == 1, 'absent-only defaults anchor differs')
                data = data.replace(anchor, anchor + b",\n  @('DxgiX86','SharedFence','false')", 1)
            path.write_bytes(data)
        info['installer_user_preservation']['packaged_sha256'] = package.sha(stage / 'installer/h024/transaction.ps1')
        tests = stage / 'TEST-SONUCLARI.json'
        package.write(tests, dict(schema=1, version=VERSION, source_revision=revision, **scope))
        info['test_report_sha256'] = package.sha(tests)
        labels = stage / 'installer/tr-TR.json'
        labels.write_text(labels.read_text(encoding='utf-8-sig').replace('Lemmylevni 1.1.6', 'Lemmylevni 1.1.7'),
                          encoding='utf-8')
        for path in (payload, info_path):
            package.write(path, info)
        package.write(catalog_path, catalog)
        (stage / 'SOURCE_REVISION.txt').write_text(revision + '\n', encoding='ascii')
        oku = '# Lemmylevni 1.1.7 RC2\n\nDeneysel paket. Kurulum için oyun kapalıyken KUR.bat dosyasını çalıştırın.\n'
        (stage / '1.1.7-RC2-OKU.md').write_text(oku, encoding='utf-8')
        (stage / 'OKU-BENI.md').write_text(oku, encoding='utf-8')
        usage = stage / 'KULLANIM.md'
        text = usage.read_text(encoding='utf-8-sig')
        start = text.index('# Lemmylevni 1.1 Base R5')
        usage.write_text(oku + '\n## Tarihsel kullanım bilgisi\n\n' + text[start:], encoding='utf-8')
        manifest = copy.deepcopy(baseline)
        manifest.update(version=VERSION, source_revision=revision, release_build=release, release_scope=scope,
                        base_release_manifest_sha256=BASE_MANIFEST)
        package.seal(stage, manifest)
        package.verify_seal(stage)
        stage.rename(output)


def write_update(base, stage, archive):
    """Write only explicitly covered project files and the installer seals."""
    allowed = set(package.ROUTES.values()) - {package.NR_RUNTIME}
    allowed.update({
        '1.1.7-OKU.md', 'OKU-BENI.md', 'KULLANIM.md', 'SOURCE_REVISION.txt', 'BUILD-INFO.json', 'TEST-SONUCLARI.json',
        'installer/components.json', 'installer/tr-TR.json', 'installer/release-manifest.json',
        'installer/critical-files.txt', 'installer/runtime-files.txt',
        *(f'installer/h024/{name}' for name in (
            'payload.json', 'layout.ps1', 'transaction.ps1', 'components.ps1', 'v156-metadata.ps1', 'diagnostics.ps1')),
    })
    entries = []
    for path in sorted(stage.rglob('*')):
        if not path.is_file():
            continue
        key = path.relative_to(stage).as_posix()
        prior = base / key
        if not prior.is_file() or package.sha(prior) != package.sha(path):
            package.require(key in allowed, 'unexpected update path: ' + key)
            entries.append((key, path))
    instructions = (
        'Lemmylevni 1.1.7 deneysel güncellemesi\n\n'
        '1. Lemmylevni 1.1.6 Tam-1 ve Tam-2-Ekler arşivlerini aynı boş klasöre çıkarın.\n'
        '2. Bu arşivdeki Lemmylevni-1.1.6-Tam klasörünü aynı konuma çıkarıp dosyaları değiştirin.\n'
        '3. Oyun kapalıyken güncellenen klasördeki KUR.bat dosyasını çalıştırın.\n'
    )
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr('GUNCELLEME-OKU.txt', instructions)
        for key, path in entries:
            out.write(path, 'Lemmylevni-1.1.6-Tam/' + key)
    with zipfile.ZipFile(archive) as out:
        package.require(out.testzip() is None, 'update archive integrity check failed')
        for key, path in entries:
            package.require(package.common.sha_bytes(out.read('Lemmylevni-1.1.6-Tam/' + key)) == package.sha(path),
                            'update ZIP member differs: ' + key)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'core', 'bridge', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument("--update-zip", type=Path)
    parser.add_argument("--inventory", type=Path)
    args = parser.parse_args()
    assemble(args.base.resolve(), args.core.resolve(), args.bridge.resolve(), args.output.resolve())
    if args.update_zip:
        write_update(args.base.resolve(), args.output.resolve(), args.update_zip.resolve())
    if args.inventory:
        print(write_inventory(args.output.resolve(), args.inventory.resolve()))
