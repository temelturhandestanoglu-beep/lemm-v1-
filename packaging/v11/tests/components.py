#!/usr/bin/env python3
"""Public-entry component transactions with real bytes, ZIPs and interruption.

Game EXEs are parser fixtures. Candidate DLLs append an inert byte overlay to
the genuine inherited DLL to test version transactions without executing code.
No hash, provider, PE parser, filesystem or process guard is substituted.
These are Linux PowerShell tests, never Windows/GPU/game evidence.
"""
from __future__ import annotations
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('package', 'pwsh', 'output'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--faults', action='store_true')
    parser.add_argument('--cases', nargs='+')
    args = parser.parse_args()
    args.package = args.package.resolve(); args.output = args.output.resolve(); args.source = args.source.resolve()
    fs = module(Path(__file__).with_name('filesystem.py'), 'component_fs')
    pe = module(args.source / 'packaging/v11/tests/fixtures.py', 'component_pe')
    fs.require(not args.output.exists(), 'Use a new evidence directory.')
    args.output.mkdir(parents=True)
    tmp = args.output / 'geçici [TEMP]'; tmp.mkdir()
    env = dict(os.environ, TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp), POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')
    results = []

    def run(label, game, action, extra=None, script=None):
        command = [str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', str(script or args.package / 'installer/h024/install.ps1'),
                   '-Target', str(game / 'Game.exe'), '-Action', action]
        if extra:
            command += extra
        result = subprocess.run(command, env=env, capture_output=True, text=True)
        (args.output / (label + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
        return result

    def okay(result):
        fs.require(result.returncode == 0, result.stdout + result.stderr)

    def check(label, fn):
        if args.cases and label not in args.cases:
            return
        try:
            value = fn() or {}
            row = dict(case=label, passed=True, **value)
        except Exception as error:
            row = dict(case=label, passed=False, error=str(error))
        results.append(row)
        fs.write_json(args.output / 'results.json', dict(passed=all(r['passed'] for r in results), cases=results,
            windows_executed=False, gpu_executed=False, substituted_hash_or_file_api=False,
            candidate_dlls='Real inherited PE bytes with a non-executed inert test overlay.'))
        print(label + ': ' + ('PASS' if row['passed'] else 'FAIL ' + row['error']), flush=True)

    def create(name, bits=64, imports=None, entry='auto'):
        game = args.output / ('oyun [çığ] ' + name); game.mkdir()
        imports = imports or ['d3d9.dll' if bits == 32 else 'd3d12.dll']
        (game / 'Game.exe').write_bytes(pe.pe_bytes(imports, 0x14c if bits == 32 else 0x8664))
        (game / 'kullanıcı kaydı.txt').write_text('Çığ, ğüşiöç Iİ\n', encoding='utf-8')
        okay(run(name + '-install', game, 'install', ['-Mode', 'mfg', '-Entry', entry]))
        runtime = game / 'OptiScaler64' if bits == 32 else game
        return game, runtime

    def manifest(game, runtime, name, overlay=b'\nL11 COMPONENT TEST 1\n', component='core'):
        registry = json.loads((runtime / 'OptiScaler/components.json').read_text(encoding='utf-8-sig'))
        owned = next(row for row in registry['components'] if row['id'] == component)
        layout = registry['layout']
        host = 'OptiScaler64/OptiScaler.dll' if layout['architecture'] == 'x86' else layout['proxy']
        file = copy.deepcopy(next(row for row in owned['files'] if row['path'] == host)) if component == 'core' else copy.deepcopy(owned['files'][0])
        directory = args.output / name; directory.mkdir()
        payload = directory / 'payload.dll'; payload.write_bytes((game / file['path']).read_bytes() + overlay)
        file.update(source='payload.dll', sha256=fs.sha(payload), bytes=payload.stat().st_size)
        update = dict(schema=1, product='Lemmylevni', series='1.1', components=[dict(id=component,
            version='1.1.1-test' if component == 'core' else owned['version'], abi=owned['abi'], requires=owned['requires'], files=[file])])
        fs.write_json(directory / 'component-update.json', update)
        return directory, update, file

    def valid(bits, label=None, imports=None, entry='auto', proxy=None):
        label = label or str(bits)
        game, runtime = create('valid-' + label, bits, imports, entry)
        try:
            before = fs.inventory(game)
            directory, data, file = manifest(game, runtime, 'update-' + label)
            if proxy:
                fs.require(file['path'] == proxy, 'Update selected a different proxy than the installed entry.')
                unchanged_state = (game / 'lemmylevni-h024-history/state.json').read_bytes()
                mismatch = run('changed-entry-' + label, game, 'install', ['-Mode', 'mfg', '-Entry', 'dxgi'])
                fs.require(mismatch.returncode != 0, 'Reinstall silently changed the selected entry.')
                fs.require(fs.inventory(game) == before and (game / 'lemmylevni-h024-history/state.json').read_bytes() == unchanged_state,
                           'Rejected entry change mutated the installation.')
            settings = runtime / 'OptiScaler.ini'; old_settings = settings.read_bytes()
            okay(run('update-' + label, game, 'update', ['-UpdatePath', str(directory)]))
            fs.require(fs.sha(game / file['path']) == file['sha256'], 'Candidate DLL was not installed.')
            fs.require(settings.read_bytes() == old_settings, 'Update modified custom settings.')
            status = run('status-' + label, game, 'status'); okay(status)
            fs.require('1.1.1-test' in status.stdout and 'SHA-256:' in status.stdout and 'Desteklenmiyor' in status.stdout, 'Status did not report versions/identities/unsupported module.')
            settings.write_bytes(old_settings + '; güncellemeden sonraki tercih çığ\n'.encode())
            okay(run('rollback-' + label, game, 'rollback'))
            fs.require(settings.read_bytes().endswith('; güncellemeden sonraki tercih çığ\n'.encode()), 'Rollback lost later custom settings.')
            settings.write_bytes(old_settings)
            fs.require(fs.inventory(game) == before, 'Component rollback did not restore original bytes.')
            return {'architecture': bits, 'actual_pe_contract_checked': True}
        finally:
            shutil.rmtree(game)

    check('update-rollback-x64', lambda: valid(64))
    check('update-rollback-x86', lambda: valid(32))
    check('update-rollback-x64-dx9', lambda: valid(64, 'dx9', ['d3d9.dll'], proxy='d3d9.dll'))
    check('update-rollback-x64-opengl', lambda: valid(64, 'opengl', ['opengl32.dll'], proxy='opengl32.dll'))
    check('update-rollback-x64-vulkan-version', lambda: valid(64, 'vulkan-version', ['vulkan-1.dll', 'version.dll'], proxy='version.dll'))
    check('update-rollback-x64-vulkan-winmm', lambda: valid(64, 'vulkan-winmm', ['vulkan-1.dll', 'winmm.dll'], proxy='winmm.dll'))
    check('update-rollback-x64-vulkan-winhttp', lambda: valid(64, 'vulkan-winhttp', ['vulkan-1.dll', 'winhttp.dll'], proxy='winhttp.dll'))

    game, runtime = create('validation')
    try:
        def rejected(name, mutate, expected=None, component='core'):
            before = fs.inventory(game); state = (game / 'lemmylevni-h024-history/state.json').read_bytes()
            directory, update, record = manifest(game, runtime, name, component=component)
            mutate(directory, update, record)
            fs.write_json(directory / 'component-update.json', update)
            result = run(name, game, 'update', ['-UpdatePath', str(directory)])
            fs.require(result.returncode != 0, 'Invalid component accepted.')
            if expected:
                fs.require(expected in result.stdout, result.stdout + result.stderr)
            fs.require(fs.inventory(game) == before and (game / 'lemmylevni-h024-history/state.json').read_bytes() == state, 'Rejected update modified actual installation.')

        check('reject-sha256', lambda: rejected('bad-sha', lambda d,u,f: f.update(sha256='0'*64), 'SHA-256'))
        check('missing-field-error-is-turkish', lambda: rejected('missing-field', lambda d,u,f: f.pop('source'), 'gerekli alan yok'))
        check('reject-settings', lambda: rejected('bad-setting', lambda d,u,f: f.update(path='OptiScaler.ini'), 'Kullanıcı ayarları'))
        check('reject-path-traversal', lambda: rejected('bad-path', lambda d,u,f: f.update(path='../outside.dll'), 'Güvenli olmayan'))
        check('reject-new-executable', lambda: rejected('bad-owned', lambda d,u,f: f.update(path='OptiScaler/new.dll'), 'ait olmayan'))
        check('reject-abi', lambda: rejected('bad-abi', lambda d,u,f: u['components'][0].update(abi='unknown'), 'ABI'))
        check('reject-dependencies', lambda: rejected('bad-deps', lambda d,u,f: u['components'][0].update(requires={}), 'bağımlılık'))
        check('preserve-provider-pins', lambda: rejected('bad-provider', lambda d,u,f: None, 'sağlayıcı', 'xefg'))

        def replace_payload(d, u, f, source):
            shutil.copyfile(source, d / 'payload.dll')
            f.update(sha256=fs.sha(d / 'payload.dll'), bytes=(d / 'payload.dll').stat().st_size)
        check('reject-wrong-architecture', lambda: rejected('bad-arch', lambda d,u,f: replace_payload(d,u,f,args.package/'opennr/x86/d3d9.dll'), 'mimarisi yanlış'))
        check('reject-wrong-export-contract', lambda: rejected('bad-exports', lambda d,u,f: replace_payload(d,u,f,args.package/'opennr/MochizukiNrRuntime.dll'), 'dışa aktarma sözleşmesi'))

        def malformed_json():
            before=fs.inventory(game)
            directory,_,_=manifest(game,runtime,'malformed-json')
            (directory/'component-update.json').write_text('{"schema": invalid JSON')
            result=run('malformed-json',game,'update',['-UpdatePath',str(directory)])
            fs.require(result.returncode != 0 and 'Dosya işlemi tamamlanamadı' in result.stdout, 'Unknown JSON exception was not converted to the Turkish public error.')
            fs.require('ConvertFrom-Json' not in result.stdout+result.stderr and 'Exception' not in result.stdout+result.stderr,'Raw exception leaked through UI.')
            fs.require(fs.inventory(game)==before,'Malformed JSON changed the installation.')
        check('raw-exception-error-is-turkish',malformed_json)

        def zip_case(name, corrupt=False, traversal=False, duplicate=False):
            before = fs.inventory(game)
            directory, update, record = manifest(game, runtime, 'source-' + name)
            archive = args.output / (name + '.zip')
            with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
                for file in directory.iterdir():
                    output.write(file, file.name)
                if traversal:
                    output.writestr('../outside.dll', b'unsafe')
                if duplicate:
                    output.writestr('PAYLOAD.DLL', b'duplicate')
            digest = fs.sha(archive)
            if corrupt:
                archive.write_bytes(archive.read_bytes()[:-17])
            result = run(name, game, 'update', ['-UpdatePath', str(archive), '-UpdateSha256', digest])
            if corrupt or traversal or duplicate:
                fs.require(result.returncode != 0 and fs.inventory(game) == before, 'Bad ZIP accepted or changed game.')
            else:
                okay(result); okay(run(name + '-rollback', game, 'rollback'))
                fs.require(fs.inventory(game) == before, 'ZIP update rollback changed files.')
            fs.require(not (args.output / 'outside.dll').exists(), 'ZIP extraction escaped containment.')
        check('verified-zip-update', lambda: zip_case('good-zip'))
        check('reject-partial-download', lambda: zip_case('partial-zip', corrupt=True))
        check('reject-zip-traversal', lambda: zip_case('traversal-zip', traversal=True))
        check('reject-zip-case-collision', lambda: zip_case('duplicate-zip', duplicate=True))

        def chain():
            before = fs.inventory(game)
            first, _, _ = manifest(game, runtime, 'chain-1')
            okay(run('chain-1', game, 'update', ['-UpdatePath', str(first)])); middle = fs.inventory(game)
            second, data, _ = manifest(game, runtime, 'chain-2', b'\nL11 COMPONENT TEST 2\n')
            data['components'][0]['version'] = '1.1.2-test'; fs.write_json(second / 'component-update.json', data)
            okay(run('chain-2', game, 'update', ['-UpdatePath', str(second)]))
            okay(run('chain-rollback-2', game, 'rollback')); fs.require(fs.inventory(game) == middle, 'Rollback skipped immediate previous version.')
            okay(run('chain-rollback-1', game, 'rollback')); fs.require(fs.inventory(game) == before, 'Rollback chain failed.')
        check('two-version-rollback-chain', chain)

        def mochi_receipt():
            before=fs.inventory(game)
            directory,update,file=manifest(game,runtime,'mochi-receipt',component='mochi')
            # Select the actual runtime DLL, independently of catalog order.
            registry=json.loads((runtime/'OptiScaler/components.json').read_text())
            owned=next(c for c in registry['components'] if c['id']=='mochi')
            file=copy.deepcopy(next(f for f in owned['files'] if f['path'].endswith('MochizukiNrRuntime.dll')))
            payload=directory/'payload.dll';payload.write_bytes((game/file['path']).read_bytes()+b'\nMOCHI RECEIPT TEST\n')
            file.update(source='payload.dll',sha256=fs.sha(payload),bytes=payload.stat().st_size)
            update['components'][0]['files']=[file];fs.write_json(directory/'component-update.json',update)
            okay(run('mochi-receipt-update',game,'update',['-UpdatePath',str(directory)]))
            receipt=json.loads((runtime/'OptiScaler/h024-assets.json').read_text())
            actual=next(f for f in receipt['runtime_files'] if f['path']=='MochizukiNrRuntime.dll')
            fs.require(receipt['release']=='H024' and receipt['product_version']=='1.1','Receipt schema identity was confused with the product version.')
            fs.require(actual['sha256']==file['sha256'] and actual['bytes']==file['bytes'],'Component update left the production picker with a stale runtime digest.')
            okay(run('mochi-receipt-rollback',game,'rollback'));fs.require(fs.inventory(game)==before,'Rollback failed to restore the matching runtime/asset receipts.')
        check('mochi-update-keeps-picker-receipt-coherent',mochi_receipt)

        def rollback_conflict():
            directory, _, file = manifest(game, runtime, 'conflict-source')
            before = fs.inventory(game)
            okay(run('conflict-update', game, 'update', ['-UpdatePath', str(directory)]))
            installed = (game / file['path']).read_bytes()
            (game / file['path']).write_bytes(installed + b'USER MODIFICATION')
            modified = fs.inventory(game)
            result = run('conflict-rollback', game, 'rollback')
            fs.require(result.returncode != 0 and fs.inventory(game) == modified, 'Rollback overwrote a later changed binary.')
            (game / file['path']).write_bytes(installed)
            okay(run('conflict-resolved', game, 'rollback'))
            fs.require(fs.inventory(game) == before, 'Safe rollback failed after restoring expected source.')
        check('rollback-preserves-conflicting-user-file', rollback_conflict)

        def caught_failure():
            before = fs.inventory(game)
            directory, _, _ = manifest(game, runtime, 'caught-source')
            script = args.output / 'caught-write-failure.ps1'
            q = lambda s: "'" + str(s).replace("'", "''") + "'"
            script.write_text("param($Target,$Action,$UpdatePath)\n$ErrorActionPreference='Stop'\n. " + q(args.package/'installer/h024/transaction.ps1') +
                "\nfunction H024-Checkpoint($Name){if($Name -eq 'write-1'){throw 'TEST IO FAILURE'}}\nInvoke-H024 -Package " + q(args.package) +
                ' -Target $Target -Action $Action -UpdatePath $UpdatePath\n', encoding='utf-8-sig')
            result = run('caught-write-failure', game, 'update', ['-UpdatePath', str(directory)], script)
            fs.require(result.returncode != 0 and fs.inventory(game) == before, 'Caught write failure did not automatically restore original files.')
            fs.require(not (game/'lemmylevni-h024-history/pending.json').exists(), 'Caught failure left unfinished transaction.')
        check('write-failure-automatic-rollback', caught_failure)

        def legacy_upgrade():
            legacy, old_runtime = create('legacy-schema')
            try:
                state_file = legacy / 'lemmylevni-h024-history/state.json'
                state = json.loads(state_file.read_text())
                # Simulate a valid inherited install on a known non-DXGI x64
                # EXE. New clean installs reject this heuristic; a same-EXE
                # receipt must not break an already established load route.
                (legacy/'Game.exe').write_bytes(pe.pe_bytes(['d3d9.dll'],0x8664))
                state['exeHash']=fs.sha(legacy/'Game.exe')
                for key in ('componentsHash', 'lastTransaction', 'lastOperationHash'):
                    state.pop(key, None)
                state['engine'] = 'daniel09'
                fs.write_json(state_file, state)
                (old_runtime / 'OptiScaler/components.json').unlink()
                retired = old_runtime / 'OptiScaler/Daniel09'; retired.mkdir()
                (retired / 'runtime-binding.json').write_text('{"schema":1,"old_record":true}')
                private = old_runtime / 'OptiScaler/NeuralHub09Present'; private.mkdir()
                shutil.copyfile(old_runtime / 'OptiScaler/amd_fidelityfx_upscaler_dx12.dll', private / 'amd_fidelityfx_upscaler_dx12.dll')
                settings = old_runtime / 'OptiScaler.ini'
                text = settings.read_text(encoding='utf-8-sig').replace('NrBackend=mochizuki', 'NrBackend=daniel09')
                settings.write_text(text.replace('[DlssNr]', '[DlssNr]\nDanielEnabled=true\nNeuralHub09Model=HT'),encoding='utf-8')
                before = fs.inventory(legacy); old_state = state_file.read_bytes()
                upgrade=run('legacy-upgrade', legacy, 'install', ['-Mode','mfg']);okay(upgrade)
                fs.require('yalnız mevcut kurulum yükseltiliyor' in upgrade.stdout,'Existing-load-route exception was not explicitly reported as unverified.')
                fs.require(not retired.exists() and not private.exists(), 'Upgrade retained active retired integration.')
                fs.require('DanielEnabled=' not in settings.read_text(encoding='utf-8-sig'), 'Upgrade retained retired profile keys.')
                current_settings = settings.read_bytes()
                okay(run('legacy-rollback', legacy, 'rollback'))
                fs.require(settings.read_bytes() == current_settings, 'Legacy rollback lost current custom settings.')
                after = fs.inventory(legacy)
                for key in set(before) | set(after):
                    if key != 'OptiScaler.ini':
                        fs.require(before.get(key) == after.get(key), 'Legacy rollback differs: ' + key)
                fs.require(json.loads(state_file.read_text()) == json.loads(old_state), 'Legacy state contract was not restored.')
                return {'boundary':'Inherited schema-1 state fixture with real runtime files; not a legacy Windows installer execution.'}
            finally:
                shutil.rmtree(legacy)
        check('legacy-upgrade-and-previous-version', legacy_upgrade)

        def uninstall_updated():
            installed, rt = create('uninstall-updated')
            try:
                directory, _, _ = manifest(installed, rt, 'uninstall-source')
                okay(run('uninstall-update', installed, 'update', ['-UpdatePath',str(directory)]))
                okay(run('uninstall-after-update', installed, 'uninstall'))
                fs.require(set(fs.inventory(installed)) == {'Game.exe','kullanıcı kaydı.txt'}, 'Uninstall did not restore original game footprint.')
            finally:
                shutil.rmtree(installed)
        check('uninstall-after-component-update', uninstall_updated)

        if args.faults:
            def interrupted_rollback():
                before = fs.inventory(game)
                directory, _, _ = manifest(game, runtime, 'rollback-fault-source')
                okay(run('rollback-fault-update', game, 'update', ['-UpdatePath',str(directory)]))
                updated = fs.inventory(game); updated_state = (game/'lemmylevni-h024-history/state.json').read_bytes()
                script = args.output/'rollback-fault.ps1'; q=lambda s: "'"+str(s).replace("'","''")+"'"
                script.write_text("param($Target,$Action)\n$ErrorActionPreference='Stop'\n. "+q(args.package/'installer/h024/transaction.ps1')+
                    "\nfunction H024-Checkpoint($Name){if($Name -eq 'receipt'){[Environment]::Exit(99)}}\nInvoke-H024 -Package "+q(args.package)+' -Target $Target -Action $Action\n',encoding='utf-8-sig')
                result=run('rollback-interrupted',game,'rollback',script=script)
                fs.require(result.returncode == 99, result.stdout+result.stderr)
                okay(run('rollback-recovery',game,'recover'))
                fs.require(fs.inventory(game)==updated and (game/'lemmylevni-h024-history/state.json').read_bytes()==updated_state,'Interrupted rollback lost current installed version.')
                okay(run('rollback-retry',game,'rollback'));fs.require(fs.inventory(game)==before,'Rollback after recovery failed.')
            check('interrupted-rollback-recovery',interrupted_rollback)

        if args.faults:
            for fault in ('prepared', 'pending', 'write-1', 'written', 'receipt'):
                def interrupted(fault=fault):
                    before = fs.inventory(game); before_state = (game / 'lemmylevni-h024-history/state.json').read_bytes()
                    directory, _, _ = manifest(game, runtime, 'fault-source-' + fault)
                    script = args.output / ('fault-' + fault + '.ps1')
                    q = lambda s: "'" + str(s).replace("'", "''") + "'"
                    script.write_text("param($Target,$Action,$UpdatePath)\n$ErrorActionPreference='Stop'\n. " + q(args.package/'installer/h024/transaction.ps1') +
                        "\nfunction H024-Checkpoint($Name){if($Name -eq " + q(fault) + "){[Environment]::Exit(99)}}\nInvoke-H024 -Package " + q(args.package) +
                        ' -Target $Target -Action $Action -UpdatePath $UpdatePath\n', encoding='utf-8-sig')
                    result = run('fault-' + fault, game, 'update', ['-UpdatePath', str(directory)], script)
                    fs.require(result.returncode == 99, result.stdout + result.stderr)
                    okay(run('recover-' + fault, game, 'recover'))
                    fs.require(fs.inventory(game) == before, 'Interrupted update did not recover every actual file.')
                    fs.require((game / 'lemmylevni-h024-history/state.json').read_bytes() == before_state, 'Interrupted update changed committed state.')
                check('interrupted-update-' + fault, interrupted)
    finally:
        shutil.rmtree(game)
    return int(any(not row['passed'] for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
