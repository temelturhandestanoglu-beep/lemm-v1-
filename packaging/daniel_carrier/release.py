#!/usr/bin/env python3
"""Reseal the complete HF7 package with only the Daniel carrier isolation Native DLL."""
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
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = Path('/workspace/library-files/lemmylevni-r5-hf7-full-20261129/validation/package')
BASE_REVISION = 'd38da913800c079f1072d9fb8761a101818a56cc'
RELEASE = 'base-r5-daniel-carrier-fix'
TITLE = 'Daniel taşıyıcı izolasyonu'
PREFIX = 'Lemmylevni-1.1-Base-R5-Daniel-Tasiyici-Tam'
BASE_ZIP = {'bytes': 616387391, 'sha256': '95e11328d323a5dbed671a57d3718960c55e64fba0768961ec0c691dd5804a7a'}
BASE_7Z = {'bytes': 391149184, 'sha256': 'cc0e7f16fef5934295a40f39c9f79d3f0d8faafa54f8296e5490c39d2c685dd4'}
BASE_FILES = 4051
BASE_BYTES = 1120052699
BASE_MEMBER_INVENTORY_SHA = '3d09a7bb5c6d7c60a1ff68bf65edf496e10d4f43d468a6040555569b590893ff'
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'
RESEAL = {MANIFEST, CRITICAL, 'installer/runtime-files.txt'}
BASE_SEALS = {
    MANIFEST: 'fe9bf652579ea1c78c92c3a3e22edb7b75a0b2e33a57b1862c66bc5ec1df8a32',
    CRITICAL: '1cf9f2f467d26c4850654e49dd3cabdbca090d80abf421bc0cab6fd7aa66ad18',
}
NATIVE = 'opennr/MochizukiNative.dll'
CATALOG = 'installer/components.json'
PAYLOAD = 'installer/h024/payload.json'
INFO = 'BUILD-INFO.json'
TESTS = 'TEST-SONUCLARI.json'
RECOVERY = 'SOURCE-RECOVERY.md'
NOTES = 'DANIEL-TASIYICI-DUZELTMESI.md'
EVIDENCE = 'evidence/daniel-carrier/'
SOURCE = EVIDENCE + 'source-manifest.json'
PATCH = EVIDENCE + 'source-changes.patch'
BUILD = EVIDENCE + 'native-build.json'
NATIVE_SOURCES = EVIDENCE + 'native-source-files.json'
TEST_EVIDENCE = EVIDENCE + 'test-results.json'
PRESERVED = EVIDENCE + 'hf7-preservation.json'
BASE_RECOVERY = EVIDENCE + 'hf7-source-recovery.md'
BASE_TESTS = EVIDENCE + 'hf7-test-results.json'
CHANGED = RESEAL | {NATIVE, CATALOG, PAYLOAD, INFO, TESTS, RECOVERY, 'SOURCE_REVISION.txt', 'OKU-BENI.md'}
ADDED = {NOTES, SOURCE, PATCH, BUILD, NATIVE_SOURCES, TEST_EVIDENCE, PRESERVED, BASE_RECOVERY, BASE_TESTS}
SCOPE = {
    'title': TITLE,
    'fix': 'MochizukiNative iki FFX tarayıcısının Daniel özel taşıyıcısını atlaması',
    'physical_game_verified': False,
    'observed_5060_dx9_fixed': False,
    'new_f5_features': False,
}
NOTE = '''\n\n## Daniel taşıyıcı izolasyonu\n\nBu tam paket HF7 tabanını korur. Yeni `MochizukiNative.dll`, Mochi'nin iki FFX
tarayıcısının Daniel'e ayrılmış özel taşıyıcıya müdahalesini engeller. Model,
kalite, F5 özellikleri ve kurulum yolları değiştirilmedi. Ayrıntı ve test sınırları
`DANIEL-TASIYICI-DUZELTMESI.md` dosyasındadır.\n\nBu düzeltmenin 5060 numaralı DX9 host kaydındaki iç SDK Present1 takılmasını
çözdüğü doğrulanmadı. Fiziksel GPU/oyun başarısı veya hatasızlık iddiası yoktur.\n'''


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


