#!/usr/bin/env python3
"""Assemble the complete Mochi 1.1 base with the reviewed Vulkan FG HUD fix."""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location('mochi110_' + name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


c = load('contracts', HERE / 'contracts.py')
aco_templates = load('aco_templates', HERE / 'aco_templates.py')
identity = load('source_identity', ROOT / 'packaging/h025/rebuild/source_identity.py')
legacy = load('seal', ROOT / 'packaging/v164/build.py')
legacy.VERSION, legacy.RELEASE_BUILD = '1.1', 'base-r5'
common, require, sha, read = legacy.common, c.require, c.sha, c.read_json
ROLES = {'core': ('OptiScaler.dll', 'opennr/OptiScaler.dll', 283),
         'nr': ('MochizukiNrRuntime.dll', 'opennr/MochizukiNrRuntime.dll', 7),
         'native': ('MochizukiNative.dll', 'opennr/MochizukiNative.dll', 42)}
NATIVE_RUNTIME_DESTINATION = 'dlssnr-amd/lemmylevni/MochizukiNative.dll'
RETIRED_LEGACY_PREFIXES = ('aco/experimental/', 'experimental/', 'aco/int4/', 'int4/')
EXPORTS = {'core': '7b303a769e884742f05217f8f0b885841f11b7bc4fdc40e6760bda2cecf3a117',
           'nr': '0ee28ec2cc98dfb92213fd81d5325d6af199d7920968b674c377975a216bffc2',
           'native': hashlib.sha256(b'1\tMochizukiNativeGetApi\n').hexdigest()}
REPLACED = {
    'opennr/OptiScaler.dll', 'opennr/MochizukiNrRuntime.dll',
    'BUILD-INFO.json', 'SOURCE_REVISION.txt', 'TEST-SONUCLARI.json',
    'installer/h024/payload.json', 'installer/components.json',
    'installer/release-manifest.json', 'installer/critical-files.txt', 'installer/runtime-files.txt',
    'installer/h024/install.ps1', 'installer/h024/transaction.ps1',
    'installer/h024/components.ps1', 'installer/h024/v156-metadata.ps1',
    'installer/h024/diagnostics.ps1', 'installer/tr-TR.json',
    'OKU-BENI.md', 'KULLANIM.md', 'KNOWN-LIMITATIONS.md', 'RAPOR-KAPSAMI.md',
    'SOURCE-RECOVERY.md',
}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def tree_hashes(root):
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'Linked package file: ' + str(path))
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha(path)
    return result


def runtime_routes(before, assets):
    rows = []
    for row in before:
        row = dict(row)
        name = row['destination']
        c.safe_path(name); c.safe_path(row['source'])
        if name.startswith('dlssnr-amd/'):
            relative = name[len('dlssnr-amd/'):]
            # The old Experimental/INT4 graphs are retired. The new official
            # optimized INT4 records are added below from the official payload.
            if relative.startswith(RETIRED_LEGACY_PREFIXES):
                continue
            # Keep the custom runtime programs used by the new-core adapter.
            if relative.startswith('shaders/runtime/st_') or relative.startswith('shaders/runtime/fast-single-source/'):
                rows.append(dict(row))
            row['destination'] = 'dlssnr-amd/legacy104/' + relative
        rows.append(row)
    for name, record in assets['files'].items():
        c.safe_path(name)
        if name.startswith('dlssnr-amd/'):
            rows.append(dict(destination=name, source='mochi110/' + name,
                             sha256=record.get('sha256', '')))
    seen = set()
    for row in rows:
        key = row['destination'].casefold()
        require(key not in seen, 'Runtime path collision: ' + key)
        seen.add(key)
    return sorted(rows, key=lambda row: row['destination'])


def retired_package_files(before):
    """An exact, bounded removal list; other providers and user data are outside it."""
    result = set()
    for name in before:
        for root in ('normal/dlssnr-amd/', 'opennr/dlssnr-amd/', 'compat-assets/dlssnr-amd/'):
            if name.startswith(root) and name[len(root):].startswith(RETIRED_LEGACY_PREFIXES):
                result.add(name)
    result.update(name for name in ('compat-model-tools/dlssnr-int4-weights.exe',
                                   'compat-model-tools/dlssnr-int4.sha256') if name in before)
    return result


