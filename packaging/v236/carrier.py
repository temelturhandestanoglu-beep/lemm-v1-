#!/usr/bin/env python3
"""Build and validate the package-owned Daniel NR FFX copy adapter."""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
ROLE = 'daniel-carrier'
NAME = 'amd_fidelityfx_dx12.dll'
RUNTIME_PATH = 'OptiScaler/DanielMFG/carrier/' + NAME
PATHS = (RUNTIME_PATH, RUNTIME_PATH + '.sha256')
SOURCE = Path('OptiScaler/dlssnr/transport/DanielNrFfxIdentity.cpp')
RECIPE = Path('packaging/v236/carrier.py')
EXPORTS = sorted(('ffxCreateContext', 'ffxDestroyContext', 'ffxConfigure', 'ffxQuery', 'ffxDispatch',
                  'LemmylevniFfxCopyIdentity', 'LemmylevniFfxCopyBind', 'LemmylevniFfxCopyObserve',
                  'LemmylevniFfxCopyRetainSource'))
EXPORTS_SHA256 = hashlib.sha256(''.join(f'{n}\t{name}\n' for n, name in enumerate(EXPORTS, 1)).encode()).hexdigest()


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


common = load('release236_carrier_common', 'packaging/v155/build.py')
identity = load('release236_carrier_source', 'packaging/h025/rebuild/source_identity.py')
require, sha = common.require, common.sha
versions = load('release236_carrier_version', 'tools/pe_version.py')


def runtime_routes(rows):
    existing = {row['destination'].casefold() for row in rows}
    existing_sources = {row['source'].casefold() for row in rows}
    require(not any(path.casefold() in existing or ('opennr/' + path).casefold() in existing_sources
                    for path in PATHS), 'Daniel carrier collides with an existing runtime route')
    return rows + [dict(source='opennr/' + path, destination=path) for path in PATHS]


def verify_sidecar(binary, sidecar):
    require(sidecar.is_file() and not sidecar.is_symlink()
            and sidecar.read_bytes() == (sha(binary) + '\n').encode('ascii'),
            'Daniel carrier digest sidecar differs')


def file_identity(binary):
    require(binary.is_file() and not binary.is_symlink(), 'Daniel carrier binary missing or linked')
    record = common.file_identity(binary)
    require(record['architecture'] == 'x64' and record['exports_sha256'] == EXPORTS_SHA256,
            'Daniel carrier DLL architecture or exports differ')
    return record


def validate_build(binary, report, snapshot):
    record = file_identity(binary)
    digest = identity.snapshot_digest(snapshot)
    require(type(report.get('schema')) is int and report['schema'] == 1
            and report.get('passed') is True and report.get('full_clean_build') is True
            and report.get('source_matches_revision') is True and report.get('source_unchanged') is True
            and report.get('cross_compiled') is True and report.get('windows_executed') is False
            and report.get('fixture') is False and report.get('role') == ROLE
            and report.get('source_revision') == snapshot['revision']
            and report.get('source_manifest_sha256') == report.get('source_manifest_sha256_after') == digest
            and report.get('build_script_sha256') == snapshot['files'].get(RECIPE.as_posix())
            and all(report.get(k) == value for k, value in record.items()), 'Daniel carrier build identity differs')
    return record