hf7 = load('daniel_carrier_hf7', REPO / 'packaging/hf7full/release.py')
seal = hf7.seal
source = hf7.source
sha, read, write, require = hf7.sha, hf7.read, hf7.write, hf7.require
file_identity = hf7.file_identity


def compact_identity(row):
    return {key: row[key] for key in ('bytes', 'sha256')}


def preservation(old, new, expected_additions):
    require(set(old) <= set(new) and set(new) - set(old) == set(expected_additions),
            'HF7 file inventory differs')
    protected, changed = {}, {}
    for name, before in old.items():
        original, current = compact_identity(before), compact_identity(new[name])
        if original == current:
            protected[name] = original
        else:
            require(name in CHANGED, 'HF7 protected member changed: ' + name)
            changed[name] = {'before': original, 'after': current}
    return {'protected': protected, 'changed': changed, 'added': sorted(expected_additions)}


def preservation_receipt(old, new, additions):
    # The new seal hashes its own preservation document. Avoid that cycle by
    # recording old seal identities here; the final verifier checks new seals.
    result = preservation({k: v for k, v in old.items() if k not in RESEAL},
                          {k: v for k, v in new.items() if k not in RESEAL}, additions)
    return dict(schema=1, baseline_revision=BASE_REVISION, baseline_files=len(old),
                baseline_zip=BASE_ZIP, baseline_7z=BASE_7Z,
                resealed_from={name: compact_identity(old[name]) for name in sorted(RESEAL)}, **result)


def inherited(record):
    record['rebuilt'] = False
    record['inherited_pinned_binary'] = True
    record['inherited_from_package_sha256'] = BASE_ZIP['sha256']


def metadata(base_catalog, base_info, revision, tree, native_report, native_identity, proof, snapshot_digest):
    catalog, info = copy.deepcopy(base_catalog), copy.deepcopy(base_info)
    catalog['source_revision'] = revision
    catalog['release_build'] = RELEASE
    catalog['release_scope'] = copy.deepcopy(SCOPE)
    replaced = 0
    for component in catalog['components']:
        for row in component['files']:
            if row['source'] == NATIVE:
                row.update(native_identity)
                replaced += 1
        if component['id'] == 'mochi':
            component['native_build'] = copy.deepcopy(native_report)
        for key in ('helper_host', 'dxgi_proxy'):
            if key in component:
                inherited(component[key])
    require(replaced == 1, 'Expected one catalog Native payload')
    for role, record in info['payload_roles'].items():
        if role == 'native':
            record.update(native_identity, source_revision=revision, rebuilt=True,
                          inherited_pinned_binary=False)
            record.pop('inherited_from_package_sha256', None)
        else:
            inherited(record)
    if 'helper_host' in info:
        inherited(info['helper_host'])
    for record in info.get('x86_transport', []):
        inherited(record)
    info['builds']['native'] = copy.deepcopy(native_report)
    # The primary core/installer still come from d38; per-role stamps identify
    # the rebuilt Native DLL. Do not restamp inherited compilation receipts.
    info.update(source_revision=revision, source_tree=tree, source_ancestor=BASE_REVISION,
                binary_source_revision=BASE_REVISION, installer_source_revision=BASE_REVISION,
                package_metadata_source_revision=revision,
                package_source_manifest_sha256=snapshot_digest,
                binary_source_revision_scope='OptiScaler core; every binary has its own payload_roles stamp',
                release_build=RELEASE, release_channel=RELEASE, release_title=TITLE,
                release_scope=copy.deepcopy(SCOPE), rebuilt_components=['native'],
                mochi_native_build=copy.deepcopy(native_report), mochi_native_sha256=native_identity['sha256'],
                mochi_native_source_revision=revision,
                source_lineage='Lemmylevni 1.1 Base R5 HF7 + Daniel taşıyıcı izolasyonu',
                source_scope='Only MochizukiNative.dll rebuilt for private Daniel carrier isolation',
                source_recovery_document=RECOVERY, source_recovery_archive=None, source_recovery_patch=PATCH,
                regression_evidence_directory=EVIDENCE.rstrip('/'),
                installer_validation='packaging/daniel_carrier/test_install.py',
                test_report_sha256=None, physical_gpu_executed=False, game_executed=False,
                windows_gpu_verified=False, stable_release_accepted=False, stability_guaranteed=False,
                observed_5060_dx9_fixed=False, new_f5_features=False,
                prior_delivery_identity=dict(source_revision=BASE_REVISION, zip=BASE_ZIP, seven_zip=BASE_7Z,
                                             manifest_sha256=BASE_SEALS[MANIFEST], critical_sha256=BASE_SEALS[CRITICAL],
                                             files=BASE_FILES, bytes=BASE_BYTES,
                                             published_member_inventory_sha256=BASE_MEMBER_INVENTORY_SHA))
    tests = dict(schema=1, version='1.1', release_build=RELEASE, release_title=TITLE,
                 source_revision=revision, source_tree=tree, release_scope=copy.deepcopy(SCOPE),
                 native_compile_passed=True, reused_binary_source_revision=BASE_REVISION,
                 targeted_cpu_regressions_passed=True, targeted_case_count=proof['case_count'],
                 full_current_cpu_workflow_executed=False,
                 prior_full_cpu_workflow_evidence='evidence/hf7full/cpu-results.json',
                 test_evidence=TEST_EVIDENCE, windows_executed=False, physical_gpu_executed=False,
                 game_executed=False, real_neuralhub_host_executed=False, real_minhook_executed=False,
                 observed_5060_dx9_fixed=False, new_f5_features=False, stability_guaranteed=False,
                 installer_evidence='Exact sealed package installer execution is recorded separately with its seal hashes.')
    return catalog, info, tests


