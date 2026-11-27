#!/usr/bin/env python3
"""Inventory pinned upstream controls without claiming source presence proves execution."""
from __future__ import annotations
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import re

COMMIT = 'a0b75c37f9cb78d59fee830301607f1a5f72c875'
PREFIX = 'third_party/mochizuki/windows/src/'


def ini(path):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(path.read_text(encoding='utf-8-sig'))
    return {section + '.' + key: value for section in parser.sections() for key, value in parser[section].items()}


def table(path):
    # The actual Key table, not help strings that happen to repeat a key name.
    return sorted(set(re.findall(r'\{\s*"([A-Za-z][A-Za-z0-9]*)"\s*,\s*(?:renodx_keys::)?k(?:Bool|Uint|Float|Text)', path.read_text())))


def feature_for(setting):
    section, key = setting.split('.', 1)
    if section.startswith('CC_'):
        return 'network_model_and_precision'
    if section == 'Network':
        if key in {'Model', 'Hotkey', 'Sound'}:
            return 'network_model_and_precision'
        if key in {'Residency', 'Memory Guard'}:
            return 'network_residency_and_memory'
        if key in {'Style Grade', 'Style Grade Acceleration'}:
            return 'style_grade'
        if key == 'OSD':
            return 'diagnostics_osd'
        return 'network_history_and_motion'
    if section == 'RenoDX':
        if key == 'NRFrameReuse':
            return 'frame_reuse'
        if key.startswith('NRScreenshot'):
            return 'paired_screenshots'
        if key.startswith('NRFast') or key == 'NRPassesMode':
            return 'fast_methods'
        if key.startswith('NRPass') or key in {'NRUnlockPasses', 'NRChainedHistory'}:
            return 'real_passes_and_per_pass_controls'
        if key in {'NRNoiseEveryFrame', 'NRPreHistory', 'NRPostHistory'}:
            return 'network_history_and_motion'
        if key.startswith('NRPresent'):
            return 'present_encoding_guides_and_frame_selection'
        if key in {'Enabled', 'NRHookPoint', 'NROutputRect'}:
            return 'processing_placement_and_output_rect'
        if key in {'NRToggleKey', 'NeuralUplift'}:
            return 'nr_toggle'
        if key.startswith('NRLook'):
            return 'renodx_look_and_scaling'
        if key.startswith('NRMVec') or key == 'NRDepthMode':
            return 'guide_calibration'
        if any(part in key for part in ('Encoding', 'Nits', 'White', 'Proxy', 'PQ', 'Feed', 'Norm', 'Codec', 'Pedestal', 'Black')):
            return 'renodx_hdr_and_black_restore'
        return 'renodx_network_and_composition'
    if section == 'wilsjo2':
        if key == 'FrameReuse':
            return 'frame_reuse'
        if key.startswith('Fast') or key == 'PassesMode':
            return 'fast_methods'
        if key.startswith('Spatial'):
            return 'wilsjo2_spatial_compression'
        if any(part in key for part in ('Exposure', 'WhitePoint')):
            return 'wilsjo2_exposure'
        return 'wilsjo2_composition'
    return {'Preprocess': 'preprocess', 'Inspect': 'comparison_and_debug_views', 'HudFix': 'hud_preservation',
            'NRControl': 'layer_chain' if key == 'Layers' else 'native_control_ui',
            'D3D12Passthrough': 'd3d12_passthrough', 'GPU': 'gpu_architecture', 'Log': 'logging'}[section]


