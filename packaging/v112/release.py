#!/usr/bin/env python3
"""Compose 1.1.2 from the sealed repaired carrier package; preserve all runtime bytes."""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = Path('/workspace/library-files/lemmylevni-daniel-installfix-20261129/package')
PARENT = '377a3c08527be9a83a327aab25e37ff74adbcfd9'
BUNDLE_BASE = 'd38da913800c079f1072d9fb8761a101818a56cc'
VERSION = '1.1.2'
RELEASE = '1.1.2-main'
PREFIX = 'Lemmylevni-1.1.2-Tam'
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'
RUNTIME = 'installer/runtime-files.txt'
INFO = 'BUILD-INFO.json'
PAYLOAD = 'installer/h024/payload.json'
CATALOG = 'installer/components.json'
TESTS = 'TEST-SONUCLARI.json'
EVIDENCE = 'evidence/1.1.2'
PINS = {
    MANIFEST: '77d2ca89a08412f40fd5ae384c4da6e59fe831840f5870d4baf46bd20033382e',
    CRITICAL: 'f7d8ae6cc81204e227201fd7222d6f91af5c0c08cf38afc105a267ee2b4d73df',
    RUNTIME: 'abb30b8ee44ceb1b144ab4f8368e852766800670c97336c15521f88be6aee219',
}
BASE_FILES, BASE_BYTES = 4086, 1122752368
CHANGED = {
    MANIFEST, CRITICAL, RUNTIME, INFO, PAYLOAD, CATALOG, TESTS,
    'SOURCE_REVISION.txt', 'SOURCE-RECOVERY.md', 'OKU-BENI.md', 'KULLANIM.md',
    'installer/h024/install.ps1', 'installer/h024/transaction.ps1',
    'installer/h024/components.ps1', 'installer/h024/v156-metadata.ps1',
    'installer/h024/diagnostics.ps1', 'installer/tr-TR.json',
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


hf7 = load('release112_hf7', REPO / 'packaging/hf7full/release.py')
seal, sha, read, write, require = hf7.seal, hf7.sha, hf7.read, hf7.write, hf7.require
profile_evidence = load('release112_profile_evidence', HERE / 'profile_evidence.py')


def compact(row):
    return {key: row[key] for key in ('bytes', 'sha256')}


def verify_base(base=BASE):
    require(base.is_dir() and not base.is_symlink(), 'Baseline must be a regular directory')
    for name, digest in PINS.items():
        require(sha(base / name) == digest, 'Repaired baseline pin differs: ' + name)
    manifest = seal.verify_seal(base)
    files = hf7.inventory(base, manifest)
    require(len(files) == BASE_FILES and sum(row['bytes'] for row in files.values()) == BASE_BYTES,
            'Repaired baseline inventory differs')
    require(read(base / INFO) == read(base / PAYLOAD), 'Baseline build and payload metadata disagree')
    return manifest, files


def preservation(old, new):
    require(set(old) <= set(new), 'A full-package baseline member was removed')
    added = set(new) - set(old)
    require(all(name.startswith(EVIDENCE + '/') or name == '1.1.2-SURUM-NOTLARI.md' for name in added),
            'Unexpected added payload: ' + ', '.join(sorted(added)))
    changed = {name for name in old if compact(old[name]) != compact(new[name])}
    require(changed <= CHANGED, 'Protected payload changed: ' + ', '.join(sorted(changed - CHANGED)))
    return {
        'baseline_files': len(old), 'preserved_files': len(old) - len(changed),
        'changed': {name: {'before': compact(old[name]), 'after': compact(new[name])} for name in sorted(changed)},
        'added': sorted(added),
    }


def verify_package(stage: Path, base: Path = BASE):
    baseline, old = verify_base(base)
    manifest = seal.verify_seal(stage)
    files = hf7.inventory(stage, manifest)
    proof = preservation(old, files)
    require(manifest['version'] == VERSION and manifest['release_build'] == RELEASE,
            'Expected the complete 1.1.2 main release')
    require(manifest['runtime'] == baseline['runtime'], 'Runtime routing or binary identity changed')
    require(not any(row['destination'].lower().endswith('rtxmfg-universal.json') for row in manifest['runtime']),
            'User MFG JSON must never become an overwriting runtime payload')
    info, catalog = read(stage / INFO), read(stage / CATALOG)
    old_info, old_catalog = read(base / INFO), read(base / CATALOG)
    require(info == read(stage / PAYLOAD), 'Build/payload records disagree')
    require(info['base_release_manifest_sha256'] == manifest['base_release_manifest_sha256'] == PINS[MANIFEST]
            and info['base_critical_sha256'] == PINS[CRITICAL]
            and info['base_installer_source_revision'] == PARENT,
            'Immediate baseline provenance differs')
    require(info['product_version'] == VERSION and info['source_revision'] == manifest['source_revision']
            == catalog['source_revision'] and info['release_build'] == catalog['release_build'] == RELEASE,
            'Current package identity differs')
    require(catalog['series'] == old_catalog['series'] == '1.1'
            and catalog['components'] == old_catalog['components'], 'Component contracts or binary descriptors changed')
    for key in ('helper_host', 'x86_transport', 'optiscaler_build', 'mochi_build', 'mochi_native_build'):
        require(info[key] == old_info[key], 'Historical build descriptor changed: ' + key)
    require(info['runtime_rebuilt_in_this_release'] is False and info['rebuilt_components'] == [],
            'Configuration release must not claim new runtime builds')
    for role, original in old_info['payload_roles'].items():
        current = info['payload_roles'][role]
        require(all(current[key] == original[key] for key in ('source_revision', 'bytes', 'sha256')),
                'Binary source/hash stamp changed: ' + role)
        require(current['rebuilt'] is False and current['inherited_pinned_binary'] is True,
                'Current-release binary reuse is not identified: ' + role)
    require((stage / 'SOURCE_REVISION.txt').read_text().strip() == manifest['source_revision'],
            'Source revision text differs')
    report = read(stage / TESTS)
    require(report['version'] == VERSION and report['source_revision'] == manifest['source_revision']
            and report['physical_gpu_executed'] is False and report['game_executed'] is False,
            'Test identity or test scope differs')
    require(sha(stage / TESTS) == info['test_report_sha256'], 'Test report binding differs')
    profile_report = read(stage / EVIDENCE / 'profile-tests.json')
    snapshot = read(stage / EVIDENCE / 'source-manifest.json')
    require(snapshot['revision'] == manifest['source_revision']
            and hf7.source.snapshot_digest(snapshot) == info['package_source_manifest_sha256']
            == info['installer_source_manifest_sha256'], 'Source manifest identity differs')
    profile_evidence.validate(profile_report, snapshot, stage / EVIDENCE / 'profile-logs')
    return {
        'schema': 1, 'passed': True, 'version': VERSION, 'source_revision': manifest['source_revision'],
        'files': len(files), 'bytes': sum(row['bytes'] for row in files.values()),
        'manifest_sha256': sha(stage / MANIFEST), 'critical_sha256': sha(stage / CRITICAL),
        'runtime_routes': len(manifest['runtime']), 'runtime_routes_unchanged': True,
        'all_original_runtime_model_and_shader_bytes_preserved': True, **proof,
    }


def replace_once(path, before: bytes, after: bytes):
    data = path.read_bytes()
    require(data.count(before) == 1, 'Version anchor differs: ' + str(path))
    path.write_bytes(data.replace(before, after, 1))


def stamp_installer(stage):
    for name in ('components.ps1', 'v156-metadata.ps1'):
        replace_once(stage / 'installer/h024' / name,
                     b"-NotePropertyName product_version -NotePropertyValue '1.1'",
                     b"-NotePropertyName product_version -NotePropertyValue '1.1.2'")
    replace_once(stage / 'installer/h024/transaction.ps1', b"product_version='1.1';",
                 b"product_version='1.1.2';")
    replace_once(stage / 'installer/h024/diagnostics.ps1', b"version='1.1';executable=",
                 b"version='1.1.2';executable=")
    language_path = stage / 'installer/tr-TR.json'
    language = read(language_path)
    for key in ('ui.1552f63c9fa2d6f4', 'ui.2ad3679163b4a729', 'ui.b0aded0ce4f5deae', 'ui.b8b619770630b731'):
        require('Lemmylevni 1.1' in language[key], 'Installer title anchor differs: ' + key)
        language[key] = language[key].replace('Lemmylevni 1.1', 'Lemmylevni 1.1.2')
    write(language_path, language)


README = '''# Lemmylevni 1.1.2 — Tam ana paket

Arşivi oyun klasörünün dışında bir yere çıkarın. Oyunu kapatın, `KUR.bat`
dosyasını çalıştırın ve oyunun gerçek EXE dosyasını seçin. Yükseltmede de aynı
EXE'yi seçin. Önceki dosyaları elle kaldırmanız gerekmez.

## XeMFG profili

Kurucu, çalışma modundan sonra ayrı bir XeMFG profil seçimi sunar:

| Seçim | Profil | Kullanım |
| --- | --- | --- |
| 0 | Mevcut profili koru | Yeniden kurulum ve yükseltmede kayıtlı seçim kalır; temiz kurulum eski davranışla başlar. |
| 1 | Eski oyunlar | BO2 ve Space Marine 1'de çalışan özgün otomatik zamanlama. Daha önce kopyalanmış yeni oyun yamasını da geri alır. |
| 2 | Black Flag Resynced / yeni oyunlar | Black Flag Resynced'de akıcılığı düzelten ek beklemeyi kapatma ayarı. |

Yeni oyun profili her yeni oyunda ölçülmüş bir iyileştirme değildir. Profili
oyuna göre seçin. Grafik API'sine veya oyun EXE'sinin adına göre gizli otomatik
profil değişikliği yapılmaz.

NR motoru, kalite, model ve XeMFG çarpanı ayrı ayarlardır. Profil seçimi bunları
değiştirmez. Eski ve yeni oyunlar kendi kurulumlarında farklı profil kullanabilir.

`GERI-AL.bat` önceki kuruluma dönmeyi, `KALDIR.bat` kurucunun yönettiği dosyaları
kaldırmayı sağlar. Mevcut kullanıcı ayarlarını koruyan geri alma davranışı sürer.

Bu tam paket mevcut model kaynaklarını, shaderları, Daniel/Mochi bileşenlerini ve
kurulum araçlarını içerir. Ayrı JSON yamasını yeniden kopyalamayın; profil seçimini
kurucu üzerinden yapın.

Paket ve kurucu sürümü 1.1.2'dir. Çalışan DLL'ler yeniden derlenmediği için F5/log
başlığında 1.1 base-r5-hf7 ve çekirdeğin PE sürümünde 1.1.0.7 görülebilir.
Dosya kimlikleri `BUILD-INFO.json` içindedir. Ayrıntılar `1.1.2-SURUM-NOTLARI.md`.
'''

NOTES = '''# 1.1.2 sürüm notları

## Birleştirilen düzeltmeler

- Daniel'in özel taşıyıcısına Mochi kancalarının müdahalesini önleyen mevcut Native düzeltmesi.
- x86 kurulumunu engelleyen tarihsel helper/transport metadata sözleşmesinin onarımı.
- Eski oyunlar ile Black Flag Resynced/yeni oyunlar için iki ayrı XeMFG zamanlama profili.
- Açık profil seçimi, sonraki kurulumlarda koruma ve hatalı uygulanan modern ayarı legacy seçimiyle geri çevirme.
- 1.1.2 paket/kurucu kimliği ve güncel kurulum makbuzları.

## Profilin tam etkisi

`legacy` yalnız `latencyPacing` alanını sayısal `0` yapar; bu MFG Unlocker'ın
özgün otomatik davranışıdır. `modern` aynı alanı `2` yapar ve ek düşük gecikme
beklemesini kapatır. `auto` var olan değeri korur, alan yoksa `0` yazar.
Mevcut UI sahiplik kuralı korunur. FlipQueue, NR, kalite ve çarpan politikaları
bu iki profil arasında değişmez. Yeni oyun profili bir FG aç/kapat anahtarı değildir.

Kullanıcı, `2` ayarının Black Flag Resynced'de sorunu çözdüğünü; BO2 ve Space
Marine 1'de ise özgün tam paketin daha iyi çalıştığını ve bu yamanın regresyon
oluşturduğunu bildirdi. Bu nedenle `2` bütün oyunlara varsayılan uygulanmaz.

## Doğrulama kapsamı

Paket içindeki `TEST-SONUCLARI.json` ve `evidence/1.1.2/` profil/fonksiyon testlerini
ve ikili koruma kanıtını içerir. Arşivin `Dogrulama/` klasörü son mühürlü paketle
çalıştırılmış PowerShell kurulum/yükseltme/geri alma/kaldırma sonuçlarını taşır.
Bu ortamda Windows oyunu, NeuralHub hesaplaması veya fiziksel GPU çalıştırılmadı.
Kullanıcı oyun geri bildirimi bu ölçümlerden ayrı kaydedildi.
'''


def source_recovery(revision):
    return f'''# 1.1.2 kaynak kurtarması

Paket/kurucu commit'i: `{revision}`. Bu sürümün doğrudan kaynak tabanı: `{PARENT}`.
Derlenmiş çekirdeğin ve diğer motorların ayrı commit/hash değerleri BUILD-INFO.json'dadır.

`{EVIDENCE}/source.bundle`, HF7 `{BUNDLE_BASE}` commit'inden sonraki artımlı Git
bundle'ıdır. Daniel taşıyıcı düzeltmesini, kurulum metadata onarımını ve 1.1.2'yi
birlikte içerir; arada eksik bir commit gerektirmez. HF7 geçmişi bulunan kaynak deposunda:

```sh
git bundle verify /tam/yol/source.bundle
git fetch /tam/yol/source.bundle HEAD
git switch --detach FETCH_HEAD
```

HF7 kaynaklarını geri kurmak için `evidence/daniel-carrier/hf7-source-recovery.md`
belgesindeki tam HF7 kaynak checkpoint'i kullanılır. `{EVIDENCE}/source-changes.patch`
aynı aralığın metin yamasıdır; iki yöntemden yalnız biri uygulanır.
`{EVIDENCE}/source-manifest.json` tam commit envanteridir.

Reçete: `packaging/v112/release.py`; profil adapter'ı `packaging/v112/pacing.py`;
kurulum testi `packaging/v112/test_install.py`; 7z yazıcısı `packaging/v112/archive.py`.
'''


def assemble(args):
    require(not args.out.exists() and not args.out.is_symlink(), 'Output already exists')
    require(not args.out.is_relative_to(args.base) and not args.base.is_relative_to(args.out),
            'Output overlaps immutable baseline')
    snapshot, tree = hf7.frozen_source(args.revision)
    require(subprocess.run(['git', '-C', str(REPO), 'merge-base', '--is-ancestor', PARENT,
                            args.revision]).returncode == 0 and args.revision != PARENT,
            'Release must descend from the repaired installer source')
    source_changes = hf7.git('diff', '--name-only', PARENT, args.revision).splitlines()
    allowed = ('packaging/v112/', 'tests/test_installer_pacing112', 'tests/installer_pacing112',
               'docs/superpowers/plans/2026-11-30-release112', 'docs/superpowers/specs/2026-11-30-release112')
    source_files = {'packaging/h024/overlay/installer/h024/transaction.ps1',
                    'packaging/h024/overlay/installer/h024/install.ps1',
                    'packaging/h024/overlay/installer/tr-TR.json'}
    require(all(name in source_files or name.startswith(allowed) for name in source_changes),
            'Runtime or unrelated source changed')
    baseline, old = verify_base(args.base)
    profile_report = read(args.profile_evidence)
    profile_logs = profile_evidence.validate(profile_report, snapshot, args.profile_evidence.parent)
    pacing = load('release112_pacing', HERE / 'pacing.py')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.release112-', dir=args.out.parent) as temporary:
        stage = Path(temporary) / 'package'; stage.mkdir()
        hf7.stage_files(args.base, stage, old, CHANGED)
        evidence = stage / EVIDENCE; evidence.mkdir(parents=True)
        for name in (INFO, TESTS, 'SOURCE-RECOVERY.md', 'OKU-BENI.md', 'KULLANIM.md'):
            shutil.copyfile(args.base / name, evidence / ('prior-' + name))
        adapter_report = pacing.apply(stage)
        write(evidence / 'profile-adapter.json', adapter_report)
        write(evidence / 'profile-tests.json', profile_report)
        for name in profile_logs:
            target = evidence / 'profile-logs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(args.profile_evidence.parent / name, target)
        stamp_installer(stage)
        (stage / 'OKU-BENI.md').write_text(README, encoding='utf-8')
        (stage / '1.1.2-SURUM-NOTLARI.md').write_text(NOTES, encoding='utf-8')
        old_usage = (args.base / 'KULLANIM.md').read_text(encoding='utf-8-sig')
        (stage / 'KULLANIM.md').write_text(
            '# Lemmylevni 1.1.2 kullanım kılavuzu\n\n'
            'Güncel kurulum ve iki XeMFG profili için `OKU-BENI.md` ve `1.1.2-SURUM-NOTLARI.md` dosyalarını okuyun. '
            'Aşağıdaki bölümler korunan 1.1 çekirdeğinin işlevlerini ve tarihsel değişikliklerini açıklar.\n\n'
            '---\n\n' + old_usage, encoding='utf-8')
        write(evidence / 'source-manifest.json', snapshot)
        (evidence / 'source-changes.patch').write_bytes(subprocess.check_output(
            ['git', '-C', str(REPO), 'diff', '--binary', BUNDLE_BASE, args.revision]))
        subprocess.run(['git', '-C', str(REPO), 'bundle', 'create', str(evidence / 'source.bundle'),
                        BUNDLE_BASE + '..HEAD'], check=True)
        subprocess.run(['git', '-C', str(REPO), 'bundle', 'verify', str(evidence / 'source.bundle')],
                       check=True, capture_output=True)
        write(evidence / 'user-feedback.json', {
            'schema': 1, 'source': 'Direct user reports in this project conversation',
            'corrected_global_success_claim': True,
            'legacy': {'latencyPacing': 0, 'games': ['Call of Duty Black Ops II', 'Warhammer Space Marine 1'],
                       'reported': 'Original carrier package worked well; latencyPacing=2 patch regressed XeMFG.'},
            'modern': {'latencyPacing': 2, 'game_confirmed': 'Assassins Creed Black Flag Resynced',
                       'other_new_games_verified': False},
            'assistant_executed_physical_game': False,
        })
        info, catalog = read(args.base / INFO), read(args.base / CATALOG)
        historical_base_metadata = {key: copy.deepcopy(value) for key, value in info.items()
                                    if key.startswith('base_') or key == 'installer_base_package_sha256'}
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION,
                    source_revision=args.revision, source_tree=tree, source_ancestor=PARENT,
                    installer_source_revision=args.revision, package_metadata_source_revision=args.revision,
                    installer_source_manifest_sha256=hf7.source.snapshot_digest(snapshot),
                    package_source_manifest_sha256=hf7.source.snapshot_digest(snapshot),
                    release_build=RELEASE, release_channel='main', release_title='İki XeMFG profili ve kararlılık',
                    runtime_rebuilt_in_this_release=False, rebuilt_components=[],
                    source_lineage='Repaired Daniel carrier full package + selectable XeMFG profiles',
                    source_scope='Installer/profile/package only; every runtime/model/shader byte retained',
                    source_recovery_document='SOURCE-RECOVERY.md',
                    source_recovery_archive=EVIDENCE + '/source.bundle',
                    source_recovery_patch=EVIDENCE + '/source-changes.patch',
                    regression_evidence_directory=EVIDENCE, installer_validation='packaging/v112/test_install.py',
                    baseline_seals=copy.deepcopy(PINS), profile_contract={'auto': 'preserve; absent=0',
                    'legacy': 0, 'modern': 2}, physical_gpu_executed=False, game_executed=False,
                    windows_gpu_verified=False, stable_release_accepted=False, stability_guaranteed=False,
                    user_runtime_feedback=EVIDENCE + '/user-feedback.json')
        info.update(base_release_manifest_sha256=PINS[MANIFEST], base_critical_sha256=PINS[CRITICAL],
                    base_release_package_sha256=None, base_installer_source_revision=PARENT,
                    base_test_report_sha256=sha(args.base / TESTS),
                    base_release_validation={'passed': True, 'scope': 'Sealed repaired full-directory identity',
                                             'files': BASE_FILES, 'bytes': BASE_BYTES},
                    base_provenance={'version': baseline['version'], 'release_build': baseline['release_build'],
                                     'runtime_source_revision': baseline['source_revision'],
                                     'installer_source_revision': PARENT, 'seals': copy.deepcopy(PINS),
                                     'kind': 'Carrier full package plus installer metadata repair'},
                    historical_base_metadata=historical_base_metadata,
                    historical_binary_compatibility_fields=['base_package_sha256',
                                                            'installer_base_package_sha256', 'base_source_revision'])
        for record in info['payload_roles'].values():
            record['rebuilt'] = False
            record['inherited_pinned_binary'] = True
            record.pop('inherited_from_package_sha256', None)
            record['inherited_from_package_manifest_sha256'] = PINS[MANIFEST]
        catalog.update(source_revision=args.revision, product_version=VERSION, release_build=RELEASE,
                       release_scope={'installer_profiles_only': True, 'runtime_bytes_preserved': True})
        info['release_scope'] = copy.deepcopy(catalog['release_scope'])
        tests = {'schema': 1, 'version': VERSION, 'release_build': RELEASE, 'source_revision': args.revision,
                 'source_tree': tree, 'profile_tests_passed': True, 'runtime_bytes_preserved': True,
                 'profile_evidence': EVIDENCE + '/profile-tests.json',
                 'historical_runtime_tests': EVIDENCE + '/prior-TEST-SONUCLARI.json',
                 'sealed_installer_evidence': 'Dogrulama/ (external to the sealed package; bound to its critical SHA-256)',
                 'physical_gpu_executed': False, 'game_executed': False, 'windows_game_executed': False}
        write(stage / TESTS, tests)
        info['test_report_sha256'] = sha(stage / TESTS)
        write(stage / INFO, info); write(stage / PAYLOAD, info); write(stage / CATALOG, catalog)
        (stage / 'SOURCE_REVISION.txt').write_text(args.revision + '\n', encoding='utf-8')
        (stage / 'SOURCE-RECOVERY.md').write_text(source_recovery(args.revision), encoding='utf-8')
        # Record only baseline members here; the final seal binds this document,
        # avoiding a receipt that attempts to hash itself.
        preserved = {name: compact(row) for name, row in old.items() if name not in CHANGED}
        write(evidence / 'preserved-baseline-files.json', {
            'baseline_manifest_sha256': PINS[MANIFEST], 'files': preserved,
            'allowed_changed_members': sorted(CHANGED), 'runtime_routes': baseline['runtime'],
        })
        manifest = copy.deepcopy(baseline)
        manifest.update(version=VERSION, source_revision=args.revision, release_build=RELEASE,
                        package_kind='full', base_release_manifest_sha256=PINS[MANIFEST],
                        base_release_package_sha256=None)
        seal.VERSION = VERSION
        seal.seal(stage, manifest)
        report = verify_package(stage, args.base)
        require(hf7.frozen_source(args.revision) == (snapshot, tree), 'Frozen source changed during assembly')
        stage.rename(args.out)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--profile-evidence', type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    print(json.dumps(assemble(args), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