def validate_runtime_footprint(before, after):
    # H024 owns each runtime destination's first path component on x64.
    # Preserve that exact rc2 set so upgrades keep their verified snapshots.
    roots = lambda rows: {c.safe_path(row['destination']).parts[0] for row in rows}
    old, new = roots(before), roots(after)
    require(old == new, 'Runtime root footprint differs from rc2: added=' + repr(sorted(new - old)) +
            ', removed=' + repr(sorted(old - new)))


def replace_once(text, before, after):
    require(text.count(before) == 1, 'Pinned installer seam changed: ' + before[:80])
    return text.replace(before, after)


def patch_transaction(text):
    before = '$assets=Prepare-H024Assets $Package $runtime $Game $Engine $Models $ModelDll $Binding -RuntimeGame $runtimeGame -StageRoot $stage'
    after = before.replace('Prepare-H024Assets', 'Prepare-Mochi110Assets') + "\n    $retiredMochi=Remove-Mochi110RetiredAssets -Runtime $runtime -ManifestPath (Join-Path $Package 'evidence/1.1/mochi110-assets.json') -RuntimeMap $map\n    $assets=Update-Mochi110RetiredReceipt -Assets $assets -Cleanup $retiredMochi"
    return replace_once(text, before, after)


def patch_asset_receipt(text):
    # Cleanup counts describe this invocation, not the installed state. Keeping
    # them here would make an identical reinstall overwrite the upgrade's
    # rollback target. Persistent retirement/readiness stays in int4/mochi110.
    return replace_once(text, "int4=$assets['int4']}",
                        "int4=$assets['int4'];mochi110=$assets['mochi110']}")


def patch_components(text):
    # Preserve component ownership, ABI checks and every other provider pin.
    # Only model paths and the Mochi readiness projection advance to 0.1.0.
    pattern = r"\$pins=@\{'dlssnr\.bin'=[^\r\n]+\}"
    found = re.findall(pattern, text)
    require(len(found) == 1, 'Pinned component model map changed')
    text = text.replace(found[0], "$pins=@{};foreach($pin in (Get-Mochi110ModelPins).GetEnumerator()){$pins[(L11-GameRelative $Layout runtime $pin.Key)]=$pin.Value}")
    before = """    $name=[IO.Path]::GetFileName($file.path);$expected=L11-GameRelative $Layout runtime ('dlssnr-amd/'+$name)
    if($id -ne 'models' -or -not $pins.ContainsKey($name) -or $file.path -cne $expected)"""
    after = """    if($id -ne 'models' -or -not $pins.ContainsKey($file.path))"""
    text = replace_once(text, before, after)
    before = """    $name=[IO.Path]::GetFileName($file.path)
    if(-not $pins.ContainsKey($name) -or $file.sha256 -cne $pins[$name] -or $file.architecture -cne 'data')"""
    after = """    if(-not $pins.ContainsKey($file.path) -or $file.sha256 -cne $pins[$file.path] -or $file.architecture -cne 'data')"""
    text = replace_once(text, before, after)
    start = text.index(" $directory=Get-L20RefreshPath $Game $Stage $Layout $Roots 'dlssnr-amd'")
    end = text.index(" $receipt|Add-Member -NotePropertyName product_version", start)
    text = text[:start] + """ $selection=Get-Mochi110Selection '' -HostIni $opti -NetworkIni $network
 $required=@($selection.required)
 $pins=Get-Mochi110ModelPins
 $verified=@{}
 foreach($relative in $pins.Keys){if($verifiedModels[$relative] -ceq $pins[$relative]){$verified[$relative]=$true}}
 foreach($relative in $required){if(-not $verified[$relative]){$mochiReady=$false}}
 $receipt.available.mochizuki=$mochiReady
 $receipt|Add-Member -NotePropertyName mochi110 -NotePropertyValue (Get-Mochi110Readiness $selection $verified) -Force
 $retired=@{files_ready=$false;reason='retired';message='Eski INT4 Mixed kaldırıldı; resmî optimize modeller korunur.';classic_model_verified=[bool]$verified['dlssnr-amd/CC_SILVER_AARDWOLD.bin'];int4_model_verified=$false;classic_source_eligible=$false;classic_recovery_requested=$false;missing_files=@();hardware_verified=$false}
 $receipt|Add-Member -NotePropertyName int4 -NotePropertyValue $retired -Force
""" + text[end:]
    return text


