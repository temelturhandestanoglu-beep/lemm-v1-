#!/usr/bin/env python3
"""The 1.1 Mochi base profile. Historical release profiles remain immutable."""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
VERSION, RELEASE_BUILD = '1.1', 'base-r4'
RESOURCE = Path('OptiScaler/resource.h')


def load(name, path, **bindings):
    spec = importlib.util.spec_from_file_location('v110_' + name, path)
    module = importlib.util.module_from_spec(spec)
    vars(module).update(bindings)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


header = load('header', HERE.parent / 'v236/release_identity.py')


def require_release_header(path, snapshot=None):
    return header.require_release_header(path, snapshot, version=VERSION, release_build=RELEASE_BUILD)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('cpu', 'source', 'build'):
        raise SystemExit('Use recipe.py cpu|source|build [options]')
    command = sys.argv.pop(1)
    if command == 'build':
        return load('build', HERE / 'build.py').main()
    profile = sys.modules[__name__]
    name = {'cpu': 'run_cpu', 'source': 'source_archive'}[command]
    module = load(name, HERE.parent / 'v236' / (name + '.py'), release=profile)
    return module.archive.main() if command == 'source' else module.main()


if __name__ == '__main__':
    raise SystemExit(main())
