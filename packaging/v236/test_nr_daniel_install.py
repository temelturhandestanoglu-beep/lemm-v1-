#!/usr/bin/env python3
"""Run the unchanged x64 lifecycle fixture with an explicitly active Daniel NR profile.

The original binary-source fixture tests actual package PowerShell transactions.
Only its user-configuration callback is extended here: it now selects Daniel NR,
sets both saved engine profiles, and chooses Daniel FG before update or repair.
The original exact-byte protected-file assertions remain in force.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
BINARY_REVISION = 'e4725475d344b6f0af207fd017bb48e8b6f69158'
PROFILE = {
    'DlssNr': {
        'NrBackend': 'daniel', 'Enabled': 'true', 'ApplyAfterRR': 'auto',
        'PresentWithoutUpscaler': 'true', 'H024ProfileVersion': '1',
        'DanielEnabled': 'true', 'DanielApplyAfterRR': 'false',
        'DanielPresentWithoutUpscaler': 'true', 'DanielNrPasses': 'auto',
        'DanielNrQuality': 'fast', 'DanielNrStructure': 'auto', 'DanielNrTone': '2.000000',
        'MochiEnabled': 'false', 'MochiApplyAfterRR': 'false',
        'MochiPresentWithoutUpscaler': 'false',
    },
    'FrameGen': {'Enabled': 'true', 'External': 'true', 'FGNvngxReplacement': 'Daniel'},
}


def put_ini(data: bytes, section: str, key: str, value: str) -> bytes:
    """Set a single fixture INI key, retaining unrelated bytes and line endings."""
    nl = b'\r\n' if b'\r\n' in data else b'\n'
    pattern = rb'(?im)^\[' + re.escape(section.encode()) + rb'\][^\r\n]*\r?\n'
    sections = list(re.finditer(pattern, data))
    if not sections:
        return data + nl + b'[' + section.encode() + b']' + nl + key.encode() + b'=' + value.encode() + nl
    assert len(sections) == 1, 'Fixture must not contain duplicate sections'
    start = sections[0].end()
    following = re.search(rb'(?m)^\s*\[', data[start:])
    end = start + following.start() if following else len(data)
    body = data[start:end]
    key_pattern = rb'(?im)^([ \t]*' + re.escape(key.encode()) + rb'[ \t]*=[ \t]*)[^\r\n]*'
    body, count = re.subn(key_pattern, lambda match: match[1] + value.encode(), body)
    assert count <= 1, 'Fixture must not contain duplicate keys'
    if count == 0:
        if body and not body.endswith(b'\n'):
            body += nl
        body += key.encode() + b'=' + value.encode() + nl
    return data[:start] + body + data[end:]


def parse_ini(data: bytes) -> dict:
    sections, section = {}, None
    for line in data.decode('utf-8-sig').splitlines():
        line = line.strip()
        if not line or line.startswith((';', '#')):
            continue
        if line.startswith('[') and ']' in line:
            section = line[1:line.index(']')]
            sections.setdefault(section, {})
        elif '=' in line and section is not None:
            key, value = line.split('=', 1)
            sections[section][key.strip()] = re.split('[;#]', value, maxsplit=1)[0].strip()
    return sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('package', 'base', 'binary-source', 'previous-package', 'pwsh', 'out'):
        parser.add_argument('--' + option, type=lambda value: Path(value).resolve(), required=True)
    args = parser.parse_args()
    # Load the frozen binary recipe rather than pretending the new installer
    # source also produced binaries or the original CPU/native evidence.
    sys.path.insert(0, str(args.binary_source / 'packaging/v236'))
    import build
    import test_nr_companion_install as fixture

    require, sha, read = build.require, build.sha, build.read
    binary = build.frozen_source_snapshot(args.binary_source)
    source = build.frozen_source_snapshot(ROOT)
    require(binary['revision'] == BINARY_REVISION, 'Unexpected binary-source revision')
    info = read(args.package / 'BUILD-INFO.json')
    require(info['binary_source_revision'] == BINARY_REVISION
            and info['installer_source_revision'] == source['revision'],
            'The package must distinguish frozen binary and installer sources')
    require(not args.out.exists(), 'Use a fresh evidence directory')
    selected = []
    original_configure = fixture.configure

    def configure(game, protected):
        original_configure(game, protected)
        ini = game / 'OptiScaler.ini'
        original = ini.read_bytes()
        data = original
        for section, values in PROFILE.items():
            for key, value in values.items():
                data = put_ini(data, section, key, value)
        parsed = parse_ini(data)
        for section, values in PROFILE.items():
            require(all(parsed.get(section, {}).get(key) == value for key, value in values.items()),
                    'The fixture failed to select the intended Daniel profile')
        fixture.write_user(game, protected, 'OptiScaler.ini', data)
        require(sha(ini) == protected['OptiScaler.ini'], 'Selected profile is not protected')
        record = dict(scenario=game.parent.name,
                      before_configuration_sha256=hashlib.sha256(original).hexdigest(),
                      protected_ini_sha256=sha(ini), profile=PROFILE,
                      model_path=parsed['DanielMFG']['DataPath'],
                      runtime_path=parsed['DanielMFG']['RuntimePath'])
        selected.append(record)
        # Keep the actual configured INI as fixture evidence. It contains only
        # generated paths and synthetic settings, no user model or runtime.
        (args.out / ('configured-' + game.parent.name + '.ini')).write_bytes(data)

    fixture.configure = configure
    fixture.run_tests(args)
    require({row['scenario'] for row in selected} == {'fresh', 'same-version'}
            and len(selected) == 2, 'Both repair and migration must select Daniel NR')
    require(build.same_json(build.identity.source_snapshot(ROOT), source)
            and build.same_json(build.identity.source_snapshot(args.binary_source), binary),
            'Fixture sources changed during execution')
    report = read(args.out / 'results.json')
    require(report['passed'] is True and len(report['commands']) == 9
            and report['checks']['protected_user_files_unchanged'] is True,
            'The unchanged lifecycle engine did not complete all nine commands')
    helpers = [Path(build.__file__), Path(fixture.__file__),
               Path(fixture.matrix.__file__), Path(fixture.fixtures.__file__)]
    proof = dict(schema=1, passed=True, scope='Active Daniel NR and Daniel FG settings retained through actual x64 package transactions',
                 binary_source_revision=BINARY_REVISION, installer_source_revision=source['revision'],
                 fixture_sha256=sha(Path(__file__)), results_sha256=sha(args.out / 'results.json'),
                 package_identity=report['package_identity'], configured_profiles=selected,
                 helper_source_revision=BINARY_REVISION,
                 helper_sha256={path.relative_to(args.binary_source).as_posix(): sha(path) for path in helpers},
                 exact_byte_protection=True, powershell_executed=True,
                 windows_executed=report['windows_executed'], game_executed=False, gpu_executed=False)
    build.write(args.out / 'daniel-selection.json', proof)
    print(json.dumps(dict(passed=True, results=str(args.out / 'results.json'),
                          daniel_proof_sha256=sha(args.out / 'daniel-selection.json'))))


if __name__ == '__main__':
    main()