def stage_installer(tree, repo):
    path = tree / 'installer/h024/install.ps1'
    text = path.read_text(encoding='utf-8-sig')
    text = replace_once(text, ". (Join-Path $PSScriptRoot 'assets.ps1')",
                        ". (Join-Path $PSScriptRoot 'assets.ps1');. (Join-Path $PSScriptRoot 'mochi110-assets.ps1');. (Join-Path $PSScriptRoot 'mochi110-retired-assets.ps1')")
    path.write_text(text, encoding='utf-8-sig')
    path = tree / 'installer/h024/transaction.ps1'
    text = patch_transaction(path.read_text(encoding='utf-8-sig'))
    text = replace_once(text, '    H024-OptimizedDefault $runtime',
                        '    # 1.1 preserves saved model choices; the runtime migrates their meanings atomically.')
    text = patch_asset_receipt(text)
    path.write_text(text, encoding='utf-8-sig')
    for name in ('transaction.ps1', 'components.ps1', 'v156-metadata.ps1', 'diagnostics.ps1'):
        path = tree / 'installer/h024' / name
        text = path.read_text(encoding='utf-8-sig')
        if name == 'components.ps1': text = patch_components(text)
        # Exact current product labels only. H024 is the durable receipt schema.
        text = text.replace("product_version='1.04'", "product_version='1.1'")
        text = text.replace("-NotePropertyName product_version -NotePropertyValue '1.04'",
                            "-NotePropertyName product_version -NotePropertyValue '1.1'")
        if name == 'diagnostics.ps1':
            text = replace_once(text, "version='1.04'", "version='1.1'")
        path.write_text(text, encoding='utf-8-sig')
    path = tree / 'installer/tr-TR.json'
    catalog = read(path)
    catalog = {key: value.replace('Lemmylevni 1.04', 'Lemmylevni 1.1') if isinstance(value, str) else value
               for key, value in catalog.items()}
    write(path, catalog)
    shutil.copyfile(repo / 'packaging/v110/mochi-assets.ps1', tree / 'installer/h024/mochi110-assets.ps1')
    shutil.copyfile(repo / 'packaging/v110/mochi-retired-assets.ps1', tree / 'installer/h024/mochi110-retired-assets.ps1')


def validate_recipe(report,role):
    scripts={'core':'packaging/h025/rebuild/build-optiscaler-cross.py',
             'nr':'packaging/h025/rebuild/build-mochizuki-cross.py',
             'native':'tools/build-mochizuki-native-cross.py'}
    require(report.get('build_script_sha256')==sha(ROOT/scripts[role]),'Build recipe identity differs: '+role)
    if role=='nr':
        require(report.get('upstream_recipe_sha256')==sha(ROOT/'tools/build-mochizuki-runtime.cmd'),
                'Compatibility runtime recipe identity differs')
    if role=='native':
        recipe=ROOT/'third_party/mochizuki/windows/build/build_asi.sh'
        require(report.get('official_build_recipe_sha256')==sha(recipe),'Native upstream recipe identity differs')
        official=set(re.findall(r'-c (windows/src/(?:core|pe)/[A-Za-z0-9_]+\.cpp)\b',recipe.read_text()))
        expected={'third_party/mochizuki/'+name for name in official}
        expected|={'OptiScaler/dlssnr/backend/MochizukiNative.cpp'}
        expected|={'OptiScaler/include/imgui/'+name+'.cpp' for name in ('imgui','imgui_draw','imgui_tables','imgui_widgets','imgui_impl_dx11','imgui_impl_vulkan','imgui_impl_dx12')}
        expected|={'third_party/minhook/src/'+name+'.c' for name in ('hook','buffer','trampoline','hde/hde64')}
        actual=report.get('compiled_source_files',[])
        require(len(expected)==42 and len(actual)==42 and set(actual)==expected and
                report.get('official_route_source_files')==sorted(official),
                'Native source-unit manifest is incomplete or substituted')


