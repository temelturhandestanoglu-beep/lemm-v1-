#!/usr/bin/env python3
"""Run 102 real PowerShell transactions against sealed 1.1.5 and 1.1.2/3/4.

Regressions caught: losing the separate legacy/modern choice, overwriting other
MFG or Daniel settings, reintroducing the x86 transport metadata rejection, and
losing the preceding upgrade behind an identical reinstall. The x64 D3D12 and
x86 D3D11 executables are parser fixtures, not running games. No Windows PE,
vendor host, model converter, inference or physical GPU is executed.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE_REVISION = 'e5013a88ee12281b31d363ab5cf0125ae170d9ec'
BASE113_REVISION = '89d2bd934c325ad486161dc25aedabfd2e3c32d0'
BASE112_REVISION = '13618158c033429e921c77a0c854d4480dc97499'
DEFAULT_BASE = Path('/workspace/library-files/lemmylevni-1.1.4-20261130/package')
DEFAULT_BASE113 = Path('/workspace/library-files/lemmylevni-1.1.4-20261130/base113')
DEFAULT_BASE112 = Path('/workspace/library-files/lemmylevni-1.1.2-20261129/package')
DEFAULT_INPUTS = Path('/workspace/library-files/lemmylevni-r4-resume-20261128')
DEFAULT_PWSH = Path('/workspace/lemmylevni-tools/pwsh-7.4.6/pwsh')
NATIVE_SOURCE = 'opennr/MochizukiNative.dll'
NATIVE_RUNTIME = 'dlssnr-amd/lemmylevni/MochizukiNative.dll'
MFG = 'RTXMFG-Universal.json'
PLUGIN_MFG = 'OptiScaler/plugins/RTXMFG-Universal.json'
BASE113_PINS = {
    'installer/release-manifest.json': '40fd7e12324fd0009825123587e2ee9c82b4c7dfe9979b339470f2ca48ee16c2',
    'installer/critical-files.txt': '8f297768d0da02dbb3189ee6dd71564b13f64de893c4c60db1284258a95fedb3',
    'installer/runtime-files.txt': '68e51140413c0b3cb4922cc9503bf0443ee1e0cd43fb46427b45b0a2b8d0a3bd',
    'installer/h024/transaction.ps1': '58e98d635fa4ef6d7499d54de0f6495372f2cb6bb24bc9ae464f974e5158dc0b',
    NATIVE_SOURCE: '64b5dcc8de62b68095a0501179151c91e5b554e2c7995b22a1b2e45b79d68cb2',
}
BASE_PINS = {'installer/release-manifest.json': '9b98fe29a6090d672176c350a6ef1f64f7631601ddc929563d149ae92dddaafa', 'installer/critical-files.txt': 'b78145c0ed83a6cc336c9ad039cc15bd82c4ac15355f92b40630f795fec35cea', 'installer/runtime-files.txt': 'fdb1f1af460ef40e2ee345c2c164474eba73b284321401b84a83732d1256d3b6', 'installer/h024/transaction.ps1': '8eac75d142312527cf7b6df574d8bf96c78869b15c3361a3b58d3778386ddbf0', 'opennr/MochizukiNative.dll': 'ffd3b24ddd9963afa4faeeebc04a512fb422cbc0c48cb05bb6ba171f447cbea0'}
BASE112_PINS = {
    'installer/release-manifest.json': '70fd6a3df95ce963061e0a845170545ee3cdd653e81775d86b92a1ad839ae215',
    'installer/critical-files.txt': '223b99991a7a0bfbd647474b05da7feb8b8df3ca407a4eb82367c874316e6412',
    'installer/runtime-files.txt': '581fc579de779e6dc5e0a4c2c67c8d9df74044e9c66212339a42e57f8be3ae67',
    'installer/h024/transaction.ps1': '9073709421d459212f27ea6ea9a12a5369c30ffb92134841b38f0745ff2e31d5',
    NATIVE_SOURCE: 'b87427c75c4aa2b35f40b56d6c3b5f3b92c8f552da1f61dc7e5b5326e04bbc9a',
}
STOCK_MODELS = {
    'dlssnr-amd/CC_SILVER_AARDWOLD.bin': '2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin': '6503c904f37f3081186078df68ccca766b5dc73fbab47771414af7f4ce6fba6e',
    'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin': 'af75dec162690b4b173317e56a28e35771c1c7247a06722dfbc0f39df424273f',
}
X86_EXES = ('t6sp.exe', 't6mp - Multiplayer Offline.exe', 't6mp.exe',
            't6zm - Zombies Offline.exe', 't6zm.exe')
CASES = {}
for arch in ('x86', 'x64'):
    for profile in ('auto', 'legacy', 'modern'):
        CASES['fresh-' + arch + '-' + profile] = dict(
            route='dxgi' if arch == 'x86' else 'x64', fresh=True, profile=profile,
            pacing=2 if profile == 'modern' else 0, transactions=2, custom_defaults=False)
for baseline_version in ('1.1.2', '1.1.3', '1.1.4'):
    for arch in ('x86', 'x64'):
        for profile in ('auto', 'legacy', 'modern'):
            CASES['upgrade' + baseline_version.replace('.', '') + '-' + arch + '-' + profile] = dict(
                route='dxgi' if arch == 'x86' else 'x64', fresh=False, profile=profile,
                baseline_version=baseline_version,
                pacing=0 if profile == 'legacy' else 2, initial_pacing=0 if profile == 'modern' else 2,
                transactions=5, custom_defaults=profile != 'legacy',
                chroma_kind='empty' if profile == 'auto' else 'custom' if profile == 'modern' else 'missing')
PRIOR_DEFAULTS = {'DlssNr': {'F5ConfidenceEnterPercent': '15', 'F5ConfidenceExitPercent': '10'},
                  'FrameGen': {'LemmylevniXeFgPacing': 'auto'}}
DEFAULTS114 = {'DlssNr': {'NrPresentWaitCapMs': '100', 'NrChromaFidelity': '0'},
               'Menu': {'LemmylevniStatusLine': 'false'}}
NEW_DEFAULTS = {section: dict(rows) for section, rows in DEFAULTS114.items()}
DEFAULTS = {'DlssNr': {**PRIOR_DEFAULTS['DlssNr'], **NEW_DEFAULTS['DlssNr']},
            'FrameGen': dict(PRIOR_DEFAULTS['FrameGen']), 'Menu': dict(NEW_DEFAULTS['Menu'])}
CUSTOM_DEFAULTS = {'DlssNr': {'F5ConfidenceEnterPercent': '42', 'F5ConfidenceExitPercent': '7',
                            'NrPresentWaitCapMs': '35', 'NrChromaFidelity': '0.375'},
                   'FrameGen': {'LemmylevniXeFgPacing': 'off'}, 'Menu': {'LemmylevniStatusLine': 'true'}}


def configure_defaults(values):
    global NEW_DEFAULTS, DEFAULTS, CUSTOM_DEFAULTS
    NEW_DEFAULTS = {section: dict(rows) for section, rows in values.items()}
    DEFAULTS = {section: dict(rows) for section, rows in PRIOR_DEFAULTS.items()}
    for section, rows in NEW_DEFAULTS.items():
        DEFAULTS.setdefault(section, {}).update(rows)
    CUSTOM_DEFAULTS['DlssNr'].update(F5AutoFfxPercent='45', GlFgInputWaitMs='8')
    CUSTOM_DEFAULTS.pop('DxgiX86', None)
    if 'DxgiX86' in NEW_DEFAULTS:
        CUSTOM_DEFAULTS['DxgiX86'] = {'SharedFence': 'true'}


def baseline_defaults(version):
    """Only keys the particular historical installer was permitted to add."""
    if version == '1.1.2':
        return {}
    if version not in ('1.1.3', '1.1.4'):
        raise RuntimeError('Unknown baseline defaults: ' + version)
    result = {section: dict(rows) for section, rows in PRIOR_DEFAULTS.items()}
    if version == '1.1.4':
        for section, rows in DEFAULTS114.items():
            result.setdefault(section, {}).update(rows)
    return result


def ini_lines(data):
    """Return raw lines plus their case-insensitive section/key identities."""
    section = b''
    for line in data.splitlines(keepends=True):
        match = re.match(rb'^(?:\xef\xbb\xbf)?\s*\[([^]]+)\]', line)
        if match:
            section = match.group(1).strip().lower()
        key = re.match(rb'^\s*([^=;#]+?)\s*=(.*)', line)
        yield line, (section, key.group(1).strip().lower()) if key else None, key.group(2) if key else None


def assert_ini_preserved(before, after, allowed_defaults):
    """Permit only correct new values for keys absent in the specific prior bytes.

    Existing keys are never filtered, even if they are one of the new defaults.
    Case, empty/custom values, comments, unknown keys and all other bytes must
    survive. The integration fixtures already contain the relevant sections.
    """
    present = {identity for _, identity, _ in ini_lines(before) if identity}
    allowed = {(section.lower().encode(), key.lower().encode()): value.encode()
               for section, rows in allowed_defaults.items() for key, value in rows.items()}
    missing = {key: value for key, value in allowed.items() if key not in present}
    retained, added = [], set()
    for line, identity, raw_value in ini_lines(after):
        if identity in missing:
            if identity in added:
                raise RuntimeError('New INI default was duplicated: ' + repr(identity))
            value = re.split(rb'[;#]', raw_value, maxsplit=1)[0].strip()
            if value != missing[identity]:
                raise RuntimeError('New INI default has an unexpected value: ' + repr(identity))
            added.add(identity)
        else:
            retained.append(line)
    if added != set(missing):
        raise RuntimeError('An expected absent-only default was not added: ' + repr(set(missing) - added))
    if b''.join(retained) != before:
        raise RuntimeError('Existing INI value/case/comment/unknown bytes changed')


def preservation_oracle_cases():
    """Positive and per-key negative controls for every configured default."""
    base, added, custom, empty = b'', b'', b'', b''
    entries = []
    for section, keys in NEW_DEFAULTS.items():
        header = ('[' + section + ']\r\n').encode()
        unknown = ('Unknown' + section + '=user bytes ; comment\r\n').encode()
        base += header + unknown
        add_lines, custom_lines, empty_lines = [], [], []
        for key, value in keys.items():
            line = (key + '=' + value + '\r\n').encode()
            custom_line = (key.swapcase() + ' = user-owned ; custom comment\r\n').encode()
            empty_line = (key.swapcase() + ' = ; user empty\r\n').encode()
            add_lines.append(line); custom_lines.append(custom_line); empty_lines.append(empty_line)
            entries.append((section + '.' + key, line, custom_line, empty_line))
        added += header + b''.join(add_lines) + unknown
        custom += header + b''.join(custom_lines) + unknown
        empty += header + b''.join(empty_lines) + unknown
    values = [('missing-added', base, added, True),
              ('custom-byte-identical', custom, custom, True),
              ('empty-byte-identical', empty, empty, True),
              ('missing-insertion', base, base, False),
              ('unknown-key-overwrite', base, added.replace(b'user bytes', b'overwritten', 1), False)]
    for identity, line, custom_line, empty_line in entries:
        values += [
            ('wrong-inserted-default:' + identity, base, added.replace(line, line.split(b'=')[0] + b'=wrong\r\n', 1), False),
            ('missing-insertion:' + identity, base, added.replace(line, b'', 1), False),
            ('duplicate-insertion:' + identity, base, added.replace(line, line + line, 1), False),
            ('existing-custom-overwrite:' + identity, custom, custom.replace(custom_line, custom_line.replace(b'user-owned', b'wrong'), 1), False),
            ('existing-empty-overwrite:' + identity, empty, empty.replace(empty_line, empty_line.replace(b'= ;', b'=wrong ;'), 1), False),
            ('existing-comment-rewrite:' + identity, custom, custom.replace(custom_line, custom_line.replace(b'custom comment', b'rewritten'), 1), False),
            ('existing-case-rewrite:' + identity, custom, custom.replace(custom_line, custom_line.upper(), 1), False),
        ]
    results = []
    for name, before, after, expected in values:
        accepted = True
        try:
            assert_ini_preserved(before, after, NEW_DEFAULTS)
        except RuntimeError:
            accepted = False
        results.append(dict(name=name, passed=accepted == expected, expected_accept=expected, actual_accept=accepted))
    return results


def expected_defaults(case):
    values = {section: dict(rows) for section, rows in DEFAULTS.items()}
    if case['custom_defaults']:
        for section, rows in CUSTOM_DEFAULTS.items():
            values.setdefault(section, {}).update(rows)
        if case.get('chroma_kind') == 'empty':
            for section, rows in NEW_DEFAULTS.items():
                for key in rows:
                    values[section][key] = ''
    return values


def assert_preferences(data, ini, expected, label):
    """Match INI identities case-insensitively; the separate oracle protects raw bytes."""
    parsed = {}
    for section, rows in ini.parse_ini(data).items():
        parsed.setdefault(section.casefold(), {}).update({key.casefold(): value for key, value in rows.items()})
    for section, rows in expected.items():
        for key, value in rows.items():
            if parsed.get(section.casefold(), {}).get(key.casefold()) != value:
                raise RuntimeError(f'{label}: {section}.{key} value differs')


def without_new_defaults(data, before, allowed_defaults=None):
    """Compatibility helper that requires a prior byte sequence; never broad-filter."""
    allowed_defaults = NEW_DEFAULTS if allowed_defaults is None else allowed_defaults
    present = {identity for _, identity, _ in ini_lines(before) if identity}
    keys = {(section.lower().encode(), key.lower().encode())
            for section, rows in allowed_defaults.items() for key in rows} - present
    section, retained = b'', []
    for line in data.splitlines(keepends=True):
        match = re.match(rb'^(?:\xef\xbb\xbf)?\s*\[([^]]+)\]', line)
        if match:
            section = match.group(1).lower()
        key = re.match(rb'^\s*([^=;#]+?)\s*=', line)
        if key and (section, key.group(1).strip().lower()) in keys:
            continue
        retained.append(line)
    return b''.join(retained)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def utc():
    return datetime.now(timezone.utc).isoformat()


def json_value(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def package_inputs(args, old, release):
    require, sha, read = old.require, old.sha, old.read
    for root, version, pins in ((args.base, '1.1.4', BASE_PINS), (args.base113, '1.1.3', BASE113_PINS), (args.base112, '1.1.2', BASE112_PINS)):
        for name, digest in pins.items():
            require(sha(root / name) == digest, 'Sealed ' + version + ' baseline pin differs: ' + name)
    # Preservation always compares 1.1.5 to the sealed 1.1.4 product. Older
    # package is an independent upgrade/rollback source, never its substitute.
    validation = release.verify_package(args.package, args.base, REPO, args.revision)[0]
    packages = {}
    for version, root in (('1.1.2', args.base112), ('1.1.3', args.base113), ('1.1.4', args.base), ('1.1.5', args.package)):
        manifest = old.seal.verify_seal(root)
        packages[version] = (root, manifest, old.inventory(root, manifest))
    baseline, candidate = packages['1.1.4'], packages['1.1.5']
    for version, revision, build in (('1.1.2', BASE112_REVISION, '1.1.2-main'),
                                     ('1.1.3', BASE113_REVISION, 'release-1.1.3'),
                                     ('1.1.4', BASE_REVISION, 'release-1.1.4')):
        manifest = packages[version][1]
        require(manifest['source_revision'] == revision and manifest['version'] == version
                and manifest['release_build'] == build and manifest['package_kind'] == 'full',
                'Wrong sealed baseline release: ' + version)
    require(candidate[1]['version'] == '1.1.5' and candidate[1]['source_revision'] == args.revision,
            'Candidate version or committed source differs')
    require(set(baseline[2]) <= set(candidate[2]), 'A complete baseline member is missing')
    routes = lambda rows: [{k: v for k, v in row.items() if k != 'sha256'} for row in rows]
    require(routes(baseline[1]['runtime']) == routes(candidate[1]['runtime']), 'Runtime mappings changed')
    for name, row in baseline[2].items():
        if name.lower().endswith(('.dll', '.exe', '.asi')) and name not in release.OWNED:
            require(candidate[2][name] == row, 'A pinned executable payload changed: ' + name)
    for row in baseline[1]['runtime']:
        name = row['source']
        if name not in release.OWNED and name != release.CARRIER_SIDECAR:
            require(baseline[2][name] == candidate[2][name], 'Protected runtime payload changed: ' + name)
    base_info, info = (read(root / 'BUILD-INFO.json') for root in (args.base, args.package))
    require(info == read(args.package / 'installer/h024/payload.json')
            and info['product_version'] == '1.1.5', 'Current build/payload metadata disagrees')
    for role, record in info['payload_roles'].items():
        require(record['source_revision'] == args.revision and record['rebuilt'] is True,
                'Owned role is not rebuilt from final source: ' + role)
        for path in record['paths']:
            require(all(record[key] == candidate[2][path][key] for key in ('sha256', 'bytes')),
                    'Owned role hash differs: ' + role)
    return {version: packages[version] for version in ('1.1.2', '1.1.3', '1.1.4')}, candidate, validation


def seed_game(game, baseline, env, fixture, pe, ini, case):
    route = case['route']
    prefix = fixture.prefix(route)
    exes = ('Game.exe',) if route == 'x64' else X86_EXES
    for name in exes:
        (game / name).write_bytes(pe.pe_bytes(fixture.ROUTES[route][1], 0x8664 if route == 'x64' else 0x14c))
    (game / 'save.dat').write_bytes(b'user save\x00\xff')
    if case['fresh']:
        return exes[0], None, None
    desired = {section: dict(values) for section, values in fixture.DANIEL_SETTINGS.items()}
    desired.update({'DanielMFG': {'DataPath': env['HF7FULL_DANIEL_FIXTURE']},
                    'V115User': {'Keep': 'profile bytes', 'Unknown115': 'özel kullanıcı'},
                    'Libraries': {'XeFGPath': 'relative/xefg', 'XeLLPath': 'relative/xell'},
                    'XeFG': {'XeFGFlipQueue': 'off'}})
    if 'DxgiX86' in NEW_DEFAULTS:
        # Keep the section present so the byte oracle measures only permitted key additions.
        desired.setdefault('DxgiX86', {})['UserKeep'] = 'existing user bytes'
    if case['custom_defaults']:
        for section, rows in CUSTOM_DEFAULTS.items():
            desired.setdefault(section, {}).update(rows)
        if case.get('chroma_kind') == 'empty':
            for section, rows in NEW_DEFAULTS.items():
                for key in rows:
                    desired[section][key] = ''
    data = (baseline / 'opennr/OptiScaler.ini').read_bytes()
    for section, keys in desired.items():
        for key, value in keys.items():
            data = ini.put_ini(data, section, key, value)
    if case['custom_defaults']:
        # Preserve user spelling/spacing/comments as well as the parsed value.
        for section, key, spelling, comment in (
                ('DlssNr', 'NrPresentWaitCapMs', b'nRpReSeNtWaItCaPmS', b'user wait comment'),
                ('DlssNr', 'NrChromaFidelity', b'nRcHrOmAfIdElItY', b'user color comment'),
                ('Menu', 'LemmylevniStatusLine', b'lEmMyLeVnIsTaTuSlInE', b'user status comment'),
                ('DlssNr', 'F5AutoFfxPercent', b'f5autoffxpercent', b'user F5 comment'),
                ('DlssNr', 'GlFgInputWaitMs', b'gLfGiNpUtWaItMs', b'user GL comment')) + (
                    (('DxgiX86', 'SharedFence', b'sHaReDfEnCe', b'user fence comment'),)
                    if 'DxgiX86' in NEW_DEFAULTS else ()):
            raw_value = desired[section][key].encode()
            data, count = re.subn(rb'(?im)^' + key.encode() + rb'=[^\r\n]*',
                                 spelling + b' = ' + raw_value + b' ; ' + comment, data)
            if count != 1:
                raise RuntimeError('Expected one custom fixture key: ' + key)
    network = (b'\xef\xbb\xbf; User network preferences\r\n[Lemmylevni]\r\nSettingsSchema=110\r\n'
               b'Adapter=compatibility\r\n[Network]\r\nModel=CC_SILVER_AARDWOLD_OPTIMIZED\r\n'
               b'Optimized=1\r\nReset Warm-up=0\r\n[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n'
               b'[NRFast]\r\nMode=1\r\nPasses=2\r\n[User]\r\nKeep=all bytes\r\n')
    # The previous explicit legacy/modern choice survives auto, and changes
    # only when the candidate receives an explicit opposite profile.
    settings = dict(followGame=route == 'x64', mode='follow' if route == 'x64' else 'manual',
                    multiplier=2 if route == 'x64' else 3, optiScalerUi='optiscaler', latencyPacing=case['initial_pacing'],
                    userNote='kullanıcı tercihi', nested={'keep': [1, False, 'özel']})
    contents = {
        'OptiScaler.ini': data + b'\r\n; User profile comment retained\r\n',
        'dlssnr-amd.ini': network,
        MFG: ('\ufeff' + json.dumps(settings, ensure_ascii=False, indent=2) + '\r\n').encode('utf-8'),
        PLUGIN_MFG: b'{"latencyPacing":1,"multiplier":7,"privatePlugin":{"keep":true}}\r\n',
        'Profiller/User.lmp': b'private profile\r\n',
        'dlssnr-amd/user-assets/known.bin': b'private user model\x00',
        'DanielMFG/store/settings.ini': b'[Overlay]\r\nToggleKey=255\r\n',
    }
    for name, content in contents.items():
        path = game / prefix / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return exes[0], desired, settings


def run_case(args, out, game, stage, name, baseline, candidate, env, modules, model_sizes, result):
    old, fixture, pe, lifecycle, ini = modules
    require, read, sha, write = old.require, old.read, old.sha, old.write
    case = CASES[name]
    route, fresh = case['route'], case['fresh']
    prefix = fixture.prefix(route)
    native_target, mfg_target = prefix + NATIVE_RUNTIME, prefix + MFG
    target, desired, expected_mfg = seed_game(game, baseline[0], env, fixture, pe, ini, case)
    initial = fixture.inventory(game)
    if fresh:
        expected_names = {'Game.exe', 'save.dat'} if route == 'x64' else {*X86_EXES, 'save.dat'}
        require(set(initial) == expected_names, 'Fresh fixture contains an existing runtime or configuration')
        expected_mfg = dict(followGame=True, mode='follow', multiplier=2, optiScalerUi='optiscaler',
                            latencyPacing=case['pacing'])
    ini_target = prefix + 'OptiScaler.ini'
    protected = {key: value for key, value in initial.items() if key not in (mfg_target, ini_target)}
    protected_ini = (game / ini_target).read_bytes() if not fresh else None
    # Each historical installer may add only its own absent defaults.
    # The later 1.1.5 comparison is rebased on the actual installed baseline.
    allowed_ini_defaults = baseline_defaults(baseline[1]['version'])
    selected = STOCK_MODELS if fresh else {}
    histories = []
    write(out / '00-user-inventory.json', initial)

    def intact():
        for relative, identity in protected.items():
            path = game / relative
            require(path.is_file() and path.stat().st_size == identity['bytes'] and sha(path) == identity['sha256'],
                    'User or PE-parser fixture bytes changed: ' + relative)
        if desired:
            assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini, desired, name)
            assert_ini_preserved(protected_ini, (game / ini_target).read_bytes(), allowed_ini_defaults)
        actual = json_value(game / mfg_target)
        require(actual == expected_mfg and type(actual.get('latencyPacing')) is int,
                'XeMFG profile or unrelated settings changed: ' + name)

    def run(label, package, action='install', profile='auto'):
        live = fixture.inventory(game)
        live_bytes = sum(row['bytes'] for row in live.values())
        planned = sum(fixture.projected(live, package[1], package[2], route,
                                       model_sizes if fresh else {}).values()) if action == 'install' else live_bytes
        if action == 'install':
            planned += 16 * 1024 * 1024  # Actual pinned host copy plus small receipts.
            if fresh:
                planned += sum(package[2][path]['bytes'] for path, _ in fixture.VENDOR.values())
        new = action == 'install' and not (game / fixture.HISTORY / 'state.json').exists()
        budget = fixture.require_space(game, stage, live_bytes, planned, new, lifecycle.transaction_budget, label)
        result['disk_budgets'].append(dict(case=name, **budget))
        require(budget['enough'], 'Insufficient transaction capacity: ' + json.dumps(budget))
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(package[0] / fixture.INSTALLER),
                   '-Target', str(game / target), '-Action', action, '-Mode', 'both' if fresh else 'auto']
        command += ['-XeMfgProfile', profile]
        if fresh and action == 'install':
            command += ['-Models', env['HF7FULL_STOCK_MODELS']]
        log = out / (label + '.log')
        row = dict(case=name, name=label, action=action, profile=profile, argv=command, complete=False,
                   started_utc=utc(), package_revision=package[1]['source_revision'],
                   package_critical_sha256=package[2][old.CRITICAL]['sha256'],
                   installer_sha256=package[2][fixture.INSTALLER]['sha256'],
                   log=log.relative_to(args.out).as_posix())
        result['commands'].append(row)
        started = time.monotonic()
        try:
            with log.open('xb') as stream:
                result['powershell_execution_attempted'] = True
                done = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=args.timeout_seconds)
            row.update(complete=True, exit_code=done.returncode)
            result['powershell_executed'] = True
        except Exception as error:
            row['error'] = str(error)
            raise
        finally:
            row['seconds'] = round(time.monotonic() - started, 3)
            if log.exists():
                row['log_sha256'] = sha(log)
            write(out / (label + '-command.json'), row)
        require(done.returncode == 0, 'PowerShell transaction failed: ' + str(log))
        require(not Path(env['HF7FULL_MODEL_TOOL_ATTEMPT']).exists(), 'A Windows model tool was attempted')
        intact()
        current = fixture.inventory(game)
        write(out / (label + '-inventory.json'), current)
        histories.append(dict(step=label, latencyPacing=json_value(game / mfg_target)['latencyPacing'],
                              native_sha256=current.get(native_target, {}).get('sha256')))
        print(name + '/' + label + ': actual PowerShell transaction passed', flush=True)
        return current

    def installed(label, package, current):
        state, receipt, registry = fixture.assert_installed(game, route, package, current, selected, stock=fresh)
        native = package[2][NATIVE_SOURCE]
        require(current[native_target] == {key: native[key] for key in ('sha256', 'bytes')},
                'Installed Native bytes differ')
        rows = [row for component in registry['components'] for row in component.get('files', [])
                if row['path'] == native_target]
        require(len(rows) == 1 and all(rows[0][key] == native[key]
                                     for key in ('sha256', 'bytes', 'architecture', 'exports_sha256')),
                'Installed Native component ownership differs')
        expected_layout = dict(schema=1, architecture='x64' if route == 'x64' else 'x86',
                               runtimeRoot='' if route == 'x64' else 'OptiScaler64',
                               proxy='dxgi.dll', x86Api='none' if route == 'x64' else 'dxgi')
        require(state['layout'] == expected_layout, 'Automatic D3D entry or runtime root differs')
        require(registry['series'] == '1.1' and receipt['release'] == 'H024'
                and receipt['product_version'] == package[1]['version'], 'Installed version/schema differs')
        require(sha(game / prefix / 'OptiScaler/components.json') == state['componentsHash'] == receipt['components_sha256']
                and sha(game / prefix / 'OptiScaler/h024-assets.json') == state['assetsHash'],
                'Installed ownership records do not bind their actual bytes')
        if route != 'x64':
            require('OptiScaler.dll' not in current and 'OptiScalerDx9Host.exe' not in current,
                    'x64 runtime binaries were installed in the x86 game root')
        assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini,
                                   {'XeFG': {'XeFGFlipQueue': 'off'}}, 'Independent INI pacing policy')
        if package[0] == candidate[0]:
            assert_preferences((game / ini_target).read_bytes(), ini,
                                       expected_defaults(case),
                                       'Absent-only 1.1.5 default and prior custom values')
        if fresh:
            assert_preferences((game / prefix / 'OptiScaler.ini').read_bytes(), ini, {
                'DlssNr': {'NrBackend': 'mochizuki', 'Enabled': 'true', 'MochiEnabled': 'true'},
                'FrameGen': {'Enabled': 'true', 'FGInput': 'Upscaler', 'FGOutput': 'XeFG',
                             'External': 'false', 'FGNvngxReplacement': 'None'},
                'Plugins': {'Path': 'OptiScaler/plugins', 'LoadAsiPlugins': 'true'},
                'Menu': {'Language': 'tr'},
            }, 'Fresh both-mode activation')
            require(sha(game / prefix / 'dlssnr-amd.ini') == package[2]['opennr/dlssnr-amd.ini']['sha256'],
                    'Fresh network template changed')
            for tag, (_, digest) in fixture.VENDOR.items():
                filename = 'nvngx_dlssnr.dll' if tag == 'nr' else 'nvngx_dlssg.dll'
                relative = prefix + 'OptiScaler/DanielMFG/lemmylevni-data/' + filename
                require(current.get(relative, {}).get('sha256') == digest, 'Managed model companion differs: ' + relative)
        for filename, value in (('state', state), ('assets', receipt), ('components', registry)):
            write(out / f'{label}-{filename}.json', value)
        return state

    def removed(current, previous):
        expected = dict(initial)
        for relative in (*fixture.USER_CONFIGS, *selected):
            target = prefix + relative
            if target in previous:
                expected[target] = previous[target]
        fixture.compare_inventory(current, expected, 'Uninstall with current user configuration')
        require(native_target not in current and all(path not in current for path in fixture.binary_routes(route)),
                'Managed bridge or runtime binaries survived uninstall')
        require(read(game / fixture.HISTORY / 'state.json')['status'] == 'uninstalled', 'Uninstall state differs')

    if fresh:
        current = run('01-candidate-install', candidate, profile=case['profile'])
        installed('01-candidate-install', candidate, current)
        removed(run('02-candidate-uninstall', candidate, 'uninstall'), current)
        return dict(name=name, passed=True, initially_runtime_empty=True, selected_profile=case['profile'],
                    selected_pacing=case['pacing'], nr_and_fg_enabled=True, prepared_model_inputs=len(selected),
                    history=histories, user_bytes_preserved=True, uninstall_verified=True)

    before = run('01-baseline-install', baseline)
    installed('01-baseline-install', baseline, before)
    protected_ini = (game / ini_target).read_bytes()
    allowed_ini_defaults = DEFAULTS if baseline[1]['version'] == '1.1.2' else NEW_DEFAULTS
    expected_mfg['latencyPacing'] = case['pacing']
    current = run('02-candidate-upgrade', candidate, profile=case['profile'])
    state = installed('02-candidate-upgrade', candidate, current)
    transaction = state['lastTransaction']
    require(re.fullmatch(r'transaction-[0-9a-f]{32}', transaction), 'Unexpected transaction directory')
    backup = game / fixture.HISTORY / transaction
    operation = read(backup / 'operation.json')
    require(sha(backup / 'operation.json') == state['lastOperationHash'] and operation['kind'] == 'install',
            'Upgrade operation does not match state')
    owned_sources = set(read(candidate[0] / 'BUILD-INFO.json')['payload_roles'][role]['path']
                        for role in read(candidate[0] / 'BUILD-INFO.json')['payload_roles'])
    binary_paths = {**fixture.binary_routes(route),
                    **{prefix + row['destination']: row['source'] for row in candidate[1]['runtime']
                       if row['source'] in owned_sources}}
    operation_paths = {row['path'] for row in operation['files']}
    for path, source in binary_paths.items():
        if baseline[2][source]['sha256'] != candidate[2][source]['sha256']:
            require(path in operation_paths, 'Changed rebuilt binary has no upgrade journal entry: ' + path)
    for path, source in binary_paths.items():
        require(sha(backup / 'rollback' / path) == baseline[2][source]['sha256'],
                'Exact baseline runtime backup is missing: ' + path)
    require(sha(backup / 'rollback-inventory.json') == operation['rollbackHash']
            and sha(backup / 'state-before.json') == operation['stateBeforeHash'], 'Upgrade backup receipt differs')
    write(out / '02-upgrade-backup.json', dict(transaction=transaction, operation=operation,
                                             exact_baseline_binary_backups_verified=sorted(binary_paths)))
    repeated = run('03-candidate-auto-reinstall', candidate)
    repeat_state = installed('03-candidate-auto-reinstall', candidate, repeated)
    fixture.compare_inventory(repeated, current, 'Auto reinstall changed selected profile or live bytes')
    require(repeat_state['lastTransaction'] == transaction, 'Identical reinstall hid the preceding upgrade')

    # Later edits must survive rollback, including the latest profile value.
    # Comparing only the original settings would miss a restore-from-backup bug.
    edits = {}
    for relative, section, key, value in (('OptiScaler.ini', 'DlssNr', 'DanielNrTone', '0.625'),
                                          ('dlssnr-amd.ini', 'NRFast', 'Passes', '3')):
        path = game / prefix / relative
        path.write_bytes(ini.put_ini(path.read_bytes(), section, key, value))
        edits[prefix + relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
        protected[prefix + relative] = edits[prefix + relative]
    desired['DlssNr']['DanielNrTone'] = '0.625'
    path = game / ini_target
    path.write_bytes(ini.put_ini(path.read_bytes(), 'DlssNr', 'NrPresentWaitCapMs', '23'))
    desired['DlssNr']['NrPresentWaitCapMs'] = '23'
    path.write_bytes(ini.put_ini(path.read_bytes(), 'DlssNr', 'NrChromaFidelity', '0.625'))
    desired['DlssNr']['NrChromaFidelity'] = '0.625'
    for section, key, value in [('DlssNr', 'F5AutoFfxPercent', '55'), ('DlssNr', 'GlFgInputWaitMs', '11')] + (
            [('DxgiX86', 'SharedFence', 'false')] if 'DxgiX86' in NEW_DEFAULTS else []):
        path.write_bytes(ini.put_ini(path.read_bytes(), section, key, value))
        desired.setdefault(section, {})[key] = value
    later_status = 'false' if case['custom_defaults'] else 'true'
    path.write_bytes(ini.put_ini(path.read_bytes(), 'Menu', 'LemmylevniStatusLine', later_status))
    desired.setdefault('Menu', {})['LemmylevniStatusLine'] = later_status
    edits[ini_target] = dict(bytes=path.stat().st_size, sha256=sha(path))
    protected[ini_target] = edits[ini_target]
    protected_ini = path.read_bytes()
    expected_mfg['multiplier'] = 5 if route != 'x64' else 4
    expected_mfg['afterUpgrade'] = {'keep': ['latest', 0]}
    (game / mfg_target).write_text(json.dumps(expected_mfg, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    plugin_target = prefix + PLUGIN_MFG
    (game / plugin_target).write_bytes(b'{"latencyPacing":1,"multiplier":9,"afterUpgrade":"plugin user"}\r\n')
    for relative in (mfg_target, plugin_target):
        path = game / relative
        edits[relative] = dict(bytes=path.stat().st_size, sha256=sha(path))
    protected[plugin_target] = edits[plugin_target]
    require(all(value != before[relative] for relative, value in edits.items()), 'A later user edit changed no bytes')
    write(out / '04-user-preference-edits.json', edits)
    rollback_label = '04-rollback-to-' + baseline[1]['version'].replace('.', '')
    restored = run(rollback_label, candidate, 'rollback')
    fixture.compare_inventory(restored, {**before, **edits}, 'Rollback lost baseline bytes or current user settings')
    installed(rollback_label, baseline, restored)
    removed(run('05-baseline-uninstall', baseline, 'uninstall'), restored)
    return dict(name=name, passed=True, selected_profile=case['profile'], selected_pacing=case['pacing'],
                initial_pacing=case['initial_pacing'], history=histories,
                baseline_version=baseline[1]['version'], baseline_revision=baseline[1]['source_revision'],
                exact_baseline_rollback_verified=True,
                exact_112_rollback_verified=baseline[1]['version'] == '1.1.2',
                exact_113_rollback_verified=baseline[1]['version'] == '1.1.3',
                exact_114_rollback_verified=baseline[1]['version'] == '1.1.4',
                explicit_legacy_patch_recovery=case['profile'] == 'legacy',
                auto_reinstall_preserved_profile=True, upgrade_rollback_record_preserved=True,
                daniel_preferences_preserved=True, post_upgrade_preferences_preserved=True,
                chroma_preference_preserved=True, wait_cap_preference_preserved=True,
                status_line_preference_preserved=True, ini_byte_preservation=True,
                plugin_json_preserved=True, uninstall_verified=True)


def main():
    global REPO
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=DEFAULT_BASE,
                        help='Sealed 1.1.4 preservation/upgrade baseline.')
    parser.add_argument('--base113', type=Path, default=DEFAULT_BASE113,
                        help='Independent sealed 1.1.3 upgrade/rollback baseline.')
    parser.add_argument('--base112', type=Path, default=DEFAULT_BASE112,
                        help='Independent sealed 1.1.2 upgrade/rollback baseline.')
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--pwsh', type=Path, default=DEFAULT_PWSH)
    parser.add_argument('--models', type=Path, default=DEFAULT_INPUTS / 'inputs/verified-models')
    parser.add_argument('--verified-host-fixture', type=Path, default=DEFAULT_INPUTS / 'inputs/host/neuralhub_host.dll')
    parser.add_argument('--support-root', type=Path,
                        help='Existing directory for temporary read-only fixture copies; defaults beside the baseline.')
    for option in ('out', 'game-root', 'temp-root'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--revision', help='Clean committed source revision; defaults to current HEAD.')
    parser.add_argument('--cases', choices=tuple(CASES), nargs='+', default=list(CASES))
    parser.add_argument('--timeout-seconds', type=int, default=900)
    args = parser.parse_args()
    REPO = args.repo.resolve()
    shared = load('v115_installer_shared', REPO / 'packaging/daniel_carrier/test_install.py')
    old, fixture = shared.helpers()
    release = load('v115_installer_release', HERE / 'release.py')
    config = release.ev.integration_config()
    configure_defaults(release.installer.defaults(config['e5_included']))
    require, sha, write = old.require, old.sha, old.write
    require(os.name == 'posix', 'Use the POSIX copy-only fixture; Windows PE execution is prohibited')
    require(60 <= args.timeout_seconds <= 900, 'Timeout must be between 60 and 900 seconds')
    require(len(set(args.cases)) == len(args.cases), 'Duplicate integration case')
    args.support_root = args.support_root or args.base.parent
    for key, value in vars(args).items():
        if isinstance(value, Path):
            require(not value.is_symlink(), 'Symlink argument: ' + key)
            setattr(args, key, value.resolve())
    for root in (args.game_root, args.temp_root, args.support_root):
        require(root.is_dir(), 'Working roots must already exist: ' + str(root))
    require(not args.out.exists(), 'Evidence output must be fresh')
    immutable = (REPO, args.base, args.base113, args.base112, args.package, args.models, args.verified_host_fixture, args.pwsh)
    require(len({args.base, args.base113, args.base112, args.package}) == 4,
            'Candidate and all three baselines must be distinct directories')
    for path in immutable:
        require(not args.out.is_relative_to(path) and not path.is_relative_to(args.out), 'Evidence overlaps an input')
    for root in (args.game_root, args.temp_root, args.support_root):
        require(all(not root.is_relative_to(path) for path in immutable), 'Temporary root is inside an input')
    args.revision = args.revision or old.git('rev-parse', 'HEAD')
    snapshot, tree = old.frozen_source(args.revision)
    baselines, candidate, validation = package_inputs(args, old, release)
    baseline = baselines['1.1.4']
    oracle = preservation_oracle_cases()
    require(all(row['passed'] for row in oracle), 'INI byte preservation oracle controls failed')
    host = load('v112_installer_host', REPO / 'packaging/v238/integrated_fixtures.py')
    pe = load('v112_installer_pe', REPO / 'packaging/v11/tests/fixtures.py')
    lifecycle = load('v112_installer_lifecycle', REPO / 'packaging/v110/test_mochi_lifecycle.py')
    ini = load('v112_installer_ini', REPO / 'packaging/v236/test_nr_daniel_install.py')
    host_bytes = host.verified_host(args.verified_host_fixture)
    model_inputs = fixture.verify_models(args.models)
    require(all(model_inputs[0].get(name) == digest for name, digest in STOCK_MODELS.items()),
            'Prepared models do not match independent stock-model pins')
    model_sizes = {name: model_inputs[1][name] for name in STOCK_MODELS}
    pwsh_sha = sha(args.pwsh)
    args.out.mkdir(parents=True)
    result = dict(schema=1, version='1.1.5', passed=False, baseline_revision=BASE_REVISION,
                  baseline_versions=['1.1.2', '1.1.3', '1.1.4'],
                  baseline_revisions={'1.1.2': BASE112_REVISION, '1.1.3': BASE113_REVISION, '1.1.4': BASE_REVISION},
                  candidate_revision=args.revision, test_source_revision=args.revision,
                  fixture_source_sha256=sha(Path(__file__)), source_tree=tree,
                  candidate_validation=validation,
                  baseline_critical_sha256={version: item[2][old.CRITICAL]['sha256']
                                            for version, item in baselines.items()},
                  baseline_pins={'1.1.2': BASE112_PINS, '1.1.3': BASE113_PINS, '1.1.4': BASE_PINS},
                  preservation_baseline_version='1.1.4',
                  candidate_critical_sha256=candidate[2][old.CRITICAL]['sha256'],
                  baseline_native_sha256=baseline[2][NATIVE_SOURCE]['sha256'], pwsh_sha256=pwsh_sha,
                  expected_cases=args.cases, expected_transactions=sum(CASES[name]['transactions'] for name in args.cases),
                  selected_prepared_models=STOCK_MODELS, host_fixture_sha256=host.HOST_SHA256,
                  ini_preservation_oracle=oracle,
                  profile_contract={'auto': 'retain existing value; absent becomes 0', 'legacy': 0, 'modern': 2},
                  pe_fixtures={'x64': {'imports': ['d3d12.dll', 'version.dll'], 'proxy': 'dxgi.dll'},
                               'x86': {'imports': ['d3d11.dll', 'dxgi.dll'], 'proxy': 'dxgi.dll',
                                       'target': X86_EXES[0], 'siblings': list(X86_EXES[1:])}},
                  cases=[], commands=[], disk_budgets=[], powershell_execution_attempted=False,
                  powershell_executed=False, windows_executed=False, real_host_executed=False,
                  physical_gpu_executed=False, game_executed=False, model_tools_executed=False)
    try:
        with ExitStack() as stack:
            lock = stack.enter_context(Path('/tmp/lemmylevni-heavy-validation.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='v115-install-stage-', dir=args.temp_root)))
            support = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='v115-install-support-', dir=args.support_root)))
            env = fixture.setup_environment(support, args.package, host, host_bytes, stage)
            stock = support / 'stock-models'
            stock.mkdir()
            for name in STOCK_MODELS:
                source, target = args.models / Path(name).name, stock / Path(name).name
                if source.stat().st_dev == stock.stat().st_dev:
                    os.link(source, target)
                else:
                    shutil.copyfile(source, target)
            env['HF7FULL_STOCK_MODELS'] = str(stock)
            version = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', '-Command',
                                      '$PSVersionTable.PSVersion.ToString()'], env=env, capture_output=True,
                                     text=True, timeout=60)
            require(version.returncode == 0 and version.stdout.strip() == '7.4.6', 'Expected actual PowerShell 7.4.6')
            result['powershell_version'] = version.stdout.strip()
            for name in args.cases:
                out = args.out / name
                out.mkdir()
                case_baseline = baselines[CASES[name].get('baseline_version', '1.1.4')]
                with tempfile.TemporaryDirectory(prefix='v115-install-game-', dir=args.game_root) as temporary:
                    result['cases'].append(run_case(args, out, Path(temporary), stage, name, case_baseline, candidate, env,
                                                   (old, fixture, pe, lifecycle, ini), model_sizes, result))
        require(len(result['commands']) == result['expected_transactions']
                and all(row['complete'] and row['exit_code'] == 0 for row in result['commands']),
                'Expected real PowerShell transactions did not all complete')
        require(old.frozen_source(args.revision) == (snapshot, tree), 'Frozen test source changed during validation')
        checked = package_inputs(args, old, release)
        require(checked[:2] == (baselines, candidate), 'Immutable package inputs changed')
        require(fixture.verify_models(args.models) == model_inputs, 'Prepared model inputs changed')
        require(host.verified_host(args.verified_host_fixture) == host_bytes, 'Host fixture input changed')
        require(sha(args.pwsh) == pwsh_sha, 'PowerShell input changed')
        result.update(passed=True, input_immutable=True, protected_runtime_payloads_preserved=True,
                      all_owned_runtime_payloads_match_candidate=True)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        write(args.out / 'results.json', result)


if __name__ == '__main__':
    main()