def validate_outputs(out, archive, inputs):
    for target in (out, archive):
        if target is None:
            continue
        require(not target.exists() and not target.is_symlink(), 'Output already exists: ' + str(target))
        require(all(not target.is_relative_to(item) and not item.is_relative_to(target) for item in inputs),
                'Output overlaps an immutable input: ' + str(target))
    if archive is not None:
        require(archive.suffix.lower() == '.zip', '--archive is an optional ZIP; 7z is produced separately')
        require(not archive.is_relative_to(out) and not out.is_relative_to(archive), 'Archive/package overlap')


def validate_case_logs(report, directory, expected_cases):
    require(report.get('passed') is True and type(report.get('process_exit_code')) is int
            and report['process_exit_code'] == 0 and type(report.get('compile_exit_code')) is int
            and report['compile_exit_code'] == 0, 'A passing compiler and regression runner receipt is required')
    cases = report.get('cases', [])
    names = [row.get('case') for row in cases]
    require(len(names) == len(set(names)) and set(names) == set(expected_cases), 'Required regression case set differs')
    require(all(type(row.get('exit_code')) is int and row['exit_code'] == 0 for row in cases),
            'A required regression case failed')
    files = {'compile.log': directory / 'compile.log'}
    for row in cases:
        name = row['case']
        require(isinstance(name, str) and re.fullmatch('[a-z0-9][a-z0-9-]*', name), 'Unsafe regression case name')
        files[name + '.log'] = directory / (name + '.log')
    require(set(report.get('log_sha256', {})) == set(files), 'Regression log inventory differs')
    for name, path in files.items():
        require(path.is_file() and not path.is_symlink() and sha(path) == report['log_sha256'][name],
                'Regression log identity differs: ' + name)
    for row in cases:
        require(files[row['case'] + '.log'].read_text(encoding='utf-8') == row.get('output'),
                'Regression log/output differs: ' + row['case'])
    return files


