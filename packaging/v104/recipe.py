#!/usr/bin/env python3
"""Build, verify and deliver the full Lemmylevni 1.04 NR edition."""

import importlib.util
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / 'v236'
VERSION, RELEASE_BUILD = '1.04', 'rc2'
INSTALLER_VALIDATION = 'packaging/v104/recipe.py'
COMPANION_DOCS = 'docs/releases/1.04'
SUPPLEMENTAL_FILES = {'UNRELEASED-LOG-FIXES.md': 'docs/releases/1.04/UNRELEASED-LOG-FIXES.md', 'UPSTREAM-KAYNAKLARI.md': 'docs/releases/1.04/UPSTREAM-KAYNAKLARI.md', 'RAPOR-KAPSAMI.md': 'docs/releases/1.04/RAPOR-KAPSAMI.md', 'tanilama/capture-stability103.ps1': 'tools/capture-stability103.ps1', 'tanilama/analyze-stability103.py': 'tools/analyze-stability103.py', 'tanilama/analyze-stability102.py': 'tools/analyze-stability102.py', 'tanilama/OKU.md': 'docs/releases/1.04/TANILAMA.md', 'tanilama/stability103/README.md': 'tools/stability103/README.md', 'tanilama/stability103/build-native.py': 'tools/stability103/build-native.py', 'tanilama/stability103/matrix.json': 'tools/stability103/matrix.json', 'tanilama/stability103/native.cpp': 'tools/stability103/native.cpp', 'tanilama/stability103/run-matrix.py': 'tools/stability103/run-matrix.py', 'tanilama/stability103/run-native.py': 'tools/stability103/run-native.py', 'tanilama/stability103/window-actions.ps1': 'tools/stability103/window-actions.ps1'}

EXTRA_PAYLOAD = {'Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt': dict(
    source='OptiScaler/library/fsr31/LICENSE-DX11.txt',
    sha256='5181f1d14a6319dd5661dc032c381a7354513412b690d0692fb612417608a208')}
STATIC_LIBRARY_SHA256 = {
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64.lib':
        '63d03205750fdddff58770e2da8581823a848d93648e1b38738f6a827e6650b9',
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64d.lib':
        'fa57595eaa9e1cf248043c1b8abbd4d2d3dfb7fd964ca2dc1dbdf000036d96db',
}
RELEASE_CHANNEL = 'candidate'
UPGRADE_VERSION = '1.04'
UPGRADE_PACKAGE_IDENTITY = {
    'source_revision': 'fab212075782a749a39608a410ffc29a0f935253',
    'source_manifest_sha256': '905e1db98169beaa17e9112786c0dd79ff7051fe59cf39f91c09babdfbe09a8e',
    'manifest_sha256': '542d7a9cb6df42f3235047cd056e2f3e6497211ce699f6179ee5a5138f648b29',
    'critical_sha256': '71c2e2583c33ac1c2f837122b9d262efea26f9e4eb429381178cc3f2d2743ed2',
    'file_inventory_sha256': '9515f0349571cd709c805e75ac96d4a33c2872072d9d856fe0c2b4252f319007',
    'files': 1983, 'bytes': 860730573,
}
UPGRADE_INSTALLER_REVISION = UPGRADE_PACKAGE_IDENTITY['source_revision']

# Historical validation helpers import their original sibling fixtures by name.
# Version-specific modules below are loaded separately and keep private globals.
sys.path.append(str(HERE.parent / 'v2382'))
sys.path.append(str(SHARED))
sys.path.append(str(HERE.parent / 'v238'))


def load(name, *, directory=SHARED, **bindings):
    spec = importlib.util.spec_from_file_location(f'v104_recipe_{name}', directory / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    vars(module).update(bindings)
    spec.loader.exec_module(module)
    return module


header = load('release_identity')
RESOURCE = header.RESOURCE


def require_release_header(path, snapshot=None):
    return header.require_release_header(path, snapshot, version=VERSION, release_build=RELEASE_BUILD)


def component(name):
    profile = sys.modules[__name__]
    if name in ('run_cpu', 'source_archive'):
        return load(name, release=profile)
    builder = load('build', release=profile)
    load('nr_export_contract', directory=HERE).bind(builder)
    load('core_export_contract', directory=HERE).bind(builder)
    # The standard assembler, verifier and companion preservation gate bind these
    # files byte-for-byte to the clean source snapshot and final package seal.
    standard_files = builder.release_files
    builder.release_files = lambda: {**standard_files(), **SUPPLEMENTAL_FILES}
    if name == 'build':
        return builder
    installer = load('test_install', builder=builder)
    finalizer = load('finalize', builder=builder, installer=installer)
    companion = load('nr_companion', finalizer=finalizer)
    release = load('nr_submit', companion=companion)
    import payload_cleanup
    import integrated_installer
    import integrated_metadata
    import recovered_assets

    recovered_assets.bind(release)
    payload_cleanup.bind(release)
    integrated_installer.bind(release)
    integrated_metadata.bind(release)
    release.PREVIOUS_PRODUCT_VERSION = UPGRADE_VERSION
    release.PREVIOUS_SOURCE_MANIFEST = f'evidence/{UPGRADE_VERSION}/source-manifest.json'
    if name == 'nr_submit':
        return release
    if name == 'test_nr_submit':
        return load(name, release=release)
    raise ValueError('Unknown 1.04 recipe component: ' + name)


def settings_fixture():
    fixture = load('settings_retry', directory=HERE.parent / 'v238')
    # Give the 1.04 rc1 user a saved F5 selection before the first upgrade. The
    # original fixture already checks exact INI bytes across all four phases.
    previous_profile = fixture.expected_profile

    def expected_profile(profile, game, prefix):
        values = previous_profile(profile, game, prefix)
        values['DlssNr']['LegacyFlowEngine'] = '1'
        return values

    fixture.expected_profile = expected_profile
    return fixture


def bind_lifecycle_retry(engine):
    settings_retry = settings_fixture()

    inherited = engine.lifecycle

    def lifecycle(args):
        inherited(args)
        settings_retry.run(args, engine)

    engine.lifecycle = lifecycle


def bind_delivery_retry(release):
    settings_retry = settings_fixture()

    inherited = release.save_lifecycle

    def save_lifecycle(source, target, identity, layer, arch):
        evidence = inherited(source, target, identity, layer, arch)
        evidence['settings_retry'] = settings_retry.save_evidence(source, target, release, layer, identity, arch)
        return evidence

    release.save_lifecycle = save_lifecycle


def main():
    commands = {
        'build': 'build', 'cpu': 'run_cpu', 'source': 'source_archive',
        'assemble': 'nr_submit', 'verify': 'nr_submit', 'finalize': 'nr_submit',
        'matrix': 'test_nr_submit', 'lifecycle': 'test_nr_submit',
    }
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(__doc__)
        print('Commands: ' + ', '.join(commands))
        return int(len(sys.argv) >= 2 and sys.argv[1] not in ('-h', '--help'))
    name = sys.argv[1]
    selected = commands[name]
    if name in ('build', 'cpu', 'source'):
        del sys.argv[1]
    recipe = component(selected)
    if selected == 'source_archive':
        return recipe.archive.main()
    if name == 'lifecycle':
        bind_lifecycle_retry(recipe)
    if name == 'finalize':
        bind_delivery_retry(recipe)
        import integrated_fixtures
        integrated_fixtures.bind_delivery(recipe)
    if name in ('matrix', 'lifecycle'):
        import integrated_fixtures
        return integrated_fixtures.run(recipe)
    return recipe.main()


if __name__ == '__main__':
    raise SystemExit(main())
