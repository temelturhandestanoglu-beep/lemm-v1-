"""Collect exact native outputs and complete text evidence, including failed builds."""
from __future__ import annotations

import argparse
import gzip
import io
import json
from pathlib import Path
import struct
import tarfile

from common import (BINARIES, checked_bytes, redact_text, regular_file, require,
                    sanitize_json, sha, write_json)
from transfer import MAX_BYTES

TEXT_SUFFIXES = {'.json', '.log', '.txt', '.md', '.sh', '.ps1', '.csv', '.xml', '.yaml', '.yml',
                '.exit', '.out', '.err', '.stdout', '.stderr'}
MAX_TEXT_FILE = 32 * 1024 * 1024
MAX_TEXT_TOTAL = 256 * 1024 * 1024


def json_bytes(value):
    return (json.dumps(sanitize_json(value), ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def make_archive(members):
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode='wb', compresslevel=6, mtime=0, filename='') as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as archive:
            for name, data in sorted(members.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), 0o644, 0
                archive.addfile(info, io.BytesIO(data))
    return output.getvalue()


def native_output(root, role, product_revision):
    filename, architecture = BINARIES[role]
    directory = root / 'build' / role
    receipt = json.loads(regular_file(directory, 'build-result.json').read_text())
    require(receipt.get('passed') is True and receipt.get('source_matches_revision') is True and
            receipt.get('source_unchanged') is True and receipt.get('source_revision') == product_revision,
            'Native output receipt is not accepted: ' + role)
    raw = checked_bytes(regular_file(directory, filename).read_bytes(), receipt, role)
    require(len(raw) >= 64 and raw[:2] == b'MZ', 'Native output is not PE: ' + role)
    offset = struct.unpack_from('<I', raw, 60)[0]
    require(offset <= len(raw) - 6 and raw[offset:offset + 4] == b'PE\0\0' and
            struct.unpack_from('<H', raw, offset + 4)[0] == (0x8664 if architecture == 'x64' else 0x14c),
            'Native output architecture differs: ' + role)
    return raw, dict(path='binaries/' + role + '/' + filename, architecture=architecture,
                     bytes=len(raw), sha256=sha(raw))


def collect(root, spec):
    root = Path(root).absolute()
    require(not root.is_symlink(), 'Build root is linked')
    root.mkdir(parents=True, exist_ok=True)
    delivery = root / 'delivery'
    require(not delivery.exists() and not delivery.is_symlink(), 'Collection output already exists')
    delivery.mkdir()
    errors, members, binaries, evidence = [], {}, {}, []
    status_file = root / 'status.json'
    if status_file.is_file() and not status_file.is_symlink():
        try:
            status = json.loads(status_file.read_text())
        except (ValueError, OSError) as error:
            status = {'passed': False, 'error': 'Invalid build status: ' + str(error)}
    else:
        status = {'passed': False, 'error': 'Build did not produce a status record'}
    for role in BINARIES:
        if not (root / 'build' / role / 'build-result.json').exists():
            continue
        try:
            raw, record = native_output(root, role, spec['product']['revision'])
            binaries[role] = record
            members[record['path']] = raw
        except (ValueError, OSError, KeyError, struct.error) as error:
            errors.append(redact_text(type(error).__name__ + ': ' + str(error)))
    candidates = list(root.glob('*.json'))
    for directory in ('phases', 'build', 'package-sources'):
        base = root / directory
        if base.is_dir() and not base.is_symlink():
            candidates.extend(path for path in base.rglob('*') if path.suffix.lower() in TEXT_SUFFIXES)
    for name in ('support/tools-result.json', 'support/sm5/receipt.json'):
        if (root / name).is_file():
            candidates.append(root / name)
    bootstrap = root / 'support/tools/bootstrap-evidence'
    if bootstrap.is_dir() and not bootstrap.is_symlink():
        candidates.extend(bootstrap.glob('*.json'))
    text_bytes = 0
    for path in sorted(set(candidates)):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        try:
            path = regular_file(root, relative)
            require(path.stat().st_size <= MAX_TEXT_FILE, 'Text evidence exceeds per-file bound: ' + relative)
            original = path.read_bytes()
            text_bytes += len(original)
            require(text_bytes <= MAX_TEXT_TOTAL, 'Text evidence exceeds total bound')
            if path.suffix.lower() == '.json':
                try:
                    value = json.loads(original)
                    cleaned = sanitize_json(value)
                    # Hash-bound source manifests/receipts retain their original bytes.
                    raw = original if cleaned == value else json_bytes(cleaned)
                except (ValueError, UnicodeError):
                    raw = redact_text(original.decode('utf-8', errors='replace')).encode()
            else:
                raw = redact_text(original.decode('utf-8', errors='replace')).encode()
            name = 'evidence/' + relative
            members[name] = raw
            evidence.append(dict(path=name, original_bytes=len(original), original_sha256=sha(original),
                                 bytes=len(raw), sha256=sha(raw), normalized_or_redacted=raw != original))
        except (ValueError, OSError) as error:
            errors.append(redact_text(type(error).__name__ + ': ' + str(error)))
    accepted = bool(status.get('passed') is True and len(binaries) == len(BINARIES) and not errors)
    summary = dict(schema=1, product_revision=spec['product']['revision'],
                   product_version=spec['product_version'], passed=accepted,
                   build_passed=status.get('passed') is True, collection_errors=errors,
                   status=status, native_binaries=binaries, evidence_files=len(evidence),
                   expected_cpu_groups=spec['expected_cpu_groups'],
                   physical_gpu_executed=False, game_executed=False,
                   final_installer_matrix_executed=False)
    members['evidence-inventory.json'] = json_bytes(evidence)
    members['source-specification.json'] = json_bytes(spec)
    members['summary.json'] = json_bytes(summary)
    archive = make_archive(members)
    if len(archive) > MAX_BYTES:
        # A small failure record remains recoverable even when unexpected logs exceed the bound.
        summary.update(passed=False, native_binaries={}, evidence_files=0,
                       collection_errors=errors + ['Archive exceeded 64 MiB; only failure summary retained'])
        archive = make_archive({'summary.json': json_bytes(summary),
                                'source-specification.json': json_bytes(spec)})
    require(0 < len(archive) <= MAX_BYTES, 'Failure summary exceeds transfer bound')
    (delivery / 'build-output.tar.gz').write_bytes(archive)
    summary['archive'] = {'bytes': len(archive), 'sha256': sha(archive)}
    write_json(delivery / 'summary.json', summary)
    print('LEMMYLEVNI_COLLECTION ' + json.dumps(summary, sort_keys=True), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--spec', type=Path, default=Path(__file__).resolve().parent / 'source.json')
    args = parser.parse_args()
    collect(args.root, json.loads(args.spec.read_text()))


if __name__ == '__main__':
    main()
