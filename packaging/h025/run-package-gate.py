#!/usr/bin/env python3
"""Run the unchanged canonical suite runner, retaining proofs while freeing fixtures."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def retire_completed_fixtures(output, suite, evidence):
    # The canonical runner has exited this independent suite before announcing it.
    # Never touch the package, source, baseline fixtures, logs or results.json.
    directory = output / suite
    if not directory.is_dir() or directory.is_symlink():
        return None
    archive = evidence / (suite + '-fixture-text.zip')
    entries = []
    kept = 0
    text_extensions = {'.json', '.log', '.md', '.txt', '.ini', '.ps1', '.py', '.xml', '.sha256', '.csv', '.tsv'}
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(directory.rglob('*')):
            relative = str(path.relative_to(output))
            if path.is_symlink():
                entries.append({'path': relative, 'symlink': str(path.readlink())})
            elif path.is_file():
                size = path.stat().st_size
                entries.append({'path': relative, 'bytes': size, 'sha256': sha(path)})
                if path.suffix.lower() in text_extensions and size < 8 * 1024 * 1024:
                    z.write(path, relative)
                    kept += 1
        z.writestr('FIXTURE-INVENTORY.json', json.dumps(entries, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise RuntimeError('Fixture evidence archive CRC failure')
    record = {'suite': suite, 'completed_exit_code': 0, 'files': len(entries),
              'bytes': sum(row.get('bytes', 0) for row in entries), 'text_files': kept,
              'archive': str(archive), 'archive_sha256': sha(archive),
              'retired_directory': str(directory)}
    shutil.rmtree(directory)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--pwsh', required=True)
    parser.add_argument('--package', required=True)
    parser.add_argument('--fixtures', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--evidence', required=True)
    args = parser.parse_args()
    source = Path(args.source).resolve()
    output = Path(args.output).resolve()
    evidence = Path(args.evidence).resolve()
    if output.exists() or evidence.exists():
        raise RuntimeError('Gate outputs must be new')
    evidence.mkdir(parents=True)
    runner = source / 'packaging/h024/tests/run.py'
    command = [sys.executable, str(runner), '--pwsh', args.pwsh,
               '--package', args.package, '--fixtures', args.fixtures, '--output', str(output)]
    allowed_suites = {'ini', 'assets', 'binding-positive', 'profile-schema', 'model-policy',
                      'links', 'adversarial', 'transaction', 'reinstall', 'active-fault',
                      'production-switch', 'footprint', 'recovery', 'concurrency', 'finalize', 'dual-engine'}
    before = {'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'source_head': subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip(),
              'canonical_runner': str(runner), 'canonical_runner_sha256': sha(runner),
              'command': command, 'package_critical_manifest_sha256': sha(Path(args.package) / 'installer/critical-files.txt'),
              'expected_suites': sorted(allowed_suites), 'windows_executed': False, 'gpu_executed': False}
    (evidence / 'execution-inputs.json').write_text(json.dumps(before, indent=2))
    cleanups = []
    env = dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1')
    with (evidence / 'canonical-runner.log').open('w') as log:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, bufsize=1, env=env)
        for line in process.stdout:
            log.write(line)
            log.flush()
            print(line, end='', flush=True)
            match = re.fullmatch(r'([a-z-]+) 0\n?', line)
            if match and match.group(1) in allowed_suites:
                suite = match.group(1)
                results = json.loads((output / 'results.json').read_text())
                if not any(row['suite'] == suite and row['exit_code'] == 0 for row in results):
                    raise RuntimeError('Canonical completed-suite announcement has no corresponding result')
                record = retire_completed_fixtures(output, suite, evidence)
                if record:
                    cleanups.append(record)
                    (evidence / 'completed-fixture-retirement.json').write_text(json.dumps(cleanups, indent=2))
        code = process.wait()
    results = json.loads((output / 'results.json').read_text()) if (output / 'results.json').is_file() else []
    final_manifest = sha(Path(args.package) / 'installer/critical-files.txt')
    complete = (code == 0 and len(results) == 16 and {row['suite'] for row in results} == allowed_suites
                and all(row['exit_code'] == 0 for row in results)
                and final_manifest == before['package_critical_manifest_sha256']
                and sha(runner) == before['canonical_runner_sha256'])
    report = {'passed': complete, 'canonical_exit_code': code, 'actual_suite_count': len(results),
              'all_16_expected_suites': len(results) == 16 and {row['suite'] for row in results} == allowed_suites,
              'critical_manifest_unchanged': final_manifest == before['package_critical_manifest_sha256'],
              'results': results, 'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'fixture_retirement': 'Only synthetic outputs of independently completed successful suites; all logs/results and text snapshots retained',
              'windows_executed': False, 'gpu_executed': False}
    (evidence / 'package-gate-result.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({'passed': complete, 'suites': len(results), 'exit_code': code}), flush=True)
    return 0 if complete else (code or 1)


if __name__ == '__main__':
    raise SystemExit(main())
