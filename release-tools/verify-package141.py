#!/usr/bin/env python3
"""Read-only 1.4.1 assembled-payload verification against the verified 1.4.0 ZIP."""
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parent
PACKAGE = Path('/dev/shm/lemmylevni141/package')
SOURCE = ROOT / 'source'
BASELINE = Path('/workspace/scratch/65873b36bd31/deliverables/Lemmylevni-1.4.0-Tam-Paket.zip')
BASE_PREFIX = 'Lemmylevni-1.4.0/'
BASE_REV = '715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd'
BASE_SHA256 = 'f4d7a2c4659bdafa533a8444133f5280977ba56241aa159d88c6ecba04d3de7a'
BINARY_REV = '230b194c57d6ea694f5a308abf800e0c461c040c'
OUTPUT = ROOT / 'evidence/package-integrity.json'
BINARIES = {'opennr/OptiScaler.dll', *('opennr/x86/' + n + '.dll' for n in ('dxgi', 'd3d9', 'opengl32'))}
HELPER = 'opennr/x86/OptiScalerDx9Host.exe'
REBUILT = BINARIES | {HELPER}
REPORT = {'schema': 2, 'passed': False, 'started_utc': datetime.now(timezone.utc).isoformat(),
          'package': str(PACKAGE), 'baseline_zip': str(BASELINE),
          'binary_source_revision': BINARY_REV, 'inherited_binary_source_revision': BASE_REV,
          'windows_executed': False, 'gpu_hardware_executed': False,
          'verification_kind': 'assembled bytes, manifests, receipts, PE ABI, actual installer transport gates and existing test evidence; no suite rerun'}


def require(value, message):
    if not value:
        raise AssertionError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=SOURCE, text=True).strip()


def safe(name):
    path = PurePosixPath(name)
    require(name and not path.is_absolute() and '\\' not in name and
            all(part not in ('', '.', '..') for part in name.split('/')), 'unsafe package path: ' + name)
    return name


def runtime_rows(text):
    rows = []
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        target, checksum, source = line.split('\t')
        require(re.fullmatch('[0-9a-fA-F]{64}', checksum), 'invalid runtime checksum: ' + source)
        rows.append((safe(target), checksum.lower(), safe(source)))
    require(len(rows) == 1132, 'runtime mapping must contain 1,132 rows')
    require(len({target.casefold() for target, _, _ in rows}) == len(rows), 'duplicate runtime destination')
    return rows


def pe(data):
    """Parse architecture and exact name/ordinal/forwarder exports without executing PE."""
    require(data[:2] == b'MZ' and len(data) >= 64, 'not a PE image')
    offset = struct.unpack_from('<I', data, 0x3c)[0]
    require(data[offset:offset + 4] == b'PE\0\0', 'missing PE signature')
    machine, count, _, _, _, optional_bytes, characteristics = struct.unpack_from('<HHIIIHH', data, offset + 4)
    optional = offset + 24
    magic = struct.unpack_from('<H', data, optional)[0]
    require(magic in (0x10b, 0x20b), 'unsupported optional header')
    directories = optional + (112 if magic == 0x20b else 96)
    export_rva, export_size = struct.unpack_from('<II', data, directories)
    sections = []
    for index in range(count):
        section = optional + optional_bytes + 40 * index
        virtual_size, virtual, size, raw = struct.unpack_from('<IIII', data, section + 8)
        sections.append((virtual, virtual_size, raw, size))

    def rva(address, size=1):
        for virtual, virtual_size, raw, raw_size in sections:
            if virtual <= address < virtual + max(virtual_size, raw_size):
                delta = address - virtual
                require(delta + size <= raw_size and raw + delta + size <= len(data), 'PE RVA outside raw image')
                return raw + delta
        raise AssertionError('PE RVA does not map to a section: ' + hex(address))

    def string(address):
        at = rva(address)
        end = data.index(b'\0', at)
        return data[at:end].decode('ascii')

    identity = {'machine': {0x14c: 'I386', 0x8664: 'AMD64'}.get(machine, hex(machine)),
                'optional_header': hex(magic), 'dll': bool(characteristics & 0x2000)}
    if not export_rva and not export_size:
        return {**identity, 'module': None, 'export_count': 0, 'exports': []}
    require(export_rva and export_size >= 40, 'invalid PE export directory')
    fields = struct.unpack_from('<IIHHIIIIIII', data, rva(export_rva, 40))
    module, base, functions, names, function_table, name_table, ordinal_table = fields[4:]
    require(functions < 65536 and names < 65536, 'unexpected PE export count')
    by_index = {}
    for index in range(names):
        name_rva = struct.unpack_from('<I', data, rva(name_table + 4 * index, 4))[0]
        ordinal_index = struct.unpack_from('<H', data, rva(ordinal_table + 2 * index, 2))[0]
        require(ordinal_index < functions, 'PE name ordinal outside function table')
        by_index.setdefault(ordinal_index, []).append(string(name_rva))
    exports = []
    for index in range(functions):
        address = struct.unpack_from('<I', data, rva(function_table + 4 * index, 4))[0]
        if not address:
            continue
        forwarder = string(address) if export_rva <= address < export_rva + export_size else None
        exports.append({'ordinal': base + index, 'names': sorted(by_index.get(index, [])), 'forwarder': forwarder})
    return {**identity,
            'module': string(module), 'export_count': len(exports), 'exports': exports}


