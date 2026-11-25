#!/usr/bin/env python3
"""Build, verify and deliver the full Lemmylevni 2.3.8.2 NR edition."""

import importlib.util
from pathlib import Path
import sys


SHARED = Path(__file__).resolve().parents[1] / 'v236'
VERSION, RELEASE_BUILD = '2.3.8.2', 'final'
INSTALLER_VALIDATION = 'packaging/v2382/recipe.py'
COMPANION_DOCS = 'docs/releases/2.3.8.2'
EXTRA_PAYLOAD = {'Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt': dict(
    source='OptiScaler/library/fsr31/LICENSE-DX11.txt',
    sha256='5181f1d14a6319dd5661dc032c381a7354513412b690d0692fb612417608a208')}
STATIC_LIBRARY_SHA256 = {
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64.lib':
        '63d03205750fdddff58770e2da8581823a848d93648e1b38738f6a827e6650b9',
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64d.lib':
        'fa57595eaa9e1cf248043c1b8abbd4d2d3dfb7fd964ca2dc1dbdf000036d96db',
}
UPGRADE_VERSION = '2.3.8.1'
UPGRADE_PACKAGE_IDENTITY = dict(
    source_revision='b3327ed3adf1a177d1e7f2fe4b363a048979b1f5',
    source_manifest_sha256='29846929118affebf3cb67f14c7f48d88f383a286900a0af7bf428ac411fb82d',
    manifest_sha256='4b7468b0cd59e9df5c7f1fcd7a1c354a2273935ab3715d7210b1a11c937d9a8d',
    critical_sha256='d7cd4bafffdd5a51a2ad983be7a8ad00ff145d2143b0de9bdd2bfe53713bdf5e',
    file_inventory_sha256='2408395bea956153a51da9e0b0a471b4d555070f4af16492df1d77f630554b74',
    files=1961,
    bytes=859622877,
)
UPGRADE_INSTALLER_REVISION = UPGRADE_PACKAGE_IDENTITY['source_revision']

# Historical validation helpers import their original sibling fixtures by name.
# Version-specific modules below are loaded separately and keep private globals.
sys.path.append(str(SHARED))
sys.path.append(str(Path(__file__).resolve().parents[1] / 'v238'))


def load(name, **bindings):
    spec = importlib.util.spec_from_file_location(f'v2382_recipe_{name}', SHARED / f'{name}.py')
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
    import nr_export_contract

    nr_export_contract.bind(builder)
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
    raise ValueError('Unknown 2.3.8.2 recipe component: ' + name)


def bind_lifecycle_retry(engine):
    import settings_retry

    inherited = engine.lifecycle

    def lifecycle(args):
        inherited(args)
        settings_retry.run(args, engine)

    engine.lifecycle = lifecycle


def bind_delivery_retry(release):
    import settings_retry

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