def validate_test_results(path, snapshot, artifact_directory=None):
    require(path.is_file() and not path.is_symlink(), 'Regression result must be a regular file')
    report = read(path)
    directory = artifact_directory if artifact_directory is not None else path.parent
    expected = {f'normal-{kind}-{markers}' for kind in range(3) for markers in range(7)} | {
        'preloaded-carrier', 'late-carrier', 'host-first'}
    artifacts = validate_case_logs(report, directory, expected)
    require(report.get('source_revision') == snapshot['revision'] and report.get('reference') is None
            and report.get('embedded') is True, 'Current committed embedded scanner evidence required')
    require(all(report.get(key) is False for key in
                ('windows_executed', 'gpu_executed', 'real_host_executed', 'real_minhook_executed')),
            'Controlled CPU scanner test must not claim Windows, host, MinHook or GPU execution')
    paths = {
        'main': 'third_party/mochizuki/windows/src/pe/nr_asi_main.cpp',
        'hud': 'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp',
        'runtime': 'OptiScaler/framegen/nvngx/DanielRuntime.cpp',
        'helper': 'OptiScaler/dlssnr/backend/MochizukiNativeFfxScope.h',
    }
    require(report.get('production_sha256') == {name: snapshot['files'][name] for name in paths.values()},
            'Regression production inputs differ from the Native release source')
    fixture = 'tests/daniel_carrier_isolation.cpp.in'
    require(report.get('fixture_sha256') == snapshot['files'][fixture], 'Regression fixture differs from the release source')
    extract = hf7.load('carrier_test_extract', REPO / 'tests/test_lmxxf_own_submit.py').function
    bodies = {name: (REPO / relative).read_text(encoding='utf-8') for name, relative in paths.items()}
    parts = {
        'MAIN_SCAN': extract(bodies['main'], 'void hook_fg_library(HMODULE m)'),
        'HUD_SCAN': extract(bodies['hud'], 'void fg_hook_libraries()'),
        'HOOK_CODE': extract(bodies['hud'], 'bool hook_code(void* fn'),
        'HOOK_EXPORT': extract(bodies['hud'], 'bool hook_export(HMODULE m'),
        'READY': extract(bodies['runtime'], 'bool NrCarrierHooksReady()'),
        'PRIVATE_CARRIER': 'namespace nr::embedded {\n' + extract(
            bodies['helper'], 'inline bool IsPrivateNrCarrier(HMODULE module)') + '\n}\n',
    }
    require(report.get('extracted_body_sha256') == {
        name: hashlib.sha256(body.encode()).hexdigest() for name, body in parts.items()},
        'Regression extracted production bodies differ')
    unit = (REPO / fixture).read_text(encoding='utf-8')
    for name, body in parts.items():
        unit = unit.replace('// @' + name + '@', body)
    generated = directory / 'carrier-isolation.cpp'
    require(generated.is_file() and not generated.is_symlink() and generated.read_bytes() == unit.encode()
            and sha(generated) == report.get('unit_sha256'), 'Executed regression unit differs from the committed inputs')
    artifacts['carrier-isolation.cpp'] = generated
    command = report.get('compile_command', [])
    require(isinstance(command, list) and '-fsanitize=address,undefined' in command
            and '-DNR_EMBEDDED_OWNER=1' in command, 'Required sanitizer/embedded compiler flags missing')
    proof = dict(case_count=len(expected), source_matches_revision=True,
                 source_revision=snapshot['revision'], source_manifest_sha256=source.snapshot_digest(snapshot),
                 runner_sha256=snapshot['files']['tests/test_daniel_carrier_isolation.py'],
                 windows_executed=False, gpu_executed=False, real_host_executed=False, real_minhook_executed=False,
                 result_sha256=sha(path), artifacts={name: compact_identity(file_identity(item))
                                                    for name, item in sorted(artifacts.items())})
    return proof, artifacts


def verify_base(base):
    require(base.is_dir() and not base.is_symlink(), 'Use the extracted complete HF7 package')
    for name, digest in BASE_SEALS.items():
        require(sha(base / name) == digest, 'Published HF7 seal differs: ' + name)
    manifest = seal.verify_seal(base)
    files = hf7.inventory(base, manifest)
    require(manifest.get('source_revision') == BASE_REVISION and manifest.get('release_build') == 'base-r5-hf7-full'
            and len(files) == BASE_FILES and sum(row['bytes'] for row in files.values()) == BASE_BYTES,
            'HF7 package source, count or expanded size differs')
    return manifest, files


