#!/usr/bin/env python3
"""Build full 1.6.1 from a verified complete 1.6.0 tree and final core/proxy builds."""
import argparse
import copy
import importlib.util
from pathlib import Path
import re
import shutil
import tempfile
import sys
import json

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('release161_support', ROOT / 'packaging/v155patch/build.py')
support = importlib.util.module_from_spec(spec); spec.loader.exec_module(support)
common = support.v155
sha, read, write, require = common.sha, common.read, common.write, common.require
VERSION, BASE_VERSION = '1.6.1', '1.6.0'
BASE_REVISION = '1ea247937038a96a0c671f31983028fff33883ac'
BASE_MANIFEST_SHA256 = '8d1382f8d0b0f7cf6de2309eb73aa2318230273e483619b2eefda0aa820d1530'
BASE_CRITICAL_SHA256 = '210178b37d3c43225fda52efa70efb2dff80628a8f15dab8e8da071c4836f2d1'
CORE, PROXY = 'opennr/OptiScaler.dll', 'opennr/x86/dxgi.dll'
LABELS = ('installer/h024/diagnostics.ps1', 'installer/h024/components.ps1',
          'installer/h024/transaction.ps1', 'installer/h024/v156-metadata.ps1',
          'installer/tr-TR.json', 'EK-DOSYALAR/OKU.txt')


def verify_base(base):
    require(sha(base / 'installer/release-manifest.json') == BASE_MANIFEST_SHA256, 'baseline manifest identity mismatch')
    require(sha(base / 'installer/critical-files.txt') == BASE_CRITICAL_SHA256, 'baseline critical inventory identity mismatch')
    manifest = read(base / 'installer/release-manifest.json')
    require(manifest['version'] == BASE_VERSION and manifest['source_revision'] == BASE_REVISION
            and manifest['package_kind'] == 'full', 'baseline release identity mismatch')
    rows = manifest['files']; names = [row['path'] for row in rows]
    require(len(set(n.casefold() for n in names)) == len(names), 'baseline path collision')
    for path in base.rglob('*'):
        require(not path.is_symlink(), 'linked baseline input')
    actual = {p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}
    require(actual == set(names) | {'installer/critical-files.txt', 'installer/release-manifest.json'},
            'baseline file inventory differs')
    for row in rows:
        common.safe_relative(row['path']); path = base / row['path']
        require(path.stat().st_size == row['bytes'] and sha(path) == row['sha256'],
                'baseline asset identity mismatch: ' + row['path'])
    return manifest


def validate_regression(tests, revision):
    require(tests.get('passed') is True and tests.get('version') == VERSION
            and tests.get('source_revision') == revision and tests.get('source_unchanged') is True
            and tests.get('fixture_payload') is not True and tests.get('cases')
            and all(case.get('passed') is True for case in tests['cases']),
            'same-revision nonfixture passing regression report required')


def validate_proxy(binary, report, revision):
    require(report.get('passed') is True and report.get('fixture') is not True
            and report.get('source_revision') == revision and report.get('sha256') == sha(binary)
            and report.get('bytes') == binary.stat().st_size
            and report.get('source_matches_revision') is True and report.get('source_unchanged') is True,
            'proxy build identity mismatch')
    spec = importlib.util.spec_from_file_location('proxy161_recipe', ROOT / 'tools/build-dxgi-proxy-cross.py')
    recipe = importlib.util.module_from_spec(spec); spec.loader.exec_module(recipe)
    expected = recipe.source_hashes(ROOT)
    require(report.get('source_sha256') == expected and report.get('source_sha256_after') == expected,
            'proxy source hash manifest mismatch')
    identity = common.file_identity(binary)
    require(identity['architecture'] == 'x86', 'proxy must be an x86 PE DLL')
    return identity


def refresh_proxy_pin(layout, original, replacement):
    before = ("'dxgi.dll'='" + original + "'").encode('ascii')
    after = ("'dxgi.dll'='" + replacement + "'").encode('ascii')
    data = layout.read_bytes()
    require(data.count(before) == 1, 'expected exact baseline DXGI pin missing or ambiguous')
    layout.write_bytes(data.replace(before, after))


