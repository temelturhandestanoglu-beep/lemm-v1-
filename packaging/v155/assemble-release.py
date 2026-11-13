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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--revision', required=True)
    a = p.parse_args()
    work = a.work.resolve()
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if revision != a.revision:
        raise ValueError('Checkout revision differs from requested release')
    report = json.loads((work / 'tests/results.json').read_text())
    core = json.loads((work / 'core/build-result.json').read_text())
    if not report['passed'] or report['source_revision'] != revision or core['source_revision'] != revision:
        raise ValueError('Build and successful tests must identify this exact source revision')
    report['core_build'] = core
    report['inherited_mochizuki'] = dict(
        source_revision='2ceaa86f96a7bd07a589e2a968a1d1f515cf4c36',
        sha256='cb1bd6884cd57082862423dcf9384d7c7533183901714fa32b0ef2a28e27d991',
        reason='Runtime source and model weights unchanged from verified 1.5.1; core adapter rebuilt.')
    report_path = work / 'release-tests.json'

    def write_report():
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

    def build(output):
        write_report()
        run(sys.executable, 'packaging/v155/build.py', '--base-zip', work / 'base/Lemmylevni-1.5.1.zip',
            '--optiscaler', work / 'core/OptiScaler.dll', '--build-result', work / 'core/build-result.json',
            '--test-report', report_path, '--payload-root', work / 'vendor',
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
    (delivery / 'final-installer-results.json').write_text(json.dumps(final_result, indent=2) + '\n')
    for source in [ROOT / 'docs/DEVIR-1.5.5.md', ROOT / 'packaging/v155/OKU.md']:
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
