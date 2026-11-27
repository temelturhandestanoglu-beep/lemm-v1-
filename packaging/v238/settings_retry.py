"""Verify Daniel preferences through upgrade, same-package retry and rollback."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


FIXTURE = 'packaging/v238/settings_retry.py'
EVIDENCE = 'settings-retry'
PASSES = 'DanielNrPasses'
FAST = {'DanielNrFastEnabled': 'false', 'DanielNrFastStrength': '2.3'}
PRIVATE = 'OptiScaler/PrivateNeuralHub'
PRESET = '1d767b534187188f78467ff5319aa276fbe8e338218a4cade77f8ea4b88c8798'
# Pins for the deterministic synthetic PE and user data. The two ancillary
# INIs are the pinned 2.3.7 installed files plus the inherited fixture marker.
GAME_SHA256 = {
    'x64': 'cb7d1f0ac42764d4c775a2527db48bec94f0c85fdc01a47591cad9121fbfc850',
    'x86': 'cee685356752abc4288d376d03465e30be7d82a70751425d703b415971e34d53',
}
USER_SHA256 = {
    'DanielMFG/data/fg-original.bin': '16d4e3c81c02faa1d54d8c2ad0376eba12fe3ed6439677ad726ec4ad50089921',
    'DanielMFG/data/nr-original.bin': '8c7f68fdd32db230ba79e8008ebb53fd394cb9f0b6e8e1d06425d2e883c5aa01',
    'DanielMFG/data/index.ini': '0e7366f26d239589eaf01697803e26858cc180bdc6f5e3ae7f0f2823ac58472b',
    'DanielMFG/store/settings.ini': '82b2593cd5b70c2757930be8896d67e161b95b6fd0f0fa62d9a1e79fc26e4973',
    f'{PRIVATE}/data/fg-before-update.bin': 'dbd6952debb6fa5c97e707ae139fe45367bfd2068e74548e22add01550398ca0',
    f'{PRIVATE}/data/nr-before-update.bin': '8c74dad98dd4ea870bcd2af99e2544dbf91e1b1c67961efd20bfba9bdb7fe8d2',
    f'{PRIVATE}/data/index.ini': '97748783aaf5702d5bb4a3ee0c3f54a177cba97cd753cb3c311e3c86600cdf2e',
    f'{PRIVATE}/runtime/neuralhub_host.dll': '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89',
    'dlssnr-amd.ini': '4d7daebbe65551a74c6cb30bea2a4bd3aa374f122c1bdb31c543fe0af89f6daf',
    'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini':
        '481572483cd93f94cc33395f6d28d0fe69d8457b27874da9285018c35463e172',
    'RTXMFG-Universal.json': PRESET,
    'OptiScaler/plugins/RTXMFG-Universal.json': PRESET,
}


def runtime_prefix(arch):
    return 'OptiScaler64/' if arch == 'x86' else ''


def phases(release, identity):
    previous = release.PREVIOUS_IDENTITY
    return (
        ('install-previous', previous, release.PREVIOUS_PRODUCT_VERSION, 'legacy.ini'),
        ('upgrade', identity, release.builder.VERSION, 'legacy.ini'),
        ('retry', identity, release.builder.VERSION, 'saved.ini'),
        ('rollback', previous, release.PREVIOUS_PRODUCT_VERSION, 'saved.ini'),
    )


def expected_profile(profile, game, prefix):
    private = game / prefix / PRIVATE
    return {**profile, 'DlssNr': {**profile['DlssNr'], PASSES: '3'},
            'DanielMFG': {'DataPath': str(private / 'data'), 'RuntimePath': str(private / 'runtime')}}


def set_profile(data, values, put_ini):
    for section, keys in values.items():
        for key, value in keys.items():
            data = put_ini(data, section, key, value)
    return data


def input_binding(release, layer, identity):
    return dict(package_identity=identity, standard_package_identity=layer.standard_identity,
                previous_package_identity=release.PREVIOUS_IDENTITY)


def verify_report(source, lifecycle, release, layer, identity, arch):
    from test_nr_daniel_install import PROFILE, parse_ini, put_ini

    require = release.require
    require(not source.is_symlink() and (source / 'results.json').is_file()
            and not (source / 'results.json').is_symlink(), 'Missing settings retry report')
    report = release.read(source / 'results.json')
    normal = release.read(lifecycle)
    inputs = input_binding(release, layer, identity)
    require(report.get('schema') == 1 and report.get('passed') is True and report.get('arch') == arch
            and report.get('source_revision') == layer.snapshot['revision']
            and report.get('fixture_sha256') == layer.snapshot['files'][FIXTURE] == release.sha(Path(__file__))
            and report.get('lifecycle_sha256') == release.sha(lifecycle)
            and all(report.get(key) == normal.get(key) == value for key, value in inputs.items())
            and report.get('input_immutable') is normal.get('input_immutable') is True
            and normal.get('passed') is True and normal.get('arch') == arch
            and normal.get('source_revision') == layer.snapshot['revision']
            and report.get('powershell_executed') is normal.get('powershell_executed') is True
            and report.get('windows_executed') is normal.get('windows_executed')
            and all(report.get(field) is False for field in ('game_executed', 'gpu_executed', 'neuralhub_executed')),
            'Settings retry report differs from lifecycle inputs or execution scope')

    profiles = {}
    for name in ('legacy.ini', 'saved.ini'):
        path = source / name
        require(path.is_file() and not path.is_symlink(), 'Missing settings retry profile')
        profiles[name] = path.read_bytes()
    legacy = profiles['legacy.ini']
    game = Path(report['fixture_game'])
    prefix = runtime_prefix(arch)
    require(game.is_absolute() and game.name == 'Game with spaces' and game.parent.name.startswith('nr-v238-retry-')
            and '..' not in game.parts, 'Settings retry Daniel profile fixture path differs')
    values = expected_profile(PROFILE, game, prefix)
    parsed = parse_ini(legacy)
    require(all(parsed.get(section, {}).get(key) == value for section, keys in values.items()
                for key, value in keys.items()) and set_profile(legacy, values, put_ini) == legacy,
            'Settings retry active Daniel profile differs')
    require(not {key.casefold() for key in FAST} & {key.casefold() for key in parsed['DlssNr']}
            and profiles['saved.ini'] == set_profile(legacy, {'DlssNr': FAST}, put_ini),
            'Settings retry Daniel preferences differ')
    profile_hashes = {name: release.digest(data) for name, data in profiles.items()}

    expected = phases(release, identity)
    rows = report.get('phases', [])
    require(len(rows) == len(expected), 'Settings retry phase count differs')
    relative = prefix + 'OptiScaler.ini'
    protected = {'Game.exe': GAME_SHA256[arch], **{prefix + path: digest for path, digest in USER_SHA256.items()}}
    for row, (phase, package, version, profile) in zip(rows, expected):
        require(row.get('phase') == phase and row.get('version') == version
                and row.get('source_revision') == package['source_revision']
                and row.get('seal') == package['critical_sha256']
                and type(row.get('exit_code')) is int and row['exit_code'] == 0,
                'Settings retry phase differs: ' + phase)
        require(row.get('protected_sha256') == {**protected, relative: profile_hashes[profile]},
                'Settings retry protected bytes differ: ' + phase)
        name = phase + '.log'
        require(row.get('path') == name and release.companion.file_matches(source / name, row),
                'Settings retry log differs: ' + name)
    return report


def save_evidence(source, target, release, layer, identity, arch):
    retry = source / EVIDENCE
    report = verify_report(retry, source / 'results.json', release, layer, identity, arch)
    output = target / EVIDENCE
    output.mkdir()
    for name in ('results.json', 'legacy.ini', 'saved.ini', *(row['path'] for row in report['phases'])):
        shutil.copyfile(retry / name, output / name)
    copied = verify_report(output, target / 'results.json', release, layer, identity, arch)
    return dict(commands=len(copied['phases']), results_sha256=release.sha(output / 'results.json'))


def verify_inputs(args, release):
    layer = release.open_layer(args.standard)
    identity = release.verify_tree(args.package, layer)
    previous = release.verify_previous(args.previous)
    return layer, dict(package_identity=identity, standard_package_identity=layer.standard_identity,
                       previous_package_identity=previous)


def run(args, engine):
    release, fixture = engine.release, engine.fixture
    lifecycle = args.out / 'results.json'
    inherited = release.read(lifecycle)
    layer, identities = verify_inputs(args, release)
    identity = identities['package_identity']
    release.require(inherited.get('input_immutable') is True
                    and inherited['source_revision'] == layer.snapshot['revision']
                    and all(inherited.get(key) == value for key, value in identities.items()),
                    'Settings retry inputs differ from the validated normal lifecycle')
    output = args.out / EVIDENCE
    output.mkdir()
    prefix = runtime_prefix(args.arch)
    profile_path = 'OptiScaler.ini'
    current_core = args.package / 'opennr/OptiScaler.dll'
    previous_core = args.previous / 'opennr/OptiScaler.dll'
    rows = []

    with tempfile.TemporaryDirectory(prefix='nr-v238-retry-', dir=args.out.parent) as temporary:
        workspace = Path(temporary)
        game = workspace / 'Game with spaces'
        game.mkdir()
        runtime = game / prefix
        core = game / ('OptiScaler64/OptiScaler.dll' if prefix else 'version.dll')
        protected = {}
        imports, machine = (['d3d9.dll'], 0x14C) if prefix else (['vulkan-1.dll', 'version.dll'], 0x8664)
        fixture.write_user(game, protected, 'Game.exe', fixture.fixtures.pe_bytes(imports, machine))
        fixture.add_models(game, protected, prefix + 'DanielMFG/data', 'original')
        fixture.write_user(game, protected, prefix + 'DanielMFG/store/settings.ini', b'[Overlay]\r\nToggleKey=255\r\n')
        staging = workspace / 'temp'
        staging.mkdir()
        env = dict(os.environ, TEMP=str(staging), TMP=str(staging), TMPDIR=str(staging),
                   POWERSHELL_TELEMETRY_OPTOUT='1', POWERSHELL_UPDATECHECK='Off',
                   DOTNET_GCHeapHardLimit='0x20000000')

        def write_profile(values, evidence):
            path = runtime / profile_path
            settings = set_profile(path.read_bytes(), values, engine.put_ini)
            fixture.write_user(game, protected, prefix + profile_path, settings)
            (output / evidence).write_bytes(settings)

        for phase, package_identity, version, profile in phases(release, identity):
            is_previous = phase == 'install-previous'
            package = args.previous if is_previous else args.package
            action, mode = ('rollback' if phase == 'rollback' else 'install'), ('mfg' if is_previous else 'auto')
            log = output / (phase + '.log')
            with log.open('xb') as stream:
                result = subprocess.run([str(args.pwsh), '-NoProfile', '-NonInteractive',
                    '-File', str(package / 'installer/h024/install.ps1'), '-Target', str(game / 'Game.exe'),
                    '-Action', action, '-Mode', mode], env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
            release.require(result.returncode == 0, f'Settings {phase} failed; see {log}')
            state = release.read(game / 'lemmylevni-h024-history/state.json')
            assets = release.read(runtime / 'OptiScaler/h024-assets.json')
            expected_core = previous_core if package_identity == release.PREVIOUS_IDENTITY else current_core
            release.require(state['status'] == 'installed'
                            and state['packageHash'] == assets['package_sha256'] == package_identity['critical_sha256']
                            and assets['source_revision'] == package_identity['source_revision']
                            and assets['product_version'] == version and release.sha(core) == release.sha(expected_core),
                            'Wrong installed source, version or seal after settings ' + phase)
            fixture.assert_protected(game, protected)
            if is_previous:
                configured = {}
                fixture.configure(runtime, configured)
                protected.update({prefix + name: digest for name, digest in configured.items()})
                write_profile(expected_profile(engine.PROFILE, game, prefix), profile)
            rows.append(dict(phase=phase, version=assets['product_version'], source_revision=assets['source_revision'],
                             seal=assets['package_sha256'], exit_code=result.returncode, path=log.name,
                             bytes=log.stat().st_size, sha256=release.sha(log), protected_sha256=dict(protected)))
            if phase == 'upgrade':
                write_profile({'DlssNr': FAST}, 'saved.ini')
            print('Settings ' + phase + ' passed', flush=True)

    after, after_identities = verify_inputs(args, release)
    release.require(after.snapshot == layer.snapshot and after_identities == identities,
                    'Settings retry source or package inputs changed')
    release.write(output / 'results.json', dict(schema=1, passed=True, arch=args.arch,
        source_revision=layer.snapshot['revision'], fixture_sha256=release.sha(Path(__file__)),
        lifecycle_sha256=release.sha(lifecycle), powershell_executed=True, windows_executed=os.name == 'nt',
        game_executed=False, gpu_executed=False, neuralhub_executed=False, fixture_game=str(game),
        input_immutable=True, phases=rows, **identities))
    verify_report(output, lifecycle, release, layer, identity, args.arch)
