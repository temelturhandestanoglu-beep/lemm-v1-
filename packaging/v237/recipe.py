#!/usr/bin/env python3
"""Build, verify and deliver the full Lemmylevni 2.3.7 NR edition."""

import importlib.util
from pathlib import Path
import sys


SHARED = Path(__file__).resolve().parents[1] / 'v236'
VERSION, RELEASE_BUILD = '2.3.7', 'final'
INSTALLER_VALIDATION = 'packaging/v237/recipe.py'
COMPANION_DOCS = 'docs/releases/2.3.7'
EXTRA_PAYLOAD = {'Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt': dict(
    source='OptiScaler/library/fsr31/LICENSE-DX11.txt',
    sha256='5181f1d14a6319dd5661dc032c381a7354513412b690d0692fb612417608a208')}
STATIC_LIBRARY_SHA256 = {
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64.lib':
        '63d03205750fdddff58770e2da8581823a848d93648e1b38738f6a827e6650b9',
    'OptiScaler/library/fsr31/ffx_backend_dx11_x64d.lib':
        'fa57595eaa9e1cf248043c1b8abbd4d2d3dfb7fd964ca2dc1dbdf000036d96db',
}
UPGRADE_PACKAGE_IDENTITY = dict(
    source_revision='95356098ea943304d35ffa440c8f32922788dfd9',
    source_manifest_sha256='68aa98303a283c06d6d0e463b5ce6345b0d75aeecd2764ddc315fdd4bf2b3d98',
    manifest_sha256='77ca50745547db562a2e1c58443d0b5cc52d81184e369b81be4491eb713f43fb',
    critical_sha256='607af1cc636fa2d5fe0a196c37a806bb0401199dfa0553670fc3e41c3d20764c',
    file_inventory_sha256='3256f9857167f82f53de69f9af5db32605848774bc8118b4650ee0d717782125',
    files=2331, bytes=899182661)
UPGRADE_INSTALLER_REVISION = '95356098ea943304d35ffa440c8f32922788dfd9'

# Historical validation helpers import their original sibling fixtures by name.
# Version-specific modules below are loaded separately and keep private globals.
sys.path.append(str(SHARED))


def load(name, **bindings):
    spec = importlib.util.spec_from_file_location(f'v237_recipe_{name}', SHARED / f'{name}.py')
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
    if name == 'build':
        return builder
    installer = load('test_install', builder=builder)
    finalizer = load('finalize', builder=builder, installer=installer)
    companion = load('nr_companion', finalizer=finalizer)
    release = load('nr_submit', companion=companion)
    if name == 'nr_submit':
        return release
    if name == 'test_nr_submit':
        return load(name, release=release)
    raise ValueError('Unknown 2.3.7 recipe component: ' + name)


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
    return recipe.main()


if __name__ == '__main__':
    raise SystemExit(main())
