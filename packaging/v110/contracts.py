"""Fail-closed source, feature and package boundaries for Lemmylevni 1.1.

Feature coverage is a source integration gate. It never establishes physical
GPU or game acceptance; the independent build and installer reports remain
mandatory. A path/symbol reference cannot replace those reports.
"""
from __future__ import annotations

import configparser
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess

VERSION = '1.1'
BASE_REVISION = '5366a762494729e3e8c5c15e19392a5218b1ee59'
UPSTREAM_COMMIT = 'a0b75c37f9cb78d59fee830301607f1a5f72c875'
BASE_MANIFEST_SHA256 = '18d9fe36556292a64b6b425dc7185fcd86a280c7188806bd46273d3652978ca2'
BASE_CRITICAL_SHA256 = '9ea605f284f84597b334133119d7c6c95b8c3bdb5fab747ba0525dd4a1723ead'


class GateError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise GateError(message)


def safe_path(name):
    require(isinstance(name, str) and name and '\\' not in name and '\x00' not in name,
            'Invalid relative path')
    path = PurePosixPath(name)
    require(not path.is_absolute() and '..' not in path.parts and '.' not in path.parts
            and path.as_posix() == name and ':' not in name, 'Unsafe path: ' + name)
    return path


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def official_settings(path):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(Path(path).read_text(encoding='utf-8-sig'))
    return {section + '.' + key for section in parser.sections() for key in parser[section]}


def verify_features(record, required_settings, repo):
    require(record.get('schema') == 1 and record.get('upstream_commit') == UPSTREAM_COMMIT,
            'Feature map belongs to a different upstream source')
    inventory = record.get('official_settings', [])
    require(len(inventory) == len(set(inventory)) and set(inventory) == set(required_settings),
            'Official settings inventory is incomplete or changed')
    features = record.get('features', [])
    require(features and len({row.get('id') for row in features}) == len(features),
            'Feature ids are missing or duplicated')
    covered = set()
    root = Path(repo).resolve()
    for row in features:
        name = row.get('id')
        require(isinstance(name, str) and name, 'Feature id is empty')
        require(row.get('status') == 'implemented', 'Feature pending: ' + name)
        require(row.get('execution') and row.get('tests'), 'Execution/test references missing: ' + name)
        require(row.get('routes') and set(row['routes']) <= {'native', 'compatibility'},
                'Source adapter coverage missing: ' + name)
        require(isinstance(row.get('restrictions'), list), 'Feature restrictions missing: ' + name)
        for entry in row['execution']:
            path = root / safe_path(entry.get('path'))
            require(path.resolve().is_relative_to(root) and path.is_file() and not path.is_symlink(),
                    'Execution path missing or linked: ' + str(path))
            symbol = entry.get('symbol')
            require(isinstance(symbol, str) and symbol and symbol in path.read_text(encoding='utf-8'),
                    'Execution symbol missing: ' + name)
        for relative in row['tests']:
            path = root / safe_path(relative)
            require(path.resolve().is_relative_to(root) and path.is_file() and not path.is_symlink(),
                    'Feature test path missing: ' + str(path))
        controls = row.get('controls', [])
        require(isinstance(controls, list) and all(isinstance(key, str) for key in controls),
                'Feature controls malformed: ' + name)
        covered.update(controls)
    require(set(required_settings) <= covered, 'Official control has no executing feature mapping')
    return dict(features=len(features), settings=len(required_settings),
                gate='source-integration-only', physical_gpu_executed=False)


