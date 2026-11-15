#!/usr/bin/env python3
"""Assemble 1.5.5 from exact source, rebuilt core and hash-locked vendor files."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess
import tempfile
import io
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASE_SHA256 = 'f3b9895954f0c6c2ace5e5d674dc3cbcda29b7ff85770a17a8f213e74f516d5f'
ANR_SHA256 = '717e93b3e63cb08dbaf6240cd585bae94d498c2749d8603d800d17ad97ef9e41'
ANR_ROOT = 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/'
REQUIRED = {ANR_ROOT + x for x in ('nvngx_dlssg.dll', 'nr_fg.ini', 'path_table.json', 'size_table.json',
                                    'adapters/pack.nrx', 'kernels/pack.nrx', 'kernels-portable/pack.nrx')}
REQUIRED |= {'OptiScaler/streamline/' + x for x in ('sl.interposer.dll', 'sl.common.dll', 'sl.dlss_g.dll', 'sl.reflex.dll', 'sl.pcl.dll', 'nvngx_dlssg.dll', 'nvngx_dlss.dll')}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def safe_relative(name):
    require(isinstance(name, str) and name and '\\' not in name and not name.startswith('/'), 'unsafe path')
    parts = name.split('/')
    require(all(p not in ('', '.', '..') and not re.search(r'[:\x00-\x1f]|[. ]$', p)
                and not re.match(r'(?i)^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)', p) for p in parts), 'unsafe path: ' + name)
    return PurePosixPath(name)


def assert_new_output(path):
    require(not path.exists() and not path.is_symlink(), 'output exists; use a new directory: ' + str(path))


def extract_base(archive, output):
    with zipfile.ZipFile(archive) as z:
        seen = set()
        for item in z.infolist():
            name = item.filename.rstrip('/')
            safe_relative(name)
            require(name.split('/')[0] == 'Lemmylevni-1.5.1', 'unexpected base root path')
            require(name.casefold() not in seen, 'base path collision')
            seen.add(name.casefold())
            require((item.external_attr >> 16) & 0o170000 != 0o120000, 'linked ZIP path')
        z.extractall(output)
    return output / 'Lemmylevni-1.5.1'


def file_identity(path):
    result = dict(sha256=sha(path), bytes=path.stat().st_size, architecture='data', exports_sha256='')
    if path.suffix.lower() in ('.dll', '.exe', '.asi'):
        data = path.read_bytes()
        try:
            require(data[:2] == b'MZ', 'invalid PE')
            offset = struct.unpack_from('<I', data, 60)[0]
            require(data[offset:offset+4] == b'PE\0\0', 'invalid PE')
            machine, characteristics = struct.unpack_from('<H', data, offset+4)[0], struct.unpack_from('<H', data, offset+22)[0]
            require(machine in (0x14c, 0x8664), 'unsupported PE architecture')
            require(bool(characteristics & 0x2000) == (path.suffix.lower() != '.exe'), 'wrong PE file role')
            spec = importlib.util.spec_from_file_location('v11_finalize', ROOT / 'packaging/v11/finalize.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            result.update(architecture='x64' if machine == 0x8664 else 'x86', exports_sha256=module.pe_exports_digest(path))
        except (IndexError, struct.error, UnicodeError) as exc:
            raise RuntimeError('invalid PE: ' + str(path)) from exc
    return result


def verify_payload_file(root, record):
    relative = safe_relative(record['source'])
    safe_relative(record['destination'])
    path = root.joinpath(*relative.parts)
    require(path.is_file(), 'payload missing: ' + record['source'])
    require(not path.is_symlink() and root.resolve() in path.resolve().parents, 'payload linked path')
    require(re.fullmatch('[0-9a-f]{64}', record['sha256']) and sha(path) == record['sha256'], 'payload identity: ' + record['source'])
    return path


def unique_destinations(records):
    seen = set()
    for record in records:
        name = str(safe_relative(record['destination'])).casefold()
        require(name not in seen, 'payload destination collision: ' + name)
        seen.add(name)


def validate_required_payload(records):
    paths = {r['destination'] for r in records}
    require(REQUIRED <= paths, 'required runtime payload missing: ' + ', '.join(sorted(REQUIRED - paths)))
    require(any(p.startswith(ANR_ROOT + 'programs/') and p.endswith('/pack.nrx') for p in paths), 'required ANR programs missing')


def check_build(path, report, revision):
    require(report.get('source_revision') == revision, 'binary source_revision mismatch')
    require(report.get('sha256') == sha(path), 'binary build identity mismatch')
    require(report.get('passed', True) is True, 'binary build failed')
    require(file_identity(path)['architecture'] == 'x64', 'runtime must be x64')


def source_archive(repository, revision, output, version='1.5.5'):
    """Portable full tracked source snapshot; uses Git without external zip tools."""
    assert_new_output(output)
    require(re.fullmatch('[0-9a-f]{40}', revision), 'full source revision required')
    require(version in ('1.5.5','1.5.6','1.5.7','1.6.1','1.6.2','1.6.3'), 'unsupported source package version')
    archive = subprocess.check_output(['git', '-C', str(repository), 'archive', '--format=tar', revision])
    prefix = 'Lemmylevni-' + version + '-Kaynak/'
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        members = source.getmembers()
        require(not any(m.issym() or m.islnk() for m in members), 'source archive contains links')
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            files = []
            for member in members:
                safe_relative(member.name.rstrip('/'))
                if member.isfile() and member.name not in ('SOURCE_REVISION.txt', 'SOURCE-IDENTITY.json', 'SOURCE-SHA256.json'):
                    info = zipfile.ZipInfo(prefix + member.name, (2026, 11, 13, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = member.mode << 16
                    data = source.extractfile(member).read()
                    target.writestr(info, data)
                    files.append(dict(path=member.name, sha256=sha_bytes(data), bytes=len(data)))
            marker = (revision + '\n').encode('ascii')
            files.append(dict(path='SOURCE_REVISION.txt', sha256=sha_bytes(marker), bytes=len(marker)))
            identity = dict(schema=1, product='Lemmylevni', version=version, source_revision=revision,
                            files=sorted(files, key=lambda f: f['path']), manifest_self_excluded=True,
                            scope='All tracked files from git archive at the exact source commit')
            target.writestr(prefix + 'SOURCE-IDENTITY.json', json.dumps(identity, ensure_ascii=False, indent=2) + '\n')
            target.writestr(prefix + 'SOURCE_REVISION.txt', revision + '\n')
            target.writestr(prefix + 'SOURCE-SHA256.json', json.dumps(dict(schema=1, revision=revision, files=identity['files']), ensure_ascii=False, indent=2) + '\n')
    return sha(output)


def build(args):
    assert_new_output(args.out)
    require(re.fullmatch('[0-9a-f]{40}', args.source_revision), 'full source revision required')
    require(sha(args.base_zip) == BASE_SHA256, 'base ZIP identity mismatch')
    build_report, tests, lock = read(args.build_result), read(args.test_report), read(args.payload_lock)
    check_build(args.optiscaler, build_report, args.source_revision)
    replay, replay_build = getattr(args, 'replay', None), getattr(args, 'replay_build_result', None)
    require(replay or build_report.get('fixture') is True, 'fresh replay build required for a release; installer fixtures must be explicitly labelled')
    if replay:
        require(replay_build, 'replay build report required')
        require(replay.suffix.lower() == '.exe', 'replay must be an executable')
        check_build(replay, read(replay_build), args.source_revision)
    require(tests.get('source_revision') == args.source_revision, 'test source_revision mismatch')
    require(tests.get('passed') is True, 'test report must explicitly pass its stated verification scope')
    require(lock.get('schema') == 1, 'payload lock schema')
    artifacts = {r['id']: r for r in lock['artifacts']}
    require(len(artifacts) == len(lock['artifacts']) and {'anr', 'streamline'} <= artifacts.keys(), 'vendor artifact lock missing')
    require(artifacts['anr']['sha256'] == ANR_SHA256 and artifacts['anr']['version'] == 'V.B15', 'ANR release identity mismatch')
    for artifact in artifacts.values():
        require(re.fullmatch('[0-9a-f]{64}', artifact['sha256']) and artifact['source_url'].startswith('https://'), 'vendor provenance missing')
        if artifact.get('archive'):
            archive = args.payload_root / safe_relative(artifact['archive'])
            require(archive.is_file() and sha(archive) == artifact['sha256'], 'vendor archive identity mismatch')
    records, licenses, prerequisites = lock['files'], lock.get('licenses', []), lock.get('prerequisites', [])
    unique_destinations(records + licenses)
    validate_required_payload(records)
    require(all(any(r['artifact'] == a for r in licenses) for a in ('anr', 'streamline')), 'vendor license/notice missing')
    for record in records + licenses:
        require(record['artifact'] in artifacts, 'unknown vendor artifact')
        verify_payload_file(args.payload_root, record)
        dest = record['destination']
        require(dest.startswith((ANR_ROOT, 'OptiScaler/streamline/', 'Licenses/', 'OptiScaler/runtime/')), 'unexpected payload destination')
    require(len(prerequisites) == 1, 'required VC++ prerequisite missing')
    for record in prerequisites:
        require(record['id'] == 'vc-runtime-x64' and record['destination'] == 'prerequisites/VC_redist.x64.exe', 'unexpected prerequisite')
        require(record['artifact'] in artifacts and re.fullmatch(r'\d+\.\d+\.\d+\.\d+', record['minimum_version']), 'prerequisite provenance missing')
        verify_payload_file(args.payload_root, record)
    if args.mochizuki:
        require(args.mochizuki_build_result, 'Mochizuki build result required')
        check_build(args.mochizuki, read(args.mochizuki_build_result), args.source_revision)
    # Stage outside output; a failed preflight never deletes or modifies user output.
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='lemmylevni155-', dir=args.out.parent) as temporary:
        base = extract_base(args.base_zip, Path(temporary))
        package = Path(temporary) / 'Lemmylevni-1.5.5'
        base.rename(package)
        historical = package / 'Tarihsel/1.5.1'
        historical.mkdir(parents=True)
        for name in ('BUILD-INFO.json', 'TEST-SONUCLARI.json', 'installer/h024/payload.json'):
            target = historical / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(package / name, target)
        old = read(package / 'BUILD-INFO.json')
        shutil.copy2(args.optiscaler, package / 'opennr/OptiScaler.dll')
        if args.mochizuki:
            shutil.copy2(args.mochizuki, package / 'opennr/MochizukiNrRuntime.dll')
        if replay:
            for existing in package.rglob('*'):
                if existing.is_file() and existing.name.casefold() == 'nr-tekrar.exe':
                    shutil.copy2(replay, existing)
        # Only changed installer source is overlaid; all integrity lists are derived below.
        for script in ('transaction.ps1', 'components.ps1', 'prerequisites.ps1'):
            shutil.copy2(ROOT / 'packaging/h024/overlay/installer/h024' / script, package / 'installer/h024' / script)
        catalog = read(package / 'installer/components.json')
        catalog['source_revision'] = args.source_revision
        for component in catalog['components']:
            if component['id'] == 'core':
                component['version'] = '1.5.5'
            for file in component['files']:
                file.update(file_identity(package / file['source']))
        runtime = []
        for line in (package / 'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
            if line and not line.startswith('#'):
                target, _, source = line.split('\t')
                runtime.append([target, sha(package / source), source])
        bundled_components = {}
        for record in records + licenses:
            destination = record['destination']
            source = 'bundled/' + destination
            target = package / source
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(verify_payload_file(args.payload_root, record), target)
            identity = file_identity(target)
            require(identity['architecture'] in ('data', 'x64'), 'bundled runtime must be x64')
            runtime.append([destination, identity['sha256'], source])
            file = dict(scope='runtime', path=destination, source=source, selector='', **identity)
            bundled_components.setdefault(record['artifact'], []).append(file)
        require(len({r[0].casefold() for r in runtime}) == len(runtime), 'runtime target collision')
        for artifact, files in bundled_components.items():
            catalog['components'].append(dict(id=artifact, name='ANR kare üretimi' if artifact == 'anr' else 'Streamline çalışma zamanı',
                version=artifacts[artifact]['version'], abi='ANR1' if artifact == 'anr' else 'Streamline2',
                requires={'core': 'L11Core1'}, supported=True, files=files))
        write(package / 'installer/components.json', catalog)
        prerequisite_rows = []
        for record in prerequisites:
            target = package / record['destination']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(verify_payload_file(args.payload_root, record), target)
            # The official x64 bundle has an x86 Burn bootstrapper; the target
            # runtime architecture is specified by its pinned artifact identity.
            require(file_identity(target)['architecture'] in ('x86', 'x64'), 'invalid VC++ setup executable')
            prerequisite_rows.append(dict(id=record['id'], path=record['destination'], sha256=record['sha256'], minimum_version=record['minimum_version']))
        write(package / 'installer/prerequisites.json', dict(schema=1, prerequisites=prerequisite_rows))
        (package / 'installer/runtime-files.txt').write_text('# Lemmylevni 1.5.5: hedef / SHA-256 / kaynak\n' + ''.join('\t'.join(r) + '\n' for r in sorted(runtime)), encoding='utf-8')
        info = dict(schema=1, product='Lemmylevni 1.5.5', product_version='1.5.5', source_revision=args.source_revision,
                    binary_source_revision=args.source_revision, host_sha256=sha(args.optiscaler), optiscaler_build=build_report,
                    fixture_build=build_report.get('fixture') is True,
                    base_package_sha256=BASE_SHA256, runtime_rows=len(runtime), helper_host=old['helper_host'],
                    x86_transport=old['x86_transport'], mochi_runtime_sha256=sha(package / 'opennr/MochizukiNrRuntime.dll'),
                    mochi_runtime_source_revision=args.source_revision if args.mochizuki else old.get('mochi_runtime_source_revision'),
                    vendor_lock=lock, release_manifest='installer/release-manifest.json',
                    test_report_sha256=sha(args.test_report), release_validation=tests,
                    historical_provenance='Tarihsel/1.5.1', windows_gpu_verified=False, fps_gain_verified=False,
                    model_weights_included=False, anr_installed_by_default=True, x86_anr_host_architecture='x64')
        if args.mochizuki:
            info['mochi_build'] = read(args.mochizuki_build_result)
        if replay:
            info['nr_replay_build'] = read(replay_build)
        write(package / 'BUILD-INFO.json', info)
        write(package / 'installer/h024/payload.json', info)
        write(package / 'TEST-SONUCLARI.json', tests)
        measurements = package / 'Olcum-Araclari'
        measurements.mkdir(exist_ok=True)
        for name in ('tools/nr-benchmark-155.py', 'tools/nr-compare-136.py', 'docs/NR-OLCUM-155.md'):
            require((ROOT / name).is_file(), 'measurement source missing: ' + name)
            shutil.copy2(ROOT / name, measurements / Path(name).name)
        if replay:
            shutil.copy2(replay, measurements / 'NR-TEKRAR.exe')
        notes = (ROOT / 'packaging/v155/OKU.md').read_text(encoding='utf-8')
        for name in ('OKU-BENI.md', '1.5.5-OKU.md', 'KULLANIM.md'):
            (package / name).write_text(notes, encoding='utf-8')
        for path in package.glob('*OKU.md'):
            if path.name != '1.5.5-OKU.md':
                path.rename(historical / path.name)
        history = package / 'Gecmis-Surum-Notlari.md'
        if history.is_file():
            history.write_text(history.read_text(encoding='utf-8-sig').replace('1.5.1-OKU.md', '1.5.5-OKU.md'), encoding='utf-8')
        extras_note = package / 'EK-DOSYALAR/OKU.txt'
        if extras_note.is_file():
            extras_note.write_text('Lemmylevni 1.5.5\n\nANR V.B15 ve gerekli Streamline dosyaları ana pakettedir; KUR.bat bunları otomatik kurar.\nBu klasöre ANR veya Streamline dosyası eklemeniz gerekmez. Güncel kurulum: 1.5.5-OKU.md.\n', encoding='utf-8')
        language = read(package / 'installer/tr-TR.json')
        language.update({k: v for k, v in read(ROOT / 'packaging/h024/overlay/installer/tr-TR.json').items() if k.startswith(('prerequisite.', 'settings.anr_'))})
        for key, value in language.items():
            if isinstance(value, str):
                language[key] = re.sub(r'Lemmylevni 1\.[0-9.]+', 'Lemmylevni 1.5.5', value)
        write(package / 'installer/tr-TR.json', language)
        diagnosis = package / 'installer/h024/diagnostics.ps1'
        diagnosis.write_text(re.sub(r"version='1\.[0-9.]+'", "version='1.5.5'", diagnosis.read_text(encoding='utf-8-sig')), encoding='utf-8-sig')
        files = [dict(path=f.relative_to(package).as_posix(), **file_identity(f)) for f in sorted(package.rglob('*'))
                 if f.is_file() and f.relative_to(package).as_posix() not in ('installer/critical-files.txt', 'installer/release-manifest.json')]
        manifest = dict(schema=1, product='Lemmylevni', version='1.5.5', source_revision=args.source_revision,
                        base_package_sha256=BASE_SHA256, vendor_artifacts=lock['artifacts'], files=files,
                        runtime=[dict(destination=t, sha256=h, source=s) for t, h, s in sorted(runtime)])
        write(package / 'installer/release-manifest.json', manifest)
        (package / 'installer/critical-files.txt').write_text(''.join(sha(f) + '\t' + f.relative_to(package).as_posix() + '\n'
            for f in sorted(package.rglob('*')) if f.is_file() and f != package / 'installer/critical-files.txt'), encoding='utf-8')
        assert_new_output(args.out)
        package.rename(args.out)
    return dict(package=str(args.out), source_revision=args.source_revision, host_sha256=sha(args.optiscaler),
                manifest_sha256=sha(args.out / 'installer/release-manifest.json'))


def main():
    if len(__import__('sys').argv) > 1 and __import__('sys').argv[1] == 'source':
        parser = argparse.ArgumentParser(description='Exact committed portable source ZIP')
        parser.add_argument('source')
        parser.add_argument('--repo', type=Path, required=True)
        parser.add_argument('--source-revision', required=True)
        parser.add_argument('--out', type=Path, required=True)
        args = parser.parse_args()
        print(json.dumps(dict(source_zip=str(args.out), sha256=source_archive(args.repo, args.source_revision, args.out))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base-zip', 'optiscaler', 'build-result', 'test-report', 'payload-root', 'payload-lock', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--source-revision', required=True)
    parser.add_argument('--mochizuki', type=Path)
    parser.add_argument('--mochizuki-build-result', type=Path)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--replay-build-result', type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
