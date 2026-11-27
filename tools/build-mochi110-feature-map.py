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
                         'coverage': 'source-bound; production/native execution verification pending'})
    features = []
    for feature, controls in sorted(groups.items()):
        source, symbol = EXECUTION[feature]
        restrictions = ['Native adapter must own admission; compiled source alone does not verify GPU execution.']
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
        features.append({'id': feature, 'status': 'pending', 'controls': controls,
                         'execution': [{'path': PREFIX + source, 'symbol': symbol}],
                         'tests': [], 'routes': ['native'], 'restrictions': restrictions,
                         'pending': 'Await executing embedded adapter, its source/control tests and actual build evidence.'})
    features.append({'id': 'semantic_migration_and_atomic_settings', 'status': 'implemented',
                     'controls': ['Lemmylevni.SettingsSchema', 'Lemmylevni.Adapter', 'Network.Reset Warm-up',
                                  'Network.Fast Saved Strength', 'Lemmylevni.CompatibilityModel',
                                  'Lemmylevni.LegacyMotionNoise', 'Lemmylevni.LegacyHostTemporal'],
                     'execution': [{'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsMigration.h', 'symbol': 'Migrate'},
                                   {'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiSettingsTransaction.h', 'symbol': 'SaveEdit'},
                                   {'path': 'OptiScaler/dlssnr/backend/LemmylevniControls.cpp', 'symbol': 'EnsureMochi010Settings'},
                                   {'path': PREFIX + 'ui/nr_ini_edit.hpp', 'symbol': 'save'}],
                     'tests': ['tests/mochi110_settings.cpp', 'tests/mochi110_native_ini.cpp.in', 'tests/test_mochi110_settings.py'],
                     'routes': ['compatibility', 'native'],
                     'restrictions': ['CPU-tested migration and persistence contract only; not model/GPU equivalence evidence.',
                                      'Native editor changes require the native route; compatibility image controls retain their host settings.',
                                      'Migrated host temporal/no-motion noise policy is explicit and remains live in the compatibility adapter.']})
    features.append({'id': 'legacy_custom_inference_extensions', 'status': 'pending',
                     'controls': ['Network.Model=CC_SMALL_FP8_EXPERIMENTAL', 'DlssNr.MochizukiInt4',
                                  'Network.Fast Method=neural detail', 'Network.Fast Match Passes', 'Network.Halo Guard', 'Network.Glow Guard'],
                     'execution': [{'path': 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp', 'symbol': 'PrepareFrameImpl'}],
                     'tests': [], 'routes': ['compatibility'],
                     'restrictions': ['Experimental and old INT4 are distinct models, not aliases for new optimized models.',
                                      'No old inference implementation may remain active under the 0.1.0 label.'],
                     'pending': 'Await new-core custom graph/precision and custom-output verification.'})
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
                                                  'Layer settings are local, not inherited from another layer or the global RenoDX section.']},
              'setting_bindings': bindings, 'features': features}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'official_settings': len(defaults), 'additional_settings': len(output['additional_official_settings']),
                      'features': len(features), 'pending_features': sum(row['status'] == 'pending' for row in features)}))


if __name__ == '__main__':
    main()