def build(repo, cross, out):
    common.assert_new_output(out)
    require(repo == ROOT, 'Run the carrier recipe from the source checkout being built')
    require(not out.is_relative_to(repo), 'Carrier output must be outside the source worktree')
    require(not subprocess.check_output(['git', '-C', str(repo), 'status', '--porcelain=v1', '--untracked-files=all']),
            'Carrier build source must be a clean Git worktree')
    snapshot = identity.source_snapshot(repo)
    version_inputs = versions.source_hashes(repo, SOURCE.with_suffix('.rc.in').as_posix())
    require(all(snapshot['files'].get(name) == digest for name, digest in version_inputs.items()),
            'Uncommitted carrier version resource input')
    llvm, sdk = cross / 'usr/lib/llvm-20/bin', cross / 'msvc'
    compiler, resource, linker = [llvm / tool for tool in ('clang', 'llvm-rc', 'lld-link')]
    include = [sdk / name for name in ('crt/include', 'sdk/include/ucrt', 'sdk/include/um',
                                        'sdk/include/shared', 'sdk/include/winrt')]
    library = [sdk / name / 'x86_64' for name in ('crt/lib', 'sdk/lib/ucrt', 'sdk/lib/um')]
    tools = (compiler, resource, linker)
    require(all(tool.is_file() for tool in tools) and all(path.is_dir() for path in include + library),
            'Pinned Windows carrier toolchain is incomplete')
    out.mkdir(parents=True)
    overlay = out / 'headers.json'
    load('release236_carrier_include_overlay', 'tools/build-dxgi-proxy-cross.py').overlay(include, overlay)
    rc, res, obj, binary = [out / name for name in ('carrier.rc', 'carrier.res', 'carrier.obj', NAME)]
    template = (repo / SOURCE.with_suffix('.rc.in')).read_text(encoding='utf-8')
    require(template.count('@CARRIER_FILENAME@') == 1, 'Carrier resource template differs')
    rc.write_text(template.replace('@CARRIER_FILENAME@', NAME), encoding='utf-8')
    compile_options = ['/std:c++20', '/EHsc', '/MT', '/O2', '/utf-8', '/W4', '/DUNICODE', '/D_UNICODE',
                       '/clang:-fms-compatibility-version=19.44', '/clang:-ivfsoverlay', '/clang:' + str(overlay)]
    commands = {
        'compile': [str(compiler), '--driver-mode=cl', '--target=x86_64-pc-windows-msvc', *compile_options,
                    *('/imsvc' + str(path) for path in include), '/c', '/Fo' + str(obj), '--', str(SOURCE)],
        'resource': [str(resource), '/I' + str(repo / 'OptiScaler'),
                     *('/I' + str(path) for path in include), '/FO' + str(res), '--', str(rc)],
        'link': [str(linker), '/DLL', '/MACHINE:X64', '/Brepro', '/INCREMENTAL:NO', '/OUT:' + str(binary),
                 *('/LIBPATH:' + str(path) for path in library), str(obj), str(res),
                 'd3d12.lib', 'dxgi.lib', 'dxguid.lib', 'kernel32.lib'],
    }
    env = dict(os.environ, LD_LIBRARY_PATH=str(cross / 'usr/lib/x86_64-linux-gnu') + os.pathsep
               + os.environ.get('LD_LIBRARY_PATH', ''))
    command_results = {}
    for step, command in commands.items():
        with (out / (step + '.log')).open('wb') as log:
            completed = subprocess.run(command, env=env, cwd=repo, stdout=log, stderr=subprocess.STDOUT, check=True)
        command_results[step] = {'command': command, 'exit_code': completed.returncode}
    version_record = versions.verify_pe(binary, versions.read_version(repo))
    require(identity.source_snapshot(repo) == snapshot, 'Product source changed during carrier build')
    record = file_identity(binary)
    digest = identity.snapshot_digest(snapshot)
    report = dict(schema=1, role=ROLE, passed=True, fixture=False, source_revision=snapshot['revision'],
                  source_manifest_sha256=digest, source_manifest_sha256_after=digest, source_matches_revision=True,
                  source_unchanged=True, full_clean_build=True, cross_compiled=True, windows_executed=False,
                  physical_gpu_executed=False, build_script_sha256=sha(Path(__file__)),
                  tool_sha256={tool.name: sha(tool) for tool in tools}, commands=commands,
                  command_results=command_results, pe_version=version_record, version_source_sha256=version_inputs,
                  version_resource_sha256=sha(res), **record)
    validate_build(binary, report, snapshot)
    common.write(out / 'build-result.json', report)
    print(f'{binary}: {record["sha256"]}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--tools-root', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    build(args.repo.resolve(), args.tools_root.resolve() / 'windows-cross', args.out.resolve())


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
