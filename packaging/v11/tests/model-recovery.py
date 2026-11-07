#!/usr/bin/env python3
"""INT4 recovery from a verified local model record without a provider installed.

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
    'bad-derived-int4-keeps-game': {'bit': 32, 'classic': 'missing', 'source_classic': True, 'fault': 'bad_int4', 'failure_text': 'Mochi INT4 modeli hazırlanamadı'},
}

NATIVE = r'''#!/usr/bin/env python3
from pathlib import Path
import json, os, sys
root = Path(os.environ['H024_RECOVERY_WORK'])
spec = json.loads((root/'active-case.json').read_text())
name = Path(sys.argv[0]).name
with (root/'calls.jsonl').open('a') as f:
    f.write(json.dumps({'tool':name, 'args':sys.argv[1:]})+'\n')
if name == 'dlssnr_extract_model.exe':
    if len(sys.argv) != 3 or Path(sys.argv[1]).read_bytes() != b'H025 PRIVATE MATERIAL model\n': sys.exit(20)
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    (out/'dlssnr-small.bin').write_bytes(b'H025 PRIVATE MATERIAL small\n')
    if spec.get('fault') == 'missing_classic': sys.exit(0)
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
    package = work / 'package'
    shutil.copytree(args.package, package)
    overlay = []
    if args.source_overlay:
        for name in ('assets.ps1', 'transaction.ps1'):
            relative = 'installer/h024/' + name
            shutil.copy2(args.source / 'packaging/h024/overlay' / relative, package / relative)
            overlay.append(relative)
    for name in ('assets.ps1', 'transaction.ps1', 'install.ps1'):
        require(sha(package / 'installer/h024' / name) ==
                sha(args.source / 'packaging/h024/overlay/installer/h024' / name),
                'Package production file differs; select --source-overlay for source development tests')
    production = {name: sha(package / 'installer/h024' / name)
                  for name in ('assets.ps1', 'transaction.ps1', 'install.ps1')}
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
                     'provider_discovery_replaced': False, 'retired_provider_present': False, 'windows_executed': False, 'gpu_executed': False}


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
    network_bytes = network.read_bytes()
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
                else:
                    check(not (models / 'dlssnr-int4.bin').exists() and not calls,
                          'Ineligible local source was used to create or claim INT4')
                check(network.read_bytes() == network_bytes, 'FP8/Fast settings changed')
                record['available'] = receipt['available']
                validation = subprocess.run([str(args.receipt_validator), str(runtime), '1',
                    '1' if spec['ready'] else '0', '1' if spec['ready'] else '0', 'private-model-fixtures'],capture_output=True,text=True)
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
    source_paths = [args.source / 'packaging/h024/overlay/installer/h024' / n for n in ('assets.ps1', 'transaction.ps1')]
    source_before = {str(p): sha(p) for p in source_paths}
    package_before = sha(args.package / 'installer/critical-files.txt')
    dual = module(args.source / 'packaging/v11/tests/fixtures.py', 'recovery_private_material')
    pe = module(args.source / 'packaging/v11/tests/fixtures.py', 'recovery_private_pe')
    package, notice = prepare_package(args, work, dual)
    write(args.output / 'fixture-notice.json', notice)
    results = []
    for name in args.cases:
        row = run_component_model_case(name,args,work,package,dual,pe) if CASES[name].get('component_update') else run_case(name, CASES[name], args, work, package, dual, pe)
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