# File-level scope is deliberately narrower than the whole OptiScaler source.
# Shared adapter/menu edits still need the independent semantic diff review.
SOURCE_PREFIXES = (
    'third_party/mochizuki/', 'OptiScaler/dlssnr/backend/mochizuki_runtime/',
    'OptiScaler/dlssnr/backend/Mochizuki', 'OptiScaler/dlssnr/backend/LemmylevniControls',
    'packaging/v110/', 'docs/releases/1.1/',
)
SOURCE_FILES = {
    # R5: independently reproduced XeFG admission and input bookkeeping fixes.
    'OptiScaler/framegen/xefg/XeFG_Dx12.cpp',
    'docs/superpowers/specs/2026-11-28-r5-stability-design.md',
    'docs/superpowers/plans/2026-11-28-r5-stability.md',
    '.github/workflows/birim-testleri.yml',
    'OptiScaler/dlssnr/backend/LmxxfBackend.cpp', 'OptiScaler/dlssnr/backend/LmxxfBackend.h',
    'OptiScaler/dlssnr/backend/Selector.cpp', 'OptiScaler/dlssnr/backend/Selector.h',
    'OptiScaler/dlssnr/amd/AmdBridge.cpp', 'OptiScaler/dlssnr/amd/PresentExperimental.h',
    'OptiScaler/Config.h', 'OptiScaler/Config.cpp', 'OptiScaler/resource.h',
    'OptiScaler/dllmain.cpp', 'OptiScaler/menu/menu_common.cpp',
    'OptiScaler/OptiScaler.vcxproj', 'OptiScaler/dlssnr/DlssNr_Menu.cpp',
    'OptiScaler/dlssnr/backend/LemmylevniFastStatus.h',
    'OptiScaler/dlssnr/backend/NrEngineAssets.h',
    'OptiScaler/dlssnr/backend/NrMochiShaderFiles.h',
    'OptiScaler/dlssnr/backend/NrAssetModelSelection.h',
    # R2's reviewed removal of retired Mochi choices also updates their enum
    # and status projection. Keep this allowance exact; no other menu/provider.
    'OptiScaler/dlssnr/backend/LemmylevniModelChoice.h',
    'OptiScaler/menu/RuntimeStatusMenu.h',
    'OptiScaler/menu/RuntimeStatusRules.h',
    'tests/lemmylevni_int4_menu.cpp',
    'tests/mochizuki_pal20.cpp',
    'tests/nr_engine_assets.cpp',
    'tests/test_mochizuki_model_alias20.py',
    'tests/mochizuki_model_alias20.cpp.in',
    'tests/optimized_alias_menu_flags.cpp.in',
    'tests/optimized_alias_profile.cpp.in',
    'tests/daniel_swapchain_interop.cpp.in',
    'tests/nr_live_adapter2381.cpp.in',
    'tests/test_daniel_binding_retry.py',
    'tests/mochizuki_idle_owner.cpp.in',
    # Existing regression bodies are kept; fixtures follow the 0.1.0 types and
    # model identities, plus the new external Mochi lifecycle seam.
    'tests/mochizuki_aco20.cpp', 'tests/mochizuki_adapter_selection104.cpp.in',
    'tests/mochizuki_async_owner104.cpp.in', 'tests/mochizuki_fast_frame_plan.cpp',
    'tests/mochizuki_fast_telemetry.cpp', 'tests/nr_fast_single_140.cpp',
    'tests/nr_interleaved_status_155.cpp', 'tests/nr_source_ownership103.cpp.in',
    'tests/nrvk_buffer_cleanup231.cpp', 'tests/renodx_allocation23.cpp.in',
    'tests/runtime_status22.cpp', 'tests/test_mochizuki_adapter_selection104.py',
    'tests/runtime_status_boundary22.cpp.in', 'tests/test_nr_product_runtime_cleanup231.py',
    'tests/test_nr_model_producer_identity.py', 'tests/test_nr_build_contract164.py',
    'tests/model_runtime_identity.cpp.in',
    'tests/nr_stage_timing_abi_140.cpp',
    'tests/test_mochizuki_async_owner104.py', 'tests/test_mochizuki_fast_admission.py',
    'tests/test_mochizuki_fast_status.py', 'tests/test_nr_live_diagnostics.py',
    'tests/test_nrvk_buffer_cleanup231.py', 'tests/test_renodx_allocation23.py',
    'tests/mochizuki_pending_runner104.cpp', 'tests/mochizuki_pending_upload104.cpp',
    'tests/test_mochizuki_pending_upload104.py',
    'tests/nr_prepare2381.cpp.in', 'tests/test_nr_prepare2381.py',
    'tests/pre_sr_admission_140.py',
    'tests/frame_admission_140.py', 'tests/frame_admission_140.cpp',
    'tests/frame_admission_140_runtime.h', 'tests/frame_admission_140_present.h',
    'OptiScaler/menu/LemmylevniTurkish.h',
    'packaging/h025/rebuild/build-mochizuki-cross.py',
    'tools/build-mochizuki-runtime.cmd',
    'tools/build-mochizuki-native-cross.py',
    'tests/lemmylevni_settings_store.cpp', 'tests/lemmylevni_fast_controls.cpp',
    'tests/lemmylevni_turkish_ui.cpp', 'tests/lemmylevni_profile_roundtrip.cpp',
    # The user's 2026-11-27 scope extension permits this reproduced existing
    # Vulkan FG HUD bug only; other provider/runtime paths remain protected.
    'OptiScaler/framegen/nvngx/Nvngx_FG.cpp',
    'tests/custom_fg_runtime.cpp.in', 'tests/test_nvngx_vulkan_hud110.py',
    'docs/superpowers/specs/2026-11-27-mochi110-design.md',
    'docs/superpowers/plans/2026-11-27-mochi110.md',
    # R3's user-authorized NR continuity repair and visible official controls.
    # Only their reviewed tests/plans are added; provider production scope is unchanged.
    'docs/superpowers/plans/2026-11-28-nr-continuity-spec.md',
    'docs/superpowers/plans/2026-11-28-nr-continuity.md',
    # R4 continues the reviewed ACO/native Frame Reuse repair only.
    'docs/superpowers/specs/2026-11-28-r4-continuation.md',
    'docs/superpowers/plans/2026-11-28-r4-stability-continuation.md',
    'tests/f5_history_reuse_s9_fixture.cpp.in', 'tests/present_guide_safety_fixture.cpp.in',
    'tests/guide_export_baseline_r2.cpp.in',
    'tests/mochi_live_identity.cpp.in', 'tests/mochi_live_settings.cpp.in',
    'tests/test_f5_confidence102.py', 'tests/test_f5_continuity.py',
    'tests/test_ffx_guide_gap.py', 'tests/test_guide_export_diagnostics.py',
    'tests/test_legacy_mode_isolation.py', 'tests/test_present_guide_safety.py',
    'tests/test_mochi010_menu_replay.cpp.in', 'tests/test_mochi010_menu_replay.py',
    'tests/test_mochi_live_settings.py', 'tests/test_mochi_live_values.py',
    'tests/test_mochi_native_menu_semantics.py', 'tests/test_xefg_recovery_liveness.py',
    'tests/child_diagnostics_fixture.cpp.in', 'tests/gl_child_lifetime_fixture.cpp.in',
}


