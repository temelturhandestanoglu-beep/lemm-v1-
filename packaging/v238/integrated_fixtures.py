"""Supply the real, nonexecuted vendor host to the integrated installer test processes."""

import argparse
import configparser
import hashlib
import os
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch


HOST_SHA256 = '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
HOST_BYTES = 15724544
CHILD_HOST = 'LEMMYLEVNI_MATRIX_FIXTURE_HOST'
HOST_RELATIVE = 'Danielblnc/NeuralHub/runtime/v0.10.0-pre.1/neuralhub_host.dll'
PRIVATE_RUNTIME = 'OptiScaler/PrivateNeuralHub/runtime/neuralhub_host.dll'
MANAGED_NR = re.compile(
    r'(?:lemmylevni-h024-history/(?:transaction-[a-f0-9]{32}/(?:rollback|before|original)|'
    r'recovered-[a-f0-9]{32}|generation-[a-f0-9]{32}/(?:before|original))/)?'
    r'(?:OptiScaler64/)?OptiScaler/DanielMFG/lemmylevni-data/nvngx_dlssnr\.dll'
)


def verified_host(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != HOST_BYTES:
        raise ValueError('Expected the original v0.10.0-pre.1 host fixture')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != HOST_SHA256:
        raise ValueError('Incorrect v0.10.0-pre.1 host fixture SHA-256')
    return data


def matrix_fixture(module, host):
    # The nested historical case writes its explicit RuntimePath inline. Replace
    # only that synthetic host input. All original preservation assertions remain.
    source = Path(module.__file__).read_text(encoding='utf-8')
    source_before = "write_user_file(custom_runtime+'/neuralhub_host.dll',('USER CUSTOM HOST '+phase).encode()+b'\\x00')"
    if source.count(source_before) != 1:
        raise ValueError('Historical matrix explicit-host fixture changed')
    source = source.replace(source_before, "write_user_file(custom_runtime+'/neuralhub_host.dll',verified_host_input)")
    module.verified_host_input = host
    exec(compile(source, module.__file__, 'exec'), vars(module))
    return module


def assert_protected(fixture, game, protected):
    for rel, expected in protected.items():
        path = game / rel
        fixture.build.require(path.is_file() and fixture.build.sha(path) == expected, 'Protected file changed: ' + rel)
    allowed_hashes = {fixture.MODEL_SHA}
    allowed_hashes.update(digest for name, digest in protected.items()
                          if Path(name).name in ('nr-original.bin', 'nr-before-update.bin'))
    for path in game.rglob('*'):
        if not path.is_file():
            continue
        if path.name.casefold() != fixture.MODEL.name.casefold():
            if path.stat().st_size != fixture.MODEL_SIZE or fixture.build.sha(path) != fixture.MODEL_SHA:
                continue
        relative = path.relative_to(game).as_posix()
        fixture.build.require(MANAGED_NR.fullmatch(relative) is not None,
                              'Unexpected NR model outside the managed installation or history: ' + relative)
        index = configparser.ConfigParser(interpolation=None)
        index.read(path.parent / 'index.ini', encoding='utf-16')
        digest = fixture.build.sha(path)
        fixture.build.require(digest in allowed_hashes and index.get('nr','File') == path.name
                              and index.get('nr','Sha256').lower() == digest,
                              'Installed NR model does not match its source and indexed SHA-256: ' + relative)


def run(engine):
    if '-h' in sys.argv or '--help' in sys.argv:
        print('Integrated test input: --verified-host-fixture PATH (exact, nonexecuted v0.10.0-pre.1 host)')
        return engine.main()
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument('--verified-host-fixture', type=Path)
    known, remaining = parser.parse_known_args(sys.argv[1:])
    path = known.verified_host_fixture
    if path is None and remaining[0] == 'matrix' and '--cases' in remaining and os.environ.get(CHILD_HOST):
        path = Path(os.environ[CHILD_HOST])
    if path is None:
        parser.error('--verified-host-fixture is required for the integrated matrix and lifecycle')
    host = verified_host(path)
    out_parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    out_parser.add_argument('--out', type=Path, required=True)
    output = out_parser.parse_known_args(remaining)[0].out.resolve()
    inherited_load = engine.installer.load
    inherited_configure = engine.fixture.configure

    def load(name, file):
        module = inherited_load(name, file)
        return matrix_fixture(module, host) if name == 'nr_submit_matrix_cases' else module

    def configure(game, protected):
        inherited_configure(game, protected)
        engine.fixture.write_user(game, protected, PRIVATE_RUNTIME, host)

    def protected_files(game, protected):
        assert_protected(engine.fixture, game, protected)

    with tempfile.TemporaryDirectory(prefix='v238-verified-runtime-', dir=output.parent) as temporary:
        location = Path(temporary) / HOST_RELATIVE
        location.parent.mkdir(parents=True)
        location.write_bytes(host)
        environment = {'LOCALAPPDATA': temporary, CHILD_HOST: str(location)}
        with patch.dict(os.environ, environment), patch.object(sys, 'argv', [sys.argv[0], *remaining]), \
                patch.object(engine.installer, 'load', load), patch.object(engine.fixture, 'configure', configure), \
                patch.object(engine.fixture, 'assert_protected', protected_files):
            result = engine.main()
        verified_host(location)
    engine.write(output / 'verified-host-fixture.json', dict(
        host_bytes=HOST_BYTES, host_sha256=HOST_SHA256, host_executed=False,
        adapter_sha256=engine.sha(Path(__file__)), results_sha256=engine.sha(output / 'results.json')))
    return result


def bind_delivery(release):
    def bind(save):
        def save_evidence(source, target, identity, layer, *args):
            filename = 'verified-host-fixture.json'
            path = source / filename
            expected = dict(host_bytes=HOST_BYTES, host_sha256=HOST_SHA256, host_executed=False,
                            adapter_sha256=layer.snapshot['files']['packaging/v238/integrated_fixtures.py'],
                            results_sha256=release.sha(source / 'results.json'))
            release.require(path.is_file() and not path.is_symlink() and
                            release.builder.same_json(release.read(path), expected),
                            'Verified-host fixture evidence differs from the frozen source and test results')
            evidence = save(source, target, identity, layer, *args)
            release.write(target / filename, expected)
            evidence['verified_host_fixture'] = expected
            return evidence
        return save_evidence

    release.save_matrix = bind(release.save_matrix)
    release.save_lifecycle = bind(release.save_lifecycle)
