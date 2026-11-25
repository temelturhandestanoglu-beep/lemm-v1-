#!/usr/bin/env python3
"""Build, verify and deliver the full Lemmylevni 2.3.8.3 NR edition."""

import importlib.util
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / 'v236'
VERSION, RELEASE_BUILD = '2.3.8.3', 'final'
INSTALLER_VALIDATION = 'packaging/v2383/recipe.py'
COMPANION_DOCS = 'docs/releases/2.3.8.3'
EXTRA_PAYLOAD = {'Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt': dict(
    source='OptiScaler/library/fsr31/LICENSE-DX11.txt',
    sha256='5181f1d14a6319dd5661dc032c381a7354513412b690d0692fb612417608a208')}
STATIC_LIBRARY_SHA256 = {
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64.lib':
        '63d03205750fdddff58770e2da8581823a848d93648e1b38738f6a827e6650b9',
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64d.lib':
        'fa57595eaa9e1cf248043c1b8abbd4d2d3dfb7fd964ca2dc1dbdf000036d96db',
}
UPGRADE_VERSION = '2.3.8.2'
UPGRADE_PACKAGE_IDENTITY = dict(
    source_revision='0971c53f3e23ab6bd5cbc286b2601902d38264e5',
    source_manifest_sha256='df3a0a76af112d11c171c9c685e52bbfd2343754235e6678981e7496bcd0c496',
    manifest_sha256='5c615794532b163b8d79d0faea68aad08442ff7de842ce4c9ad534fe54f0d59e',
    critical_sha256='55fc979f522b2b3c852c4ddf39c19268f885ad581cdb0181e26e767884e26e2f',
    file_inventory_sha256='6321539d8b1cb7b659b3e681a3d224c8c6d8e66a1bc151c1b62ad3c874c3ef23',
    files=1961,
    bytes=859768099,
)
UPGRADE_INSTALLER_REVISION = UPGRADE_PACKAGE_IDENTITY['source_revision']

# Historical validation helpers import their original sibling fixtures by name.
# Version-specific modules below are loaded separately and keep private globals.
sys.path.append(str(HERE.parent / 'v2382'))
sys.path.append(str(SHARED))
sys.path.append(str(HERE.parent / 'v238'))


def load(name, *, directory=SHARED, **bindings):
    spec = importlib.util.spec_from_file_location(f'v2383_recipe_{name}', directory / f'{name}.py')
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
    raise ValueError('Unknown 2.3.8.3 recipe component: ' + name)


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
