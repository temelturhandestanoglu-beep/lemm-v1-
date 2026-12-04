#!/usr/bin/env python3
"""Assemble a sealed 1.1.7.x package from an unpacked, sealed 1.1.6 base."""
import argparse
import csv
import copy
from collections import Counter
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'packaging/v164'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as package
import mfg173
import ffx240

VERSION = '1.1.9.1'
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


def add_opensr(runtime, stage, manifest):
    """Install the embedded runtime and kernels beside OptiScaler."""
    dll = runtime / 'OpenSrRuntime.dll'
    kernels = runtime / 'opensr'
    required = ('osr_ingest.spv', 'rrl_tlay_probe.spv', 'LICENSE.txt', 'SOURCE.txt',
                'THIRD_PARTY.md', 'RUNTIME-THIRD-PARTY.md')
    package.require(dll.is_file() and all((kernels / path).is_file() for path in required),
                    'OpenSR runtime, kernels or provenance missing')
    package.require(package.common.file_identity(dll)['architecture'] == 'x64', 'OpenSR PE architecture differs')
    for path in [dll, *sorted(kernels.rglob('*'))]:
        package.require(not path.is_symlink(), 'OpenSR input is a symbolic link')
        if not path.is_file():
            continue
        relative = path.relative_to(runtime).as_posix()
        source = 'runtime-opensr/' + relative
        destination = stage / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        manifest['runtime'].append(dict(destination=relative, source=source))


MODEL_OWNERSHIP = Path(__file__).resolve().parent / 'model-ownership.ps1'
OWNERSHIP_ANCHOR = b" function Add-H200PrivateTree([string]$Relative){\n"
OWNERSHIP_STATE = b"function H200-PreserveUserFiles($Snapshot,$Stage,$Layout,$Game,$Map,[string[]]$Roots,$InstalledState=$null){"


def add_model_ownership(data):
    """Let undo drop unchanged installer-generated models; keep every other model."""
    package.require(data.count(OWNERSHIP_STATE) == 1, 'installed-state preservation signature differs')
    package.require(data.count(OWNERSHIP_ANCHOR) == 1, 'private-tree preservation anchor differs')
    package.require(b'model-ownership 1.1.7' not in data, 'model ownership already applied')
    block = MODEL_OWNERSHIP.read_bytes().replace(b'\r\n', b'\n')
    package.require(not block.startswith(b'\xef\xbb\xbf') and block.endswith(b'\n'), 'model ownership fragment differs')
    block = b' # model-ownership 1.1.7\n' + block
    start = data.index(OWNERSHIP_STATE)
    anchor = data.index(OWNERSHIP_ANCHOR)
    package.require(start < anchor, 'private-tree anchor is outside the preservation function')
    return data[:anchor] + block + data[anchor:]