PARSERS = {
    'Network': ('pe/nr_pe_config.cpp', 'Config::load'),
    'Preprocess': ('pe/nr_pe_config.cpp', 'parse_preprocess_key'),
    'RenoDX': ('pe/nr_pe_config.cpp', 'parse_renodx_key'),
    'wilsjo2': ('core/nr_wilsjo2.cpp', 'parse_key'),
    'Inspect': ('pe/nr_pe_config.cpp', 'read_chain'),
    'HudFix': ('pe/nr_pe_config.cpp', 'read_chain'),
    'NRControl': ('pe/nr_pe_menu.cpp', 'NRControl'),
    'D3D12Passthrough': ('pe/nr_d3d12_passthrough.cpp', 'Enabled'),
    'GPU': ('pe/nr_pe_config.cpp', 'gpu_manual'),
    'Log': ('pe/nr_pe_log.cpp', 'ClearOnStart'),
}
EXECUTION = {
    'network_model_and_precision': ('pe/nr_pe_session.cpp', 'create_feature'),
    'network_residency_and_memory': ('pe/nr_pe_session.cpp', 'residency'),
    'network_history_and_motion': ('core/nr_runtime.cpp', 'record_engine'),
    'style_grade': ('core/nr_runtime.cpp', 'style_grade'),
    'diagnostics_osd': ('pe/nr_pe_menu.cpp', 'draw_game'),
    'preprocess': ('core/nr_renodx.cpp', 'preprocess'),
    'fast_methods': ('core/nr_renodx.cpp', 'Stage::record'),
    'real_passes_and_per_pass_controls': ('core/nr_renodx.cpp', 'Stage::record'),
    'renodx_look_and_scaling': ('core/nr_renodx.cpp', 'Stage::record'),
    'renodx_hdr_and_black_restore': ('core/nr_renodx.cpp', 'sdr_black_restore'),
    'renodx_network_and_composition': ('core/nr_renodx.cpp', 'Stage::record'),
    'guide_calibration': ('pe/nr_asi_main.cpp', 'present_guides'),
    'present_encoding_guides_and_frame_selection': ('pe/nr_asi_main.cpp', 'present_frames'),
    'processing_placement_and_output_rect': ('pe/nr_asi_main.cpp', 'renodx_layer'),
    'nr_toggle': ('pe/nr_pe_config.cpp', 'NrToggle::frame'),
    'paired_screenshots': ('pe/nr_screenshot.cpp', 'screenshot'),
    'wilsjo2_spatial_compression': ('core/nr_wilsjo2.cpp', 'Stage::record'),
    'wilsjo2_exposure': ('core/nr_wilsjo2.cpp', 'Stage::record'),
    'wilsjo2_composition': ('core/nr_wilsjo2.cpp', 'Stage::record'),
    'comparison_and_debug_views': ('pe/nr_asi_main.cpp', 'inspect'),
    'hud_preservation': ('pe/nr_asi_hudcap.cpp', 'fg_delay'),
    'native_control_ui': ('pe/nr_pe_menu.cpp', 'draw_game'),
    'layer_chain': ('pe/nr_pe_config.cpp', 'read_chain'),
    'd3d12_passthrough': ('pe/nr_d3d12_passthrough.cpp', 'enabled'),
    'gpu_architecture': ('pe/nr_pe_config.cpp', 'gpu_manual'),
    'logging': ('pe/nr_pe_log.cpp', 'log'),
    'frame_reuse': ('core/nr_frame_reuse.cpp', 'Stage::record'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream-root', type=Path, required=True)
    parser.add_argument('--default-ini', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = args.upstream_root / 'windows/src'
    defaults = ini(args.default_ini)
    reno = table(root / 'core/nr_renodx_keys.hpp')
    wilsjo = table(root / 'ui/nr_wilsjo2_keys.hpp') + table(root / 'ui/nr_wilsjo2_shared_keys.hpp')
    wilsjo += ['Preset', 'Pass2Preset', 'Pass3Preset', 'Downscale', 'Passes', 'UnlockPasses', 'PassesMode', 'FastMethod', 'FastInterleavedPasses',
                'FastInterleavedPreset', 'FastInterleavedDepthDisocclusion', 'FastEditStrength', 'ColourLimit']
    wilsjo += ['Fast' + method + field for method in ('Extrapolation', 'Feedback', 'Hybrid') for field in ('Passes', 'HaloLimit', 'Fine')]
    wilsjo += ['Pass' + str(n) + field for n in range(2, 31) for field in ('Style', 'Intensity', 'LocalStructure', 'LocalTone', 'SkinStructure', 'AutoMask')]
    all_controls = sorted(set(defaults) | {'RenoDX.' + k for k in reno} | {'wilsjo2.' + k for k in wilsjo})
    bindings, groups = [], {}
    for control in all_controls:
        section, key = control.split('.', 1)
        feature = feature_for(control)
        groups.setdefault(feature, []).append(control)
        source, symbol = PARSERS.get(section, ('pe/nr_pe_config.cpp', 'Config::load'))
        bindings.append({'control': control, 'shipped_default': defaults.get(control), 'feature': feature,
                         'parser': {'path': PREFIX + source, 'symbol': symbol},
                         'ui': ['OptiScaler/dlssnr/backend/MochizukiNativeSettingsMenu.h::DrawNativeSettings',
                                PREFIX + 'ui/nr_control_ui.hpp::draw_renodx' if section == 'RenoDX' else
                                PREFIX + 'ui/nr_control_pages.hpp'],
                         'coverage': 'production control/parser binding and CPU owner/publication contracts; physical GPU behavior unverified'})
    features = []
    for feature, controls in sorted(groups.items()):
        source, symbol = EXECUTION[feature]
        restrictions = ['The shared owner admits one source adapter per epoch; native requests never silently fall back.',
                        'Source/control and CPU lifecycle evidence only; physical Windows/game/GPU execution remains unverified.']
        if feature == 'frame_reuse':
            restrictions += ['Present only; valid real motion vectors; unavailable with Interleaved.',
                             'Delayed colour, depth, motion, HUD and FG input must refer to the same displayed frame.',
                             'Pending split tail retains every resource through actual GPU completion.']
        if feature == 'paired_screenshots':
            restrictions += ['Product F5 is reserved. Native screenshot starts from the UI or another assigned key.']
        if feature == 'hud_preservation':
            restrictions += ['Game HUD-less source requires a corresponding game-provided FG input; unsupported sources report why.']
        if feature == 'd3d12_passthrough':
            restrictions += ['D3D12 and supported AMD machine-code path; upstream restart and architecture restrictions apply.']
        execution = [{'path': PREFIX + source, 'symbol': symbol},
                     {'path': 'OptiScaler/dlssnr/backend/MochizukiRouteController.cpp', 'symbol': 'api.Initialize(&init)'},
                     {'path': 'OptiScaler/dlssnr/backend/MochizukiNative.cpp', 'symbol': 'MochizukiNativeGetApi'},
                     {'path': PREFIX + 'pe/nr_asi_main.cpp', 'symbol': 'install_native'}]
        tests = ['tests/test_mochi110_feature_controls.py', 'tests/test_mochi110_source.py',
                 'tests/mochi110_native_owner.cpp', 'tests/test_mochi110_route_gate.cpp']
        if feature in {'native_control_ui', 'paired_screenshots', 'layer_chain'}:
            tests += ['tests/mochi110_native_ini.cpp.in', 'tests/mochi110_settings.cpp']
        if feature in {'wilsjo2_composition', 'wilsjo2_exposure', 'wilsjo2_spatial_compression'}:
            tests += ['tests/mochi110_wilsjo2_flow.cpp', 'tests/test_mochi110_runtime_safety.py']
        if feature == 'network_model_and_precision':
            tests += ['tests/nr_engine_assets.cpp', 'tests/test_mochizuki_model_alias20.py', 'packaging/v110/test_mochi_assets.ps1']
        if feature == 'frame_reuse':
            execution += [{'path': PREFIX + 'pe/nr_frame_reuse_d3d12.hpp', 'symbol': 'take_pending'},
                          {'path': PREFIX + 'core/nr_frame_reuse_pending.hpp', 'symbol': 'discard_unexecuted_tail'}]
            tests += ['tests/mochi110_completion.cpp']
        features.append({'id': feature, 'status': 'implemented', 'controls': controls,
                         'execution': execution, 'tests': tests, 'routes': ['native'],
                         'verification_scope': 'source integration, complete source provenance, CPU control/owner contracts',
                         'physical_gpu_executed': False, 'restrictions': restrictions})
    features.append({'id': 'semantic_migration_and_atomic_settings', 'status': 'implemented',
                     'controls': ['Lemmylevni.SettingsSchema', 'Lemmylevni.Adapter', 'Network.Reset Warm-up',
                                  'Network.Fast Saved Strength', 'Lemmylevni.CompatibilityModel',
                                  'Lemmylevni.LegacyMotionNoise', 'Lemmylevni.LegacyHostTemporal'],
                     'execution': [{'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h', 'symbol': 'Migrate'},
                                   {'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h', 'symbol': 'SaveEdit'},
                                   {'path': 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp', 'symbol': 'EnsureMochi010Settings'},
                                   {'path': PREFIX + 'ui/nr_ini_edit.hpp', 'symbol': 'save'}],
                     'tests': ['tests/mochi110_settings.cpp', 'tests/mochi110_native_ini.cpp.in', 'tests/test_mochi110_settings.py',
                               'tests/mochi110_removed_models.cpp', 'tests/test_mochi110_model_writers.py',
                               'packaging/v110/test_retired_models.ps1'],
                     'routes': ['compatibility', 'native'],
                     'restrictions': ['CPU-tested migration and persistence contract only; not model/GPU equivalence evidence.',
                                      'Native editor changes require the native route; compatibility image controls retain their host settings.',
                                      'Migrated host temporal/no-motion noise policy is explicit and remains live in the compatibility adapter.',
                                      'Retired Experimental migrates to official Small; retired INT4 Mixed migrates to official Silver.',
                                      'Explicit schema110 official model and optimized precision levels take priority over dormant old host flags.']})
    features.append({'id': 'custom_inference_extensions', 'status': 'implemented',
                     'controls': ['Network.Fast Method=neural detail', 'Network.Fast Match Passes', 'Network.Halo Guard', 'Network.Glow Guard'],
                     'execution': [{'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp', 'symbol': 'PrepareFrameImpl'},
                                   {'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiComposition110.hpp', 'symbol': 'RecordNetwork'},
                                   {'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFast110.hpp', 'symbol': 'record'},
                                   {'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiPasses110.hpp', 'symbol': 'captured'}],
                     'tests': ['tests/mochi110_optional_fast.cpp',
                               'tests/test_mochi110_runtime_safety.py', 'tests/mochizuki_fast_frame_plan.cpp',
                               'tests/test_mochizuki_model_alias20.py', 'tests/mochi110_settings.cpp',
                               'tools/build-mochi110-plan-parity.py'], 'routes': ['compatibility'],
                     'restrictions': ['Custom Fast match/halo/glow/warmup shaders are retained separately from the retired model payload.',
                                      'Every graph executes on the new core; official model weights and custom shader inputs are separately pinned.',
                                      'Custom Fast match/halo/glow/warmup do not execute in native layers; route election reports the restriction.',
                                      'Graph/plan and CPU control tests do not establish physical GPU image quality.'],
                     'physical_gpu_executed': False})
    features.append({'id': 'selected_model_assets_and_preparation', 'status': 'implemented',
                     'controls': ['Network.Model', 'CC_SILVER_AARDWOLD_OPTIMIZED.Layers', 'CC_SMALL_FP8_OPTIMIZED.Layers',
                                  'LayerN.Network', 'Lemmylevni.Adapter'],
                     'execution': [{'path': 'packaging/v110/mochi-assets.ps1', 'symbol': 'Prepare-Mochi110Assets'},
                                   {'path': 'OptiScaler/dlssnr/backend/NrAssetModelSelection.h', 'symbol': 'ResolveModelSelection'},
                                   {'path': 'OptiScaler/dlssnr/backend/NrEngineAssets.h', 'symbol': 'VerifyMochi'}],
                     'tests': ['tests/nr_engine_assets.cpp', 'packaging/v110/test_mochi_assets.ps1',
                               'tests/test_mochizuki_model_alias20.py', 'packaging/v110/test_retired_payload.py',
                               'packaging/v110/test_retired_installation.ps1'],
                     'routes': ['native', 'compatibility'], 'physical_gpu_executed': False,
                     'restrictions': ['Checks the actual route DLL, selected official weights and every optimized shader fallback path.',
                                      'Official optimized INT4 weights remain available; only the old Experimental and INT4 Mixed models are retired.',
                                      'Native Small requires only its selected model family; missing unrelated Silver does not force extraction.',
                                      'All generated model files use pinned hashes; optional unavailable families remain unavailable.',
                                      'Linux portable-tool weight generation and PowerShell reuse tests do not prove execution of the Windows PE tools.']})
    output = {'schema': 1, 'upstream_commit': COMMIT, 'physical_gpu_executed': False,
              'official_settings': sorted(defaults),
              'additional_official_settings': sorted(set(all_controls) - set(defaults)),
              'official_default_ini_sha256': hashlib.sha256(args.default_ini.read_bytes()).hexdigest(),
              'dynamic_layers': {'section': 'LayerN', 'number_range': [1, 9999],
                                 'control_keys': ['Enabled', 'Processing', 'Placement', 'Network', 'ToggleKey'],
                                 'processing_values': ['RenoDX', 'wilsjo2'], 'placement_values': ['before', 'after', 'present'],
                                 'renodx_keys': reno, 'wilsjo2_keys': sorted(set(wilsjo)),
                                 'parser': {'path': PREFIX + 'pe/nr_pe_config.cpp', 'symbol': 'read_chain'},
                                 'restrictions': ['NRControl.Layers=0 runs only the first layer; later duplicate LayerN replaces that layer.',
                                                  'Layer settings are local, not inherited from another layer or the global RenoDX section.',
                                                  'Explicit enabled/toggleable layers require their own models; an unused global Model is not a dependency.',
                                                  'Disabled layers with ToggleKey retain required assets because they can activate without an INI edit.']},
              'setting_bindings': bindings, 'features': features}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'official_settings': len(defaults), 'additional_settings': len(output['additional_official_settings']),
                      'features': len(features), 'pending_features': sum(row['status'] == 'pending' for row in features)}))


if __name__ == '__main__':
    main()