def frozen_source(revision):
    snapshot, tree = hf7.frozen_source(revision)
    require(revision != BASE_REVISION, 'The Native fix requires a new committed source revision')
    result = subprocess.run(['git', '-C', str(REPO), 'merge-base', '--is-ancestor', BASE_REVISION, revision])
    require(result.returncode == 0, 'Release source is not descended from the HF7 baseline')
    changed = set(hf7.git('diff', '--name-only', BASE_REVISION, revision).splitlines())
    product = {
        'third_party/mochizuki/windows/src/pe/nr_asi_main.cpp',
        'third_party/mochizuki/windows/src/pe/nr_asi_hudcap.cpp',
        'OptiScaler/dlssnr/backend/MochizukiNativeFfxScope.h',
    }
    ancillary = {'.github/workflows/birim-testleri.yml', 'provenance/mochi110-upstream.json'}
    allowed = lambda name: name in product | ancillary or name.startswith((
        'packaging/daniel_carrier/', 'tests/daniel_carrier_', 'tests/test_daniel_carrier_',
        'docs/superpowers/plans/2026-11-29-daniel-carrier-'))
    require(product <= changed and all(allowed(name) for name in changed),
            'Source change extends outside the reviewed carrier fix: ' + ', '.join(sorted(name for name in changed if not allowed(name))))
    return snapshot, tree


def validate_native(directory, snapshot):
    report = read(directory / 'build-result.json')
    binary = directory / 'MochizukiNative.dll'
    require(binary.is_file() and not binary.is_symlink() and
            all(report.get(key) is not True for key in ('fixture', 'fixture_payload', 'fixture_build'))
            and report.get('physical_gpu_tested') is False, 'Native release build/physical test boundary differs')
    require(read(directory / 'source-manifest.json') == snapshot, 'Native full source snapshot differs')
    identity = hf7.validate_build('native', binary, report, snapshot, {})
    hf7.verify_native_sources(directory / 'source-files.json', report, snapshot)
    return report, identity


def source_patch(revision):
    return subprocess.check_output(['git', '-C', str(REPO), 'diff', '--binary', '--full-index', '--no-ext-diff',
                                    BASE_REVISION, revision])


def notes(revision, native_report, proof):
    return f'''# {TITLE}

Sürüm: `{RELEASE}`. Yeni Native kaynak commit'i: `{revision}`.

## Düzeltmenin kapsamı

Kapsam: MochiNative FFX taramasının Daniel özel taşıyıcısına müdahalesi.
MochizukiNative içindeki iki gerçek FFX tarayıcısı, Daniel'e ayrılmış taşıyıcıyı
artık atlar. Normal oyun FFX modüllerinin taranması korunur. Paket yalnız
`{NATIVE}` ikilisini yeniden derler; HF7'nin çekirdeği, x64 yardımcı hostu,
x86 proxy'leri, Daniel başlangıcı/INI/kilitleri ve DX9 sunum kodu değişmedi.
Model dosyaları, kalite ayarları, kurulum yolları ve F5 özellikleri korunur.
1.04'e dönüş yapılmadı.

## Gerçekte doğrulananlar

- Native DLL, bu commit'in tam kaynak görüntüsünden {native_report['compiled_translation_units']} birimle temiz derlendi.
- Native x64 mimarisi ve export ABI'si HF7 ile aynı kaldı.
- {proof['case_count']} kontrollü CPU vakası iki production tarayıcı gövdesini ve Daniel readiness ölçütünü çalıştırdı.
  ASan/UBSan açıktı; normal FFX modülleri, önceden yüklü taşıyıcı, sonradan yüklenen
  taşıyıcı ve önce kurulmuş host kancası durumları kapsandı.
- Test kaynakları, oluşturulmuş C++ birimi ve log SHA256 değerleri bu kaynak commit'iyle bağlandı.
- HF7'nin {BASE_FILES} dosyasının tamamı dosya adı, boyut ve SHA256 ile yeniden kontrol edilir.
  Değişiklik listesi `{PRESERVED}`, yeni tam mühür `{MANIFEST}` içindedir.
- Kurucu işlem testi bu paketin son mühür kimlikleriyle ayrı kaydedilir; burada
  henüz yapılmış bir Windows veya oyun testi olarak gösterilmez.

## Açık kalan 5060 bulgusu

5060 DX9 host kaydında açık kalan `OriginalPresent` ve iç `Present1`, XeFG SDK
sunum zincirindedir. Kayıt, çağrının içeride hangi modülde beklediğini göstermez.
Daniel kapalı hostunun içinde takıldığı kesinleştirilmiş değildir.

Bu taşıyıcı izolasyonu düzeltmesinin o 5060 olayını çözdüğü doğrulanmadı.
Fiziksel GPU/oyun yürütmesi, NR inference, görüntü kalitesi, FPS kazancı veya
hatasızlık garantisi yoktur. Yeni F5 özelliği eklenmedi. Kontrollü CPU testi
gerçek Windows/MinHook patch işlemi ya da gerçek NeuralHub hostu çalıştırmaz.

## Kurulum ve kaynak kimliği

Bu tam kurulum paketidir. Arşivi oyun klasörünün dışında açın; oyun kapalıyken
`KUR.bat` ile gerçek oyun EXE'sini seçin. Geri alma ve kaldırma için paketin
mevcut `GERI-AL.bat` ve `KALDIR.bat` akışı geçerlidir.

Core/host/DXGI ikilileri `{BASE_REVISION}` kaynaklarından aynen korunur.
Yeni commit yalnız Native DLL ve paketleme/test kayıtlarının güncel kimliğidir;
ikili başına kaynak kaydı `BUILD-INFO.json` içindeki `payload_roles` alanındadır.
Eski `evidence/hf7full/` ve diğer tarihsel kanıtlar değiştirilmedi. Güncel test
özeti `{TESTS}`, kaynak kurtarma adımları `{RECOVERY}` içindedir.
'''