def assemble(args):
    base, output = args.base.resolve(), args.out.resolve()
    common.assert_new_output(output)
    require(not output.is_relative_to(base), 'output must be outside the baseline')
    report = read(args.core / 'build-result.json'); revision = report.get('source_revision', '')
    support.require_source(revision)
    tests = read(args.tests); validate_regression(tests, revision)
    core_identity = support.checked_binary(args.core / 'OptiScaler.dll', report, revision)
    require(b'1.6.1-lemmylevni' in (args.core / 'OptiScaler.dll').read_bytes(), 'core version banner is not 1.6.1')
    proxy_report = read(args.dxgi_proxy_build_result)
    proxy_identity = validate_proxy(args.dxgi_proxy, proxy_report, revision)
    baseline = verify_base(base)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='release161-', dir=output.parent) as td:
        tree = Path(td) / 'release'; shutil.copytree(base, tree)
        # Verify the copied bytes too; an input changing during copy cannot be sealed.
        verify_base(tree)
        history = tree / 'Tarihsel' / BASE_VERSION
        for name in ('BUILD-INFO.json', 'TEST-SONUCLARI.json', 'SOURCE_REVISION.txt',
                     'installer/release-manifest.json', 'installer/components.json',
                     'installer/critical-files.txt', 'installer/runtime-files.txt', 'installer/h024/payload.json',
                     'installer/h024/layout.ps1',
                     '1.6.0-OKU.md', 'OKU-BENI.md', 'KULLANIM.md', 'OLCUM.md', 'BLACK-FLAG-OLCUM.md', *LABELS):
            target = history / name; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tree / name, target)
        (tree / '1.6.0-OKU.md').unlink()
        catalog = read(tree / 'installer/components.json')
        old_proxy = next(row for component in catalog['components'] for row in component['files'] if row['source'] == PROXY)
        refresh_proxy_pin(tree / 'installer/h024/layout.ps1', old_proxy['sha256'], proxy_identity['sha256'])
        replacements = {CORE: (args.core / 'OptiScaler.dll', core_identity), PROXY: (args.dxgi_proxy, proxy_identity)}
        found = set()
        for component in catalog['components']:
            if component['id'] == 'core': component['version'] = VERSION
            for row in component['files']:
                if row['source'] in replacements:
                    source, identity = replacements[row['source']]
                    require(row['exports_sha256'] == identity['exports_sha256'], 'rebuilt export identity differs')
                    shutil.copyfile(source, tree / row['source'])
                    require(common.file_identity(tree / row['source']) == identity, 'rebuilt input changed during copy')
                    row.update(identity); found.add(row['source'])
                    if row['source'] == PROXY:
                        component['dxgi_proxy'] = dict(source=PROXY, version=VERSION, source_revision=revision,
                            rebuilt=True, inherited_pinned_binary=False, build=proxy_report, **identity)
        require(found == set(replacements), 'core/proxy catalog routes missing')
        catalog['source_revision'] = revision
        write(tree / 'installer/components.json', catalog)
        for name in LABELS:
            path = tree / name; data = path.read_bytes()
            require(BASE_VERSION.encode() in data, 'baseline version label missing: ' + name)
            path.write_bytes(data.replace(BASE_VERSION.encode(), VERSION.encode()))
        for name in ('1.6.1-OKU.md', 'OKU-BENI.md', 'KULLANIM.md'):
            shutil.copyfile(HERE / 'OKU.md', tree / name)
        for name in ('OLCUM.md', 'BLACK-FLAG-OLCUM.md'):
            shutil.copyfile(HERE / 'OLCUM.md', tree / name)
        (tree / 'SOURCE_REVISION.txt').write_text(revision + '\n', encoding='ascii')
        write(tree / 'TEST-SONUCLARI.json', tests)
        info = read(tree / 'BUILD-INFO.json')
        info.update(product='Lemmylevni ' + VERSION, product_version=VERSION,
                    source_revision=revision, binary_source_revision=revision, host_sha256=core_identity['sha256'],
                    optiscaler_build=report, rebuilt_components=['core', 'x86-dxgi-proxy'],
                    base_installer_source_revision=BASE_REVISION, historical_provenance='Tarihsel/1.6.0',
                    base_release_manifest_sha256=BASE_MANIFEST_SHA256,
                    test_report_sha256=sha(args.tests), installer_validation='packaging/v161/test_install.py',
                    release_validation=dict(passed=True, regression_cases=len(tests['cases']),
                                            game_tested=False, physical_gpu_tested=False),
                    windows_gpu_verified=False, fps_gain_verified=False, ghosting_elimination_verified=False)
        for row in info['x86_transport']:
            if row['path'] == PROXY:
                row.update(sha256=proxy_identity['sha256'], bytes=proxy_identity['bytes'], source_revision=revision,
                           rebuilt=True, inherited_pinned_binary=False, build=proxy_report)
                row.pop('inherited_from_package_sha256', None)
        # Preserve base_package_sha256: the inherited helper's binary identity
        # contract still pins its original full-package build. Record the new
        # immediate baseline separately instead of lying about inherited bytes.
        for name in ('BUILD-INFO.json', 'installer/h024/payload.json'): write(tree / name, info)
        evidence = tree / 'evidence/1.6.1'; evidence.mkdir(parents=True)
        write(evidence / 'core-build.json', report); write(evidence / 'dxgi-proxy-build.json', proxy_report)
        manifest = copy.deepcopy(baseline)
        for row in manifest['runtime']: row['sha256'] = sha(tree / row['source'])
        (tree / 'installer/runtime-files.txt').write_text('# Lemmylevni 1.6.1\n' + ''.join(
            '\t'.join((r['destination'], r['sha256'], r['source'])) + '\n' for r in manifest['runtime']), encoding='utf-8')
        manifest.update(version=VERSION, source_revision=revision, package_kind='full',
                        base_release_manifest_sha256=BASE_MANIFEST_SHA256)
        excluded = {'installer/release-manifest.json', 'installer/critical-files.txt'}
        manifest['files'] = [dict(path=p.relative_to(tree).as_posix(), **common.file_identity(p))
                             for p in sorted(tree.rglob('*')) if p.is_file() and p.relative_to(tree).as_posix() not in excluded]
        write(tree / 'installer/release-manifest.json', manifest)
        (tree / 'installer/critical-files.txt').write_text(''.join(
            sha(p) + '\t' + p.relative_to(tree).as_posix() + '\n' for p in sorted(tree.rglob('*'))
            if p.is_file() and p != tree / 'installer/critical-files.txt'), encoding='utf-8')
        support.require_source(revision)
        tree.rename(output)
    print('Full 1.6.1 package:', output)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'source':
        parser = argparse.ArgumentParser(description='Exact committed 1.6.1 portable source ZIP')
        parser.add_argument('source')
        parser.add_argument('--repo', type=Path, required=True)
        parser.add_argument('--revision', required=True)
        parser.add_argument('--out', type=Path, required=True)
        args = parser.parse_args()
        print(json.dumps(dict(sha256=common.source_archive(args.repo, args.revision, args.out, version=VERSION), source_zip=str(args.out))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'core', 'tests', 'out', 'dxgi-proxy', 'dxgi-proxy-build-result'):
        parser.add_argument('--' + name, type=Path, required=True)
    assemble(parser.parse_args())


if __name__ == '__main__': main()
