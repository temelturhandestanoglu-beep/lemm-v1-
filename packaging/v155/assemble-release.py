#!/usr/bin/env python3
"""Build, install-test, then freeze the exact 1.5.5 deliverables."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(*args):
    subprocess.run(list(map(str, args)), cwd=ROOT, check=True)


def require_clean_source(revision):
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if actual != revision:
        raise ValueError('Checkout revision changed during assembly; refusing source attribution')
    if subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=ROOT).returncode:
        raise ValueError('Tracked source differs from the commit; refusing source attribution')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--revision', required=True)
    a = p.parse_args()
    work = a.work.resolve()
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if revision != a.revision:
        raise ValueError('Checkout revision differs from requested release')
    require_clean_source(revision)
    report = json.loads((work / 'tests/results.json').read_text())
    core = json.loads((work / 'core/build-result.json').read_text())
    runtime = json.loads((work / 'runtime/build-result.json').read_text())
    replay = json.loads((work / 'replay/build-result.json').read_text())
    if not report['passed'] or not replay['passed'] or any(x['source_revision'] != revision for x in (report, core, runtime, replay)):
        raise ValueError('Build and successful tests must identify this exact source revision')
    report['core_build'] = core
    report['runtime_build'] = runtime
    report['replay_build'] = replay
    report['release_ready'] = False
    report['release_status'] = 'verification_candidate_not_published'
    report['open_acceptance_gates'] = [
        'Physical RX 9070 XT game lifecycle and long-session validation',
        'Same-capture real-model performance and HUD/skin/Interleaved visual acceptance']
    report_path = work / 'release-tests.json'

    def write_report():
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

    def build(output):
        write_report()
        run(sys.executable, 'packaging/v155/build.py', '--base-zip', work / 'base/Lemmylevni-1.5.1.zip',
            '--optiscaler', work / 'core/OptiScaler.dll', '--build-result', work / 'core/build-result.json',
            '--test-report', report_path, '--payload-root', work / 'vendor',
            '--mochizuki', work / 'runtime/MochizukiNrRuntime.dll',
            '--mochizuki-build-result', work / 'runtime/build-result.json',
            '--replay', work / 'replay/NR-TEKRAR.exe', '--replay-build-result', work / 'replay/build-result.json',
            '--payload-lock', ROOT / 'packaging/v155/vendor-lock.json', '--source-revision', revision, '--out', output)

    def install_test(package, evidence):
        run(sys.executable, 'packaging/v155/test-release.py', '--package', package,
            '--base', work / 'base/extracted/Lemmylevni-1.5.1', '--pwsh', shutil.which('pwsh'), '--out', evidence)
        result = json.loads((evidence / 'results.json').read_text())
        if not result['passed'] or result['source_revision'] != revision:
            raise ValueError('Installer evidence failed or identifies different source')
        return result

    candidate = work / 'candidate/Lemmylevni-1.5.5'
    build(candidate)
    report['installer'] = install_test(candidate, work / 'installer-test')
    final = work / 'final/Lemmylevni-1.5.5'
    build(final)
    final_result = install_test(final, work / 'final-installer-test')
    delivery = work / 'delivery'
    require_clean_source(revision)
    delivery.mkdir(exist_ok=False)
    archive = delivery / 'Lemmylevni-1.5.5.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zipped:
        for path in sorted(final.rglob('*')):
            if path.is_file():
                zipped.write(path, path.relative_to(final.parent).as_posix())
    run(sys.executable, 'packaging/v155/build.py', 'source', '--repo', ROOT,
        '--source-revision', revision, '--out', delivery / 'Lemmylevni-1.5.5-Kaynak.zip')
    for source in [report_path, work / 'core/build-result.json', final / 'installer/release-manifest.json']:
        shutil.copy2(source, delivery / source.name)
    shutil.copy2(work / 'runtime/build-result.json', delivery / 'runtime-build-result.json')
    shutil.copy2(work / 'replay/build-result.json', delivery / 'replay-build-result.json')
    (delivery / 'final-installer-results.json').write_text(json.dumps(final_result, indent=2) + '\n')
    for source in [ROOT / 'docs/DEVIR-1.5.5.md', ROOT / 'docs/TEST-KAPSAMI-1.5.5.md',
                   ROOT / 'packaging/v155/OKU.md']:
        if source.is_file():
            shutil.copy2(source, delivery / source.name)
    for path in delivery.glob('*.zip'):
        with zipfile.ZipFile(path) as zipped:
            bad = zipped.testzip()
            if bad:
                raise ValueError('ZIP CRC failure: ' + bad)
    (delivery / 'SHA256SUMS.txt').write_text(''.join(sha(path) + '  ' + path.name + '\n'
        for path in sorted(delivery.iterdir()) if path.is_file()), encoding='utf-8')
    print('Verified release archives:', archive, flush=True)


if __name__ == '__main__':
    main()
