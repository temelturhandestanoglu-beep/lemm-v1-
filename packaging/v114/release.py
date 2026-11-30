#!/usr/bin/env python3
"""Compose the complete 1.1.4 candidate and ZIP deliveries from sealed 1.1.3."""
from __future__ import annotations

import argparse
import copy
import importlib.util
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
def sibling(name):
    module_name = 'lemmylevni_v114_' + name
    spec = importlib.util.spec_from_file_location(module_name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


ev, installer = sibling('evidence'), sibling('installer')

VERSION, BUILD = ev.VERSION, ev.BUILD
BASE = Path('/workspace/library-files/lemmylevni-1.1.4-20261130/base113')
MANIFEST, CRITICAL, RUNTIME = ('installer/release-manifest.json', 'installer/critical-files.txt',
                               'installer/runtime-files.txt')
PINS = {MANIFEST: '40fd7e12324fd0009825123587e2ee9c82b4c7dfe9979b339470f2ca48ee16c2',
        CRITICAL: '8f297768d0da02dbb3189ee6dd71564b13f64de893c4c60db1284258a95fedb3',
        RUNTIME: '68e51140413c0b3cb4922cc9503bf0443ee1e0cd43fb46427b45b0a2b8d0a3bd'}
UPGRADE_CRITICAL = {
    '1.1.2': '223b99991a7a0bfbd647474b05da7feb8b8df3ca407a4eb82367c874316e6412',
    '1.1.3': PINS[CRITICAL],
}
UPGRADE_REVISIONS = {
    '1.1.2': '13618158c033429e921c77a0c854d4480dc97499',
    '1.1.3': '89d2bd934c325ad486161dc25aedabfd2e3c32d0',
}
CARRIER_SIDECAR = ev.ROLE_PATHS['daniel-carrier'][0] + '.sha256'
OWNED = {path for paths in ev.ROLE_PATHS.values() for path in paths}
METADATA = {MANIFEST, CRITICAL, RUNTIME, 'BUILD-INFO.json', 'installer/h024/payload.json',
            'installer/components.json', 'SOURCE_REVISION.txt', 'TEST-SONUCLARI.json',
            'installer/h024/transaction.ps1', 'installer/h024/layout.ps1',
            'installer/h024/components.ps1', 'installer/h024/v156-metadata.ps1',
            'installer/h024/diagnostics.ps1', 'installer/tr-TR.json', CARRIER_SIDECAR}
DOCS = {'OKU-BENI.md', 'KULLANIM.md', 'SOURCE-RECOVERY.md'}
ADDED = {'1.1.4-OKU.md', 'installer/release114-evidence.json'}
CHANGED = OWNED | METADATA | DOCS
require, sha, read, write, load = ev.require, ev.sha, ev.read, ev.write, ev.load


def helpers(repo):
    seal = load('v114_seal', Path(repo) / 'packaging/v164/build.py')
    seal.VERSION = VERSION
    return seal, seal.common


def inventory(package, manifest):
    values = {row['path']: {key: row[key] for key in ('bytes', 'sha256', 'architecture', 'exports_sha256')}
              for row in manifest['files']}
    for relative in (MANIFEST, CRITICAL):
        path = package / relative
        values[relative] = dict(bytes=path.stat().st_size, sha256=sha(path), architecture='data', exports_sha256='')
    return values


def verify_base(base, repo):
    base = Path(base)
    require(base.is_dir() and not base.is_symlink(), 'Immutable baseline must be a regular directory')
    for relative, digest in PINS.items():
        require(sha(base / relative) == digest, 'Sealed 1.1.3 baseline pin differs: ' + relative)
    seal, _ = helpers(repo)
    manifest = seal.verify_seal(base)
    files = inventory(base, manifest)
    require(manifest['version'] == '1.1.3' and manifest['source_revision'] == ev.BASE_REVISION
            and manifest['release_build'] == 'release-1.1.3' and manifest['package_kind'] == 'full'
            and len(manifest['files']) == 4108 and len(files) == 4110, 'Wrong complete 1.1.3 baseline')
    return manifest, files


def preservation(old, new):
    require(set(old) <= set(new), 'A baseline file was removed')
    require(set(new) - set(old) == ADDED, 'Unexpected new package files')
    changed = {name for name in old if old[name] != new[name]}
    require(changed <= CHANGED, 'Protected baseline bytes changed: ' + ', '.join(sorted(changed - CHANGED)))
    unchanged = {name: old[name] for name in old if name not in changed}
    require('opennr/dlssnr-amd/nr_present_probe.exe' in unchanged, 'Historical upstream probe was replaced')
    return {'baseline_files': len(old), 'unchanged_files': len(unchanged),
            'changed_files': sorted(changed), 'added_files': sorted(ADDED)}, unchanged


def refresh_metadata(base, stage, snapshot, tree, identities, reports, status, gate, adapter, common):
    revision = snapshot['revision']
    info, catalog = read(base / 'BUILD-INFO.json'), read(base / 'installer/components.json')
    old_info = copy.deepcopy(info)
    # The sidecar is a runtime seal, not a new runtime route.
    identities = dict(identities)
    identities[CARRIER_SIDECAR] = common.file_identity(stage / CARRIER_SIDECAR)
    for component in catalog['components']:
        affected = False
        for row in component['files']:
            if row['source'] in identities:
                row.update(identities[row['source']]); affected = True
        if affected:
            component['version'] = VERSION
        if component['id'] == 'mochi':
            component['runtime_build'] = copy.deepcopy(reports['nr'])
            component['native_build'] = copy.deepcopy(reports['native'])
        if component['id'] == 'bridges':
            for role in ('host', 'dxgi', 'd3d9', 'opengl32'):
                relative = ev.ROLE_PATHS[role][0]
                row, = [row for row in component['files'] if row['source'] == relative]
                record = dict(path=row['path'], source=relative, version=VERSION, source_revision=revision,
                              rebuilt=True, inherited_pinned_binary=False, build=reports[role], **identities[relative])
                component['helper_host' if role == 'host' else role + '_proxy'] = record
                if role == 'host':
                    info['helper_host'] = copy.deepcopy(record)
                transport, = [row for row in info['x86_transport'] if row['path'] == relative]
                transport.update(identities[relative], source_revision=revision, rebuilt=True,
                                 inherited_pinned_binary=False, build=reports[role])
                for key in ('inherited_from_package_sha256', 'inherited_from_package_manifest_sha256'):
                    transport.pop(key, None)
    roles = {}
    for role, paths in ev.ROLE_PATHS.items():
        roles[role] = dict(path=paths[0], paths=list(paths), source_revision=revision, rebuilt=True,
                           inherited_pinned_binary=False, build=reports[role], **identities[paths[0]])
    for key in ('d3d9_proxy', 'opengl32_proxy'):
        info.get('inherited_components', {}).pop(key, None)
    info.update(product='Lemmylevni ' + VERSION, product_version=VERSION, release_build=BUILD,
                release_channel=BUILD, source_revision=revision, source_tree=tree,
                source_ancestor=ev.BASE_REVISION, binary_source_revision=revision,
                binary_source_revision_scope='Every rebuilt owned binary is bound to this exact final source',
                installer_source_revision=revision, package_metadata_source_revision=revision,
                installer_source_manifest_sha256=ev.snapshot_digest(snapshot),
                package_source_manifest_sha256=ev.snapshot_digest(snapshot),
                runtime_rebuilt_in_this_release=True, rebuilt_components=list(ev.ROLE_PATHS),
                payload_roles=roles, builds=copy.deepcopy(reports),
                host_sha256=identities[ev.ROLE_PATHS['core'][0]]['sha256'], optiscaler_build=reports['core'],
                mochi_build=reports['nr'], mochi_runtime_source_revision=revision,
                mochi_runtime_sha256=identities[ev.ROLE_PATHS['nr'][0]]['sha256'],
                mochi_runtime_rebuilt=True, mochi_runtime_inherited_pinned_binary=False,
                mochi_native_build=reports['native'], mochi_native_source_revision=revision,
                mochi_native_sha256=identities[ev.ROLE_PATHS['native'][0]]['sha256'],
                nr_replay_build=reports['nr-replay'], daniel_carrier_build=reports['daniel-carrier'],
                core_product_version=VERSION, all_owned_pe_product_version=VERSION,
                release_title='1.1.4 doğrulanmış değişiklikler ve tam paket',
                release_scope={'installer_profiles_only': False, 'owned_binaries_rebuilt': True,
                               'vendor_model_shader_bytes_preserved': True, 'runtime_routes_preserved': True,
                               **status},
                source_scope='Exact final source, owned clean builds, surgical installer and documentation changes',
                source_lineage='Sealed 1.1.3 plus the explicitly accepted final changes',
                installer_validation='packaging/v114/test_install.py',
                regression_evidence_directory='Dogrulama/ (outside the immutable package seal)',
                base_release_manifest_sha256=PINS[MANIFEST], base_critical_sha256=PINS[CRITICAL],
                base_installer_source_revision=ev.BASE_REVISION,
                base_release_package_sha256='f6863aa078399ecebcbd6e2dafb28c314266ad01173439abbc2a79a8a2ebdf7f',
                base_test_report_sha256=sha(base / 'TEST-SONUCLARI.json'),
                baseline_seals=PINS, profile_contract={'auto': 'preserve; absent=0', 'legacy': 0, 'modern': 2},
                new_ini_defaults=installer.DEFAULTS, new_ini_defaults_policy='absent only; preserve every existing value',
                source_recovery_document='SOURCE-RECOVERY.md',
                source_recovery_archive='Lemmylevni-1.1.4-Kaynak.zip (separate ordinary source ZIP)',
                source_recovery_patch=None, physical_gpu_executed=False, windows_gpu_verified=False,
                game_executed=False, stable_release_accepted=False, stability_guaranteed=False,
                release114_gate=gate, installer114_adapter=adapter)
    # Do not mislabel inherited derivation snapshots as today's installer hashes.
    info['historical_113_metadata'] = {key: old_info.get(key) for key in
        ('installer_origin', 'installer_migrations', 'installer_user_preservation', 'nr_submit',
         'release_scope', 'base_provenance', 'prior_delivery_identity', 'source_recovery_archive',
         'source_revision', 'source_tree', 'release_build', 'release113_gate', 'installer113_adapter')}
    info['installer_user_preservation']['packaged_sha256'] = sha(stage / 'installer/h024/transaction.ps1')
    info['base_provenance'] = {'version': '1.1.3', 'source_revision': ev.BASE_REVISION,
                               'seals': PINS, 'kind': 'Exact complete published 1.1.3 package'}
    catalog.update(product_version=VERSION, source_revision=revision, release_build=BUILD,
                   release_scope=copy.deepcopy(info['release_scope']))
    tests = {'schema': 1, 'version': VERSION, 'release_build': BUILD, 'source_revision': revision,
             'source_tree': tree, 'cpu_workflow_passed': True, 'cpu_workflow_groups': 53,
             'owned_clean_builds_passed': True, 'owned_roles': list(ev.ROLE_PATHS), **status,
             'sealed_installer_validation': 'Required separately before ZIP delivery; bound to final critical SHA-256',
             'physical_gpu_executed': False, 'windows_game_executed': False, 'game_executed': False,
             'stability_guaranteed': False, 'gate': gate}
    write(stage / 'TEST-SONUCLARI.json', tests)
    info['test_report_sha256'] = sha(stage / 'TEST-SONUCLARI.json')
    for name in ('BUILD-INFO.json', 'installer/h024/payload.json'):
        write(stage / name, info)
    write(stage / 'installer/components.json', catalog)


def documentation(stage, revision, items, status):
    cell = lambda value: value.replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')
    rows = '\n'.join('| ' + row['id'] + ' | ' + ('Uygulandı' if row['status'] == 'applied' else 'Geri alındı')
                     + ' | ' + ('Tam' if row['acceptance_scope'] == 'full' else 'Kısmi')
                     + ' | ' + cell(row['summary_tr']) + ' |' for row in items)
    reasons = '\n\n'.join('### ' + row['id'] + '\n\nGerekçe: ' + cell(row['why'])
                         + '\n\nSınırlamalar: '
                         + ('; '.join(cell(value) for value in row['limitations']) if row['limitations']
                            else 'Bildirilen kabul ölçütlerinde açık sınırlama yok.') for row in items)
    defaults = '; '.join('`[' + section + ']` altında '
                         + ', '.join('`' + key + '=' + value + '`' for key, value in values.items())
                         for section, values in installer.DEFAULTS.items())
    text = f'''# Lemmylevni 1.1.4 — Tam paket

Arşivi oyun klasörünün dışında çıkarın. Oyunu kapatın; `KUR.bat` dosyasını çalıştırıp oyunun gerçek EXE dosyasını seçin. 1.1.2 veya 1.1.3 yükseltmesinde de aynı EXE'yi seçin. `GERI-AL.bat` önceki kuruluma döner; `KALDIR.bat` kurucunun yönettiği dosyaları kaldırır. Sonradan düzenlenen kullanıcı ayarları korunur.

Bu paket **ön sürümdür**. **Windows/GPU/oyunda test edilmedi.** `Ekler/` içindeki NVIDIA model dosyası ve Daniel NeuralHub kurucusu nedeniyle **paketi herkese açık paylaşmayın**.

## Bu sürümdeki gerçek durum

Kapsam: **{status['status']}**. Kaynak commit'i: `{revision}`. Çalışma zamanı ve PE ürün sürümü `1.1.4`; derleme etiketi `release-1.1.4`.

| Madde | Durum | Kabul kapsamı | Açıklama |
| --- | --- | --- | --- |
{rows}

Tablo yalnız 1.1.4 iş emrindeki C1–C4 kabulünü gösterir. 1.1.3'ten devralınan ve bu iş emrinin dışında kalan sınırlamalar çözülmüş sayılmaz. İlk C1 adayının reddi/geri alması ve eski C2/C3 durdurmaları tarihsel kayıtlarda korunur; kullanıcı düzeltmesinden sonraki kabul sonuçları yukarıdadır. Bütün kendi çalışma zamanı ikilileri aynı son kaynaktan temiz derlenir. Modeller, üçüncü taraf bileşenler, paketteki bağımsız shader dosyaları ve mevcut çalışma zamanı yolları korunur. C4'ün yeniden üretilen gömülü shader'ı yeni çekirdek ikilisinin içindedir.

## Kabul gerekçeleri ve sınırlar

{reasons}

## XeMFG profili

| Seçim | Etki |
| --- | --- |
| auto — Mevcut profili koru | Kayıtlı `latencyPacing` değerini korur; alan yoksa `0` yazar. |
| legacy — Eski oyunlar | Yalnız `latencyPacing=0` seçer. |
| modern — Black Flag Resynced / yeni oyunlar | Yalnız `latencyPacing=2` seçer. |

Modern profil bütün oyunlara varsayılan uygulanmaz. NR motoru, model, kalite, çarpan ve `XeFGFlipQueue=off` politikası ayrı kalır.

## Eksik anahtarlar için varsayılanlar

Kurucu, yalnız anahtar yoksa {defaults} yazar. Kayıtlı değerler değiştirilmez. XeMFG'nin ayrı JSON profil seçimi korunur.

| Bölüm | Anahtar | Varsayılan | Etki |
| --- | --- | --- | --- |
| DlssNr | NrPresentWaitCapMs | 100 | FG kılavuzu yokken ve NrQueueBudgetMs negatifken önceki NR işini bekleme sınırı; 16–4000 ms. 4000, 1.1.3'ün eski bekleme/sınıflama yolunu aynen kullanır. |
| DlssNr | NrChromaFidelity | 0 | Renk sadakati kapalı. 1, uygun SDR NR Colour Guard yolunda kaynak renk tonu/doygunluğunu NR parlaklığına yaklaştırır. 0 çıktısı tabanla aynı kalır. |
| Menu | LemmylevniStatusLine | false | FPS katmanındaki hareket/MFG/sayaç satırı kapalı. |

100 ms sınırı yalnız tanımlanan önceki NR işi beklemesini kapsar; bütün GPU beklemelerinin veya toplam kare gecikmesinin üst sınırı değildir. Sürekli yetişmeyen NR işi 4 saniyelik izleme sonunda eski davranış gibi NR'yi durdurur. FG kılavuzlu 16 ms yolu ve GL/Vulkan geri kopyasının zorunlu beklemesi korunur.

## 60 saniyelik ölçüm

1. Oyunda aynı sorunlu sahneye gelin; yükleme ekranı bittikten sonra **Insert** ile menüyü açın.
2. **MFG telemetri ve gecikme → 60 saniyelik ölçüm başlat** düğmesine basın; menüyü kapatıp 60 saniye oynayın.
3. `OptiScaler.log` ile aynı klasördeki `Lemmylevni-Olcum-<oyun>-YYYYMMDD-HHMMSS.txt` dosyasını geri gönderin. Son özet menüde de görünür.

Başlatma telemetriyi açar; bitiş anlık görüntüleri ve özet dosyası üretildikten sonra önceki ayar geri yüklenir. Ölçüm sırasında menüden telemetri kapatılırsa FG metrikleri `bilinmiyor` olabilir. Present aralıkları 60 saniyelik ölçüme aittir; FG satırı mevcut Recorder'ın bitiş anındaki gözlem penceresidir. Bunlardan fiziksel ekran FPS'i veya oyundaki iyileşme sonucu çıkarılmaz.

## Kanıt kapsamı

Tam CPU koşusu 53 grubun tümünü ve gerçek çıkış günlüklerini kapsar. C1–C4 testleri ve 1.1.4 sürüm testi ayrıca aynı son kaynakta çalıştırılır. Dokuz temiz derleme tarifi on owned PE rolünü üretir; beklenen 349 derleyici çağrısı PCH dahil sayılır ve önbellekten nesne kullanımı sıfırdır. PE sürüm/ABI ve kaynak kimlikleri doğrulanır. Son mühürlü paketle x86/x64 temiz kurulum, 1.1.2 ve 1.1.3 üstüne yükseltme, aynı paketle yeniden kurulum, kendi önceki sürümüne geri alma ve kaldırma için 18 senaryo/72 PowerShell işlemi; ayrıca 32 ayar/profil vakası `Dogrulama/` altındadır.

**Oyunda test edilmedi.** Kurucu kanıtları Linux üzerindeki PowerShell çalışmasına aittir; Windows üzerinde kurulum çalıştırıldığı anlamına gelmez. **Gerçek Windows oyunu veya fiziksel GPU çalıştırılmadı. FPS, oyun kararlılığı veya bütün oyunlarla uyumluluk sonucu üretilmedi.**

`Dogrulama/FILES-SHA256.txt` tüm paket dosyalarının; `Dogrulama/UNCHANGED-SHA256.txt` 1.1.3 ile aynı kalan bütün dosyaların kimliğini listeler. Kaynaklar ayrı `Lemmylevni-1.1.4-Kaynak.zip` içindedir. Tarihsel belgeler ve eski kanıtlar kendi sürümlerine aittir.
'''
    (stage / 'OKU-BENI.md').write_text(text, encoding='utf-8')
    (stage / '1.1.4-OKU.md').write_text(text, encoding='utf-8')
    old_usage = (stage / 'KULLANIM.md').read_text(encoding='utf-8-sig')
    (stage / 'KULLANIM.md').write_text('# Lemmylevni 1.1.4\n\nGüncel kurulum ve doğrulanmış kapsam: `1.1.4-OKU.md`. Aşağıdaki metin tarihsel kullanım bilgisidir.\n\n---\n\n' + old_usage, encoding='utf-8')
    (stage / 'SOURCE-RECOVERY.md').write_text(
        '# 1.1.4 kaynak kimliği\n\nKaynak commit: `' + revision + '`. Dal: `' + ev.BRANCH + '`.\n\n'
        'Ayrı `Lemmylevni-1.1.4-Kaynak.zip`, gerçek izlenen kaynak dosyalarını, dosya modlarını ve SHA-256 envanterini içerir. '
        'Yeni bundle veya base64 kaynak taşıması üretilmedi. Eski paket içindeki tarihsel kurtarma dosyaları değiştirilmeden korunmuştur.\n',
        encoding='utf-8')


def verify_package(package, base, repo, revision):
    package, base, repo = map(Path, (package, base, repo))
    snapshot, tree = ev.frozen_source(repo, revision)
    baseline, old = verify_base(base, repo)
    seal, common = helpers(repo)
    manifest = seal.verify_seal(package)
    files = inventory(package, manifest)
    proof, unchanged = preservation(old, files)
    require(manifest['version'] == VERSION and manifest['release_build'] == BUILD
            and manifest['source_revision'] == revision and manifest['package_kind'] == 'full',
            'Candidate release identity differs')
    strip_hash = lambda rows: [{k: v for k, v in row.items() if k != 'sha256'} for row in rows]
    require(strip_hash(manifest['runtime']) == strip_hash(baseline['runtime']), 'Runtime routing changed')
    info, catalog = read(package / 'BUILD-INFO.json'), read(package / 'installer/components.json')
    require(info == read(package / 'installer/h024/payload.json') and info['product_version'] == VERSION
            and info['source_revision'] == info['installer_source_revision'] == catalog['source_revision'] == revision
            and info['release_build'] == catalog['release_build'] == BUILD,
            'Build/payload/catalog release identity differs')
    require(info['source_tree'] == tree and info['package_source_manifest_sha256'] == ev.snapshot_digest(snapshot),
            'Package is not bound to the exact final source tree')
    require((package / 'SOURCE_REVISION.txt').read_text().strip() == revision
            and info['test_report_sha256'] == sha(package / 'TEST-SONUCLARI.json'), 'Source or test binding differs')
    require(info.get('runtime_rebuilt_in_this_release') is True
            and set(info.get('rebuilt_components', [])) == set(ev.ROLE_PATHS)
            and set(info.get('payload_roles', {})) == set(ev.ROLE_PATHS), 'Owned build role inventory differs')
    sealed_evidence = read(package / 'installer/release114-evidence.json')
    require(info['builds'] == sealed_evidence['build_reports']
            and info['release114_gate'] == sealed_evidence['gate'], 'Sealed build evidence descriptors differ')
    old_catalog = read(base / 'installer/components.json')
    require(catalog['series'] == old_catalog['series'] == '1.1'
            and [c['id'] for c in catalog['components']] == [c['id'] for c in old_catalog['components']],
            'Component series or membership changed')
    for previous, current in zip(old_catalog['components'], catalog['components']):
        require(current['abi'] == previous['abi'] and current['requires'] == previous['requires']
                and current['supported'] == previous['supported'], 'Component ABI contract changed')
        require([{k: v for k, v in r.items() if k not in ('sha256', 'bytes', 'architecture', 'exports_sha256')}
                 for r in current['files']] ==
                [{k: v for k, v in r.items() if k not in ('sha256', 'bytes', 'architecture', 'exports_sha256')}
                 for r in previous['files']], 'Component routing changed')
        for record in current['files']:
            actual = files[record['source']]
            require(all(record[key] == actual[key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                    'Catalog payload identity differs: ' + record['source'])
    versions = load('v114_verify_pe_version', repo / 'tools/pe_version.py')
    expected_version = ev.release_version(repo, versions)
    for role, paths in ev.ROLE_PATHS.items():
        record = info['payload_roles'][role]
        require(record['path'] == paths[0] and record['paths'] == list(paths)
                and record['source_revision'] == revision and record['rebuilt'] is True
                and record['inherited_pinned_binary'] is False, 'Owned role provenance differs: ' + role)
        build = record['build']
        require(build == info['builds'][role] and build.get('source_revision') == revision
                and all(build.get(key) is True for key in ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged'))
                and all(build.get(key) == record[key] for key in ('bytes', 'sha256')),
                'Owned clean build evidence differs: ' + role)
        for relative in paths:
            require(all(record[key] == files[relative][key] for key in ('sha256', 'bytes', 'architecture', 'exports_sha256'))
                    and files[relative]['architecture'] == old[relative]['architecture']
                    and files[relative]['exports_sha256'] == old[relative]['exports_sha256'], 'Owned ABI or hash differs: ' + relative)
            require(versions.verify_pe(package / relative, expected_version) == record['build']['pe_version'],
                    'Owned PE version differs: ' + relative)
    bridges, = [component for component in catalog['components'] if component['id'] == 'bridges']
    require(bridges['helper_host'] == info['helper_host'], 'Helper metadata diverged')
    for record in info['x86_transport']:
        require(record['source_revision'] == revision and record['rebuilt'] is True
                and all(record[key] == files[record['path']][key] for key in ('bytes', 'sha256', 'architecture', 'exports_sha256')),
                'Transport metadata diverged: ' + record['path'])
    require((package / CARRIER_SIDECAR).read_bytes() ==
            (files[ev.ROLE_PATHS['daniel-carrier'][0]]['sha256'] + '\n').encode('ascii'), 'Carrier sidecar differs')
    return {'schema': 1, 'passed': True, 'version': VERSION, 'source_revision': revision,
            'source_tree': info['source_tree'], 'files': len(files), 'bytes': sum(r['bytes'] for r in files.values()),
            'critical_sha256': sha(package / CRITICAL), 'manifest_sha256': sha(package / MANIFEST),
            'runtime_routes_preserved': True, 'owned_abis_preserved': True,
            'physical_gpu_executed': False, 'game_executed': False, **proof}, files, unchanged


def assemble(args):
    for path in (args.out, args.evidence_out):
        require(not path.exists() and not path.is_symlink(), 'Output must be new: ' + str(path))
        require(not path.is_relative_to(args.base) and not path.is_relative_to(args.repo), 'Output overlaps an input')
    snapshot, tree = ev.frozen_source(args.repo, args.revision)
    baseline, old = verify_base(args.base, args.repo)
    seal, common = helpers(args.repo)
    cpu, cpu_files = ev.validate_cpu(args.cpu, snapshot, tree)
    items, item_files, status = ev.validate_items(args.items, snapshot, tree, args.repo)
    identities, reports, binaries, build_files = ev.validate_builds(args.repo, args.builds, snapshot, old, common)
    gate = {'cpu_report_sha256': sha(args.cpu), 'cpu_groups': 53, 'items_report_sha256': sha(args.items),
            'cpu_report_path': 'cpu/' + args.cpu.name, 'items_report_path': 'items/' + args.items.name,
            'owned_binary_sha256': {role: identities[paths[0]]['sha256'] for role, paths in ev.ROLE_PATHS.items()},
            'source_manifest_sha256': ev.snapshot_digest(snapshot), **status}
    gate['clean_build_reports'] = {role: sha((args.builds / ev.BUILD_FILES[role]).parent / 'build-result.json')
                                   for role in ev.SCRIPTS}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.v114-stage-', dir=args.out.parent) as tmp:
        stage = Path(tmp) / 'package'; stage.mkdir()
        for relative in sorted(old):
            target = stage / relative; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(args.base / relative, target)
        for role, paths in ev.ROLE_PATHS.items():
            for relative in paths:
                shutil.copyfile(binaries[role], stage / relative)
                require(common.file_identity(stage / relative) == identities[relative], 'Built binary changed during staging')
        (stage / CARRIER_SIDECAR).write_text(identities[ev.ROLE_PATHS['daniel-carrier'][0]]['sha256'] + '\n', encoding='ascii')
        adapter = installer.apply(stage, old, identities)
        refresh_metadata(args.base, stage, snapshot, tree, identities, reports, status, gate, adapter, common)
        documentation(stage, args.revision, items['items'], status)
        (stage / 'SOURCE_REVISION.txt').write_text(args.revision + '\n', encoding='ascii')
        write(stage / 'installer/release114-evidence.json', {'schema': 1, 'source_revision': args.revision,
              'source_tree': tree, 'gate': gate, 'items': items['items'], 'adapter': adapter,
              'own_binary_identities': identities, 'build_reports': reports,
              'evidence_stage': 'Sealed candidate; exact installer and delivery acceptance are external receipts'})
        manifest = copy.deepcopy(baseline)
        manifest.update(version=VERSION, source_revision=args.revision, release_build=BUILD,
                        base_release_manifest_sha256=PINS[MANIFEST], package_kind='full',
                        release_scope={'owned_binaries_rebuilt': True, 'runtime_routes_preserved': True, **status})
        seal.seal(stage, manifest)
        validation, files, unchanged = verify_package(stage, args.base, args.repo, args.revision)
        require(ev.frozen_source(args.repo, args.revision) == (snapshot, tree), 'Frozen source changed during packaging')
        verify_base(args.base, args.repo)
        args.evidence_out.mkdir(parents=True)
        for group, inputs in (('cpu', cpu_files), ('items', item_files), ('builds', build_files)):
            for relative, source in inputs.items():
                target = args.evidence_out / group / ev.safe_relative(relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                require(not target.exists(), 'Duplicate evidence destination')
                shutil.copyfile(source, target)
                require(sha(source) == sha(target), 'Evidence copy hash differs')
        write(args.evidence_out / 'source-manifest.json', snapshot)
        write(args.evidence_out / 'assembly.json', validation)
        (args.evidence_out / 'FILES-SHA256.txt').write_text(''.join(files[n]['sha256'] + '  ' + n + '\n' for n in sorted(files)))
        (args.evidence_out / 'UNCHANGED-SHA256.txt').write_text(''.join(unchanged[n]['sha256'] + '  ' + n + '\n' for n in sorted(unchanged)))
        stage.rename(args.out)
    return validation


def zip_write(path, members):
    require(not path.exists(), 'Archive already exists')
    require(len({name.casefold() for name in members}) == len(members), 'ZIP member collision')
    expected = {}
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for name, source in sorted(members.items()):
            ev.safe_relative(name)
            if isinstance(source, bytes):
                mode = 0o100644
                record = {'bytes': len(source), 'sha256': sha256(source).hexdigest(), 'mode': mode}
            else:
                require(source.is_file() and not source.is_symlink(), 'Linked or missing archive input')
                mode = stat.S_IFREG | stat.S_IMODE(source.stat().st_mode)
                record = {'bytes': source.stat().st_size, 'sha256': sha(source), 'mode': mode}
            info = zipfile.ZipInfo(name, (2026, 11, 30, 0, 0, 0))
            info.create_system = 3; info.external_attr = mode << 16; info.compress_type = zipfile.ZIP_DEFLATED
            if isinstance(source, bytes):
                archive.writestr(info, source)
            else:
                with source.open('rb') as original, archive.open(info, 'w', force_zip64=True) as target:
                    shutil.copyfileobj(original, target, length=1024 * 1024)
            expected[name] = record
    with zipfile.ZipFile(path) as archive:
        records = archive.infolist()
        require(len(records) == len(expected) and {r.filename for r in records} == set(expected), 'ZIP membership differs')
        for record in records:
            actual = expected[record.filename]
            require(record.file_size == actual['bytes'] and record.external_attr >> 16 == actual['mode']
                    and not record.is_dir() and not stat.S_ISLNK(record.external_attr >> 16), 'ZIP mode or size differs')
            with archive.open(record) as stream:
                import hashlib
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == actual['sha256'], 'ZIP hash differs')
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path), 'files': len(expected),
            'all_members_read_back': True, 'member_manifest': expected}


def source_zip(repo, revision, output):
    snapshot, tree = ev.frozen_source(repo, revision)
    entries = subprocess.check_output(['git', '-C', str(repo), 'ls-tree', '-r', '-z', revision])
    members, rows = {}, []
    prefix = 'Lemmylevni-1.1.4-Kaynak/'
    for entry in entries.split(b'\0'):
        if not entry:
            continue
        metadata, name = entry.split(b'\t', 1); mode, kind, blob = metadata.decode().split()
        relative = name.decode('utf-8'); path = repo / ev.safe_relative(relative)
        require(mode in ('100644', '100755') and kind == 'blob', 'Unsupported source archive member')
        data = path.read_bytes()
        require(sha256(data).hexdigest() == snapshot['files'][relative], 'Source archive input changed')
        require(stat.S_IMODE(path.stat().st_mode) == int(mode, 8) & 0o777, 'Source working-tree mode differs')
        members[prefix + relative] = path
        rows.append({'path': relative, 'bytes': len(data), 'sha256': snapshot['files'][relative], 'mode': mode})
    for name in ('SOURCE_REVISION.txt', 'SOURCE-SHA256.json', 'SOURCE-TREE.txt'):
        require(prefix + name not in members, 'Portable source metadata collides with tracked file')
    members[prefix + 'SOURCE_REVISION.txt'] = (revision + '\n').encode('ascii')
    members[prefix + 'SOURCE-TREE.txt'] = (tree + '\n').encode('ascii')
    members[prefix + 'SOURCE-SHA256.json'] = (json.dumps({'schema': 1, 'revision': revision, 'tree': tree, 'files': rows},
                                                       ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    result = zip_write(output, members)
    require(ev.frozen_source(repo, revision) == (snapshot, tree), 'Source changed while writing ordinary ZIP')
    result.update(source_revision=revision, source_tree=tree, tracked_files=len(rows), newly_created_bundle=False)
    return result


def validate_install_matrix(validation, root, proof, revision):
    require(validation.get('passed') is True and validation.get('input_immutable') is True
            and validation.get('version') == VERSION and validation.get('candidate_revision') == revision
            and validation.get('candidate_critical_sha256') == proof['critical_sha256']
            and validation.get('powershell_executed') is True and validation.get('windows_executed') is False,
            'Completed actual PowerShell matrix bound to this sealed package is required')
    require(validation.get('baseline_versions') == ['1.1.2', '1.1.3']
            and validation.get('baseline_critical_sha256') == UPGRADE_CRITICAL
            and validation.get('baseline_revisions') == UPGRADE_REVISIONS,
            'Both exactly sealed 1.1.2 and 1.1.3 upgrade baselines are required')
    case_ids = [kind + '-' + arch + '-' + profile
                for kind in ('fresh', 'upgrade112', 'upgrade113')
                for arch in ('x86', 'x64') for profile in ('auto', 'legacy', 'modern')]
    require(validation.get('expected_cases') == case_ids and len(validation.get('cases', [])) == 18
            and [row.get('name') for row in validation['cases']] == case_ids
            and all(row.get('passed') is True for row in validation['cases'])
            and validation.get('expected_transactions') == len(validation.get('commands', [])) == 72,
            'Complete 18-case / 72-transaction matrix required')
    for row in validation['cases']:
        if row['name'].startswith('upgrade'):
            version = '1.1.2' if row['name'].startswith('upgrade112-') else '1.1.3'
            require(row.get('baseline_version') == version
                    and row.get('baseline_revision') == UPGRADE_REVISIONS[version]
                    and row.get('exact_baseline_rollback_verified') is True,
                    'Upgrade must verify rollback to its own exact baseline')
    operations = {}
    for name in case_ids:
        profile = name.rsplit('-', 1)[1]
        if name.startswith('fresh-'):
            rows = [('01-candidate-install', 'install', profile, VERSION),
                    ('02-candidate-uninstall', 'uninstall', 'auto', VERSION)]
        else:
            version = '1.1.2' if name.startswith('upgrade112-') else '1.1.3'
            rows = [('01-baseline-install', 'install', 'auto', version),
                    ('02-candidate-upgrade', 'install', profile, VERSION),
                    ('03-candidate-auto-reinstall', 'install', 'auto', VERSION),
                    ('04-rollback-to-' + version.replace('.', ''), 'rollback', 'auto', VERSION),
                    ('05-baseline-uninstall', 'uninstall', 'auto', version)]
        for label, action, selected, version in rows:
            operations[(name, label)] = (action, selected,
                revision if version == VERSION else UPGRADE_REVISIONS[version],
                proof['critical_sha256'] if version == VERSION else UPGRADE_CRITICAL[version])
    require([(row.get('case'), row.get('name')) for row in validation['commands']] == list(operations),
            'Every distinct matrix transaction must execute once in its case sequence')
    require(len({row.get('log') for row in validation['commands']}) == 72,
            'Transactions must have distinct execution logs')
    for row in validation['commands']:
        require(row.get('complete') is True and type(row.get('exit_code')) is int and row['exit_code'] == 0,
                'Installer transaction did not execute successfully')
        require(tuple(row.get(key) for key in ('action', 'profile', 'package_revision', 'package_critical_sha256'))
                == operations[(row['case'], row['name'])],
                'Transaction action, profile or exact package identity differs')
        ev.bound_file(root, {'path': row['log'], 'sha256': row['log_sha256']})
    return 18, 72


def archive(args):
    require(not args.output.exists() and not args.receipt.exists(), 'Delivery output or receipt already exists')
    require(all(not args.output.is_relative_to(root) and not args.receipt.is_relative_to(root)
                for root in (args.package, args.base, args.repo, args.evidence, args.validation, args.defaults)),
            'Delivery output overlaps immutable inputs')
    proof, files, unchanged = verify_package(args.package, args.base, args.repo, args.revision)
    snapshot, tree = ev.frozen_source(args.repo, args.revision)
    gate = read(args.package / 'BUILD-INFO.json')['release114_gate']
    cpu_path = ev.bound_file(args.evidence, {'path': gate['cpu_report_path'], 'sha256': gate['cpu_report_sha256']})
    items_path = ev.bound_file(args.evidence, {'path': gate['items_report_path'], 'sha256': gate['items_report_sha256']})
    ev.validate_cpu(cpu_path, snapshot, tree)
    _, _, status = ev.validate_items(items_path, snapshot, tree, args.repo)
    require(all(gate[key] == value for key, value in status.items()), 'Item terminal decisions changed after sealing')
    for role, digest in gate['clean_build_reports'].items():
        path = ev.bound_file(args.evidence, {'path': 'builds/' + role + '/build-result.json', 'sha256': digest})
        report = read(path)
        require(report == read(args.package / 'BUILD-INFO.json')['builds'][role], 'Build report changed after sealing')
        ev.command_records(path.parent, report)
    validation = read(args.validation / 'results.json')
    installer_cases, installer_transactions = validate_install_matrix(
        validation, args.validation, proof, args.revision)
    defaults = read(args.defaults / 'results.json')
    require(defaults.get('passed') is True and len(defaults.get('cases', [])) == 32
            and all(row.get('passed') is True for row in defaults['cases'])
            and defaults.get('tested_transaction_sha256') == files['installer/h024/transaction.ps1']['sha256']
            and defaults.get('exit_code') == 0 and defaults.get('adapter_applied') is False,
            'Actual final packaged defaults/profile evidence required')
    require(sha(args.defaults / 'powershell.log') == defaults['log_sha256'], 'Defaults log hash differs')
    expected_unchanged = ''.join(unchanged[n]['sha256'] + '  ' + n + '\n' for n in sorted(unchanged))
    expected_files = ''.join(files[n]['sha256'] + '  ' + n + '\n' for n in sorted(files))
    require((args.evidence / 'UNCHANGED-SHA256.txt').read_text() == expected_unchanged
            and (args.evidence / 'FILES-SHA256.txt').read_text() == expected_files, 'Complete hash lists differ')
    members = {'Lemmylevni-1.1.4-Tam/' + name: args.package / name for name in files}
    for label, root in (('', args.evidence), ('kurulum/', args.validation), ('profiller/', args.defaults)):
        for path in sorted(root.rglob('*')):
            require(not path.is_symlink(), 'Linked delivery evidence')
            if path.is_file():
                name = 'Dogrulama/' + label + path.relative_to(root).as_posix()
                require(name not in members, 'Evidence ZIP collision')
                members[name] = path
    result = zip_write(args.output, members)
    require(ev.frozen_source(args.repo, args.revision) == (snapshot, tree), 'Source changed during delivery validation')
    result.update(version=VERSION, source_revision=args.revision, package=proof, installer_cases=installer_cases,
                  installer_transactions=installer_transactions, defaults_cases=32, delivery_ready=True,
                  physical_gpu_executed=False, game_executed=False)
    write(args.receipt, result)
    return {key: value for key, value in result.items() if key != 'member_manifest'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('assemble', 'verify', 'archive', 'source'):
        p = sub.add_parser(name)
        p.add_argument('--repo', type=Path, required=True)
        p.add_argument('--revision', required=True)
        if name != 'source':
            p.add_argument('--base', type=Path, default=BASE)
        if name == 'assemble':
            for key in ('out', 'evidence-out', 'builds', 'cpu', 'items'):
                p.add_argument('--' + key, type=Path, required=True)
        elif name in ('verify', 'archive'):
            p.add_argument('--package', type=Path, required=True)
        if name == 'archive':
            for key in ('evidence', 'validation', 'defaults', 'output', 'receipt'):
                p.add_argument('--' + key, type=Path, required=True)
        if name == 'source':
            p.add_argument('--output', type=Path, required=True)
            p.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    if args.command == 'assemble':
        result = assemble(args)
    elif args.command == 'verify':
        result = verify_package(args.package, args.base, args.repo, args.revision)[0]
    elif args.command == 'archive':
        result = archive(args)
    else:
        require(not args.receipt.exists() and not args.output.is_relative_to(args.repo)
                and not args.receipt.is_relative_to(args.repo), 'Source archive output overlaps or replaces an input')
        result = source_zip(args.repo, args.revision, args.output)
        write(args.receipt, result)
        result = {key: value for key, value in result.items() if key != 'member_manifest'}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
