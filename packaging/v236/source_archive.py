#!/usr/bin/env python3
"""Create a readable 2.3.6 source ZIP with genuine Git history and offline restore."""
import importlib.util
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


release = globals().get('release') or load('release236_archive_identity', HERE / 'release_identity.py')
archive = load('release236_archive_contracts', HERE.parent / 'v231/source_archive.py')
previous_label = archive.VERSION + '-' + archive.RELEASE_BUILD
archive.release = release
archive.VERSION, archive.RELEASE_BUILD = release.VERSION, release.RELEASE_BUILD
archive.PREFIX = f'Lemmylevni-{release.VERSION}-{release.RELEASE_BUILD}-Kaynak'
archive.README = archive.README.replace(previous_label, release.VERSION + '-' + release.RELEASE_BUILD)
archive.ZIP_TIME = (2026, 11, 23, 0, 0, 0)
archive.__doc__ = __doc__.replace('2.3.6', release.VERSION)
source_archive = archive.source_archive


if __name__ == '__main__':
    archive.main()