def validate_build(directory, role, snapshot):
    file, _, count = ROLES[role]
    report = read(directory / 'build-result.json')
    validate_recipe(report,role)
    require(all(report.get(key) is True for key in
                ('passed', 'full_clean_build', 'source_matches_revision', 'source_unchanged')),
            'Incomplete or dirty build: ' + role)
    require(report.get('release_evidence', True) is True, 'Diagnostic build is not release evidence')
    require(report.get('source_revision') == snapshot['revision'] and
            report.get('source_manifest_sha256') == identity.snapshot_digest(snapshot) and
            report.get('source_manifest_sha256_after') == identity.snapshot_digest(snapshot),
            'Build source identity differs: ' + role)
    require(read(directory / 'source-manifest.json') == snapshot, 'Different source manifest: ' + role)
    require(report.get('compiled_translation_units') == count, 'Incomplete source-unit coverage: ' + role)
    binary = directory / file
    actual = common.file_identity(binary)
    require(actual['architecture'] == 'x64' and actual['sha256'] == report.get('sha256') and
            actual['bytes'] == report.get('bytes') and actual['exports_sha256'] == EXPORTS[role],
            'Binary bytes, architecture or exact ABI differ: ' + role)
    if role == 'core':
        for name in ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders'):
            require(report.get(name, {}).get('passed') is True, 'Existing shader gate failed: ' + name)
    if role == 'native':
        require(report.get('source_built_native_routes') is True, 'Full native adapter was not built')
        probe = directory / 'nr_present_probe.exe'
        require(probe.is_file() and common.file_identity(probe)['architecture']=='x64' and
                sha(probe) == report.get('present_probe_sha256'), 'Native probe missing or incompatible')
    return binary, report, actual


def feature_gate(repo):
    features = read(repo / 'provenance/mochi110-features.json')
    defaults = repo / 'provenance/mochi110-defaults.ini'
    require(sha(defaults) == features['official_default_ini_sha256'], 'Official defaults identity changed')
    return c.verify_features(features, c.official_settings(defaults), repo)


