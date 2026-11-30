#!/usr/bin/env python3
"""Run all nine pinned, fresh 1.1.5 native recipes after final CPU/item gates.

Without --execute this prints the plan and invokes no recipe. Execution requires
the committed packaging/v115 validators; no source or earlier outputs are edited.
The count of reused objects is inferred only from observed fresh output paths,
complete compile journals, unique existing compile outputs and absence of cache
messages. Windows, physical-GPU and game execution are never implied.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
BASE_REVISION = 'e5013a88ee12281b31d363ab5cf0125ae170d9ec'
MANIFEST_SHA256 = 'b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6'
BRANCH = 'work/lemmylevni-1.1.5'
EXPECTED_COMPILES = {'core': 286, 'nr': 7, 'native': 46, 'host': 1, 'dxgi': 5,
                     'd3d9': 1, 'opengl32': 1, 'daniel-carrier': 1, 'nr-replay': 1}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def file_record(path):
    path = Path(path)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)}


def git_clean(repo, revision):
    get = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    return (get('rev-parse', 'HEAD') == revision and get('branch', '--show-current') == BRANCH
            and not get('status', '--porcelain=v1', '--untracked-files=all'))


def commands(repo, tools, out, revision):
    """Concrete role commands: paths, jobs, flags and order are not adaptive."""
    python = [sys.executable, '-B']
    common = ['--repo', str(repo), '--tools-root', str(tools)]
    clean = ['--clean', '--jobs', '2']
    glslang = ['--glslang', str(tools / 'glslang-16.5.0/bin/glslang')]
    recipes = [
        ('core', 'packaging/h025/rebuild/build-optiscaler-cross.py',
         common + ['--out', str(out / 'core')] + clean
         + ['--shader-compiler', str(tools / 'sm5/compiler/compile.exe'),
            '--windows-runner', str(tools / 'sm5/assets/wibo-x86_64')]),
        ('nr', 'packaging/h025/rebuild/build-mochizuki-cross.py',
         common + ['--out', str(out / 'nr')] + clean + glslang),
        ('native', 'tools/build-mochizuki-native-cross.py',
         common + ['--out', str(out / 'native')] + clean + glslang),
        ('host', 'tools/build-dx9-host-cross.py',
         ['--repo', str(repo), '--toolchain', str(tools), '--out', str(out / 'host'), '--revision', revision]),
    ]
    for role in ('dxgi', 'd3d9', 'opengl32'):
        recipes.append((role, 'tools/build-dxgi-proxy-cross.py',
                        ['--repo', str(repo), '--toolchain', str(tools), '--out', str(out / role),
                         '--revision', revision, '--kind', role]))
    recipes.extend([
        ('daniel-carrier', 'packaging/v236/carrier.py', common + ['--out', str(out / 'daniel-carrier')]),
        ('nr-replay', 'tools/build-nr-replay-cross.py',
         ['--repo', str(repo), '--toolchain', str(tools), '--out', str(out / 'nr-replay'), '--revision', revision]),
    ])
    return [dict(role=role, recipe=script, command=python + [str(repo / script)] + args,
                 expected_compile_invocations=EXPECTED_COMPILES[role], output=str(out / role))
            for role, script, args in recipes]


def native_environment(tools):
    """Match the restored build-env.sh without shell interpolation or imports."""
    cross = tools / 'windows-cross'
    env = os.environ.copy()
    env.update(LEMMYLEVNI_TOOLCHAIN_ROOT=str(tools), LEMMYLEVNI_TOOLS_ROOT=str(tools),
               LEMMYLEVNI_CROSS_ROOT=str(cross), LEMMYLEVNI_GLSLANG=str(tools / 'glslang-16.5.0/bin/glslang'),
               LEMMYLEVNI_DXC=str(cross / 'dxc/bin/dxc'),
               LEMMYLEVNI_SM5_COMPILER=str(tools / 'sm5/compiler/compile.exe'),
               LEMMYLEVNI_WINDOWS_RUNNER=str(tools / 'sm5/assets/wibo-x86_64'),
               LEMMYLEVNI_VULKAN_ICD=str(tools / 'software-vulkan/lavapipe.json'),
               LEMMYLEVNI_TEST_VK_ICD=str(tools / 'software-vulkan/lavapipe.json'),
               VK_ICD_FILENAMES=str(tools / 'software-vulkan/lavapipe.json'),
               VK_DRIVER_FILES=str(tools / 'software-vulkan/lavapipe.json'),
               PWSH=str(tools / 'pwsh-7.4.6/pwsh'), PYTHONDONTWRITEBYTECODE='1',
               ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0',
               POWERSHELL_TELEMETRY_OPTOUT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1',
               VSCMD_SKIP_SENDTELEMETRY='1', POWERSHELL_UPDATECHECK='Off', DOTNET_EnableDiagnostics='0')
    prefixes = {
        'PATH': [tools / 'software-vulkan/usr/bin', tools / 'glslang-16.5.0/bin',
                 tools / 'pwsh-7.4.6', cross / 'usr/lib/llvm-20/bin'],
        'LD_LIBRARY_PATH': [cross / 'usr/lib/x86_64-linux-gnu', cross / 'dxc/lib',
                            tools / 'software-vulkan/usr/lib/x86_64-linux-gnu'],
        'LIBRARY_PATH': [tools / 'software-vulkan/usr/lib/x86_64-linux-gnu'],
        'CPATH': [tools / 'software-vulkan/usr/include'],
        'PKG_CONFIG_PATH': [tools / 'software-vulkan/usr/lib/x86_64-linux-gnu/pkgconfig'],
    }
    for key, paths in prefixes.items():
        env[key] = os.pathsep.join([*(str(path) for path in paths), *([env[key]] if env.get(key) else [])])
    env.pop('GITHUB_ACTIONS', None)
    return env


def verify_tools(tools):
    """Bind installed executables to the completed pinned bootstrap evidence."""
    evidence = tools / 'bootstrap-evidence'
    restoration = read(evidence / 'toolchain-restoration.json')
    known = read(evidence / 'native-tool-paths.json')
    require(restoration.get('toolchain_ready') is True, 'Pinned toolchain was not restored')
    manifest = evidence / 'vs-manifest-17.14.44.json'
    require(sha(manifest) == MANIFEST_SHA256 == known.get('manifest_sha256'), 'Microsoft manifest pin differs')
    require(sha(tools / 'build-env.sh') == restoration.get('build_env_sha256'), 'Restored build environment changed')
    verification = read(evidence / 'sdk-tree-verification.json')
    require(verification.get('passed') is True and verification.get('expected_entries') == 9702
            and verification.get('actual_entries') == 9702 and not verification.get('mismatches')
            and not verification.get('extra_entries'), 'Pinned SDK restoration verification failed')
    actual = {}
    for name, record in restoration.get('tools', {}).items():
        path = Path(record['path'])
        require(path.resolve().is_relative_to(tools) and path.is_file(), 'Restored tool path differs: ' + name)
        current = file_record(path)
        require(current['sha256'] == record.get('sha256') == record.get('retained_sha256')
                and current['bytes'] == record.get('bytes') and record.get('matches_retained_pin') is True,
                'Restored tool bytes differ: ' + name)
        actual[name] = current
    require(set(actual) == {'clang', 'lld-link', 'dxc', 'glslang', 'pwsh', 'sm5-compiler', 'wibo'},
            'Restored tool inventory differs')
    for name in ('llvm-rc', 'xwin'):
        path = Path(known[name]['path'])
        require(path.resolve().is_relative_to(tools) and path.is_file() and sha(path) == known[name]['sha256'],
                'Pinned auxiliary tool bytes differ: ' + name)
        actual[name] = file_record(path)
    compiler_dll = tools / 'sm5/compiler/d3dcompiler_47.dll'
    require(sha(compiler_dll) == '0ae6e52072857c3acfde53b98f56c3c6d9bd0e7b09f247ae7f40bfd451593c4c',
            'Pinned SM5 D3DCompiler differs')
    actual['d3dcompiler_47'] = file_record(compiler_dll)
    receipts = [evidence / name for name in ('toolchain-restoration.json', 'native-tool-paths.json',
               'sdk-tree-verification.json', 'download-results.json', 'glslang-result.json',
               'support-download-results.json', 'vs-manifest-17.14.44.json')]
    receipts.append(tools / 'build-env.sh')
    return {'tools': actual, 'receipts': [file_record(path) for path in receipts],
            'sdk_restoration_entries': 9702, 'sdk_bytes_reverified_by_this_runner': False}


def compile_output(command):
    """Extract a real clang compile output; do not count resource/link/shader work."""
    if not isinstance(command, list) or not command or Path(command[0]).name not in ('clang', 'clang-cl'):
        return None
    if '/c' not in command and '-c' not in command:
        return None
    outputs = []
    for index, value in enumerate(command):
        if value in ('/Fo', '-o'):
            require(index + 1 < len(command), 'Missing clang output argument')
            outputs.append(command[index + 1])
        elif value.startswith('/Fo') and len(value) > 3:
            outputs.append(value[3:])
    require(len(outputs) == 1, 'Compile command must have exactly one explicit output')
    return Path(outputs[0])


def inspect_compile_evidence(role, directory, commands, log):
    records, output_paths = [], set()
    for index, row in enumerate(commands):
        path = compile_output(row.get('command'))
        if path is None:
            continue
        require(type(row.get('exit_code')) is int and row['exit_code'] == 0, 'Compile command failed: ' + role)
        require(path.is_absolute(), 'Compile output must be absolute: ' + role)
        require(path.resolve().is_relative_to(directory.resolve()) and path.is_file() and not path.is_symlink(),
                'Compile output missing or outside new role directory: ' + str(path))
        require(path not in output_paths, 'Duplicate compile output: ' + str(path))
        output_paths.add(path)
        records.append(dict(command_index=index, **file_record(path)))
    cache_lines = re.findall(r'^(?:CACHED|REUSED)\b[^\r\n]*', Path(log).read_text(errors='replace'), re.M)
    require(not cache_lines, 'Builder reused an object: ' + role)
    require(len(records) == EXPECTED_COMPILES[role],
            f'Actual compile inventory differs for {role}: {len(records)} != {EXPECTED_COMPILES[role]}')
    return {'compile_invocations': len(records), 'compile_outputs': records, 'cache_messages': cache_lines,
            'reused_owned_objects': 0,
            'basis': 'Role output did not exist before invocation; all expected unique compile outputs were produced by successful journaled clang commands.'}


def cleanup_intermediates(directory, receipt):
    """Discard only accepted compiler/linker intermediates; retain PE and evidence."""
    directory = Path(directory).resolve()
    compilation = receipt.get('compilation', {})
    require(receipt.get('passed') is True and compilation.get('reused_owned_objects') == 0,
            'Native cleanup requires a successfully accepted fresh role')
    records = compilation.get('compile_outputs', [])
    require(isinstance(records, list) and records, 'Recorded compile outputs required before cleanup')
    paths = set()
    for record in records:
        path = Path(record['path'])
        require(not path.is_symlink() and path.resolve().is_relative_to(directory)
                and path.suffix.lower() in ('.obj', '.o', '.pch') and path.is_file(),
                'Native cleanup output is missing or outside the accepted role')
        require(path.stat().st_size == record['bytes'] and sha(path) == record['sha256'],
                'Compile output changed before cleanup')
        paths.add(path)
    for path in directory.rglob('*'):
        if path.suffix.lower() in ('.obj', '.o', '.pch', '.pdb', '.ilk', '.exp'):
            require(not path.is_symlink() and path.resolve().is_relative_to(directory),
                    'Linked native intermediate is not an owned cleanup path')
            if path.is_file():
                paths.add(path)
    removed_bytes = sum(path.stat().st_size for path in paths)
    for path in paths:
        path.unlink()
    return {'removed_files': len(paths), 'removed_bytes': removed_bytes,
            'product_and_json_log_evidence_retained': True}


def observe_journal(directory):
    """Keep partial-failure counts separate from complete release acceptance."""
    report_path, journal_path = directory / 'build-result.json', directory / 'commands.json'
    records, origin = None, None
    if report_path.is_file():
        report = read(report_path)
        if isinstance(report.get('command_results'), dict):
            records, origin = list(report['command_results'].values()), report_path
        elif isinstance(report.get('commands'), list):
            records, origin = report['commands'], report_path
    if records is None and journal_path.is_file():
        records, origin = read(journal_path), journal_path
    if records is None:
        return {'available': False, 'compile_invocations_observed': None,
                'reason': 'Recipe did not produce a command journal; no compile count inferred.'}
    require(isinstance(records, list), 'Malformed actual command journal')
    compiles = [row for row in records if compile_output(row.get('command')) is not None]
    return {'available': True, 'journal': file_record(origin),
            'compile_invocations_observed': len(compiles),
            'successful_compile_invocations_observed': sum(type(row.get('exit_code')) is int and row['exit_code'] == 0
                                                          for row in compiles),
            'failed_compile_invocations_observed': sum(type(row.get('exit_code')) is int and row['exit_code'] != 0
                                                      for row in compiles),
            'unfinished_compile_invocations_observed': sum(type(row.get('exit_code')) is not int for row in compiles)}


def execute_recipe(row, repo, env, logs, timeout):
    log = logs / (row['role'] + '.log')
    begin, stamp = time.monotonic(), utc()
    print(json.dumps({'event': 'build-start', 'role': row['role'], 'started_utc': stamp}), flush=True)
    with log.open('wb') as stream:
        proc = subprocess.Popen(row['command'], cwd=repo, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            while True:
                remaining = timeout - (time.monotonic() - begin)
                if remaining <= 0:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    code = 124
                    stream.write(b'\nNative recipe exceeded the recorded timeout.\n')
                    break
                try:
                    code = proc.wait(timeout=min(30, remaining))
                    break
                except subprocess.TimeoutExpired:
                    print(json.dumps({'event': 'build-running', 'role': row['role'],
                                      'seconds': round(time.monotonic() - begin, 1)}), flush=True)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
    return dict(row, exit_code=code, started_utc=stamp, finished_utc=utc(),
                seconds=round(time.monotonic() - begin, 3), cwd=str(repo),
                log=str(log), log_sha256=sha(log), recipe_sha256=sha(repo / row['recipe']),
                output_absent_before=True, recipe_timeout_seconds=timeout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--tools-root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cpu', type=Path, required=True)
    parser.add_argument('--items', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--role-timeout', type=int, default=3600)
    args = parser.parse_args()
    repo, tools, out = args.repo.resolve(), args.tools_root.resolve(), args.out.resolve()
    cpu, items = args.cpu.resolve(), args.items.resolve()
    require(re.fullmatch('[0-9a-f]{40}', args.revision) is not None, 'Full final commit required')
    require(not out.is_relative_to(repo) and not repo.is_relative_to(out), 'Output must be outside source')
    require(args.role_timeout > 0, 'Positive role timeout required')
    plan = dict(schema=1, execution_requested=args.execute, source_revision=args.revision, repo=str(repo),
                output=str(out), tools_root=str(tools), cpu=str(cpu), items=str(items),
                clean_output_required=True, expected_recipe_count=9, expected_owned_roles=10,
                expected_compile_invocations=sum(EXPECTED_COMPILES.values()),
                commands=commands(repo, tools, out, args.revision),
                product_builds_executed=False, fixture=False, windows_executed=False,
                physical_gpu_executed=False, game_executed=False)
    if not args.execute:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    require(not out.exists() and not out.is_symlink(), 'Output must be an entirely new directory')
    require(repo == Path('/workspace/lemmylevni-src').resolve(),
            'Final native build must use the fixed /workspace/lemmylevni-src source path')
    ev = load('v115_native_evidence', repo / 'packaging/v115/evidence.py')
    before, tree = ev.frozen_source(repo, args.revision)
    versions = load('v115_native_version', repo / 'tools/pe_version.py')
    ev.release_version(repo, versions)
    cpu_report, cpu_files = ev.validate_cpu(cpu, before, tree)
    item_report, item_files, status = ev.validate_items(items, before, tree, repo)
    require(cpu_report.get('fixture') is False and item_report.get('template_only') is not True,
            'Real final CPU/item executions required')
    support = verify_tools(tools)
    input_files = {str(path): file_record(path) for path in [*cpu_files.values(), *item_files.values()]}
    env = native_environment(tools)
    out.mkdir(parents=True)
    logs = out / 'orchestration'
    logs.mkdir()
    write(logs / 'plan.json', plan)
    write(logs / 'source-manifest.json', before)
    write(logs / 'input-evidence.json', input_files)
    write(logs / 'toolchain-before.json', support)
    write(logs / 'environment.json', {key: env[key] for key in ('LEMMYLEVNI_TOOLCHAIN_ROOT',
          'LEMMYLEVNI_DXC', 'LEMMYLEVNI_GLSLANG', 'PWSH', 'PATH', 'LD_LIBRARY_PATH', 'CPATH',
          'LIBRARY_PATH', 'PKG_CONFIG_PATH', 'ASAN_OPTIONS', 'LSAN_OPTIONS', 'PYTHONDONTWRITEBYTECODE')})
    start, stamp = time.monotonic(), utc()
    rows, errors = [], []
    for row in plan['commands']:
        if not git_clean(repo, args.revision):
            errors.append('Source no longer clean/exact before role ' + row['role'])
            break
        if Path(row['output']).exists():
            errors.append('Role output appeared before invocation: ' + row['role'])
            break
        receipt = execute_recipe(row, repo, env, logs, args.role_timeout)
        receipt['git_clean_after'] = git_clean(repo, args.revision)
        try:
            receipt['observed_journal'] = observe_journal(Path(row['output']))
        except Exception as error:
            receipt['observed_journal'] = {'available': False, 'compile_invocations_observed': None,
                                           'reason': str(error)}
        try:
            require(receipt['exit_code'] == 0, 'Recipe exited nonzero')
            report_path = Path(row['output']) / 'build-result.json'
            report = read(report_path)
            records = ev.command_records(Path(row['output']), report)
            require(report.get('passed') is True and report.get('source_revision') == args.revision
                    and report.get('full_clean_build') is True and report.get('source_unchanged') is True,
                    'Actual builder clean/source result differs')
            receipt['build_report'] = file_record(report_path)
            receipt['compilation'] = inspect_compile_evidence(row['role'], Path(row['output']), records,
                                                               Path(receipt['log']))
            receipt['passed'] = receipt['git_clean_after']
        except Exception as error:
            receipt['passed'] = False
            receipt['error'] = str(error)
        rows.append(receipt)
        write(logs / (row['role'] + '.receipt.json'), receipt)
        if receipt['passed']:
            receipt['intermediate_cleanup'] = cleanup_intermediates(Path(row['output']), receipt)
            write(logs / (row['role'] + '.receipt.json'), receipt)
        print(json.dumps({'event': 'build-complete', 'role': row['role'], 'exit_code': receipt['exit_code'],
                          'passed': receipt['passed'], 'seconds': receipt['seconds'],
                          'error': receipt.get('error')}), flush=True)
    artifacts, validated_roles = {}, []
    source_unchanged = False
    try:
        after, after_tree = ev.frozen_source(repo, args.revision)
        require(before == after and tree == after_tree, 'Complete source changed during native build')
        source_unchanged = True
        write(logs / 'source-manifest-after.json', after)
        after_support = verify_tools(tools)
        write(logs / 'toolchain-after.json', after_support)
        require(support == after_support, 'Pinned tool bytes/receipts changed during native build')
        require(all(file_record(Path(path)) == record for path, record in input_files.items()),
                'Final CPU/item evidence changed during native build')
        require(len(rows) == 9 and all(row['passed'] for row in rows), 'One or more native recipes failed')
        release = load('v115_native_release', repo / 'packaging/v115/release.py')
        _, baseline_files = release.verify_base(release.BASE, repo)
        _, common = release.helpers(repo)
        identities, reports, binaries, _ = ev.validate_builds(repo, out, before, baseline_files, common)
        require(len(binaries) == 10, 'Ten owned PE roles were not validated')
        artifacts = {role: dict(file_record(binary), pe_version=reports[role]['pe_version'])
                     for role, binary in binaries.items()}
        validated_roles = list(binaries)
        write(logs / 'owned-pe-identities.json', identities)
    except Exception as error:
        errors.append(str(error))
    all_green = not errors and len(rows) == 9 and all(row['passed'] for row in rows)
    report = dict(schema=1, passed=all_green, product_builds_executed=bool(rows), fixture=False,
                  source_revision=args.revision, source_tree=tree,
                  source_manifest_sha256=ev.snapshot_digest(before),
                  source_unchanged=source_unchanged and all(row['git_clean_after'] for row in rows)
                  and git_clean(repo, args.revision),
                  started_utc=stamp, finished_utc=utc(), seconds=round(time.monotonic() - start, 3),
                  cpu=file_record(cpu), items=file_record(items), item_status=status,
                  recipes=rows, recipes_passed=sum(row['passed'] for row in rows),
                  recipes_failed=sum(not row['passed'] for row in rows),
                  recipes_not_run=9-len(rows), owned_pe_roles_verified=validated_roles,
                  owned_binaries=artifacts, errors=errors,
                  compile_invocations_observed=sum(row['observed_journal'].get('compile_invocations_observed') or 0
                                                   for row in rows),
                  compiled_invocations=sum(row['observed_journal'].get('successful_compile_invocations_observed') or 0
                                           for row in rows),
                  compile_counts_complete=all_green,
                  reused_owned_objects=0 if all_green else None,
                  windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  orchestration=file_record(Path(__file__).resolve()))
    write(out / 'builds-result.json', report)
    print(json.dumps({key: report[key] for key in ('passed', 'recipes_passed', 'recipes_failed',
          'recipes_not_run', 'compiled_invocations', 'reused_owned_objects', 'seconds', 'errors')},
          ensure_ascii=False), flush=True)
    return 0 if all_green else 1


if __name__ == '__main__':
    raise SystemExit(main())