def assemble(base, core, bridge, output, opensr, mfg, ffx):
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
        require(report['pe_version']['file_version'] == ([int(part) for part in VERSION.split('.')] + [0, 0, 0])[:4],
                'PE version differs: ' + role)  # a three-part version is x.y.z.0 in the PE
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
        scope = {'status': 'RELEASE', 'game_acceptance': 'PENDING_USER', 'rebuilt_binaries': [package.ROUTES[role] for role in inputs],
                 'base': '1.1.6', 'physical_gpu_executed': False, 'game_executed': False}
        catalog.update(product_version=VERSION, release_build=release, release_scope=scope)
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION, release_build=release,
                    release_channel=release, release_title='Lemmylevni ' + VERSION,
                    source_revision=revision, source_tree=tree, binary_source_revision=revision,
                    binary_source_revision_scope=('OptiScaler.dll, OptiScalerDx9Host.exe ve opennr/x86 köprüleri bu kaynaktan '
                                                  'derlendi; MochizukiNrRuntime.dll ve diğer sahip olunan dosyalar 1.1.6 paketinden '
                                                  'sabit SHA-256 ile devralındı (her birinin kaynağı payload_roles altında)'),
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
            data = data.replace(b"'1.1.6'", ("'" + VERSION + "'").encode(), 1)
            if name == 'transaction':
                anchor = b"  @('DlssNr','GlFgInputWaitMs','0')"
                require(data.count(anchor) == 1, 'absent-only defaults anchor differs')
                data = data.replace(anchor, anchor + b",\n  @('DxgiX86','SharedFence','false')", 1)
                data = add_model_ownership(data)
            path.write_bytes(data)
        info['installer_user_preservation']['packaged_sha256'] = package.sha(stage / 'installer/h024/transaction.ps1')
        tests = stage / 'TEST-SONUCLARI.json'
        package.write(tests, dict(schema=1, version=VERSION, source_revision=revision, **scope))
        info['test_report_sha256'] = package.sha(tests)
        labels = stage / 'installer/tr-TR.json'
        labels.write_text(labels.read_text(encoding='utf-8-sig').replace('Lemmylevni 1.1.6', 'Lemmylevni ' + VERSION),
                          encoding='utf-8')
        for path in (payload, info_path):
            package.write(path, info)
        package.write(catalog_path, catalog)
        (stage / 'SOURCE_REVISION.txt').write_text(revision + '\n', encoding='ascii')
        oku = (ROOT / 'packaging/v117' / (VERSION + '-OKU.md')).read_text(encoding='utf-8')
        (stage / (VERSION + '-OKU.md')).write_text(oku, encoding='utf-8')
        (stage / 'OKU-BENI.md').write_text(oku, encoding='utf-8')
        usage = stage / 'KULLANIM.md'
        text = usage.read_text(encoding='utf-8-sig')
        start = text.index('# Lemmylevni 1.1 Base R5')
        usage.write_text(oku + '\n## Tarihsel kullanım bilgisi\n\n' + text[start:], encoding='utf-8')
        manifest = copy.deepcopy(baseline)
        manifest.update(version=VERSION, source_revision=revision, release_build=release, release_scope=scope,
                        base_release_manifest_sha256=BASE_MANIFEST)
        add_opensr(opensr, stage, manifest)
        mfg_record = mfg173.apply(stage, catalog, manifest, info, mfg173.read_archive(mfg), package.common)
        ffx240.apply(stage, catalog, manifest, info, ffx240.read_sdk(ffx), package.common)
        for path in (payload, info_path):
            package.write(path, info)
        package.write(catalog_path, catalog)
        require(mfg_record['version'] == mfg173.PIN['version'], 'MFG upgrade record differs')
        package.seal(stage, manifest)
        package.verify_seal(stage)
        stage.rename(output)


def write_full(stage, archive):
    """Archive the sealed installation tree, publishing only after its CRC check."""
    package.verify_seal(stage)
    package.require(stage not in archive.parents, 'archive must be outside the package tree')
    package.require((stage / 'KUR.bat').is_file(), 'KUR.bat missing')
    sources = installer_sources(stage)
    package.require(all((stage / source).is_file() for source in sources), 'installer source missing')
    with tempfile.TemporaryDirectory(dir=archive.parent) as temporary:
        pending = Path(temporary) / archive.name
        with zipfile.ZipFile(pending, 'x', compression=zipfile.ZIP_DEFLATED) as output:
            for path in sorted(stage.rglob('*')):
                package.require(not path.is_symlink(), 'unexpected symlink: ' + str(path))
                if path.is_file():
                    output.write(path, 'Lemmylevni-' + VERSION + '/' + path.relative_to(stage).as_posix())
        with zipfile.ZipFile(pending) as output:
            package.require(output.testzip() is None, 'full archive CRC check failed')
        os.link(pending, archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'core', 'bridge', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument("--opensr", type=Path, required=True)
    parser.add_argument("--mfg", type=Path, required=True, help="official MFGUnlocker-v1.7.3.zip")
    parser.add_argument("--ffx", type=Path, required=True, help="FidelityFX SDK v2.4.0 Kits/FidelityFX/signedbin")
    parser.add_argument("--full-zip", type=Path)
    parser.add_argument("--inventory", type=Path)
    args = parser.parse_args()
    assemble(args.base.resolve(), args.core.resolve(), args.bridge.resolve(), args.output.resolve(), args.opensr.resolve(),
             args.mfg.resolve(), args.ffx.resolve())
    if args.full_zip:
        write_full(args.output.resolve(), args.full_zip.resolve())
    if args.inventory:
        print(write_inventory(args.output.resolve(), args.inventory.resolve()))