def recovery_doc(revision, tree):
    return f'''# Daniel taşıyıcı izolasyonu kaynak kurtarması

Güncel kaynak commit'i `{revision}`, Git ağacı `{tree}`.
Tam kaynak SHA256 görüntüsü `{SOURCE}`; Native gerçek derleme kaydı `{BUILD}`;
derlemenin kullandığı alt kaynak kümesi `{NATIVE_SOURCES}`.

1. Önce doğrulanmış HF7 `{BASE_REVISION}` kaynak ağacını yeniden kurun.
   Bu tabanın özgün kurtarma belgesi değiştirilmeden `{BASE_RECOVERY}` altında saklanır.
2. Temiz HF7 ağacında `{PATCH}` dosyasını `git apply --check` ile doğrulayın,
   ardından `git apply --index` ile uygulayın. Patch tam blob kimlikleri içerir.
3. `git write-tree` sonucu yukarıdaki ağaç kimliğiyle eşleşmelidir. Patch bir Git
   commit nesnesi değildir; özgün commit kimliği için asıl depo/bundle gerekir.
   Dosyaları ayrıca `{SOURCE}` içindeki tam SHA256 görüntüsüyle karşılaştırın.
4. `tools/build-mochizuki-native-cross.py` temiz release derleme yolunu kullanın.
   `packaging/daniel_carrier/release.py`, Native receipt ve kaynak görüntüsü eşleşmeden
   paket yayınlamaz. Korumalı tam HF7 dosya karşılaştırması `{PRESERVED}` içindedir.

Paket içindeki core/host/DXGI yeniden derlenmedi ve `{BASE_REVISION}` olarak kalır;
Native `{revision}` kaynaklarından gelir. Tarihsel build kayıtları güncel kaynak
kimliğine yeniden damgalanmaz. Bu kaynak zinciri fiziksel oyun başarısı değildir.
'''


