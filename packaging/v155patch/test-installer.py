#!/usr/bin/env python3
"""Exercise the shipped patch in actual PowerShell; synthetic game PEs are never run."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def require(ok, message):
    if not ok:
        raise AssertionError(message)

def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in root.rglob('*')
            if p.is_file() and 'lemmylevni-h024-history' not in p.parts}

def quote(value):
    return "'" + str(value).replace("'", "''") + "'"

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('patch', 'base', 'out', 'pwsh'):
        ap.add_argument('--' + name, type=Path, required=True)
    ap.add_argument('--bits', nargs='+', type=int, choices=(32,64), help='Optional targeted rerun; default tests both layouts')
    ap.add_argument('--quick', action='store_true', help='Only x64 apply/repeat/rollback/reapply for a RED/GREEN iteration')
    args = ap.parse_args()
    args.out = args.out.resolve()
    require((args.patch / 'Apply-Patch.ps1').is_file(), 'Incremental installer is absent')
    require(not args.out.exists(), 'Use a fresh evidence directory')
    args.out.mkdir(parents=True)
    manifest = read(args.patch / 'patch.json')
    spec = importlib.util.spec_from_file_location('game_fixtures', ROOT / 'packaging/v11/tests/fixtures.py')
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    result = dict(schema=1, passed=False, source_revision=manifest['source_revision'],
                  fixture_payload=manifest.get('fixture', False), test_bits=args.bits or ([64] if args.quick else [64,32]), windows_executed=os.name == 'nt',
                  powershell_executed=True, gpu_executed=False, game_executed=False, cases=[], commands=[],
                  scope='Real patch PowerShell, filesystem transactions and actual supplied payload hashes; nonexecuted synthetic game targets.')
    env = dict(os.environ, DOTNET_GCHeapHardLimit='0x20000000', POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off')

    def run(label, exe, *, action='apply', package=None, success=True, checkpoint=None):
        started = time.monotonic()
        package = package or args.patch
        if action == 'base':
            cmd = [str(package / 'installer/h024/install.ps1'), '-Target', str(exe), '-Mode', 'mfg']
        else:
            script = {'apply':'Apply-Patch.ps1','rollback':'Rollback-Patch.ps1','recover':'Recover-Patch.ps1'}[action]
            cmd = [str(package / script), '-Target', str(exe)]
        if checkpoint:
            wrapper = args.out / (label + '.ps1')
            wrapper.write_text("$ErrorActionPreference='Stop'\n" + checkpoint + '\n& ' + quote(cmd[0]) + ' -Target ' + quote(exe) + '\nexit $LASTEXITCODE\n', encoding='utf-8-sig')
            cmd = [str(wrapper)]
        proc = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive', '-File', *cmd], env=env,
                              capture_output=True, text=True, encoding='utf-8', errors='replace')
        (args.out / (label + '.log')).write_text(proc.stdout + proc.stderr, encoding='utf-8')
        result['commands'].append(dict(name=label, exit_code=proc.returncode, seconds=round(time.monotonic()-started, 3)))
        require((proc.returncode == 0) == success, label + ': unexpected exit; see ' + str(args.out / (label+'.log')))
        print(label + ': OK', flush=True)

    def passed(name):
        result['cases'].append(dict(name=name, passed=True))

    try:
        with tempfile.TemporaryDirectory(prefix='patch155-test-', dir=args.out.parent) as td:
            work = Path(td)
            staging=work/'staging';staging.mkdir()
            env.update(TMPDIR=str(staging), TEMP=str(staging), TMP=str(staging))
            for bits in result['test_bits']:
                game = work / ('game' + str(bits)); game.mkdir()
                exe = game / 'Game.exe'
                # x64 uses renamed version proxy; x86 resolves native DX9 + x64 helper.
                exe.write_bytes(fixtures.pe_bytes(['d3d9.dll'] if bits == 32 else ['vulkan-1.dll', 'version.dll'], 0x14c if bits == 32 else 0x8664))
                (game / 'save.txt').write_bytes(b'USER SAVE\x00')
                run('base-'+str(bits), exe, action='base', package=args.base)
                runtime = game / 'OptiScaler64' if bits == 32 else game
                core = runtime / ('OptiScaler.dll' if bits == 32 else 'version.dll')
                ini = runtime / 'OptiScaler.ini'
                anr = runtime / 'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'
                ini.write_bytes(ini.read_bytes() + b'\r\n[UserPatch]\r\nKeep=exact bytes\r\n')
                anr.write_bytes(anr.read_bytes() + b'\r\n; user ANR edits before patch\r\n')
                original = inventory(game)
                old_core = core.read_bytes()
                old_state = (game / 'lemmylevni-h024-history/state.json').read_bytes()
                sr = runtime / 'OptiScaler/streamline/nvngx_dlss.dll'
                require(not sr.exists(), 'Test base already has SR payload')
                for action in ('apply','repeat'):
                    run(action+'-'+str(bits), exe)
                    for row in manifest['files']:
                        if row['id'] == 'host' and bits == 64:
                            continue
                        dst = core if row['id']=='core' else runtime / row['path']
                        require(sha(dst) == row['sha256'], 'Payload not committed: '+row['id'])
                    registry = read(runtime / 'OptiScaler/components.json')
                    require(registry['source_revision']==manifest['source_revision'], 'Registry source revision is stale')
                    receipt = read(runtime / 'OptiScaler/h024-assets.json')
                    require(receipt['product_version']=='1.5.5-duzeltme1' and receipt['source_revision']==manifest['source_revision'], 'Asset version/source is stale')
                    for row in manifest['files']:
                        if row['id']=='host' and bits==64:
                            continue
                        relative=core.name if row['id']=='core' else row['path']
                        asset=next(a for a in receipt['runtime_files'] if a['path']==relative)
                        require(all(asset[key]==row[key] for key in ('sha256','bytes','architecture','exports_sha256')), 'Asset PE identity is stale')
                    if bits == 32:
                        bridge = next(c for c in registry['components'] if c['id']=='bridges')
                        hostrow = next(r for r in manifest['files'] if r['id']=='host')
                        require(bridge['version']=='1.4.1' and bridge['helper_host']['sha256']==hostrow['sha256']
                                and bridge['helper_host']['source_revision']==manifest['source_revision']
                                and bridge['helper_host']['build']['source_revision']==manifest['source_revision'], 'Helper provenance is stale')
                    require(sha(ini)==original[ini.relative_to(game).as_posix()] and sha(anr)==original[anr.relative_to(game).as_posix()], 'Patch changed INI bytes')
                    if action == 'apply':
                        patched = inventory(game)
                        patch_state = (game / 'lemmylevni-h024-history/state.json').read_bytes()
                    else:
                        require(inventory(game)==patched and (game / 'lemmylevni-h024-history/state.json').read_bytes()==patch_state, 'Repeat was not an exact no-op')
                anr.write_bytes(anr.read_bytes()+b'; post-patch ANR edit\r\n')
                original[anr.relative_to(game).as_posix()] = sha(anr)
                run('rollback-'+str(bits), exe, action='rollback')
                require(inventory(game)==original and not sr.exists(), 'Rollback did not restore original binaries/receipts and remove new SR')
                require(read(game / 'lemmylevni-h024-history/state.json')==json.loads(old_state), 'Rollback failed to restore prior state')
                run('reapply-'+str(bits), exe)
                run('reset-'+str(bits), exe, action='rollback')
                passed('apply-repeat-rollback-reapply-'+str(bits))
                if args.quick:
                    shutil.rmtree(game)
                    continue
                # Identity rejection must not start a new transaction or modify live files.
                for mutation in ('wrong-core','partial-runtime','tampered-assets','existing-sr','missing-payload','tampered-payload','tampered-manifest'):
                    package = args.patch
                    changed = None
                    if mutation == 'wrong-core':
                        changed = core; old = changed.read_bytes(); changed.write_bytes(old+b'foreign')
                    elif mutation == 'partial-runtime':
                        changed = runtime / 'MochizukiNrRuntime.dll'; old = changed.read_bytes()
                        row = next(r for r in manifest['files'] if r['id']=='runtime')
                        changed.write_bytes((args.patch/row['source']).read_bytes())
                    elif mutation == 'tampered-assets':
                        changed = runtime / 'OptiScaler/h024-assets.json'; old = changed.read_bytes(); changed.write_bytes(old+b' ')
                    elif mutation == 'existing-sr':
                        changed = sr; old = None; sr.write_bytes(b'unowned SR')
                    else:
                        package = work / (mutation+str(bits)); shutil.copytree(args.patch, package)
                        if mutation == 'tampered-manifest':
                            (package/'patch.json').write_bytes((package/'patch.json').read_bytes()+b' ')
                        else:
                            payload = package / manifest['files'][0]['source']
                            payload.unlink()
                            if mutation == 'tampered-payload': payload.write_bytes(b'tampered')
                    before = inventory(game)
                    run(mutation+'-'+str(bits), exe, package=package, success=False)
                    require(inventory(game)==before and read(game / 'lemmylevni-h024-history/state.json')==json.loads(old_state), mutation+' changed live installation')
                    if changed:
                        if old is None: changed.unlink()
                        else: changed.write_bytes(old)
                    passed(mutation+'-'+str(bits))
                    if package != args.patch:
                        shutil.rmtree(package)
                for point in ('write-1','receipt'):
                    checkpoint = "function global:H024-Checkpoint($Name){if($Name -eq '"+point+"'){throw 'injected patch failure'}}"
                    run('failure-'+point+'-'+str(bits), exe, success=False, checkpoint=checkpoint)
                    require(inventory(game)==original, 'Failure did not restore originals')
                    require(not (game/'lemmylevni-h024-history/pending.json').exists(), 'Recovered failure left pending journal')
                    passed('failure-recovery-'+point+'-'+str(bits))
                checkpoint = "function global:H024-Checkpoint($Name){if($Name -eq 'write-1'){[Diagnostics.Process]::GetCurrentProcess().Kill()}}"
                run('crash-'+str(bits), exe, success=False, checkpoint=checkpoint)
                require((game/'lemmylevni-h024-history/pending.json').is_file(), 'Crash did not leave recovery journal')
                run('recover-'+str(bits), exe, action='recover')
                require(inventory(game)==original, 'Crash recovery did not restore originals')
                passed('crash-recover-'+str(bits))
                checkpoint = "function global:H024-Checkpoint($Name){if($Name -eq 'prepared'){[IO.File]::AppendAllText("+quote(core)+", 'live-conflict')}}"
                run('live-conflict-'+str(bits), exe, success=False, checkpoint=checkpoint)
                expected = dict(original); expected[core.relative_to(game).as_posix()] = sha(core)
                require(core.read_bytes()==old_core+b'live-conflict' and inventory(game)==expected, 'Concurrent live edit was overwritten')
                core.write_bytes(old_core)
                passed('live-file-conflict-'+str(bits))
                checkpoint = "function global:H024-Checkpoint($Name){if($Name -eq 'update-before-stage'){[IO.File]::WriteAllText("+quote(sr)+", 'new-unowned')}}"
                run('new-file-race-'+str(bits), exe, success=False, checkpoint=checkpoint)
                require(sr.read_bytes()==b'new-unowned' and core.read_bytes()==old_core, 'New-file conflict overwritten')
                sr.unlink(); passed('new-file-race-'+str(bits))
                shutil.rmtree(game)
            game = work/'notinstalled'; game.mkdir(); exe=game/'Game.exe'; exe.write_bytes(fixtures.pe_bytes(['d3d12.dll'],0x8664))
            before=inventory(game); run('not-installed', exe, success=False)
            require(inventory(game)==before and not (game/'lemmylevni-h024-history').exists(), 'Absent installation touched')
            passed('not-installed')
        result['passed']=True
    except Exception as exc:
        result['error']=str(exc)
        raise
    finally:
        (args.out/'results.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
