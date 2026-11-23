#!/usr/bin/env python3
"""Run the existing clean full Windows-target build and collect evidence only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from restore import git, load_rows, require, verify_tree_bytes


def redact_resolved_urls(value):
    if isinstance(value, dict):
        return {key: redact_resolved_urls(item) for key, item in value.items() if key != 'resolved_url'}
    if isinstance(value, list):
        return [redact_resolved_urls(item) for item in value]
    return value


def collect(root, output):
    output.mkdir(parents=True, exist_ok=True)
    for name in ('core', 'sm5', 'tools/bootstrap-evidence'):
        directory = root / name
        if not directory.exists():
            continue
        for path in directory.rglob('*'):
            if path.is_file() and not path.is_symlink() and path.suffix in ('.json', '.log'):
                target = output / name / path.relative_to(directory)
                target.parent.mkdir(parents=True, exist_ok=True)
                if path.name == 'download-results.json':
                    target.write_text(json.dumps(redact_resolved_urls(json.loads(path.read_text())), indent=2) + '\n')
                else:
                    shutil.copyfile(path, target)
    for name in ('restore.json', 'build-verification.json', 'core-console.log', 'disk-before.txt'):
        if (root / name).is_file():
            shutil.copyfile(root / name, output / name)
    rows = []
    for path in sorted(output.rglob('*')):
        if path.is_file() and path.name != 'EVIDENCE-SHA256.json':
            rows.append(dict(path=path.relative_to(output).as_posix(), bytes=path.stat().st_size,
                             sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    (output / 'EVIDENCE-SHA256.json').write_text(json.dumps(dict(files=rows,
        binaries_included=False, release_created=False, installer_created=False,
        windows_native_execution=False, physical_gpu_executed=False, fps_gain_verified=False), indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--collect-only', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    evidence = root / 'evidence'
    if args.collect_only:
        collect(root, evidence)
        return 0
    inputs = Path(__file__).resolve().parent
    manifest = json.loads((inputs / 'manifest.json').read_text())
    source = root / 'source'
    product = manifest['product']
    rows = load_rows(inputs / 'product-files.json.gz', product['revision'])
    verify_tree_bytes(source, rows)
    require(git(source, 'rev-parse', 'HEAD').decode().strip() == product['revision'], 'Wrong build source commit')
    command = ['python3', '-B', str(source / 'packaging/h025/rebuild/build-optiscaler-cross.py'),
               '--repo', str(source), '--tools-root', str(root / 'tools'), '--out', str(root / 'core'),
               '--clean', '--jobs', '2', '--shader-compiler', str(root / 'sm5/compiler/compile.exe'),
               '--windows-runner', str(root / 'sm5/assets/wibo-x86_64')]
    report = dict(schema=1, passed=False, source=product, command=command,
                  native_windows_executed=False, physical_gpu_executed=False,
                  product_in_game_executed=False, fps_gain_verified=False,
                  release_created=False, installer_created=False)
    try:
        with (root / 'core-console.log').open('xb') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                                    env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        report['exit_code'] = result.returncode
        require(result.returncode == 0, 'Full product build failed; see core-console.log')
        built = json.loads((root / 'core/build-result.json').read_text())
        require(built.get('passed') and built.get('full_clean_build') and built.get('source_matches_revision') and
                built.get('source_unchanged') and built['source_revision'] == product['revision'],
                'Build result lacks the required exact clean-source proof')
        for field in ('f5_smooth_shader', 'f5_match_shader'):
            require(built[field]['passed'] and built[field]['shader_compiled'] and built[field]['source_unchanged'],
                    'Build omitted existing shader verification: ' + field)
        verify_tree_bytes(source, rows)
        require(git(source, 'rev-parse', 'HEAD^{tree}').decode().strip() == product['tree'], 'Post-build tree changed')
        report.update(passed=True, source_unchanged=True, full_clean_build=True,
                      dll_sha256=built['sha256'], dll_bytes=built['bytes'],
                      compiled_translation_units=built['compiled_translation_units'])
    except Exception as error:
        report['error'] = str(error)
    finally:
        (root / 'build-verification.json').write_text(json.dumps(report, indent=2) + '\n')
        collect(root, evidence)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