def verify_stage(stage, base, base_manifest, old_files, snapshot, tree):
    manifest = seal.verify_seal(stage)
    files = hf7.inventory(stage, manifest)
    additions = ADDED | {EVIDENCE + 'test-logs/' + name for name in read(stage / TEST_EVIDENCE)['log_sha256']} | {
        EVIDENCE + 'test-logs/carrier-isolation.cpp'}
    delta = preservation(old_files, files, additions)
    require(NATIVE in delta['changed'], 'Native payload did not change from HF7')
    require(read(stage / PRESERVED) == preservation_receipt(old_files, files, additions),
            'Protected HF7 inventory receipt differs')
    require(manifest['source_revision'] == snapshot['revision'] and manifest['release_build'] == RELEASE
            and manifest['release_scope'] == SCOPE, 'Current release identity/claim scope differs')
    expected_manifest = copy.deepcopy(base_manifest)
    expected_manifest.update(source_revision=snapshot['revision'], release_build=RELEASE, release_scope=SCOPE)
    for key in ('files', 'runtime'):
        expected_manifest.pop(key)
    require({key: value for key, value in manifest.items() if key not in ('files', 'runtime')} == expected_manifest,
            'Inherited manifest metadata differs')
    require([(row['destination'], row['source']) for row in manifest['runtime']] ==
            [(row['destination'], row['source']) for row in base_manifest['runtime']], 'Runtime routes changed')
    require(read(stage / SOURCE) == snapshot and (stage / 'SOURCE_REVISION.txt').read_text().strip() == snapshot['revision']
            and (stage / PATCH).read_bytes() == source_patch(snapshot['revision']), 'Packaged source identity differs')
    report = read(stage / BUILD)
    identity = hf7.validate_build('native', stage / NATIVE, report, snapshot, {})
    require(report.get('physical_gpu_tested') is False, 'Native receipt claims an unperformed physical test')
    hf7.verify_native_sources(stage / NATIVE_SOURCES, report, snapshot)
    proof, artifacts = validate_test_results(stage / TEST_EVIDENCE, snapshot, stage / EVIDENCE / 'test-logs')
    catalog, info, tests = metadata(read(base / CATALOG), read(base / INFO), snapshot['revision'], tree,
                                    report, identity, proof, source.snapshot_digest(snapshot))
    info['test_report_sha256'] = sha(stage / TESTS)
    require(read(stage / CATALOG) == catalog and read(stage / INFO) == read(stage / PAYLOAD) == info
            and read(stage / TESTS) == tests, 'Current package metadata differs')
    for component in catalog['components']:
        for row in component['files']:
            require(all(row[key] == files[row['source']][key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                    'Catalog payload identity differs: ' + row['source'])
    require((stage / 'OKU-BENI.md').read_bytes() == (base / 'OKU-BENI.md').read_bytes() + NOTE.encode()
            and (stage / NOTES).read_text() == notes(snapshot['revision'], report, proof)
            and (stage / RECOVERY).read_text() == recovery_doc(snapshot['revision'], tree), 'Current notes differ')
    require(sha(stage / BASE_RECOVERY) == old_files[RECOVERY]['sha256']
            and sha(stage / BASE_TESTS) == old_files[TESTS]['sha256'], 'Inherited source/test notes differ')
    return files, dict(schema=1, passed=True, release_build=RELEASE, source_revision=snapshot['revision'],
                       source_tree=tree, files=len(files), baseline_members_checked=len(old_files),
                       protected_members=len(delta['protected']), changed_members=delta['changed'],
                       runtime_routes=len(manifest['runtime']), release_scope=copy.deepcopy(SCOPE),
                       critical_sha256=files[CRITICAL]['sha256'], manifest_sha256=files[MANIFEST]['sha256'],
                       native=identity, targeted_test_proof=proof, historical_evidence_preserved=True,
                       baseline_archives_reopened_this_run=False)


def assemble(args, base_manifest, old_files, snapshot, tree):
    validate_outputs(args.out, args.archive, (args.base, args.native_build, args.test_results.parent, REPO))
    report, identity = validate_native(args.native_build, snapshot)
    proof, artifacts = validate_test_results(args.test_results, snapshot)
    require(identity['sha256'] != old_files[NATIVE]['sha256'], 'New Native DLL is identical to HF7')
    catalog, info, tests = metadata(read(args.base / CATALOG), read(args.base / INFO), snapshot['revision'], tree,
                                    report, identity, proof, source.snapshot_digest(snapshot))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.archive is not None:
        args.archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.daniel-carrier-stage-', dir=args.out.parent) as temporary:
        stage = Path(temporary) / PREFIX
        stage.mkdir()
        # This helper hardlinks protected bytes only. Every existing writable
        # member, including all three reseal targets, is copied before writes.
        hf7.stage_files(args.base, stage, old_files, CHANGED)
        (stage / EVIDENCE / 'test-logs').mkdir(parents=True)
        shutil.copyfile(args.native_build / 'MochizukiNative.dll', stage / NATIVE)
        shutil.copyfile(args.native_build / 'build-result.json', stage / BUILD)
        shutil.copyfile(args.native_build / 'source-files.json', stage / NATIVE_SOURCES)
        shutil.copyfile(args.test_results, stage / TEST_EVIDENCE)
        shutil.copyfile(args.base / RECOVERY, stage / BASE_RECOVERY)
        shutil.copyfile(args.base / TESTS, stage / BASE_TESTS)
        for name, path in artifacts.items():
            shutil.copyfile(path, stage / EVIDENCE / 'test-logs' / name)
        write(stage / SOURCE, snapshot)
        (stage / PATCH).write_bytes(source_patch(snapshot['revision']))
        (stage / 'SOURCE_REVISION.txt').write_text(snapshot['revision'] + '\n', encoding='ascii')
        (stage / NOTES).write_text(notes(snapshot['revision'], report, proof), encoding='utf-8')
        (stage / RECOVERY).write_text(recovery_doc(snapshot['revision'], tree), encoding='utf-8')
        (stage / 'OKU-BENI.md').write_bytes((args.base / 'OKU-BENI.md').read_bytes() + NOTE.encode())
        write(stage / TESTS, tests)
        info['test_report_sha256'] = sha(stage / TESTS)
        for name, value in ((CATALOG, catalog), (INFO, info), (PAYLOAD, info)):
            write(stage / name, value)
        additions = ADDED | {EVIDENCE + 'test-logs/' + name for name in artifacts}
        (stage / PRESERVED).touch(exist_ok=False)
        preseal = {name: compact_identity(file_identity(stage / name)) for name in set(old_files) | additions}
        write(stage / PRESERVED, preservation_receipt(old_files, preseal, additions))
        manifest = copy.deepcopy(base_manifest)
        manifest.update(source_revision=snapshot['revision'], release_build=RELEASE, release_scope=copy.deepcopy(SCOPE))
        seal.seal(stage, manifest)
        files, receipt = verify_stage(stage, args.base, base_manifest, old_files, snapshot, tree)
        require(verify_base(args.base) == (base_manifest, old_files), 'HF7 baseline changed during assembly')
        require(frozen_source(snapshot['revision']) == (snapshot, tree), 'Source changed during assembly')
        if args.archive is not None:
            with tempfile.TemporaryDirectory(prefix='.daniel-carrier-zip-', dir=args.archive.parent) as archiving:
                archive = Path(archiving) / args.archive.name
                with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zipped:
                    for name in sorted(files):
                        zipped.write(stage / name, f'{PREFIX}/{name}')
                receipt['archive'] = hf7.verify_zip(archive, files, PREFIX)
                os.link(archive, args.archive)
                try:
                    require(not args.out.exists(), 'Output appeared during assembly')
                    stage.rename(args.out)
                except Exception:
                    args.archive.unlink()
                    raise
        else:
            require(not args.out.exists(), 'Output appeared during assembly')
            stage.rename(args.out)
            receipt['archive'] = None
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--native-build', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--test-results', type=Path, required=True,
                        help='Current embedded tests/test_daniel_carrier_isolation.py results.json with adjacent unit/logs')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--archive', type=Path, help='Optional ZIP; omit when creating the 7z container separately')
    parser.add_argument('--verify-only', action='store_true', help='Verify an existing package; never write it')
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink input/output rejected: ' + key)
            setattr(args, key, value.resolve())
    snapshot, tree = frozen_source(args.revision)
    base_manifest, old_files = verify_base(args.base)
    if args.verify_only:
        files, receipt = verify_stage(args.out, args.base, base_manifest, old_files, snapshot, tree)
        report, identity = validate_native(args.native_build, snapshot)
        require(read(args.out / BUILD) == report and file_identity(args.out / NATIVE) == identity,
                'Verified package differs from supplied Native build')
        proof, _ = validate_test_results(args.test_results, snapshot)
        require(receipt['targeted_test_proof'] == proof, 'Verified package differs from supplied regression evidence')
        if args.archive is not None:
            receipt['archive'] = hf7.verify_zip(args.archive, files, PREFIX)
        require(frozen_source(args.revision) == (snapshot, tree), 'Source changed during verification')
    else:
        receipt = assemble(args, base_manifest, old_files, snapshot, tree)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
