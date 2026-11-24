#!/usr/bin/env python3
"""Run actual package transactions with the pinned 2.3.1 upgrade baseline by default."""
import argparse
import importlib.util
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = globals().get('builder') or load('release236_install_preflight', HERE / 'build.py')
historical = load('release236_old_upgrade_gates', HERE.parent / 'v231/test_install.py')
require, sha = builder.require, builder.sha
verify_preserved_anr = historical.verify_preserved_anr
_matrix_contract = load('release236_matrix_case_contract', HERE.parent / 'v20/test_install.py')
MATRIX_CASES = set(_matrix_contract.CASES) | {
    'fresh-32-dxgi', 'upgrade-32-dxgi', 'tampered-proxy', 'missing-proxy',
    'fresh-32-opengl', 'upgrade-32-opengl',
} | {prefix + role for prefix in ('tampered-', 'missing-')
     for role in ('d3d9-proxy', 'opengl-proxy', 'anr-provider', 'anr-adapter', 'anr-hdr-program')
} | {'mixed-' + role for role in ('core', 'host', 'runtime', 'proxy', 'd3d9-proxy', 'opengl-proxy')}


def seal_evidence(directory):
    """Add a separate receipt without rewriting the original matrix result."""
    report = builder.read(directory / 'results.json')
    logs = []
    names = set()
    for command in report['commands']:
        name = command['log']
        require(isinstance(name, str) and Path(name).name == name and name not in ('', '.', '..')
                and '\\' not in name and name not in names, 'Unsafe or duplicate installer command log')
        builder.common.safe_relative(name)
        path = directory / name
        require(path.is_file() and not path.is_symlink(), 'Installer command log missing or linked')
        logs.append(dict(path=name, bytes=path.stat().st_size, sha256=sha(path)))
        names.add(name)
    require(logs, 'Installer command evidence is empty')
    receipt = dict(schema=1, version=builder.VERSION,
                   results_sha256=sha(directory / 'results.json'),
                   package_identity=report.get('anr_update', {}).get('package_identity'), logs=logs)
    builder.write(directory / 'receipt.json', receipt)
    return receipt


def verify_upgrade231(package, baseline, lock):
    builder.verify_base(baseline)
    record = verify_preserved_anr(package, baseline, lock)
    require(sha(package / 'opennr/OptiScaler.dll') != sha(baseline / 'opennr/OptiScaler.dll'),
            builder.VERSION + ' upgrade must carry a newly built core')
    record.update(baseline_release_build='final', release_build=builder.RELEASE_BUILD,
                  baseline_source_revision=builder.baseline.REVISION, same_version_core_changed=False, core_changed=True)
    return record


def main():
    options = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    options.add_argument('--base-version', choices=('1.6.4', '2.0.0', '2.1.0', '2.2.0', '2.3.0', '2.3.1'),
                         default='2.3.1')
    options.add_argument('--repo', type=Path, default=builder.ROOT)
    args, remaining = options.parse_known_args()
    matrix = load('release236_installer_matrix', HERE.parent / 'v20/test_install.py')
    matrix.__doc__ = __doc__ + ' The existing 34 cases and all older pinned upgrade gates remain available.'
    verify_b18_update = matrix.verify_updated_anr

    def verify_inputs(package, baseline, lock):
        snapshot = builder.frozen_source_snapshot(args.repo)
        builder.verify_package(package, snapshot, lock)
        package_id = builder.package_identity(package, snapshot)
        if args.base_version == '2.3.1':
            record = verify_upgrade231(package, baseline, lock)
        elif args.base_version == '1.6.4':
            # The historical 1.6.4 gate is deliberately distinct from the new immediate baseline.
            historical.builder.verify_base(baseline)
            record = verify_b18_update(package, baseline, lock)
        else:
            gates = {'2.0.0': historical.verify_base20, '2.1.0': historical.verify_base21,
                     '2.2.0': historical.verify_base22, '2.3.0': historical.verify_base23}
            gates[args.base_version](baseline)
            record = verify_preserved_anr(package, baseline, lock)
            require(sha(package / 'opennr/OptiScaler.dll') != sha(baseline / 'opennr/OptiScaler.dll'),
                    builder.VERSION + ' upgrade must carry a newly built core')
            old = builder.read(baseline / 'BUILD-INFO.json')
            record.update(baseline_release_build=old['release_build'], release_build=builder.RELEASE_BUILD,
                          baseline_source_revision=old['source_revision'], same_version_core_changed=False, core_changed=True)
        return dict(record, baseline_product_version=args.base_version,
                    baseline_manifest_sha256=sha(baseline / 'installer/release-manifest.json'),
                    package_identity=package_id)

    matrix.verify_updated_anr = verify_inputs
    original = sys.argv
    try:
        sys.argv = [original[0], *remaining]
        matrix.main(version=builder.VERSION, base_version=args.base_version)
        paths = argparse.ArgumentParser(add_help=False)
        paths.add_argument('--out', type=Path, required=True)
        evidence, _ = paths.parse_known_args(remaining)
        seal_evidence(evidence.out.resolve())
    finally:
        sys.argv = original


if __name__ == '__main__':
    main()