def main():
    require(sha(BASELINE) == BASE_SHA256, 'verified baseline ZIP identity differs')
    revision = git('rev-parse', 'HEAD')
    require(not git('status', '--porcelain=v1', '-uno'), 'tracked source changes remain')
    after_build = git('diff', '--name-only', BINARY_REV, revision).splitlines()
    require(all(name.startswith('packaging/') for name in after_build),
            'post-build source changes extend beyond installer packaging: ' + repr(after_build))
    REPORT.update(source_revision=revision, installer_only_changes_after_binary_revision=after_build)
    paths = {safe(path.relative_to(PACKAGE).as_posix()): path for path in PACKAGE.rglob('*') if path.is_file()}
    require(not any(path.is_symlink() for path in PACKAGE.rglob('*')), 'package contains symlink')
    require(not any('__pycache__' in PurePosixPath(name).parts for name in paths), 'package contains Python cache')
    require(len(paths) == len({name.casefold() for name in paths}), 'case-insensitive package path collision')
    current = {name: {'sha256': sha(path), 'bytes': path.stat().st_size} for name, path in paths.items()}
    stamps = {name: (path.stat().st_size, path.stat().st_mtime_ns) for name, path in paths.items()}

    critical = {}
    for line in paths['installer/critical-files.txt'].read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        checksum, name = line.split('\t')
        safe(name)
        require(name not in critical and re.fullmatch('[0-9a-fA-F]{64}', checksum), 'bad critical row: ' + name)
        critical[name] = checksum.lower()
    require(set(critical) == set(paths) - {'installer/critical-files.txt'}, 'critical manifest does not cover the full payload exactly')
    for name, checksum in critical.items():
        require(current[name]['sha256'] == checksum, 'critical hash mismatch: ' + name)
    new_rows = runtime_rows(paths['installer/runtime-files.txt'].read_text())
    for _, checksum, name in new_rows:
        require(current[name]['sha256'] == checksum, 'runtime hash mismatch: ' + name)
    REPORT.update(total_package_files=len(paths), critical_files=len(critical), runtime_rows=len(new_rows),
                  critical_manifest_sha256=current['installer/critical-files.txt']['sha256'],
                  runtime_manifest_sha256=current['installer/runtime-files.txt']['sha256'])

    with zipfile.ZipFile(BASELINE) as archive:
        entries = [entry for entry in archive.infolist() if not entry.is_dir()]
        require(all(entry.filename.startswith(BASE_PREFIX) for entry in entries), 'unexpected baseline archive root')
        old_info = {safe(entry.filename[len(BASE_PREFIX):]): entry for entry in entries}
        require(len(old_info) == len(entries), 'duplicate baseline ZIP entry')

        def old_bytes(name):
            return archive.read(old_info[name])

        old = {}
        for name, entry in old_info.items():
            with archive.open(entry) as stream:
                checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
            old[name] = {'sha256': checksum, 'bytes': entry.file_size}
        old_rows = runtime_rows(old_bytes('installer/runtime-files.txt').decode())
        require({(target, source) for target, _, source in new_rows} ==
                {(target, source) for target, _, source in old_rows}, 'runtime target/source mapping changed')
        removed, added = set(old) - set(current), set(current) - set(old)
        require(removed == {'1.4.0-OKU.md'}, 'unexpected baseline files removed: ' + repr(sorted(removed)))
        require(added == {'1.4.1-OKU.md'}, 'unexpected added package files: ' + repr(sorted(added)))
        changed = {name for name in current.keys() & old.keys() if current[name] != old[name]}
        allowed = REBUILT | {'BUILD-INFO.json', 'KUR.bat', 'TANI.bat', 'GERI-AL.bat', 'KALDIR.bat',
                             'KULLANIM.md', 'OKU-BENI.md', 'Gecmis-Surum-Notlari.md',
                             'Teshis/NR-Tekrar/NR-KARSILASTIR.ps1', 'Teshis/NR-Tekrar/OKU.md'}
        allowed |= {name for name in paths if name.startswith('installer/')}
        require(changed <= allowed, 'unrelated payload changed: ' + repr(sorted(changed - allowed)))
        binary_changes = {name for name in changed if PurePosixPath(name).suffix.lower() in {'.dll', '.exe', '.asi'}}
        require(binary_changes <= REBUILT and {'opennr/OptiScaler.dll', 'opennr/x86/dxgi.dll', 'opennr/x86/d3d9.dll'} <= binary_changes,
                'unexpected changed binary set: ' + repr(binary_changes))
        REPORT.update(baseline_zip_sha256=sha(BASELINE), baseline_zip_entries=len(entries), baseline_crc_read_verified=True,
                      runtime_mappings_preserved=1132, package_files_added=sorted(added), package_files_removed=sorted(removed),
                      package_files_changed=sorted(changed), binary_changes=sorted(binary_changes),
                      rebuilt_with_identical_bytes=sorted(REBUILT - binary_changes))
        runtime_changes = sorted({name for _, _, name in new_rows if current[name] != old[name]})
        require(set(runtime_changes) <= REBUILT, 'non-binary runtime payload changed')
        REPORT['runtime_changes'] = runtime_changes

        catalogue = json.loads(paths['installer/components.json'].read_text())
        old_catalogue = json.loads(old_bytes('installer/components.json'))
        require(catalogue['source_revision'] == revision, 'component catalogue source revision differs')
        components = {component['id']: component for component in catalogue['components']}
        old_components = {component['id']: component for component in old_catalogue['components']}
        require(set(components) == set(old_components) and len(components) == len(catalogue['components']), 'component identity set changed')
        for name, component in components.items():
            require(len({row['source'].casefold() for row in component['files']}) == len(component['files']), 'duplicate component source: ' + name)
            for row in component['files']:
                require(current[row['source']] == {'sha256': row['sha256'].lower(), 'bytes': row['bytes']}, 'component payload mismatch: ' + row['source'])
        for name in ('mfg', 'xefg', 'xell'):
            require(components[name] == old_components[name], 'vendor component metadata changed: ' + name)
            for row in components[name]['files']:
                require(current[row['source']] == old[row['source']], 'vendor bytes changed: ' + row['source'])
        mochi = components['mochi']['files']
        require(len(mochi) == 1100 and mochi == old_components['mochi']['files'], '1,100 Mochizuki file receipts changed')
        for row in mochi:
            require(current[row['source']] == old[row['source']], 'Mochizuki runtime/model asset changed: ' + row['source'])
        require(any(row['source'] == 'opennr/MochizukiNrRuntime.dll' for row in mochi), 'Mochizuki runtime absent from component')
        REPORT.update(vendor_metadata_and_bytes_unchanged=['mfg', 'xefg', 'xell'], unchanged_mochizuki_component_files=1100,
                      mochi_runtime_sha256=current['opennr/MochizukiNrRuntime.dll']['sha256'])

        for name in ('opennr/dlssnr-amd.ini', 'opennr/OptiScaler.ini'):
            require(current[name] == old[name], 'packaged settings changed: ' + name)
        flip = re.findall(r'^\s*XeFGFlipQueue\s*=\s*([^;#\r\n]+)', paths['opennr/OptiScaler.ini'].read_text(), re.M | re.I)
        require(flip and all(value.strip().casefold() == 'off' for value in flip), 'XeFGFlipQueue is not off')
        REPORT.update(settings_bit_identical=True, xefg_flip_queue='off')

        abi = {}
        for name in sorted(BINARIES):
            before, after = pe(old_bytes(name)), pe(paths[name].read_bytes())
            require(before == after, 'PE architecture or export ABI changed: ' + name)
            require(after['dll'] and after['export_count'] > 0 and after['machine'] == ('AMD64' if name == 'opennr/OptiScaler.dll' else 'I386'), 'incorrect DLL role/architecture: ' + name)
            abi[name] = {**after, 'sha256': current[name]['sha256'], 'bytes': current[name]['bytes'], 'exports_match_baseline': True}
        REPORT['pe_abi'] = abi

        build = json.loads((ROOT / 'evidence/build-core-result.json').read_text())
        require(build['source_revision'] == BINARY_REV, 'core build receipt revision differs')
        require(current['opennr/OptiScaler.dll'] == {key: build[key] for key in ('sha256', 'bytes')}, 'core build artifact differs from package')
        require(sha(Path(build['file'])) == build['sha256'], 'core build artifact no longer matches its receipt')
        for name in ('dxgi', 'd3d9', 'opengl32'):
            artifact = Path('/dev/shm/lemmylevni141/build-x86') / (name + '.dll')
            require(current['opennr/x86/' + name + '.dll'] == {'sha256': sha(artifact), 'bytes': artifact.stat().st_size}, 'x86 build artifact differs from package: ' + name)
        x86_build_path = Path('/dev/shm/lemmylevni141/build-x86/build-result.json')
        x86_build = json.loads(x86_build_path.read_text())
        require(x86_build['source_revision'] == BINARY_REV and x86_build['delivery_source_revision'] == revision,
                'x86 build receipt revision differs')
        require(len(x86_build['binaries']) == 3 and {row['name'] for row in x86_build['binaries']} ==
                {'dxgi.dll', 'd3d9.dll', 'opengl32.dll'}, 'x86 build receipt artifact set differs')
        require(x86_build['build_script_sha256'] == sha(x86_build_path.parent / 'build.sh'), 'x86 build script receipt mismatch')
        for row in x86_build['binaries']:
            name = 'opennr/x86/' + row['name']
            require(current[name] == {key: row[key] for key in ('sha256', 'bytes')}, 'x86 receipt payload mismatch: ' + name)
            require(row['source_revision'] == BINARY_REV and row['rebuilt'] and not row['inherited_pinned_binary'], 'x86 receipt provenance mismatch')
            exports = abi[name]['exports']
            export_text = ''.join(f"{entry['ordinal']}\t{export_name}\n" for entry in exports
                                  for export_name in (entry['names'] or ['']))
            require(row['architecture'] == 'x86' and row['machine'] == 0x14c and row['is_dll'] and
                    row['exports_sha256'] == digest(export_text.encode()), 'x86 receipt PE ABI mismatch')
            for kind, log in row['logs'].items():
                path = x86_build_path.parent / (Path(row['name']).stem + '-' + kind + '.log')
                require(log == {'sha256': sha(path), 'bytes': path.stat().st_size}, 'x86 build log receipt mismatch: ' + str(path))

        helper_build_path = Path('/dev/shm/lemmylevni141/host-build/build-result.json')
        helper_build = json.loads(helper_build_path.read_text())
        helper_revision = helper_build['source_revision']
        helper_inputs = ['tools/dx9-x86/host.cpp', 'tools/dx9-x86/dx9_wire.h', 'tools/build-dx9-host-cross.py']
        require(helper_build['passed'] is True and helper_build['cross_compiled'] is True and
                helper_build['source_unchanged'] is True and helper_build['architecture'] == 'x64', 'helper rebuild did not pass')
        require(re.fullmatch('[0-9a-f]{40}', helper_revision) and helper_revision != BASE_REV,
                'helper must have a current actual build revision')
        require(not git('diff', '--name-only', helper_revision, revision, '--', *helper_inputs), 'helper inputs changed after build')
        require(set(helper_build['source_sha256']) == set(helper_inputs[:2]), 'helper source receipt input set differs')
        for name, checksum in helper_build['source_sha256'].items():
            require(sha(SOURCE / name) == checksum and sha(helper_build_path.parent / 'source' / name) == checksum,
                    'helper compiled source receipt mismatch: ' + name)
        require(helper_build['build_script_sha256'] == sha(SOURCE / helper_inputs[2]), 'helper build script receipt mismatch')
        require([row['kind'] for row in helper_build['commands']] == ['compile', 'link'] and
                all(row['exit_code'] == 0 for row in helper_build['commands']), 'helper compile/link did not succeed')
        helper_artifact = helper_build_path.parent / 'OptiScalerDx9Host.exe'
        require(current[HELPER] == {key: helper_build[key] for key in ('sha256', 'bytes')} ==
                {'sha256': sha(helper_artifact), 'bytes': helper_artifact.stat().st_size}, 'helper artifact differs from actual build receipt')
        helper_pe = pe(paths[HELPER].read_bytes())
        require(helper_pe == pe(old_bytes(HELPER)) and helper_pe['machine'] == 'AMD64' and not helper_pe['dll'],
                'rebuilt helper architecture/role/export ABI changed')
        REPORT['helper_rebuild'] = {'source_revision': helper_revision, 'receipt_sha256': sha(helper_build_path),
                                   **current[HELPER], 'baseline_bytes_identical': current[HELPER] == old[HELPER],
                                   'compiled_source_hashes_verified': True, 'architecture': 'x64', 'is_dll': False}

        documents = {}
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
            metadata = json.loads(paths[name].read_text())
            baseline_metadata = json.loads(old_bytes(name))
            require(metadata['product_version'] == '1.4.1' and metadata['source_revision'] == revision, 'release identity mismatch: ' + name)
            require(metadata['binary_source_revision'] == BINARY_REV, 'new binary source revision mismatch: ' + name)
            require(metadata['mochi_runtime_source_revision'] == BASE_REV, 'unchanged Mochizuki runtime relabelled: ' + name)
            require(metadata['host_sha256'] == current['opennr/OptiScaler.dll']['sha256'], 'core metadata hash mismatch: ' + name)
            require(metadata['mochi_runtime_sha256'] == current['opennr/MochizukiNrRuntime.dll']['sha256'], 'runtime metadata hash mismatch: ' + name)
            inherited_labels = {'source_revision': BASE_REV, 'inherited_pinned_binary': True, 'rebuilt': False,
                                'inherited_from_release': '1.4.0', 'runtime_tested': False}
            require(metadata['mochi_build'] == {**baseline_metadata['mochi_build'], **inherited_labels, 'source_commit': BASE_REV},
                    'inherited Mochizuki build receipt altered: ' + name)
            require(metadata['nr_replay_build'] == {**baseline_metadata['nr_replay_build'], **inherited_labels},
                    'inherited replay build receipt altered: ' + name)
            helper = metadata['helper_host']
            require(helper['source_revision'] == helper_revision and helper['build'] ==
                    {**helper_build, 'inherited_pinned_binary': False, 'rebuilt': True}, 'actual helper build receipt differs: ' + name)
            require(not helper['inherited_pinned_binary'] and helper['rebuilt'], 'rebuilt helper provenance flags differ')
            require(helper['effective_source_identity'] == {'source_revision': helper_revision, 'delivery_source_revision': revision,
                    'checked_paths': helper_inputs, 'production_inputs_unchanged': True,
                    'source_hashes_verified': helper_build['source_sha256']}, 'helper source identity does not match actual compiled inputs')
            require(current[helper['source']] == {'sha256': helper['sha256'], 'bytes': helper['bytes']}, 'helper payload mismatch')
            require(helper == components['bridges']['helper_host'], 'helper metadata differs between catalogues')
            require(metadata['optiscaler_build'] == {**build, 'file': 'opennr/OptiScaler.dll', 'rebuilt': True,
                    'inherited_pinned_binary': False, 'runtime_tested': False}, 'new core receipt differs: ' + name)
            require(metadata['x86_build'] == x86_build, 'x86 embedded build receipt differs: ' + name)
            require(len(metadata['x86_transport']) == 4, 'transport receipt count differs')
            for row in metadata['x86_transport']:
                require(current[row['path']] == {key: row[key] for key in ('sha256', 'bytes')}, 'transport receipt payload mismatch')
                expected_revision = helper_revision if row['path'].endswith('.exe') else BINARY_REV
                require(row['source_revision'] == expected_revision, 'transport source revision mislabelled: ' + row['path'])
                require(row['rebuilt'] is True and row['inherited_pinned_binary'] is False, 'transport build provenance flags differ')
            require(metadata['runtime_rows'] == 1132 and metadata['mfg_unlocker_version'] == '1.7.0.1145', 'runtime count or MFG version changed')
            for flag in ('windows_gpu_verified', 'fps_gain_verified', 'model_weights_included'):
                require(metadata[flag] is False, 'unsupported delivery claim: ' + flag)
            documents[name] = metadata
        require(documents['BUILD-INFO.json'] == documents['installer/h024/payload.json'], 'top-level and installer payload receipts differ')
        REPORT['receipt_provenance_verified'] = True

    # Manifest consistency alone does not prove installer acceptance. Its real
    # transport gate also pins proxy bytes and validates helper provenance.
    layout_path = paths['installer/h024/layout.ps1']
    layout = layout_path.read_text(encoding='utf-8-sig')
    transport = layout.split('function Assert-H024Transport(', 1)[1].split('\nfunction ', 1)[0]
    pin_match = re.search(r'\$pins\s*=\s*@\{([^}]+)\}', transport)
    require(pin_match is not None, 'cannot locate actual installer transport pins')
    pairs = re.findall(r"'([^']+)'\s*=\s*'([0-9a-f]{64})'", pin_match.group(1))
    pins = dict(pairs)
    require(len(pairs) == 3 and set(pins) == {'dxgi.dll', 'd3d9.dll', 'opengl32.dll'}, 'unexpected installer transport pin set')
    require(all(current['opennr/x86/' + name]['sha256'] == checksum for name, checksum in pins.items()),
            'production installer pins do not match packaged proxy bytes')
    REPORT['production_transport_pins'] = pins
    pwsh = Path('/workspace/scratch/8de66858c43f/work136/toolchain/pwsh-7.4.6/pwsh')
    runner = ROOT / 'verify-package-transport141.ps1'
    gate_records = []
    for kind, transaction in [('package', paths['installer/h024/transaction.ps1']),
                              ('source', SOURCE / 'packaging/h024/overlay/installer/h024/transaction.ps1')]:
        command = [str(pwsh), '-NoLogo', '-NoProfile', '-NonInteractive', '-File', str(runner),
                   '-Package', str(PACKAGE), '-Transaction', str(transaction)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60,
                                env={**os.environ, 'POWERSHELL_TELEMETRY_OPTOUT': '1', 'POWERSHELL_UPDATECHECK': 'Off'})
        log = ROOT / 'evidence' / ('package-transport-' + kind + '.log')
        log.write_text(result.stdout + result.stderr)
        cases = json.loads(result.stdout) if result.stdout.strip().startswith('[') else []
        gate_records.append({'kind': kind, 'command': command, 'exit_code': result.returncode,
                             'cases': cases, 'log_sha256': sha(log)})
    REPORT['actual_installer_transport_gates'] = gate_records
    require(all(row['exit_code'] == 0 and len(row['cases']) == 3 and
                {case['api'] for case in row['cases']} == {'dx9', 'dxgi', 'opengl'} and
                all(case['passed'] is True for case in row['cases']) for row in gate_records),
            'actual source/package Assert-H024Transport rejected the assembled payload')

    model_names = {'nvngx_dlssnr.dll', 'dlssnr.bin', 'dlssnr-small.bin', 'dlssnr-int4.bin'}
    require(not any(PurePosixPath(name).name.casefold() in model_names for name in paths), 'unexpected bundled model weights')
    for relative, path in ((path.relative_to(SOURCE / 'packaging/h024/overlay').as_posix(), path)
                           for path in (SOURCE / 'packaging/h024/overlay').rglob('*') if path.is_file()):
        if relative in paths and relative not in {'installer/critical-files.txt', 'installer/runtime-files.txt', 'installer/components.json', 'installer/h024/payload.json'}:
            require(sha(path) == current[relative]['sha256'], 'installer overlay differs from source: ' + relative)
    for path in (SOURCE / 'tools/nr-replay').iterdir():
        if path.is_file():
            name = 'Teshis/NR-Tekrar/' + path.name
            require(name in current and sha(path) == current[name]['sha256'], 'replay script differs from source: ' + name)

    collector = json.loads((ROOT / 'collector/results.json').read_text())
    suites = collector['suites']
    skipped = [row for row in suites if row['status'] != 'passed']
    require(len(suites) == 82 and len(skipped) == 1 and skipped[0]['name'] == 'renodx-sdr-software-vulkan' and
            skipped[0]['status'] == 'passed_with_skips' and skipped[0]['skipped_methods'] == 1 and skipped[0]['exit_code'] == 0,
            'collector does not report the expected 81 passing groups and one known skip group')
    require(collector['source_revision'] == BINARY_REV and collector['source_unchanged'] and collector['shader_input_unchanged'] and
            collector['executed_checks_passed'] and not collector['all_requested_checks_executed'], 'collector source/integrity result invalid')
    require(collector['fast_single_shader_check'] == 'pinned_rebuild', 'Method4 shader build was not pinned')
    shader_records = {}
    for folder, key in (('renodx', 'shader_input_sha256'), ('runtime', 'runtime_shader_input_sha256')):
        prefix = 'dlssnr-amd/shaders/' + folder + '/'
        rows = {PurePosixPath(target).name: current[name]['sha256'] for target, _, name in new_rows
                if target.startswith(prefix) and '/' not in target[len(prefix):] and target.endswith('.spv')}
        tested = collector[key]
        require(set(tested) <= set(rows) and all(rows[name] == checksum for name, checksum in tested.items()),
                'tested ' + folder + ' shaders differ from assembled target payload')
        if folder == 'renodx':
            require(set(tested) == set(rows), 'RenoDX tested view differs from full stage shader set')
        else:
            # The collected Fast view contains the 21 files in the runtime source
            # folder. Six other mapped adapters are baseline assets and were not
            # part of that shader execution claim; their hashes were checked above.
            untested = {name: checksum for name, checksum in rows.items() if name not in tested}
            require(len(tested) == 21 and set(untested) == {'cascade_blur.spv', 'runtime_blit.spv', 'runtime_dehalo.spv',
                    'runtime_depth.spv', 'runtime_predict_apply.spv', 'runtime_predict_gain.spv'},
                    'unexpected untested runtime shader set')
            REPORT['additional_baseline_identical_runtime_shaders_not_in_tested_view'] = untested
        shader_records[folder] = tested
    require(len(shader_records['renodx']) == 20, 'RenoDX shader target count changed')
    REPORT.update(collector={'source_revision': BINARY_REV, 'groups': 82, 'passed': 81, 'passed_with_skips': 1,
                             'known_skip': skipped[0]['skip_reason'], 'results_sha256': sha(ROOT / 'collector/results.json')},
                  tested_shader_hashes_match_package=shader_records)
    require(git('rev-parse', 'HEAD') == revision and not git('status', '--porcelain=v1', '-uno'), 'source changed during verification')
    require(set(paths) == {path.relative_to(PACKAGE).as_posix() for path in PACKAGE.rglob('*') if path.is_file()}, 'package file set changed during verification')
    for name, path in paths.items():
        require((path.stat().st_size, path.stat().st_mtime_ns) == stamps[name], 'package changed during verification: ' + name)
    REPORT.update(package_unchanged_during_verification=True, passed=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        REPORT['error'] = str(error)
    REPORT['finished_utc'] = datetime.now(timezone.utc).isoformat()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(REPORT, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: value for key, value in REPORT.items()
                      if key not in ('pe_abi', 'tested_shader_hashes_match_package')}, ensure_ascii=False, indent=2))
    sys.exit(0 if REPORT['passed'] else 1)