def verify_source_scope(changed):
    for name in changed:
        safe_path(name)
        permitted = name in SOURCE_FILES or name.startswith(SOURCE_PREFIXES)
        permitted |= name.startswith('provenance/mochi110-')
        permitted |= name.startswith(('tests/test_mochi110_', 'tests/mochi110_', 'tools/build-mochi110-'))
        require(permitted, 'Source change is outside reviewed 1.1 scope: ' + name)


def source_delta(repo):
    data = subprocess.check_output(['git', '-C', str(repo), 'diff', '--name-only', '-z',
                                    BASE_REVISION, 'HEAD'])
    changed = [name.decode('utf-8') for name in data.split(b'\x00') if name]
    verify_source_scope(changed)
    return changed


def verify_preserved_files(before, after, replaced, added, removed=()):
    before_names, after_names = set(before), set(after)
    replaced, added, removed = set(replaced), set(added), set(removed)
    require(replaced <= before_names and removed <= before_names and not (replaced & removed),
            'Replacement/removal allowlist differs from baseline')
    require(not (added & before_names), 'Added payload overwrites baseline')
    require(after_names == (before_names - removed) | added, 'Package file inventory differs from exact scope')
    for name in before_names - replaced - removed:
        require(before[name] == after[name], 'A protected baseline file changed: ' + name)


def verify_baseline(package):
    root = Path(package)
    require(root.is_dir() and not root.is_symlink(), 'Baseline package missing or linked')
    for relative, digest in [('installer/release-manifest.json', BASE_MANIFEST_SHA256),
                              ('installer/critical-files.txt', BASE_CRITICAL_SHA256)]:
        path = root / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == digest,
                'Pinned rc2 identity differs: ' + relative)
    manifest = read_json(root / 'installer/release-manifest.json')
    require(manifest.get('source_revision') == BASE_REVISION and manifest.get('version') == '1.04'
            and manifest.get('release_build') == 'rc2', 'Baseline version/source differs')
    expected = {row['path']: row for row in manifest['files']}
    require(len(expected) == len(manifest['files']), 'Baseline duplicate file')
    actual = set()
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'Linked baseline file')
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    require(actual == set(expected) | {'installer/release-manifest.json', 'installer/critical-files.txt'},
            'Baseline file inventory differs')
    for name, record in expected.items():
        path = root / safe_path(name)
        require(path.stat().st_size == record['bytes'] and sha(path) == record['sha256'],
                'Baseline file differs: ' + name)
    return manifest
