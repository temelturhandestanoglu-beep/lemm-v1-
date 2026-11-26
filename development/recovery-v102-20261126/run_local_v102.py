#!/usr/bin/env python3
"""Run the frozen 1.02 product recipe locally with recorded control provenance."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time

sys.dont_write_bytecode = True


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_record(path):
    path = Path(path)
    require(path.is_file(), 'Required file is missing: ' + str(path))
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def load_controls(directory):
    for name in ('common.py', 'advance.py', 'pipeline.py', 'source.json', 'package_sources.ps1'):
        path = directory / name
        require(path.is_file() and not path.is_symlink(), 'Missing or linked control: ' + name)
    sys.path.insert(0, str(directory))
    common = importlib.import_module('common')
    pipeline = importlib.import_module('pipeline')
    for name in ('common', 'advance', 'pipeline'):
        require(Path(sys.modules[name].__file__).resolve() == directory / (name + '.py'),
                'Loaded control module differs: ' + name)
    return common, pipeline


def software_vulkan(icd, library_directory):
    require(icd.is_file() and not icd.is_symlink(), 'Software ICD must be a regular JSON file')
    require(library_directory.is_dir(), 'Vulkan library directory is missing')
    manifest = json.loads(icd.read_text())
    name = manifest.get('ICD', {}).get('library_path')
    require(isinstance(name, str) and name, 'ICD library_path is missing')
    library = Path(name)
    require(library.name in ('libvulkan_lvp.so', 'libvk_swiftshader.so'),
            'Expected a Lavapipe or SwiftShader software ICD')
    if not library.is_absolute():
        library = (icd.parent if len(library.parts) > 1 else library_directory) / library
    loader = library_directory / 'libvulkan.so.1'
    return dict(icd=file_record(icd), library=file_record(library.resolve()),
                loader=file_record(loader.resolve()), physical_gpu_validation=False)


def execute(args):
    source = args.source.resolve()
    controls = args.controls.resolve()
    support = args.support.resolve()
    icd = args.software_icd.resolve()
    library_directory = args.vulkan_libdir.resolve()
    requested_out = args.out.absolute()
    require(not requested_out.exists() and not requested_out.is_symlink(),
            'Output must be new; existing output will not be overwritten')
    output = requested_out.resolve()
    for protected in (source, controls, support, library_directory, icd.parent):
        require(not output.is_relative_to(protected) and not protected.is_relative_to(output),
                'Output overlaps an input directory: ' + str(protected))

    common, pipeline = load_controls(controls)
    spec_path = args.spec.resolve()
    require(spec_path.is_file() and not spec_path.is_symlink(), 'Fresh source specification is missing')
    spec_bytes = spec_path.read_bytes()
    spec = json.loads(spec_bytes)
    require(spec.get('schema') == 1 and spec.get('finalized') is True and
            spec.get('product_version') == '1.02' and
            spec.get('build_script') == 'packaging/v102/build-product.sh' and
            spec.get('cpu_workflow') == '.github/workflows/birim-testleri.yml',
            'Fresh 1.02 source specification is required')
    import yaml
    workflow = yaml.safe_load((source / spec['cpu_workflow']).read_text())
    current_groups = len([step for step in workflow['jobs']['test']['steps'] if 'run' in step])
    require(spec['expected_cpu_groups'] == current_groups == 43 and len(common.BINARIES) == 7,
            'Expected the current seven-binary, 43-group product specification')
    output.mkdir(parents=True, exist_ok=False)
    runner = pipeline.Runner(output, spec)
    started = time.monotonic()
    runner.status.update(
        execution_kind='local', github_actions_executed=False,
        physical_gpu_executed=False, windows_os_executed=False, game_executed=False,
        software_vulkan_requested=True,
        system=dict(os=platform.system(), release=platform.release(),
                    machine=platform.machine(), python=platform.python_version()),
        source_expected=spec['product'],
        source_spec_sha256=hashlib.sha256(spec_bytes).hexdigest(),
        driver=file_record(Path(__file__).resolve()),
        free_disk_bytes_before=shutil.disk_usage(output).free)
    common.write_json(output / 'status.json', runner.status)
    try:
        require(platform.system() == 'Linux', 'This local cross-build driver expects Linux')
        before = common.verify_identity(source, spec['product'])
        require(before == spec['product'], 'Full source identity and complete history differ')
        common.write_json(output / 'source-before-build.json', before)
        for key, expected in (('build_script', spec['build_script_sha256']),
                              ('cpu_workflow', spec['cpu_workflow_sha256'])):
            require(common.sha(common.regular_file(source, spec[key]).read_bytes()) == expected,
                    'Frozen source entry point differs: ' + key)

        tools_path = support / 'tools-result.json'
        require(tools_path.is_file() and not tools_path.is_symlink(), 'Tools receipt is missing')
        tools_result = json.loads(tools_path.read_text())
        require(tools_result.get('passed') is True, 'Pinned tool bootstrap did not pass')
        vulkan = software_vulkan(icd, library_directory)
        control_records = {name: file_record(controls / name) for name in
                           ('common.py', 'advance.py', 'pipeline.py', 'source.json', 'package_sources.ps1')}
        common.write_json(output / 'local-inputs.json', dict(
            execution_kind='local', source=str(source), controls=str(controls), support=str(support),
            source_identity=before, source_spec=spec, source_spec_file=file_record(spec_path),
            source_entry_points={key: file_record(source / spec[key])
                                 for key in ('build_script', 'cpu_workflow')},
            controls_files=control_records, tools_receipt=file_record(tools_path),
            software_vulkan=vulkan, core_jobs=2,
            github_context_fabricated=False, source_restoration_performed=False))

        env = common.public_env()
        env.update(LEMMYLEVNI_CORE_JOBS='2',
                   LEMMYLEVNI_VULKAN_ICD=str(icd), LEMMYLEVNI_TEST_VK_ICD=str(icd),
                   VK_ICD_FILENAMES=str(icd), VK_DRIVER_FILES=str(icd))
        inherited_libraries = env.get('LD_LIBRARY_PATH', '')
        env['LD_LIBRARY_PATH'] = str(library_directory) + (
            ':' + inherited_libraries if inherited_libraries else '')

        build_code = runner.run(
            'seven-role-build-and-cpu',
            ['bash', str(source / spec['build_script']), str(support), str(output / 'build')],
            cwd=source, env=env, timeout=7200, required=False)
        package_code = runner.run(
            'package-source-parse',
            [str(support / 'tools/pwsh-7.4.6/pwsh'), '-NoProfile', '-NonInteractive', '-File',
             str(controls / 'package_sources.ps1'), '-SourceRoot', str(source),
             '-Output', str(output / 'package-sources/results.json')],
            env=env, timeout=300, required=False)
        after = common.verify_identity(source, spec['product'])
        require(after == spec['product'], 'Full source identity or complete history changed during build')
        common.write_json(output / 'source-after-build.json', after)
        for name, record in control_records.items():
            require(file_record(controls / name) == record, 'Control changed during build: ' + name)
        require(build_code == 0 and package_code == 0, 'Product build or installer source parse failed')
        acceptance = pipeline.validate_build(output, spec)
        common.write_json(output / 'build-acceptance.json', acceptance)
        runner.status.update(passed=True, acceptance=acceptance)
    except Exception as error:
        runner.status.update(passed=False, error=common.redact_text(type(error).__name__ + ': ' + str(error)))
    finally:
        runner.status.update(seconds=round(time.monotonic() - started, 3),
                             free_disk_bytes_after=shutil.disk_usage(output).free)
        common.write_json(output / 'status.json', runner.status)
        print('LEMMYLEVNI_LOCAL_EXECUTION_STATUS ' + json.dumps(runner.status, sort_keys=True), flush=True)
    return 0 if runner.status['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('source', 'controls', 'support', 'out', 'software-icd', 'vulkan-libdir', 'spec'):
        parser.add_argument('--' + flag, type=Path, required=True)
    args = parser.parse_args()
    try:
        return execute(args)
    except Exception as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
