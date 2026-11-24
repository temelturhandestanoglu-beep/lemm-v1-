#!/usr/bin/env python3
"""Supplement normal release gates with the delivered b515 2.3.7 upgrade case.

Run once per architecture after the new standard and NR package trees are built.
The existing lifecycle engine still verifies fresh source/build/composition,
distinct core bytes, package seals, real PowerShell transactions, exact user
file retention and rollback. Only its previous-package pin changes in memory.
This supplemental evidence cannot replace the normal 2.3.6 upgrade gates.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
import recipe


VERSION = '2.3.7'
SOURCE_MANIFEST = 'evidence/2.3.7/source-manifest.json'
WRAPPER = 'packaging/v237/test_settings_upgrade.py'
ARCHIVE = dict(bytes=535352763,
               sha256='6f6d1ce64d0f4f3e0b0dae7556e314e274fe83d2f0259f94f7427bb098b93b5c')
DELIVERY_RECEIPT = dict(bytes=6950,
    sha256='8d40098bd928b8852f85ab119bc5d14658f93e7a7dc13e50c23e643a1ed76b22')
PREVIOUS_IDENTITY = dict(
    source_revision='b5159982b03b3ae060efac51284dace26d69400f',
    source_manifest_sha256='c418e3a6c2d536f0ef8f55e1d035b981d34876dc18cc7d8439e2fea720b609ef',
    manifest_sha256='afca7641c18591d1b7de8748b9860acf4ab62e3df31ccd8df817e60e80be8c77',
    critical_sha256='32738b3d7b621b31a1ac99bd7eb16e3c2df06c3ec78931d5e759cdd17fd23bbb',
    file_inventory_sha256='8e3388bbef4d586c6793a216f8fa91486795bb7257a23c95564fb46a595f7db3',
    files=2336, bytes=899225134)


def load_engine():
    """Use private helper globals; leave the production recipe's pins intact."""
    engine = recipe.component('test_nr_submit')
    release = engine.release
    release.require(release.builder.VERSION == VERSION, 'This test requires the 2.3.7 recipe')
    release.PREVIOUS_PRODUCT_VERSION = VERSION
    release.PREVIOUS_SOURCE_MANIFEST = SOURCE_MANIFEST
    release.PREVIOUS_IDENTITY = dict(PREVIOUS_IDENTITY)
    release.PREVIOUS_INSTALLER_REVISION = PREVIOUS_IDENTITY['source_revision']
    return engine


def verify_previous_inputs(engine, previous, archive, receipt_path):
    """Require the delivered ZIP, original receipt and full sealed byte tree."""
    release = engine.release
    for path, pin, label in ((archive, ARCHIVE, 'archive'),
                             (receipt_path, DELIVERY_RECEIPT, 'delivery receipt')):
        release.require(path.is_file() and not path.is_symlink() and
                        path.stat().st_size == pin['bytes'] and release.sha(path) == pin['sha256'],
                        'Previous 2.3.7 ' + label + ' differs from the pinned delivery')
    receipt = release.read(receipt_path)
    release.require(receipt.get('version') == VERSION and
                    receipt.get('source_revision') == receipt.get('installer_source_revision') ==
                    PREVIOUS_IDENTITY['source_revision'] and
                    receipt.get('package_identity') == PREVIOUS_IDENTITY and
                    all(receipt.get('archive', {}).get(key) == value for key, value in ARCHIVE.items()),
                    'Original delivery receipt does not bind the expected archive and tree')
    identity = release.verify_previous(previous)
    release.require(identity == PREVIOUS_IDENTITY, 'Previous 2.3.7 package identity differs')
    return identity


def run(args):
    engine = load_engine()
    release = engine.release
    verify_previous_inputs(engine, args.previous, args.previous_zip, args.previous_receipt)
    # Preserve every current-package gate and every transaction assertion.
    engine.lifecycle(argparse.Namespace(package=args.tree, standard=args.standard,
        previous=args.previous, pwsh=args.pwsh, out=args.out, arch=args.arch))
    verify_previous_inputs(engine, args.previous, args.previous_zip, args.previous_receipt)
    report = release.read(args.out / 'results.json')
    snapshot = release.source_snapshot()
    release.require(snapshot['revision'] == report['source_revision'] and
                    snapshot['files'].get(WRAPPER) == release.sha(Path(__file__)),
                    'Supplemental test wrapper differs from the frozen product source')
    release.require('same-version' in report['scenarios'] and report['passed'] is True and
                    report['input_immutable'] is True,
                    'The unchanged engine did not complete the same-version lifecycle')
    prefix = 'OptiScaler64/' if args.arch == 'x86' else ''
    private = prefix + 'OptiScaler/PrivateNeuralHub/'
    retained = [prefix + 'OptiScaler.ini', prefix + 'DanielMFG/store/settings.ini',
                private + 'runtime/neuralhub_host.dll',
                private + 'data/fg-before-update.bin', private + 'data/nr-before-update.bin']
    phases = report['scenarios']['same-version']
    reference = phases[1]['protected_sha256']
    release.require(all(name in reference and all(row['protected_sha256'].get(name) == reference[name]
                        for row in phases[1:]) for name in retained),
                    'Daniel profile or private files were not retained through update and reversal')
    output = args.out / 'settings-upgrade-receipt.json'
    release.require(not output.exists(), 'Supplemental receipt output already exists')
    release.write(output, dict(schema=1, passed=True, supplemental=True,
        scope='Actual package PowerShell transactions on synthetic game files; no game, GPU or NeuralHub execution',
        version=VERSION, arch=args.arch, source_revision=report['source_revision'],
        wrapper=dict(path=WRAPPER, sha256=release.sha(Path(__file__))),
        previous_archive=ARCHIVE, previous_delivery_receipt=DELIVERY_RECEIPT,
        previous_package_identity=PREVIOUS_IDENTITY, package_identity=report['package_identity'],
        standard_package_identity=report['standard_package_identity'],
        results=dict(path='results.json', bytes=(args.out / 'results.json').stat().st_size,
                     sha256=release.sha(args.out / 'results.json')),
        retained_user_files={name: reference[name] for name in retained},
        powershell_executed=report['powershell_executed'], windows_executed=report['windows_executed'],
        game_executed=False, gpu_executed=False, neuralhub_executed=False,
        normal_release_gates_replaced=False))
    print('Supplemental same-version receipt: ' + str(output), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('tree', 'standard', 'previous', 'previous-zip', 'previous-receipt', 'pwsh', 'out'):
        parser.add_argument('--' + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument('--arch', choices=('x64', 'x86'), required=True)
    args = parser.parse_args()
    try:
        run(args)
    except (KeyError, OSError, RuntimeError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, 'Same-version 2.3.7 lifecycle: ' + str(error) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