def assemble(args):
    repo, baseline, official, tree = (getattr(args, k).resolve() for k in ('repo', 'baseline', 'official', 'out'))
    require(not tree.exists() and not tree.is_relative_to(repo) and not repo.is_relative_to(tree),
            'Choose an absent package output outside the source tree')
    require(not tree.is_relative_to(baseline) and not tree.is_relative_to(official), 'Output overlaps inputs')
    require(all(not tree.is_relative_to(path.resolve()) and not path.resolve().is_relative_to(tree)
                for path in (args.core_build,args.nr_build,args.native_build,args.tests)),
            'Package output overlaps build/test evidence')
    snapshot = identity.source_snapshot(repo)
    require(not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain']).strip(),
            'Package requires a clean committed source tree')
    changed = c.source_delta(repo)
    feature = feature_gate(repo)
    original = c.verify_baseline(baseline)
    assets = read(repo / 'provenance/mochi110-assets.json')
    require(assets['upstream_commit'] == c.UPSTREAM_COMMIT, 'Wrong official payload source')
    require(assets['legacy104']['baseline_revision'] == c.BASE_REVISION, 'Wrong legacy data source')
    for relative, row in {**assets['files'], **assets.get('reference_files', {})}.items():
        path = official / c.safe_path(relative)
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == row['bytes'] and
                sha(path) == row['sha256'], 'Official payload changed: ' + relative)
    aco_templates.verify_native_templates(official / 'dlssnr-amd', assets['files'], require)
    for relative, row in assets['legacy104']['files'].items():
        path = baseline / c.safe_path(row['source'])
        require(path.is_file() and path.stat().st_size == row['bytes'] and sha(path) == row['sha256'],
                'Legacy model/shader input changed: ' + relative)
    builds = {role: validate_build(getattr(args, role + '_build').resolve(), role, snapshot) for role in ROLES}
    cpu = read(args.tests / 'results.json')
    require(cpu.get('passed') is True and cpu.get('source_unchanged') is True and
            cpu.get('source_commit') == snapshot['revision'] and
            cpu.get('source_manifest_sha256') == identity.snapshot_digest(snapshot) and
            cpu.get('workflow_sha256') == sha(repo / '.github/workflows/birim-testleri.yml'),
            'Full current CPU workflow has not passed on this source')
    require(cpu.get('steps') and all(row.get('exit') == 0 for row in cpu['steps']), 'Failed CPU workflow step')
    expected_steps=[step for step in yaml.safe_load((repo / '.github/workflows/birim-testleri.yml').read_bytes())['jobs']['test']['steps'] if 'run' in step]
    require(len(cpu['steps'])==len(expected_steps), 'CPU workflow evidence omitted a step')
    for row,expected in zip(cpu['steps'],expected_steps):
        require(row.get('name')==expected.get('name') and
                (args.tests / c.safe_path(row['script'])).read_text()==expected['run'],
                'CPU workflow evidence has a substituted or reordered step')
    before = tree_hashes(baseline)
    removed = retired_package_files(before)
    shutil.copytree(baseline, tree)
    for relative in sorted(removed):
        (tree / c.safe_path(relative)).unlink()
    for relative in assets['files']:
        target = tree / 'mochi110' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(official / relative, target)
    for relative in assets.get('reference_files', {}):
        target = tree / 'mochi110' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(official / relative, target)
    for role, (binary, _, _) in builds.items():
        shutil.copyfile(binary, tree / ROLES[role][1])
    shutil.copyfile(args.native_build / 'nr_present_probe.exe', tree / 'opennr/nr_present_probe.exe')
    stage_installer(tree, repo)
    manifest = copy.deepcopy(original)
    manifest.update(version='1.1', release_build='base-r5', source_revision=snapshot['revision'],
                    base_release_manifest_sha256=c.BASE_MANIFEST_SHA256,
                    base_release_package_sha256='1c13db4e77c538ea121f1eb0c471905676dd4236efaf9ba85980f82cebc78ded',
                    package_kind='full-mochi-010-base',
                    mochi110=dict(upstream=c.UPSTREAM_COMMIT, official_assets=len(assets['files']),
                                  legacy_assets=len(assets['legacy104']['files']), feature_gate=feature))
    manifest['runtime'] = runtime_routes(original['runtime'], assets)
    manifest['runtime'].append(dict(destination=NATIVE_RUNTIME_DESTINATION, source='opennr/MochizukiNative.dll', sha256=builds['native'][2]['sha256']))
    manifest['runtime'].append(dict(destination='dlssnr-amd/lemmylevni/nr_present_probe.exe', source='opennr/nr_present_probe.exe', sha256=sha(tree / 'opennr/nr_present_probe.exe')))
    validate_runtime_footprint(original['runtime'], manifest['runtime'])
    catalog = read(tree / 'installer/components.json')
    catalog['source_revision'] = snapshot['revision']
    for component in catalog['components']:
        if component['id'] == 'core':
            component['version'] = '1.1'
            for row in component['files']:
                if row['source'] == ROLES['core'][1]: row.update(builds['core'][2])
        if component['id'] == 'mochi':
            component.update(version='0.1.0-lemmylevni-1.1', upstream_commit=c.UPSTREAM_COMMIT,
                             runtime_build=builds['nr'][1], native_build=builds['native'][1])
            component['files'] = [dict(scope='runtime', path=row['destination'], source=row['source'],
                                       **common.file_identity(tree / row['source']), selector='')
                                  for row in manifest['runtime'] if row['destination'].startswith('dlssnr-amd/')
                                  or row['destination'] in ('MochizukiNrRuntime.dll', 'nr_present_probe.exe')]
    write(tree / 'installer/components.json', catalog)
    previous_info = read(baseline / 'BUILD-INFO.json')
    info = copy.deepcopy(previous_info)
    info.update(product='Lemmylevni 1.1', product_version='1.1', release_build='base-r5', source_revision=snapshot['revision'],
                binary_source_revision=snapshot['revision'], source_ancestor=c.BASE_REVISION,
                source_lineage='Mochi update, bounded Vulkan FG HUD guard/failure fix and R5 XeFG input/status admission fixes from exact Lemmylevni 1.04 rc2; other provider/helper payloads retained.',
                installer_source_revision=snapshot['revision'], installer_source_manifest_sha256=identity.snapshot_digest(snapshot),
                installer_validation='packaging/v110/run_installer.py', installer_base_package_sha256=manifest['base_release_package_sha256'],
                rebuilt_components=['core', 'nr-runtime', 'mochi-native'],
                builds={role: result[1] for role, result in builds.items()},
                host_sha256=builds['core'][2]['sha256'], optiscaler_build=builds['core'][1],
                mochi_runtime_source_revision=snapshot['revision'], mochi_runtime_sha256=builds['nr'][2]['sha256'],
                mochi_build=builds['nr'][1], mochi_native_build=builds['native'][1],
                mochi_runtime_rebuilt=True, mochi_runtime_inherited_pinned_binary=False,
                base_source_revision=c.BASE_REVISION, base_release_manifest_sha256=c.BASE_MANIFEST_SHA256,
                base_critical_sha256=c.BASE_CRITICAL_SHA256,
                release_channel='base-r5', stable_release_accepted=False, windows_gpu_verified=False,
                fps_gain_verified=False, ghosting_elimination_verified=False,
                release_validation='Exact sealed package installer evidence is delivered separately with its SHA-256.',
                regression_evidence_directory='evidence/1.1', runtime_rows=len(manifest['runtime']),
                source_scope=changed, mochi010_feature_coverage=feature,
                inherited_components={item['id']: dict(version=item.get('version'), source_revision=c.BASE_REVISION)
                                      for item in catalog['components'] if item['id'] not in ('core', 'mochi')},
                prior_delivery_identity=dict(source_revision=c.BASE_REVISION, manifest_sha256=c.BASE_MANIFEST_SHA256,
                                             critical_sha256=c.BASE_CRITICAL_SHA256))
    write(tree / 'BUILD-INFO.json', info)
    write(tree / 'installer/h024/payload.json', info)
    (tree / 'SOURCE_REVISION.txt').write_text(snapshot['revision'] + '\n')
    evidence = tree / 'evidence/1.1'
    evidence.mkdir(parents=True)
    write(evidence / 'source-manifest.json', snapshot)
    write(evidence / 'baseline-identity.json', info['prior_delivery_identity'])
    for role, result in builds.items(): write(evidence / (role + '-build.json'), result[1])
    write(evidence / 'cpu-results.json', cpu)
    for row in cpu['steps']:
        for key in ('script', 'log'):
            path = args.tests / c.safe_path(row[key])
            require(sha(path) == row[key + '_sha256'], 'CPU evidence changed: ' + row[key])
            target = evidence / 'cpu' / row[key]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    for path in sorted((repo / 'provenance').glob('mochi110-*')):
        shutil.copyfile(path, evidence / path.name)
    docs = {'OKU-BENI.md': 'OKU.md', 'KULLANIM.md': 'OKU.md', 'KNOWN-LIMITATIONS.md': 'SINIRLAR.md',
            'RAPOR-KAPSAMI.md': 'TEST-KAPSAMI.md', '1.1-YENILIKLER.md': 'YENILIKLER.md',
            'SOURCE-RECOVERY.md': 'SOURCE-RECOVERY.md'}
    for destination, source in docs.items():
        shutil.copyfile(repo / 'docs/releases/1.1' / source, tree / destination)
    for name in ('LICENSE',):
        target = tree / 'mochi110' / name
        shutil.copyfile(repo / 'third_party/mochizuki' / name, target)
    report = dict(schema=1, version='1.1', source_revision=snapshot['revision'],
                  compile_passed=True, cpu_workflow_passed=True, cpu_workflow_steps=len(cpu['steps']),
                  source_feature_gate=feature, windows_executed=False, physical_gpu_executed=False,
                  game_executed=False, stability_guaranteed=False,
                  installer_evidence='Separate report bound to installer/critical-files.txt SHA-256; not inferred from compilation.')
    write(tree / 'TEST-SONUCLARI.json', report)
    legacy.seal(tree, manifest)
    after = tree_hashes(tree)
    added = set(after) - set(before)
    require(all(name.startswith(('mochi110/', 'evidence/1.1/')) or name in
                {'opennr/MochizukiNative.dll', 'opennr/nr_present_probe.exe',
                 'installer/h024/mochi110-assets.ps1', 'installer/h024/mochi110-retired-assets.ps1', '1.1-YENILIKLER.md'} for name in added),
            'An added package file is outside Mochi scope')
    c.verify_preserved_files(before, after, REPLACED, added, removed)
    protected = {name: digest for name, digest in before.items() if name not in REPLACED and name not in removed}
    write(evidence / 'protected-baseline-files.json', dict(schema=1, baseline=c.BASE_REVISION, files=protected))
    write(evidence / 'retired-legacy-files.json', dict(schema=1, reason='User requested removal of old Experimental and INT4 Mixed models',
          files={name: before[name] for name in sorted(removed)}, official_optimized_int4_preserved=True))
    legacy.seal(tree, manifest)
    c.verify_preserved_files(before, tree_hashes(tree), REPLACED, set(tree_hashes(tree)) - set(before), removed)
    require(identity.source_snapshot(repo) == snapshot, 'Source changed during packaging')
    result = verify_package(tree)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def verify_package(tree):
    tree = tree.resolve()
    manifest = legacy.verify_seal(tree)
    info = read(tree / 'BUILD-INFO.json')
    require(info['product'] == 'Lemmylevni 1.1' and manifest['version'] == info['product_version'] == '1.1' and manifest['release_build'] == info['release_build'] == 'base-r5',
            'Wrong package version')
    require(manifest['source_revision'] == info['source_revision'] == (tree / 'SOURCE_REVISION.txt').read_text().strip(),
            'Package source identities disagree')
    require(read(tree / 'installer/h024/payload.json') == info, 'Installer payload provenance differs')
    frozen = read(tree / 'evidence/1.1/source-manifest.json')
    require(frozen['revision'] == info['source_revision'], 'Frozen source identity differs')
    protected = read(tree / 'evidence/1.1/protected-baseline-files.json')
    require(protected['baseline'] == c.BASE_REVISION, 'Protected baseline differs')
    for relative, digest in protected['files'].items():
        require(sha(tree / c.safe_path(relative)) == digest, 'Protected component changed: ' + relative)
    assets = read(tree / 'evidence/1.1/mochi110-assets.json')
    retired = read(tree / 'evidence/1.1/retired-legacy-files.json')
    require(all(not (tree / c.safe_path(name)).exists() for name in retired['files']),
            'A retired legacy model asset re-entered the package')
    for relative, row in assets['files'].items():
        path = tree / 'mochi110' / c.safe_path(relative)
        require(sha(path) == row['sha256'] and path.stat().st_size == row['bytes'], 'Official asset changed')
    routes = {row['destination']: row for row in manifest['runtime']}
    require(len(routes) == len(manifest['runtime']), 'Duplicate runtime route')
    require(routes.get(NATIVE_RUNTIME_DESTINATION, {}).get('source') == ROLES['native'][1] and
            all(name.casefold() != 'mochizukinative.dll' for name in routes),
            'Native module is not installed at its private managed path')
    for relative in assets['files']:
        if relative.startswith('dlssnr-amd/'):
            require(routes.get(relative, {}).get('source') == 'mochi110/' + relative,
                    'Official asset not installed: ' + relative)
    for relative, row in assets['legacy104']['files'].items():
        require(routes.get('dlssnr-amd/legacy104/' + relative, {}).get('source') == row['source'],
                'Legacy model data not installed: ' + relative)
    require(routes.get('dlssnr-amd/lemmylevni/nr_present_probe.exe', {}).get('source')=='opennr/nr_present_probe.exe',
            'Source-built native Present probe is not installed at the embedded menu path')
    for role, (_, relative, count) in ROLES.items():
        actual = common.file_identity(tree / relative)
        report = read(tree / ('evidence/1.1/' + role + '-build.json'))
        require(actual['sha256'] == report['sha256'] and actual['exports_sha256'] == EXPORTS[role] and
                report['source_manifest_sha256'] == identity.snapshot_digest(frozen) and
                report['compiled_translation_units'] == count and report['passed'] is True,
                'Packaged build differs: ' + role)
    return dict(schema=1, version='1.1', source_revision=info['source_revision'],
                files=len(manifest['files']) + 2, protected_files=len(protected['files']),
                bytes=sum(p.stat().st_size for p in tree.rglob('*') if p.is_file()),
                critical_sha256=sha(tree / 'installer/critical-files.txt'),
                manifest_sha256=sha(tree / 'installer/release-manifest.json'),
                physical_gpu_verified=False, passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    stage = sub.add_parser('assemble')
    for key in ('repo', 'baseline', 'official', 'core-build', 'nr-build', 'native-build', 'tests', 'out'):
        stage.add_argument('--' + key, type=Path, required=True)
    check = sub.add_parser('verify')
    check.add_argument('--package', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'assemble': assemble(args)
    else: print(json.dumps(verify_package(args.package), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
