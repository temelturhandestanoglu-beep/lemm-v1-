#!/usr/bin/env python3
"""Assemble and verify the complete HF7-Full installer from the sealed R5 release."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PREFIX = 'Lemmylevni-1.1-Base-R5-HF7-Tam'
RELEASE = 'base-r5-hf7-full'
R5 = '7cb87d4125354a22355b99505aa9195dd85d0245'
HF4 = '06222f809475575e7edabd990bdbf56f089eaabc'
R5_ARCHIVE = {'bytes': 615335096, 'sha256': '749b8a6cf39e2b311c536e0f2e1119adf8371012e45fcf001c7c696415ec56d6'}
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'
RESEAL = {MANIFEST, CRITICAL, 'installer/runtime-files.txt'}
R5_SEAL = {MANIFEST: '43b80630a0e6e34b8c1ea71a46cf61bb6b9ab899a7ff85bb780826f8b5b73b14',
           CRITICAL: '34b3cf4a334f3ccdd5ebc919c5e516dd3bf22be246e32144cf3e07151f784694'}
CATALOG = 'installer/components.json'
PAYLOAD = 'installer/h024/payload.json'
LAYOUT = 'installer/h024/layout.ps1'
CORE = 'opennr/OptiScaler.dll'
HOST = 'opennr/x86/OptiScalerDx9Host.exe'
DXGI = 'opennr/x86/dxgi.dll'
NR = 'opennr/MochizukiNrRuntime.dll'
NATIVE = 'opennr/MochizukiNative.dll'
PROBE = 'opennr/nr_present_probe.exe'
REBUILT = {'core': CORE, 'host': HOST, 'dxgi': DXGI, 'native': NATIVE}
SCRIPTS = {'core': 'packaging/h025/rebuild/build-optiscaler-cross.py',
           'host': 'tools/build-dx9-host-cross.py', 'dxgi': 'tools/build-dxgi-proxy-cross.py',
           'native': 'tools/build-mochizuki-native-cross.py'}
ABI = {'core': '6c8f4fa0cf105b9f3a7a4cae1915de636f8311ee084e0dc36644adcc545ac28d',
       'host': hashlib.sha256(b'').hexdigest(),
       'dxgi': '45f3118acc808626ee8136899eb4be274b1e31671b25ba68b6395cdc0d70a55e',
       'native': 'bf266862a86e00d9701ddeb721a401a6481eca3a631b47360c1bb2ab7d0559a5'}
DXGI_STDCALL = ['__CreateDXGIFactory@8', '__CreateDXGIFactory1@8', '__CreateDXGIFactory2@12',
                '__OptiScalerX86Status@4']
HF7_CORE_IMPORT_MODULES = '8b4010243c0b9b7b3520171c617706860dc5eca910528d09cd1c034a063cdbec'
HF4_NR = {'bytes': 2776064, 'sha256': '2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154',
          'architecture': 'x64', 'exports_sha256': '0ee28ec2cc98dfb92213fd81d5325d6af199d7920968b674c377975a216bffc2'}
HF4_REPORT_SHA = '25d0a95c5c13bacfceb77c58b6d52677870ba6b9d1a76594f8d6f8ace0c477d2'
HF4_SOURCES_SHA = '03ad57bab6c0fb2cad2faadfe14e84c0c92c7bb5b85e84accc7d33df38b11ddd'
EVIDENCE = 'evidence/hf7full/'
PRESERVED = EVIDENCE + 'r5-preservation.json'
SOURCE = EVIDENCE + 'source-manifest.json'
BUILD_EVIDENCE = {role: EVIDENCE + role + '-build.json' for role in (*REBUILT, 'nr')}
CPU_EVIDENCE = EVIDENCE + 'cpu-results.json'
PE_EVIDENCE = EVIDENCE + 'core-pe-version.json'
NR_SOURCES = EVIDENCE + 'hf4-nr-source-files.json'
NATIVE_SOURCES = EVIDENCE + 'native-source-files.json'
RECOVERY = 'SOURCE-RECOVERY.md'
R5_RECOVERY = EVIDENCE + 'r5-source-recovery.md'
SOURCE_BUNDLE = 'Mochi-R5-HF7-Tam-Kaynak-ve-Kanit.zip'
DIAGNOSTICS = ('tools/read-fault-evidence.py', 'tools/fault-evidence-schema-v1.json',
               'docs/diagnostics/FAULT-EVIDENCE.md')
CHANGED = RESEAL | set(REBUILT.values()) | {NR, CATALOG, PAYLOAD, LAYOUT, 'BUILD-INFO.json',
           'SOURCE_REVISION.txt', 'TEST-SONUCLARI.json', 'OKU-BENI.md', 'KULLANIM.md', RECOVERY}
ADDED = {PRESERVED, SOURCE, CPU_EVIDENCE, PE_EVIDENCE, NR_SOURCES, NATIVE_SOURCES, R5_RECOVERY,
         *BUILD_EVIDENCE.values(), *DIAGNOSTICS}
DOC_NOTE = (f'\n\n## Lemmylevni 1.1 Base R5 HF7-Full\n\n'
            'Bu tam paket ile temiz kurulum yapabilir veya mevcut kurulumu yükseltebilirsiniz. '
            'Arşivi oyun klasörünün dışında açın. Oyun kapalıyken `KUR.bat` dosyasını çalıştırın '
            've oyunun gerçek EXE dosyasını seçin. Yükseltmede aynı EXE dosyasını seçin. '
            '`GERI-AL.bat` önceki kurulumu geri yükler. `KALDIR.bat` kurucunun yönettiği '
            'dosyaları kaldırır. Daha önce oyun klasörüne elle yama uyguladıysanız '
            'mevcut kurulumun yedeğini saklayın.\n\n'
            '`TEST-SONUCLARI.json` bu paketin kaynak ve CPU kanıtını belirtir. '
            '`SOURCE-RECOVERY.md` tam sürümün kaynak zincirini açıklar. '
            'R5 belgeleri önceki tabanın sonuçlarını içerir.\n\n'
            'LMVD tanı dosyasını çevrimdışı çözmek için paket kökünde '
            '`python tools/read-fault-evidence.py yakalama.lmvd --out tani` çalıştırın. '
            'JSON sözlüğü betiğin yanında kalmalıdır. Kullanım ve kayıt anlamları '
            '`docs/diagnostics/FAULT-EVIDENCE.md` dosyasındadır.\n\n'
            'DX9 ve OpenGL, R5 ile gelen doğrulanmış eski x86 proxy’lerini kullanır. '
            'Bu proxy’ler güncel x64 yardımcıya isteğe bağlı ilerleme haritası argümanını vermez.\n')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def recovery_doc(revision, tree):
    return f'''# Lemmylevni 1.1 Base R5 HF7 Tam kaynak kurtarması

Bu paketin ürün commit’i `{revision}`, Git ağacı `{tree}`.
`SOURCE_REVISION.txt` ve `{SOURCE}` güncel kaynağı bağlar.
Güncel çekirdek, x64 yardımcı, x86 DXGI ve native Mochi derleme kayıtları
sırasıyla `{BUILD_EVIDENCE['core']}`, `{BUILD_EVIDENCE['host']}`,
`{BUILD_EVIDENCE['dxgi']}` ve `{BUILD_EVIDENCE['native']}`.
HF4 Mochizuki NR çalışma zamanı kendi `{HF4}` kaynak commit’i ve
`{BUILD_EVIDENCE['nr']}` kaydıyla korunur. `{NR_SOURCES}` derlemeye bağlı
dosya SHA-256 değerlerini taşır. R5 Present probu ve RC2 kökenli DX9/OpenGL
proxy’lerinin ayrı kaynak ve ikili kimlikleri `BUILD-INFO.json` içindeki
`payload_roles` bölümündedir.

1. R5’in tam `{R5}` kaynak ağacını, önceki teslimin R5 kurtarma
   checkpoint’iyle yeniden kurun. R5’in özgün kurtarma belgesi kopyası
   `{R5_RECOVERY}` altında tarihsel girdi olarak saklanır.
2. Ayrı `{SOURCE_BUNDLE}` arşivindeki güncel manifesti ve artımlı Git
   bundle SHA-256 değerini doğrulayın. Bundle, R5 commit’inden bu paketin
   tam ürün commit’ine giden kaynak geçmişini taşır.
3. Kurtarma yardımcısını kullanarak yeni bir çıktı dizininde son commit ve
   Git ağacını doğrulayın. Ürün manifesti `{SOURCE}` ile eşleşmelidir.

`evidence/1.1/` önceki R5 tabanının tarihsel kanıtıdır. Bu paketin güncel CPU,
PE ve derleme kayıtları `{EVIDENCE}` altındadır.
'''


def load(name, path):
    spec = importlib.util.spec_from_file_location('hf7full_' + name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


seal = load('seal', REPO / 'packaging/v164/build.py')
seal.VERSION = '1.1'
source = load('source', REPO / 'packaging/h025/rebuild/source_identity.py')
sha = seal.sha
read = seal.read
file_identity = seal.common.file_identity


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args], text=True).strip()


def frozen_source(revision):
    require(re.fullmatch('[a-f0-9]{40}', revision) and git('rev-parse', 'HEAD') == revision,
            'Exact HF7-Full commit required')
    require(not git('status', '--porcelain', '--untracked-files=all'), 'The source checkout is dirty')
    snap = source.source_snapshot(REPO)
    require(snap['revision'] == revision, 'Source snapshot revision differs')
    return snap, git('rev-parse', 'HEAD^{tree}')


def archive_identity(path):
    require(path.is_file() and not path.is_symlink(), 'Archive must be a regular file')
    return {'bytes': path.stat().st_size, 'sha256': sha(path)}


def inventory(stage, manifest):
    return {**{row['path']: row for row in manifest['files']},
            **{name: {'bytes': (stage / name).stat().st_size, 'sha256': sha(stage / name)}
               for name in (MANIFEST, CRITICAL)}}


def verify_zip(archive, files, prefix=PREFIX):
    result = archive_identity(archive)
    expected = {f'{prefix}/{name}': record for name, record in files.items()}
    with zipfile.ZipFile(archive) as handle:
        members = handle.infolist()
        require(len(members) == len(expected) and {row.filename for row in members} == set(expected),
                'ZIP inventory differs')
        for row in members:
            record = expected[row.filename]
            require(not row.is_dir() and not stat.S_ISLNK(row.external_attr >> 16)
                    and row.file_size == record['bytes'], 'ZIP member size or type differs: ' + row.filename)
            with handle.open(row) as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            require(digest == record['sha256'], 'ZIP member hash differs: ' + row.filename)
    return dict(**result, files=len(files), all_member_crc_and_sha256_verified=True)


def make_zip(stage, archive, files):
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as handle:
        for name in sorted(files):
            handle.write(stage / name, f'{PREFIX}/{name}')


def verify_base(base, base_zip):
    require(base.is_dir() and not base.is_symlink(), 'Use the extracted R5 package directory')
    require(archive_identity(base_zip) == R5_ARCHIVE, 'R5 archive differs from the published pin')
    for name, digest in R5_SEAL.items():
        require(sha(base / name) == digest, 'R5 seal differs: ' + name)
    manifest = seal.verify_seal(base)
    files = inventory(base, manifest)
    require(manifest['release_build'] == 'base-r5' and manifest['source_revision'] == R5
            and len(files) == 4036, 'R5 payload identity differs')
    verify_zip(base_zip, files, 'Lemmylevni-1.1-Base-R5')
    return manifest, files


def stage_files(base, stage, names, changed):
    same_volume = base.stat().st_dev == stage.stat().st_dev
    for name in sorted(names):
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if same_volume and name not in changed:
            os.link(base / name, target)
        else:
            shutil.copyfile(base / name, target)


def preservation(old, new, allowed_changes, expected_additions):
    require(set(new) - set(old) == expected_additions and set(old) <= set(new), 'R5 file inventory changed')
    changed, protected = {}, {}
    for name, before in old.items():
        after = new[name]['sha256']
        if after == before['sha256']:
            protected[name] = after
        else:
            require(name in allowed_changes, 'R5 member changed outside the allowlist: ' + name)
            changed[name] = {'before': before['sha256'], 'after': after}
    return {'protected': protected, 'changed': changed}


def release_preservation(old, new):
    result = preservation({name: row for name, row in old.items() if name not in RESEAL},
                          {name: row for name, row in new.items() if name not in RESEAL}, CHANGED, ADDED)
    return dict(schema=1, r5_revision=R5, r5_archive=R5_ARCHIVE,
                resealed={name: old[name]['sha256'] for name in sorted(RESEAL)}, **result)


def core_unit_count():
    project = ET.parse(REPO / 'OptiScaler/OptiScaler.vcxproj')
    node = '{http://schemas.microsoft.com/developer/msbuild/2003}'
    entries = project.findall(f'{node}ItemGroup/{node}ClCompile')
    return sum(Path(name.replace('\\', '/')).name != 'pch.cpp'
               for entry in entries for name in entry.attrib['Include'].split(';') if name and '%(' not in name)


def validate_build(role, path, report, snap, transports):
    actual = file_identity(path)
    require(actual['architecture'] == ('x86' if role == 'dxgi' else 'x64')
            and actual['exports_sha256'] == ABI[role], 'Wrong PE architecture or export ABI: ' + role)
    require(report.get('source_revision') == snap['revision'] and report.get('build_script_sha256') == snap['files'][SCRIPTS[role]]
            and all(report.get(k) is True for k in ('passed', 'source_matches_revision', 'source_unchanged'))
            and all(report.get(k) == actual[k] for k in ('bytes', 'sha256')), 'Build provenance differs: ' + role)
    if role == 'core':
        digest = source.snapshot_digest(snap)
        require(report.get('full_clean_build') is True and report.get('controlled_incremental_rebuild') is None
                and report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == digest
                and report.get('source_file_count') == len(snap['files'])
                and report.get('compiled_translation_units') == core_unit_count() >= 284
                and all(report.get(k, {}).get('passed') is True
                        for k in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders')),
                'Core clean build, source inventory or shader verification differs')
    elif role == 'native':
        digest = source.snapshot_digest(snap)
        require(all(report.get(k) is True for k in ('full_clean_build', 'release_evidence', 'source_built_native_routes'))
                and report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == digest
                and report.get('source_file_count') == len(snap['files'])
                and report.get('compiled_translation_units') == 42, 'Native clean build or release inventory differs')
        verifier = load('native_recipe', REPO / 'packaging/v110/build.py')
        verifier.validate_recipe(report, 'native')
    else:
        expected = transports[role]
        require(report.get('cross_compiled') is True and report.get('architecture') == actual['architecture']
                and report.get('source_sha256') == report.get('source_sha256_after') == expected
                and all(snap['files'].get(k) == digest for k, digest in expected.items()),
                'Transport source inventory differs: ' + role)
        if role == 'dxgi':
            require(report.get('proxy_kind') == 'dxgi' and report.get('stdcall_symbols_verified') == DXGI_STDCALL
                    and report.get('working_tree_explicitly_allowed') is False
                    and report.get('source_differences_from_revision') == [], 'DXGI build roles differ')
    return actual


def validate_nr(path, report):
    require(file_identity(path) == HF4_NR and report.get('source_revision') == HF4
            and report.get('sha256') == HF4_NR['sha256'] and report.get('bytes') == HF4_NR['bytes']
            and report.get('compiled_translation_units') == 7
            and all(report.get(k) is True for k in ('passed', 'source_matches_revision', 'source_unchanged', 'full_clean_build')),
            'HF4 runtime identity differs')


def verify_nr_sources(path, report, snapshot):
    require(sha(path) == report.get('runtime_source_manifest_sha256') == HF4_SOURCES_SHA,
            'HF4 runtime source manifest identity differs')
    sources = read(path)
    require(len(sources) == report.get('runtime_source_file_count') == 124
            and all(snapshot['files'].get(name) == digest for name, digest in sources.items()),
            'HF4 runtime source inputs differ from the frozen checkout')


def verify_native_sources(path, report, snapshot):
    require(report.get('runtime_source_manifest_file') == 'source-files.json'
            and sha(path) == report.get('runtime_source_manifest_sha256'), 'Native source manifest identity differs')
    sources = read(path)
    require(len(sources) == report.get('runtime_source_file_count') and len(sources) >= 42
            and all(snapshot['files'].get(name) == digest for name, digest in sources.items())
            and set(report['compiled_source_files']) <= sources.keys(), 'Native build inputs differ from the checkout')


def verify_diagnostics(stage, snapshot):
    files = {}
    for name in DIAGNOSTICS:
        digest = snapshot['files'].get(name)
        require(digest is not None and sha(stage / name) == sha(REPO / name) == digest,
                'Diagnostics source bytes differ: ' + name)
        files[name] = digest
    return files


def core_import_modules(path, readobj):
    output = subprocess.check_output([str(readobj), '--coff-imports', str(path)], text=True)
    modules = sorted({(kind, name.casefold())
                      for kind, name in re.findall(r'(?m)^(Import|DelayImport) \{\n\s+Name: ([^\r\n]+)', output)})
    digest = hashlib.sha256(''.join(f'{kind}\t{name}\n' for kind, name in modules).encode()).hexdigest()
    require(digest == HF7_CORE_IMPORT_MODULES, 'Core direct/delay import-module sets differ from HF7')
    return {'import_module_count': len(modules), 'import_modules_sha256': digest}


def pe_version(path, readobj):
    dump = subprocess.check_output([str(readobj), '--coff-resources', str(path)], text=True)
    require(re.findall(r'Type: (\S+) \(ID (\d+)\)', dump) == [('VERSIONINFO', '16')], 'PE version resource differs')
    blocks = re.findall(r'(?ms)^\s*Data \(\n(.*?)^\s*\)', dump)
    require(len(blocks) == 1, 'PE version resource data missing or ambiguous')
    data = bytearray()
    for line in blocks[0].splitlines():
        match = re.fullmatch(r'\s*([0-9A-Fa-f]+):\s+([0-9A-Fa-f ]+)\s+\|.*\|', line)
        require(match and int(match[1], 16) == len(data), 'Invalid PE resource dump row')
        data.extend(bytes.fromhex(match[2]))
    key = 'VS_VERSION_INFO\0'.encode('utf-16le')
    offset = (6 + len(key) + 3) & ~3
    require(len(data) >= offset + 52 and data[:6] == struct.pack('<HHH', len(data), 52, 0)
            and data[6:6 + len(key)] == key, 'Invalid VS_VERSION_INFO')
    signature, struct_version, file_hi, file_lo, product_hi, product_lo, _, _, _, file_type, _, _, _ = \
        struct.unpack_from('<13I', data, offset)
    require((signature, struct_version, file_type) == (0xfeef04bd, 0x10000, 2)
            and (file_hi, file_lo, product_hi, product_lo) == (10 << 16, 1, (1 << 16) | 1, 7),
            'Expected HF7-Full product PE version 1.1.0.7 and file version 10.0.0.1')
    return {'sha256': sha(path), 'file_version': [10, 0, 0, 1], 'product_version': [1, 1, 0, 7],
            **core_import_modules(path, readobj)}


def verify_cpu(cpu, snapshot, directory=None):
    import yaml

    workflow = '.github/workflows/birim-testleri.yml'
    digest = source.snapshot_digest(snapshot)
    steps = [step for step in yaml.safe_load((REPO / workflow).read_text())['jobs']['test']['steps'] if 'run' in step]
    require(cpu.get('passed') is True and cpu.get('source_unchanged') is True
            and cpu.get('source_commit') == snapshot['revision']
            and cpu.get('source_manifest_sha256') == cpu.get('source_manifest_sha256_after') == digest
            and cpu.get('workflow_sha256') == snapshot['files'][workflow]
            and len(cpu.get('steps', [])) == len(steps) >= 52, 'Full current CPU workflow evidence differs')
    for index, (row, step) in enumerate(zip(cpu['steps'], steps), 1):
        script = f'{index:02d}.sh'
        log = f'{index:02d}.log'
        require(row['index'] == index and row['name'] == step['name'] and row['exit'] == 0
                and row['script'] == script and row['log'] == log
                and row['script_sha256'] == hashlib.sha256(step['run'].encode()).hexdigest()
                and re.fullmatch('[0-9a-f]{64}', row['log_sha256']), 'CPU group evidence differs: ' + step['name'])
        if directory is not None:
            require(sha(directory / script) == row['script_sha256'] and sha(directory / log) == row['log_sha256'],
                    'CPU group output differs: ' + step['name'])


def transport_sources():
    host = load('host_sources', REPO / SCRIPTS['host'])
    dxgi = load('dxgi_sources', REPO / SCRIPTS['dxgi'])
    return {'host': host.local_sources(REPO), 'dxgi': dxgi.source_hashes(REPO, 'dxgi')}


def release_metadata(base, old_files, snapshot, tree, reports, identities, pe, cpu):
    revision = snapshot['revision']
    catalog = read(base / CATALOG)
    info = read(base / 'BUILD-INFO.json')
    catalog['source_revision'] = revision
    for component in catalog['components']:
        for row in component['files']:
            if row['source'] in identities:
                row.update(identities[row['source']])
        if component['id'] == 'mochi':
            component['runtime_build'] = reports['nr']
            component['native_build'] = reports['native']
        if component['id'] == 'bridges':
            component['version'] = '1.1'
            for role, key in (('host', 'helper_host'), ('dxgi', 'dxgi_proxy')):
                relative = REBUILT[role]
                row, = [row for row in component['files'] if row['source'] == relative]
                record = dict(path=row['path'], source=relative, version='1.1', source_revision=revision,
                              rebuilt=True, inherited_pinned_binary=False, build=reports[role], **identities[relative])
                component[key] = record
                if role == 'host':
                    info['helper_host'] = copy.deepcopy(record)
                transport, = [row for row in info['x86_transport'] if row['path'] == relative]
                transport.update(identities[relative], source_revision=revision, rebuilt=True,
                                 inherited_pinned_binary=False, build=reports[role])
                transport.pop('inherited_from_package_sha256', None)
    original_bridges = info['inherited_components'].pop('bridges')
    info['inherited_components']['d3d9_proxy'] = original_bridges
    info['inherited_components']['opengl32_proxy'] = copy.deepcopy(original_bridges)
    info['builds'].update(reports)
    role_records = {role: dict(path=name, source_revision=revision, rebuilt=True, **identities[name])
                    for role, name in REBUILT.items()}
    role_records['nr'] = dict(path=NR, source_revision=HF4, rebuilt=False, **HF4_NR)
    for role, name, built_at in (('present_probe', PROBE, R5),
                                 ('d3d9', 'opennr/x86/d3d9.dll', original_bridges['source_revision']),
                                 ('opengl32', 'opennr/x86/opengl32.dll', original_bridges['source_revision'])):
        role_records[role] = dict(**old_files[name], source_revision=built_at, rebuilt=False)
        if role in ('d3d9', 'opengl32'):
            role_records[role].update(current_transitive_sources_match=False,
                                      forwards_optional_host_progress_argument=False)
    info.update(source_revision=revision, binary_source_revision=revision, installer_source_revision=revision,
                source_tree=tree, source_ancestor=R5, installer_source_manifest_sha256=source.snapshot_digest(snapshot),
                release_build=RELEASE, release_channel=RELEASE, rebuilt_components=list(REBUILT),
                core_product_version=pe['product_version'], payload_roles=role_records,
                fault_evidence_tools={name: snapshot['files'][name] for name in DIAGNOSTICS},
                source_recovery_document=RECOVERY, source_recovery_archive=SOURCE_BUNDLE,
                host_sha256=identities[CORE]['sha256'], optiscaler_build=reports['core'],
                mochi_runtime_source_revision=HF4, mochi_runtime_sha256=HF4_NR['sha256'],
                mochi_build=reports['nr'], mochi_runtime_rebuilt=False, mochi_runtime_inherited_pinned_binary=True,
                mochi_native_build=reports['native'], mochi_native_sha256=identities[NATIVE]['sha256'],
                installer_validation='packaging/hf7full/run_installer.py', regression_evidence_directory=EVIDENCE.rstrip('/'),
                source_lineage='Lemmylevni 1.1 Base R5 HF7-Full', source_scope='Güncel HF7 çekirdeği ve eşleşen yardımcı dosyalarla tam kurulum; yeni F5 özelliği içermez',
                test_report_sha256=None,
                prior_delivery_identity=dict(source_revision=R5, archive=R5_ARCHIVE,
                                             manifest_sha256=R5_SEAL[MANIFEST], critical_sha256=R5_SEAL[CRITICAL]))
    tests = dict(schema=1, version='1.1', release_build=RELEASE, source_revision=revision,
                 source_tree=tree, compile_passed=True, cpu_workflow_passed=True,
                 cpu_workflow_steps=len(cpu['steps']), windows_executed=False, physical_gpu_executed=False,
                 game_executed=False, stability_guaranteed=False,
                 installer_evidence='Kurucu işlem kanıtı bu paketin mühür kimliğiyle ayrı yayımlanır.')
    return catalog, info, tests


def verify_stage(stage, base, base_manifest, old_files, snapshot, tree, readobj):
    manifest = seal.verify_seal(stage)
    files = inventory(stage, manifest)
    revision = snapshot['revision']
    require(manifest['source_revision'] == revision and manifest['release_build'] == RELEASE
            and manifest['package_kind'] == 'full-mochi-010-base', 'HF7-Full release identity differs')
    require([(row['destination'], row['source']) for row in manifest['runtime']]
            == [(row['destination'], row['source']) for row in base_manifest['runtime']], 'Runtime routes differ from R5')
    retained = {key: value for key, value in manifest.items() if key not in ('files', 'runtime', 'source_revision', 'release_build')}
    require(all(retained.get(key) == base_manifest[key] for key in retained)
            and set(manifest) == set(base_manifest), 'R5 manifest inheritance differs')
    receipt = release_preservation(old_files, files)
    require(read(stage / PRESERVED) == receipt, 'R5 preservation evidence differs')
    for name in ('OKU-BENI.md', 'KULLANIM.md'):
        require((stage / name).read_bytes() == (base / name).read_bytes() + DOC_NOTE.encode(),
                'HF7-Full installation instructions differ: ' + name)
    require((stage / RECOVERY).read_bytes() == recovery_doc(revision, tree).encode('utf-8')
            and sha(stage / R5_RECOVERY) == old_files[RECOVERY]['sha256'], 'Source recovery documents differ')
    verify_diagnostics(stage, snapshot)
    require(read(stage / SOURCE) == snapshot and (stage / 'SOURCE_REVISION.txt').read_text().strip() == revision,
            'Packaged source snapshot differs')
    reports = {role: read(stage / name) for role, name in BUILD_EVIDENCE.items()}
    transports = transport_sources()
    identities = {name: validate_build(role, stage / name, reports[role], snapshot, transports)
                  for role, name in REBUILT.items()}
    validate_nr(stage / NR, reports['nr'])
    require(sha(stage / BUILD_EVIDENCE['nr']) == HF4_REPORT_SHA, 'HF4 build report bytes differ')
    verify_nr_sources(stage / NR_SOURCES, reports['nr'], snapshot)
    verify_native_sources(stage / NATIVE_SOURCES, reports['native'], snapshot)
    identities[NR] = HF4_NR
    pe = pe_version(stage / CORE, readobj)
    require(read(stage / PE_EVIDENCE) == pe, 'Core PE version receipt differs')
    cpu = read(stage / CPU_EVIDENCE)
    verify_cpu(cpu, snapshot)
    catalog, info, tests = release_metadata(base, old_files, snapshot, tree, reports, identities, pe, cpu)
    info['test_report_sha256'] = sha(stage / 'TEST-SONUCLARI.json')
    require(read(stage / CATALOG) == catalog and read(stage / 'BUILD-INFO.json') == read(stage / PAYLOAD) == info
            and read(stage / 'TEST-SONUCLARI.json') == tests, 'Installer or build metadata differs')
    for component in catalog['components']:
        for row in component['files']:
            expected = files[row['source']]
            require(all(expected[key] == row[key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                    'Catalog refers to different payload bytes: ' + row['source'])
    pins = {kind: files[f'opennr/x86/{kind}.dll']['sha256'] for kind in seal.PROXIES}
    layout = (stage / LAYOUT).read_bytes()
    expected_layout = (base / LAYOUT).read_bytes().replace(old_files[DXGI]['sha256'].encode(), pins['dxgi'].encode())
    require(layout == expected_layout and all(layout.count(f"'{kind}.dll'='{digest}'".encode()) == 1
                                              for kind, digest in pins.items()), 'Installer transport pins differ')
    return files, dict(schema=1, passed=True, release_build=RELEASE, source_revision=revision,
                       source_tree=tree, files=len(files), runtime_routes=len(manifest['runtime']),
                       protected_r5_files=len(receipt['protected']), critical_sha256=files[CRITICAL]['sha256'],
                       manifest_sha256=files[MANIFEST]['sha256'], core_pe=pe)


def assemble(args, base_manifest, old_files, snapshot, tree):
    inputs = {role: getattr(args, role + '_build') for role in REBUILT}
    inputs['nr'] = args.hf4_nr_build
    roots = [args.base, args.base_zip, REPO, *inputs.values(), args.cpu]
    for output in (args.package, args.archive):
        require(not output.exists() and not output.is_symlink() and all(not output.is_relative_to(root)
                and not root.is_relative_to(output) for root in roots), 'Output exists or overlaps an immutable input')
    require(not args.archive.is_relative_to(args.package), 'ZIP output must be outside the package tree')
    reports = {role: read(directory / 'build-result.json') for role, directory in inputs.items()}
    binaries = {name: inputs[role] / Path(name).name for role, name in {**REBUILT, 'nr': NR}.items()}
    transports = transport_sources()
    identities = {name: validate_build(role, binaries[name], reports[role], snapshot, transports)
                  for role, name in REBUILT.items()}
    require(read(inputs['core'] / 'source-manifest.json') == snapshot, 'Core build source snapshot differs')
    require(read(inputs['native'] / 'source-manifest.json') == snapshot, 'Native build source snapshot differs')
    validate_nr(binaries[NR], reports['nr'])
    require(sha(inputs['nr'] / 'build-result.json') == HF4_REPORT_SHA, 'HF4 build report bytes differ')
    verify_nr_sources(inputs['nr'] / 'source-files.json', reports['nr'], snapshot)
    verify_native_sources(inputs['native'] / 'source-files.json', reports['native'], snapshot)
    identities[NR] = HF4_NR
    pe = pe_version(binaries[CORE], args.readobj)
    cpu = read(args.cpu / 'results.json')
    verify_cpu(cpu, snapshot, args.cpu)
    catalog, info, tests = release_metadata(args.base, old_files, snapshot, tree, reports, identities, pe, cpu)
    with tempfile.TemporaryDirectory(prefix='.hf7full-stage-', dir=args.package.parent) as staging, \
            tempfile.TemporaryDirectory(prefix='.hf7full-zip-', dir=args.archive.parent) as archiving:
        stage = Path(staging) / PREFIX
        stage.mkdir()
        stage_files(args.base, stage, old_files, CHANGED)
        for name, binary in binaries.items():
            shutil.copyfile(binary, stage / name)
        proxy_pins = {kind: old_files[f'opennr/x86/{kind}.dll']['sha256'] for kind in seal.PROXIES}
        seal.refresh_proxy_pins(stage / LAYOUT, proxy_pins, {**proxy_pins, 'dxgi': identities[DXGI]['sha256']})
        for name in ('OKU-BENI.md', 'KULLANIM.md'):
            with (stage / name).open('ab') as stream:
                stream.write(DOC_NOTE.encode())
        (stage / 'SOURCE_REVISION.txt').write_text(snapshot['revision'] + '\n', encoding='ascii')
        write(stage / 'TEST-SONUCLARI.json', tests)
        info['test_report_sha256'] = sha(stage / 'TEST-SONUCLARI.json')
        for name, value in ((CATALOG, catalog), ('BUILD-INFO.json', info), (PAYLOAD, info)):
            write(stage / name, value)
        (stage / EVIDENCE).mkdir()
        shutil.copyfile(args.base / RECOVERY, stage / R5_RECOVERY)
        (stage / RECOVERY).write_bytes(recovery_doc(snapshot['revision'], tree).encode('utf-8'))
        shutil.copyfile(inputs['nr'] / 'source-files.json', stage / NR_SOURCES)
        shutil.copyfile(inputs['native'] / 'source-files.json', stage / NATIVE_SOURCES)
        for name in DIAGNOSTICS:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, target)
        for role, name in BUILD_EVIDENCE.items():
            shutil.copyfile(inputs[role] / 'build-result.json', stage / name)
        for name, value in ((SOURCE, snapshot), (CPU_EVIDENCE, cpu), (PE_EVIDENCE, pe)):
            write(stage / name, value)
        (stage / PRESERVED).touch(exist_ok=False)
        preseal = {name: {'sha256': sha(stage / name)} for name in set(old_files) | ADDED}
        write(stage / PRESERVED, release_preservation(old_files, preseal))
        manifest = copy.deepcopy(base_manifest)
        manifest.update(source_revision=snapshot['revision'], release_build=RELEASE)
        seal.seal(stage, manifest)
        files, receipt = verify_stage(stage, args.base, base_manifest, old_files, snapshot, tree, args.readobj)
        archive = Path(archiving) / args.archive.name
        make_zip(stage, archive, files)
        receipt['archive'] = verify_zip(archive, files)
        require(frozen_source(snapshot['revision']) == (snapshot, tree), 'Source changed during assembly')
        require(verify_base(args.base, args.base_zip) == (base_manifest, old_files), 'R5 changed during assembly')
        os.link(archive, args.archive)
        try:
            require(not args.package.exists(), 'Output appeared during assembly')
            stage.rename(args.package)
        except Exception:
            args.archive.unlink()
            raise
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='command', required=True)
    for command in ('assemble', 'verify'):
        child = subparsers.add_parser(command)
        for name in ('base', 'base-zip', 'package', 'archive', 'readobj'):
            child.add_argument('--' + name, type=Path, required=True)
        child.add_argument('--revision', required=True)
        if command == 'assemble':
            for name in ('core-build', 'host-build', 'dxgi-build', 'native-build', 'hf4-nr-build', 'cpu'):
                child.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), f'Symlink not accepted for {key}')
            setattr(args, key, value.resolve())
    snapshot, tree = frozen_source(args.revision)
    base_manifest, old_files = verify_base(args.base, args.base_zip)
    if args.command == 'assemble':
        receipt = assemble(args, base_manifest, old_files, snapshot, tree)
    else:
        files, receipt = verify_stage(args.package, args.base, base_manifest, old_files, snapshot, tree, args.readobj)
        receipt['archive'] = verify_zip(args.archive, files)
        require(frozen_source(args.revision) == (snapshot, tree), 'Source changed during verification')
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
