#!/usr/bin/env python3
"""Public installer model selection and INT4 recovery without a provider installed.

Regression caught: a ready FP8 model must not prevent preparing missing or
nonpinned classic weights from the same validated classic-capable binding.
The public entry discovers existing models and binding in the game directory;
no -Models/-Binding arguments or provider discovery replacement are used.

Private boundary: exact synthetic closed materials and native extractor /
converter processes only. Package/source overlays are opt-in and recorded.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess

CASES = {
    'independent-model-update': {'component_update': True},
    'x64-missing-classic': {'bit': 64, 'classic': 'missing', 'source_classic': True, 'ready': True},
    'x64-nonpinned-classic': {'bit': 64, 'classic': 'invalid', 'source_classic': True, 'ready': True},
    'x86-missing-classic': {'bit': 32, 'classic': 'missing', 'source_classic': True, 'ready': True},
    'x86-nonpinned-classic': {'bit': 32, 'classic': 'invalid', 'source_classic': True, 'ready': True},
    'cached-classic-and-int4': {'bit': 32, 'classic': 'valid', 'cached_int4': True, 'source_classic': True, 'ready': True},
    'small-only-source-keeps-fp8': {'bit': 64, 'classic': 'missing', 'source_classic': False, 'ready': False},
    'different-explicit-source-no-inherited-claim': {'bit': 32, 'classic': 'missing', 'source_classic': True, 'different_source': True, 'ready': False},
    'bad-extracted-classic-keeps-game': {'bit': 64, 'classic': 'invalid', 'source_classic': True, 'fault': 'bad_classic', 'failure_text': 'Çıkarılan Mochi modelinin doğrulaması başarısız'},
    'promised-classic-not-produced-keeps-game': {'bit': 64, 'classic': 'missing', 'source_classic': True, 'fault': 'missing_classic', 'failure_text': 'Klasik Mochi modeli hazırlanamadı'},
    'bad-derived-int4-keeps-game': {'bit': 32, 'classic': 'missing', 'source_classic': True, 'fault': 'bad_int4', 'ready': False, 'optional_int4_failure': True},
    'root-auto-x64': {'root': 'valid', 'source': 'root'},
    'root-auto-x86-host': {'root': 'valid', 'source': 'root', 'bit': 32},
    'explicit-over-root': {'root': 'valid', 'source': 'explicit'},
    'binding-over-root': {'root': 'valid', 'source': 'binding'},
    'implicit-binding-without-required-model-uses-root': {'root': 'valid', 'source': 'binding_then_root', 'small_binding': True},
    'explicit-binding-without-required-model-stops': {'root': 'valid', 'small_binding': True, 'explicit_binding': True, 'error': 'Gerekli Mochi modeli eksik veya geçersiz: dlssnr.bin'},
    'invalid-binding-falls-back-to-root': {'root': 'valid', 'source': 'root', 'invalid_binding': True},
    'complete-weights-ignore-root': {'root': 'invalid', 'cached': True},
    'selected-int4-derived-with-invalid-root': {'root': 'invalid', 'derive_only': True},
    'selected-int4-derived-with-valid-root': {'root': 'valid', 'derive_only': True},
    'mfg-ignores-model-inputs': {'root': 'invalid', 'mfg': True},
    'mfg-keeps-existing-weights': {'root': 'invalid', 'mfg': True, 'cached': True},
    'no-root-dll-no-recursive-search': {'root': 'nested', 'error': 'Bu modeli içeren NVIDIA NR DLL dosyasını'},
    'invalid-root-dll-allows-explicit-retry': {'root': 'invalid', 'attempted': True, 'retry': True, 'error': 'Yerel modelden Mochi dosyaları çıkarılamadı'},
    'unreadable-root-dll-keeps-game': {'root': 'unreadable', 'error': 'okunamadı'},
    'linked-root-dll-keeps-game': {'root': 'linked', 'error': 'okunamadı'},
    'nonpinned-root-output-keeps-game': {'root': 'valid', 'fault': 'bad_small', 'attempted': True, 'error': 'Çıkarılan Mochi modelinin doğrulaması başarısız'},
    'root-source-tamper-keeps-game': {'root': 'valid', 'fault': 'mutated_model', 'attempted': True, 'error': 'çıkarma sırasında değişti'},
}

PRODUCTION = ('installer/h024/assets.ps1', 'installer/h024/transaction.ps1',
              'installer/h024/install.ps1', 'installer/tr-TR.json')

NATIVE = r'''#!/usr/bin/env python3
from pathlib import Path
import json, os, sys
root = Path(os.environ['H024_RECOVERY_WORK'])
spec = json.loads((root/'active-case.json').read_text())
name = Path(sys.argv[0]).name
with (root/'calls.jsonl').open('a') as f:
    f.write(json.dumps({'tool':name, 'args':sys.argv[1:]})+'\n')
if name == 'dlssnr_extract_model.exe':
    if len(sys.argv) != 3: sys.exit(20)
    model = Path(sys.argv[1]).read_bytes()
    if model not in (b'H025 PRIVATE MATERIAL model\n', b'H025 PRIVATE MATERIAL small-model\n'): sys.exit(20)
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    (out/'dlssnr-small.bin').write_bytes(b'NONPINNED SMALL OUTPUT\n' if spec.get('fault') == 'bad_small' else b'H025 PRIVATE MATERIAL small\n')
    if spec.get('fault') == 'mutated_model': Path(sys.argv[1]).write_bytes(b'CHANGED SOURCE\n')
    if spec.get('fault') == 'missing_classic' or model == b'H025 PRIVATE MATERIAL small-model\n': sys.exit(0)
    (out/'dlssnr.bin').write_bytes(b'NONPINNED CLASSIC OUTPUT\n' if spec.get('fault') == 'bad_classic' else b'H025 PRIVATE MATERIAL classic\n')
else:
    if len(sys.argv) != 4 or Path(sys.argv[1]).read_bytes() != b'H025 PRIVATE MATERIAL classic\n': sys.exit(21)
    Path(sys.argv[3]).write_bytes(b'NONPINNED INT4 OUTPUT\n' if spec.get('fault') == 'bad_int4' else b'H025 PRIVATE MATERIAL int4\n')
'''


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def inventory(root, exclude_history=False):
    found = []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        if exclude_history and relative.split('/')[0] == 'lemmylevni-h024-history':
            continue
        require(not path.is_symlink(), 'Linked test input: ' + str(path))
        row = {'path': relative, 'kind': 'directory' if path.is_dir() else 'file'}
        if path.is_file():
            row.update(bytes=path.stat().st_size, sha256=sha(path))
        found.append(row)
    return found


def prepare_package(args, work, dual):
    package = work / 'Kurulum [çığ] klasörü'
    shutil.copytree(args.package, package)
    overlay = []
    if args.source_overlay:
        for relative in PRODUCTION:
            shutil.copy2(args.source / 'packaging/h024/overlay' / relative, package / relative)
            overlay.append(relative)
    for relative in PRODUCTION:
        require(sha(package / relative) == sha(args.source / 'packaging/h024/overlay' / relative),
                'Package production file differs; select --source-overlay for source development tests')
    production = {relative: sha(package / relative) for relative in PRODUCTION}
    boundary = package / 'installer/h024/private-fixture-boundary.ps1'
    boundary.write_text(dual.BOUNDARY, encoding='utf-8-sig')
    with (package / 'installer/h024/transaction.ps1').open('a', encoding='utf-8') as f:
        f.write("\n. (Join-Path $PSScriptRoot 'private-fixture-boundary.ps1')\n")
    pins = {hashlib.sha256(dual.MATERIAL[k]).hexdigest(): dual.PINS[k]
            for k in ('provider', 'small', 'classic', 'int4')}
    for name, kind in [('dlssnr_extract_model.exe', 'extractor'), ('dlssnr-int4-weights.exe', 'converter')]:
        tool = package / 'compat-model-tools' / name
        tool.write_text(NATIVE + '\n# ' + kind + '\n')
        tool.chmod(0o755)
        pins[sha(tool)] = dual.PINS[kind]
    write(work / 'material-pins.json', [{'actual': a, 'pinned': b} for a, b in pins.items()])
    critical = package / 'installer/critical-files.txt'
    rows = []
    for path in sorted(package.rglob('*')):
        if path.is_file() and path != critical:
            actual = sha(path)
            rows.append(pins.get(actual, actual) + '\t' + path.relative_to(package).as_posix())
    critical.write_text('\n'.join(rows) + '\n')
    for relative, kind in [('external/runtime/neuralhub_host.dll', 'provider'), ('external/data/model.dll', 'model')]:
        path = work / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(dual.MATERIAL[kind])
    # No retired provider exists in any successful 1.1 test. The old source
    # record is data only; the production path must not depend on its runtime.
    shutil.rmtree(work / 'external/runtime')
    return package, {'retired_provider_present': False, 'source_overlay': overlay, 'production_input_sha256': production,
                     'substitutions': ['Exact private model/provider identities under owned work root',
                                       'Native Windows extractor and converter processes',
                                       'Private critical manifest only'],
                     'provider_discovery_replaced': False, 'windows_executed': False, 'gpu_executed': False}


def run_case(name, spec, args, work, package, dual, pe):
    output = args.output / name
    output.mkdir()
    game = work / 'games' / name / 'oyun çığ'
    runtime = game / 'OptiScaler64' if spec['bit'] == 32 else game
    models = runtime / 'dlssnr-amd'
    models.mkdir(parents=True)
    target = game / 'Game.exe'
    target.write_bytes(pe.pe_bytes(['d3d9.dll'] if spec['bit'] == 32 else ['d3d12.dll'],
                                  0x14c if spec['bit'] == 32 else 0x8664))
    (game / 'user-save.txt').write_text('Unrelated save must remain unchanged.\n')
    (runtime / 'OptiScaler.ini').write_text('[DlssNr]\nNrBackend=mochizuki\nMochizukiInt4=false\nMochizukiAco=true\nMochizukiOriginalModel=false\n')
    network = runtime / 'dlssnr-amd.ini'
    network.write_bytes(b'[Network]\r\nModel = CC_SMALL_FP8_EXPERIMENTAL\r\nFast Passes = 1\r\nFast Strength = 2\r\n')
    # Exact one-time migration shipped before the model selection change.
    expected_network = network.read_bytes() + b'; Optimized varsayilani: 1 (Lemmylevni 1.3)\r\nOptimized = 1\r\n'
    (models / 'dlssnr-small.bin').write_bytes(dual.MATERIAL['small'])
    if spec['classic'] != 'missing':
        (models / 'dlssnr.bin').write_bytes(dual.MATERIAL['classic'] if spec['classic'] == 'valid' else b'NONPINNED OLD CLASSIC\n')
    if spec.get('cached_int4'):
        (models / 'dlssnr-int4.bin').write_bytes(dual.MATERIAL['int4'])
    model = work / 'external/data/model.dll'
    binding = {'schema': 1, 'has_classic': spec['source_classic'], 'has_small': True,
               'model_sha256': sha(model), 'model_bytes': model.stat().st_size,
               'runtime_directory': str(work / 'external/runtime'), 'data_directory': str(model.parent),
               'model_file': str(model)}
    write(runtime / 'OptiScaler/Daniel09/runtime-binding.json', binding)
    before = inventory(game, True)
    calls_path = work / 'calls.jsonl'
    calls_path.unlink(missing_ok=True)
    write(work / 'active-case.json', spec)
    env = dict(os.environ, H025_TEST_ROOT=str(work), H024_RECOVERY_WORK=str(work),
               LOCALAPPDATA=str(work / 'empty-localappdata'), TMPDIR=str(work / 'tmp'),
               TMP=str(work / 'tmp'), TEMP=str(work / 'tmp'), PYTHONDONTWRITEBYTECODE='1',
               POWERSHELL_TELEMETRY_OPTOUT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')
    command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
               str(package / 'installer/h024/install.ps1'), '-Target', str(target), '-Engine', 'mochizuki']
    if spec.get('different_source'):
        other = work / 'external/data/different-model.dll'
        other.write_bytes(b'UNVERIFIED DIFFERENT EXPLICIT SOURCE\n')
        command += ['-ModelDll', str(other)]
    run = subprocess.run(command, env=env, capture_output=True, text=True)
    log = run.stdout + run.stderr
    (output / 'public-install.log').write_text(log, encoding='utf-8')
    calls = [json.loads(line) for line in calls_path.read_text().splitlines()] if calls_path.exists() else []
    failures = []
    record = {'case': name, 'spec': spec, 'command': command, 'install_exit_code': run.returncode,
              'models_argument_used': False, 'binding_argument_used': False, 'calls': calls,
              'passed': False, 'failures': failures, 'windows_executed': False, 'gpu_executed': False}
    def check(ok, reason):
        if not ok:
            failures.append(reason)
    try:
        if 'failure_text' in spec:
            check(run.returncode != 0 and spec['failure_text'] in log, 'Expected integrity failure before commit')
            check(inventory(game, True) == before and not (game / 'lemmylevni-h024-history').exists(),
                  'Integrity failure changed live game/history')
            check(bool(calls), 'Failure did not reach the intended native asset boundary')
        else:
            check(run.returncode == 0, 'Public installation failed: ' + log[-1200:])
            receipt_path = runtime / 'OptiScaler/h024-assets.json'
            if receipt_path.exists():
                receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
                write(output / 'h024-assets.json', receipt)
                check(receipt['available'] == {'mochizuki': True}, 'Existing engine availability semantics changed')
                check(receipt['model_source'].get('has_classic') == spec['source_classic'], 'Validated model capability not retained')
                status = receipt.get('int4', {})
                check(status.get('files_ready') is spec['ready'], 'INT4 readiness does not describe installed files')
                check(bool(status.get('reason')) and bool(status.get('message')), 'Missing explicit INT4 status and explanation')
                check(status.get('message', 'MISSING STATUS') in log, 'Committed INT4 status was not shown to user')
                record['int4'] = status
                if spec['ready']:
                    for filename, kind in [('dlssnr.bin', 'classic'), ('dlssnr-int4.bin', 'int4')]:
                        path = models / filename
                        check(path.is_file() and path.read_bytes() == dual.MATERIAL[kind], 'Missing verified ' + filename)
                        rows = [r for r in receipt['model_files'] if r['path'] == 'dlssnr-amd/' + filename]
                        check(len(rows) == 1 and rows[0]['sha256'] == dual.PINS[kind], 'Verified model not recorded: ' + filename)
                    for relative in ('int4/settings.txt', 'int4/shaders/temporal', 'int4/vit', 'aco/int4/records'):
                        check((models / relative).exists(), 'Menu prerequisite missing: ' + relative)
                    expected = [] if spec.get('cached_int4') else ['dlssnr_extract_model.exe', 'dlssnr-int4-weights.exe']
                    check([c['tool'] for c in calls] == expected, 'Wrong extractor/converter path or cache behavior')
                elif spec.get('optional_int4_failure'):
                    check(not (models / 'dlssnr-int4.bin').exists(), 'Unverified INT4 output was retained')
                    check((models / 'dlssnr.bin').read_bytes() == dual.MATERIAL['classic'], 'Verified classic model lost')
                    check([c['tool'] for c in calls] == ['dlssnr_extract_model.exe', 'dlssnr-int4-weights.exe'], 'Optional failure boundary not reached')
                    check(not any(row['path'] == 'dlssnr-amd/dlssnr-int4.bin' for row in receipt['model_files']), 'Rejected INT4 was claimed in receipt')
                    check(status.get('classic_model_verified') is True and status.get('int4_model_verified') is False, 'Optional INT4 availability is incorrect')
                else:
                    check(not (models / 'dlssnr-int4.bin').exists() and not calls,
                          'Ineligible local source was used to create or claim INT4')
                check(network.read_bytes() == expected_network, 'Settings differ beyond the exact inherited Optimized migration')
                record['available'] = receipt['available']
                validation = subprocess.run([str(args.receipt_validator), str(runtime), '1',
                    '1' if spec['ready'] or spec.get('optional_int4_failure') else '0', '1' if spec['ready'] else '0', 'private-model-fixtures'],capture_output=True,text=True)
                (output/'production-validator.log').write_text(validation.stdout+validation.stderr,encoding='utf-8')
                check(validation.returncode == 0,'Production C++ VerifyMochi rejected the actual installer receipt: '+validation.stdout+validation.stderr)
                record['production_cpp_validator_exit_code']=validation.returncode
            else:
                check(False, 'Normal installation receipt missing')
            if run.returncode == 0:
                undo = subprocess.run(command + ['-Action', 'undo'], env=env, capture_output=True, text=True)
                (output / 'public-undo.log').write_text(undo.stdout + undo.stderr, encoding='utf-8')
                record['undo_exit_code'] = undo.returncode
                check(undo.returncode == 0 and inventory(game, True) == before, 'Public undo did not restore exact first state')
        record['passed'] = not failures
        write(output / 'result.json', record)
        return record
    finally:
        shutil.rmtree(game.parent)


def run_root_case(name, spec, args, work, package, dual, pe):
    output = args.output / name
    output.mkdir()
    game = work / 'games' / name / 'oyun [çığ] klasörü'
    game.mkdir(parents=True)
    bit = spec.get('bit', 64)
    runtime = game / 'OptiScaler64' if bit == 32 else game
    target = game / 'Oyun.exe'
    target.write_bytes(pe.pe_bytes(['d3d9.dll'] if bit == 32 else ['d3d12.dll'],
                                  0x14c if bit == 32 else 0x8664))
    (game / 'kişisel kayıt.txt').write_text('İŞĞ çığ\n', encoding='utf-8')
    proxy = game / ('d3d9.dll' if bit == 32 else 'dxgi.dll')
    proxy.write_bytes(b'Unrelated original proxy bytes\n')
    explicit = work / 'external/data/model.dll'
    root_dll = package / 'nvngx_dlssnr.dll'
    nested_dll = package / 'subdirectory/nvngx_dlssnr.dll'
    root_kind = spec['root']
    if root_kind in ('valid', 'invalid', 'unreadable'):
        root_dll.write_bytes(dual.MATERIAL['model'] if root_kind != 'invalid' else b'NOT A MODEL DLL\n')
        if root_kind == 'unreadable':
            root_dll.chmod(0)
    elif root_kind == 'nested':
        nested_dll.parent.mkdir()
        nested_dll.write_bytes(dual.MATERIAL['model'])
    elif root_kind == 'linked':
        root_dll.symlink_to(explicit)
    binding = runtime / 'OptiScaler/model-source.json'
    bound_source = explicit
    if spec.get('small_binding'):
        bound_source = explicit.with_name('small-model.dll')
        bound_source.write_bytes(b'H025 PRIVATE MATERIAL small-model\n')
    if spec.get('source') == 'binding' or spec.get('invalid_binding') or spec.get('small_binding'):
        write(binding, {
            'schema': 1, 'model_file': str(bound_source), 'model_bytes': bound_source.stat().st_size,
            'model_sha256': '0' * 64 if spec.get('invalid_binding') else sha(bound_source),
            'has_classic': not spec.get('small_binding'), 'has_small': True,
        })
    models = runtime / 'dlssnr-amd'
    if spec.get('cached') or spec.get('derive_only'):
        models.mkdir(parents=True)
        existing_models = [('dlssnr-small.bin', 'small'), ('dlssnr.bin', 'classic')]
        if spec.get('cached'):
            existing_models.append(('dlssnr-int4.bin', 'int4'))
        for filename, kind in existing_models:
            (models / filename).write_bytes(dual.MATERIAL[kind])
    if spec.get('derive_only'):
        (runtime / 'OptiScaler.ini').write_text('[DlssNr]\nEnabled=true\nMochizukiInt4=true\nMochizukiAco=true\n')
    if spec.get('small_binding'):
        (runtime / 'OptiScaler.ini').write_text('[DlssNr]\nEnabled=true\nMochizukiOriginalModel=true\n')
    before = inventory(game)
    calls_path = work / 'calls.jsonl'
    calls_path.unlink(missing_ok=True)
    write(work / 'active-case.json', spec)
    env = dict(os.environ, H025_TEST_ROOT=str(work), H024_RECOVERY_WORK=str(work),
               LOCALAPPDATA=str(work / 'empty-localappdata'), TMPDIR=str(work / 'tmp'),
               TMP=str(work / 'tmp'), TEMP=str(work / 'tmp'), POWERSHELL_UPDATECHECK='Off',
               POWERSHELL_TELEMETRY_OPTOUT='1')
    command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File',
               str(package / 'installer/h024/install.ps1'), '-Target', str(target)]
    if spec.get('source') == 'explicit':
        command += ['-ModelDll', str(explicit)]
    if spec.get('explicit_binding'):
        command += ['-Binding', str(binding)]
    if spec.get('mfg'):
        outside_models = work / 'outside-models'
        outside_models.mkdir(exist_ok=True)
        (outside_models / 'dlssnr-small.bin').write_bytes(dual.MATERIAL['small'])
        command += ['-Mode', 'mfg', '-ModelDll', str(work / 'missing-model.dll'),
                    '-Binding', str(work / 'missing-binding.json'), '-Models', str(outside_models)]
    failures = []
    record = {'case': name, 'spec': spec, 'command': command, 'failures': failures,
              'windows_executed': False, 'gpu_executed': False}

    def invoke(label, extra=()):
        result = subprocess.run(command + list(extra), env=env, capture_output=True, text=True)
        log = result.stdout + result.stderr
        (output / (label + '.log')).write_text(log, encoding='utf-8')
        record[label + '_exit_code'] = result.returncode
        return result.returncode, log

    def calls():
        return [json.loads(line) for line in calls_path.read_text().splitlines()] if calls_path.exists() else []

    try:
        code, log = invoke('install')
        record['calls'] = calls()
        if spec.get('error'):
            require(code != 0 and spec['error'] in log, 'Expected a clear failure before commit: ' + log)
            require(inventory(game) == before, 'Failed install changed game files or history')
            expected = []
            if spec.get('attempted') or spec.get('explicit_binding'):
                path = bound_source if spec.get('explicit_binding') else root_dll
                expected = [{'tool': 'dlssnr_extract_model.exe', 'args': [str(path)]}]
            require([{'tool': c['tool'], 'args': c['args'][:1]} for c in record['calls']] == expected,
                    'Wrong extraction attempts for a rejected source')
            if spec.get('retry'):
                code, log = invoke('explicit-retry', ['-ModelDll', str(explicit)])
                require(code == 0, 'Explicit model failed after automatic rejection: ' + log)
                require(calls()[-2]['args'][0] == str(explicit), 'Explicit retry extracted the automatic DLL')
        else:
            require(code == 0, 'Public installation failed: ' + log)
            source = spec.get('source')
            expected_tools = ['dlssnr_extract_model.exe', 'dlssnr-int4-weights.exe'] if source else []
            if spec.get('derive_only'):
                expected_tools = ['dlssnr-int4-weights.exe']
            elif source == 'binding_then_root':
                expected_tools.insert(0, 'dlssnr_extract_model.exe')
            require([c['tool'] for c in record['calls']] == expected_tools,
                    'Wrong extraction/conversion path or verified-weight reuse')
            if source == 'binding_then_root':
                require([c['args'][0] for c in record['calls'][:2]] == [str(bound_source), str(root_dll)],
                        'Implicit binding was not tried before the root fallback')
                require(record['calls'][0]['args'][1] != record['calls'][1]['args'][1],
                        'Fallback reused the previous extraction directory')
            elif source:
                require(record['calls'][0]['args'][0] == str(root_dll if source == 'root' else explicit),
                        'Selected source precedence is incorrect')
        if code == 0:
            receipt = json.loads((runtime / 'OptiScaler/h024-assets.json').read_text(encoding='utf-8-sig'))
            write(output / 'h024-assets.json', receipt)
            if spec.get('mfg'):
                require(receipt['int4']['reason'] == 'mochi_not_requested', 'MFG misreported INT4 status')
            if spec.get('mfg') and not spec.get('cached'):
                require(receipt['available'] == {'mochizuki': False} and not receipt['model_files'],
                        'MFG unexpectedly prepared or reported a model')
            else:
                require(receipt['available'] == {'mochizuki': True}, 'Mochizuki unavailable after model preparation')
                expected_pins = {'dlssnr-amd/dlssnr-small.bin': dual.PINS['small'],
                                 'dlssnr-amd/dlssnr.bin': dual.PINS['classic'],
                                 'dlssnr-amd/dlssnr-int4.bin': dual.PINS['int4']}
                require({row['path']: row['sha256'] for row in receipt['model_files']} == expected_pins,
                        'Verified model files are missing from the runtime receipt')
                validator = subprocess.run([str(args.receipt_validator), str(runtime), '1', '1', '1',
                                            'private-model-fixtures'], capture_output=True, text=True)
                (output / 'production-validator.log').write_text(validator.stdout + validator.stderr, encoding='utf-8')
                require(validator.returncode == 0, 'Production C++ VerifyMochi rejected the receipt')
                if bit == 32:
                    require((runtime / 'OptiScalerDx9Host.exe').is_file() and not (game / 'dlssnr-amd').exists(),
                            'x86 installation did not prepare models under the x64 host')
            code, log = invoke('undo', ['-Action', 'undo'])
            require(code == 0 and inventory(game, True) == before, 'Public undo did not restore the original game: ' + log)
    except Exception as error:
        failures.append(str(error))
    finally:
        root_dll.unlink(missing_ok=True)
        if nested_dll.parent.exists():
            shutil.rmtree(nested_dll.parent)
        shutil.rmtree(game.parent)
    record['passed'] = not failures
    write(output / 'result.json', record)
    return record


def run_component_model_case(name,args,work,package,dual,pe):
    output=args.output/name;output.mkdir()
    game=work/'games'/name/'oyun çığ';game.mkdir(parents=True)
    target=game/'Game.exe';target.write_bytes(pe.pe_bytes(['d3d12.dll'],0x8664))
    (game/'kişisel kayıt.txt').write_text('çığ İŞĞ\n',encoding='utf-8')
    before=inventory(game,True)
    env=dict(os.environ,H025_TEST_ROOT=str(work),H024_RECOVERY_WORK=str(work),LOCALAPPDATA=str(work/'empty-localappdata'),
             TMPDIR=str(work/'tmp'),TMP=str(work/'tmp'),TEMP=str(work/'tmp'),POWERSHELL_UPDATECHECK='Off',POWERSHELL_TELEMETRY_OPTOUT='1')
    failures=[]
    def invoke(label,action,extra=()):
        result=subprocess.run([str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(package/'installer/h024/install.ps1'),
            '-Target',str(target),'-Action',action,*extra],env=env,capture_output=True,text=True)
        (output/(label+'.log')).write_text(result.stdout+result.stderr,encoding='utf-8')
        require(result.returncode==0,result.stdout+result.stderr)
    def validate(label,small):
        result=subprocess.run([str(args.receipt_validator),str(game),'1' if small else '0','0','0','private-model-fixtures'],capture_output=True,text=True)
        (output/(label+'.json')).write_text(result.stdout+result.stderr,encoding='utf-8')
        require(result.returncode==0,'Production picker disagreed with installed model state: '+result.stdout+result.stderr)
    try:
        invoke('model-free-mfg','install',['-Mode','mfg']);validate('before-model',False)
        settings=(game/'OptiScaler.ini').read_bytes()
        registry=json.loads((game/'OptiScaler/components.json').read_text())
        component=next(c for c in registry['components'] if c['id']=='models')
        directory=work/'independent-model-update';directory.mkdir()
        payload=directory/'dlssnr-small.bin';payload.write_bytes(dual.MATERIAL['small'])
        update=dict(schema=1,product='Lemmylevni',series='1.1',components=[dict(id='models',version=component['version'],abi=component['abi'],requires=component['requires'],
            files=[dict(path='dlssnr-amd/dlssnr-small.bin',source='dlssnr-small.bin',sha256=dual.PINS['small'],bytes=payload.stat().st_size,architecture='data',exports_sha256='')])])
        write(directory/'component-update.json',update)
        invoke('model-update','update',['-UpdatePath',str(directory)]);validate('after-model',True)
        require((game/'OptiScaler.ini').read_bytes()==settings,'Model-only update changed selected NR/FG settings.')
        receipt=json.loads((game/'OptiScaler/h024-assets.json').read_text())
        require(receipt['release']=='H024' and receipt['product_version']=='1.1','Technical asset schema changed.')
        require(len(receipt['model_files'])==1 and receipt['model_files'][0]['sha256']==dual.PINS['small'],'Model update did not update the picker receipt.')
        write(output/'updated-h024-assets.json',receipt)
        invoke('model-rollback','rollback');validate('after-model-rollback',False)
        require((game/'OptiScaler.ini').read_bytes()==settings,'Model rollback changed NR/FG settings.')
        invoke('undo','undo');require(inventory(game,True)==before,'Undo after model update/rollback lost original files.')
    except Exception as error:
        failures.append(str(error))
    finally:
        shutil.rmtree(game.parent)
    record=dict(case=name,passed=not failures,failures=failures,production_cpp_validator=True,real_runtime_sha256=True,
                private_model_materials=True,windows_executed=False,gpu_executed=False)
    write(output/'result.json',record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'pwsh', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--source-overlay', action='store_true')
    parser.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    args = parser.parse_args()
    for key in ('package', 'pwsh', 'output', 'source'):
        setattr(args, key, getattr(args, key).resolve())
    require(not args.output.exists(), 'Use a fresh output directory')
    args.output.mkdir(parents=True)
    args.receipt_validator=args.output/'receipt-validator'
    compile_result=subprocess.run(['g++','-std=c++20','-O2','-I'+str(args.source),'-I'+str(args.source/'external/nlohmann'),
        str(args.source/'packaging/v11/tests/receipt-validator.cpp'),'-lcrypto','-o',str(args.receipt_validator)],capture_output=True,text=True)
    (args.output/'validator-build.log').write_text(compile_result.stdout+compile_result.stderr,encoding='utf-8')
    require(compile_result.returncode == 0,'Production receipt validator fixture did not compile: '+compile_result.stderr)
    work = args.output / 'private-work'
    work.mkdir(); (work / 'tmp').mkdir()
    source_paths = [args.source / 'packaging/h024/overlay' / name for name in PRODUCTION]
    source_before = {str(p): sha(p) for p in source_paths}
    package_before = sha(args.package / 'installer/critical-files.txt')
    dual = module(args.source / 'packaging/v11/tests/fixtures.py', 'recovery_private_material')
    pe = module(args.source / 'packaging/v11/tests/fixtures.py', 'recovery_private_pe')
    package, notice = prepare_package(args, work, dual)
    write(args.output / 'fixture-notice.json', notice)
    results = []
    for name in args.cases:
        spec = CASES[name]
        if 'root' in spec:
            row = run_root_case(name, spec, args, work, package, dual, pe)
        elif spec.get('component_update'):
            row = run_component_model_case(name, args, work, package, dual, pe)
        else:
            row = run_case(name, spec, args, work, package, dual, pe)
        results.append(row)
        print(row['case'] + ': ' + ('PASS' if row['passed'] else 'FAIL ' + '; '.join(row['failures'])), flush=True)
    require(source_before == {str(p): sha(p) for p in source_paths}, 'Production input changed during test')
    require(package_before == sha(args.package / 'installer/critical-files.txt'), 'Published package changed')
    summary = {'schema': 1, 'passed': all(r['passed'] for r in results), 'case_count': len(results),
               'cases': results, 'source_sha256': source_before, 'source_unchanged': True,
               'package_manifest_sha256': package_before, 'source_overlay': notice['source_overlay'],
               'fixture_notice_sha256': sha(args.output / 'fixture-notice.json'),
               'windows_executed': False, 'native_converter_executed': False, 'gpu_executed': False,
               'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    write(args.output / 'results.json', summary)
    shutil.rmtree(work)
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
