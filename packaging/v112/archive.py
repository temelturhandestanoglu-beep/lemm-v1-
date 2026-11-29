#!/usr/bin/env python3
"""Write a sealed directory and optional external evidence directly to verified 7z."""

import argparse
from hashlib import file_digest, sha256
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
from time import monotonic

sys.dont_write_bytecode = True
TRANSCODER = Path(__file__).resolve().with_name('archive_support.py')
PACKAGE_PREFIX = 'Lemmylevni-1.1.2-Tam'
VALIDATION_PREFIX = 'Dogrulama'
MAX_BYTES = 512 * 1024 * 1024
CHUNK = 1024 * 1024
MANIFEST = 'installer/release-manifest.json'
CRITICAL = 'installer/critical-files.txt'
RUNTIME = 'installer/runtime-files.txt'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_transcoder():
    spec = importlib.util.spec_from_file_location('carrier_delivery_transcoder', TRANSCODER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def safe_name(name):
    require(isinstance(name, str), 'Non-string member path')
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and '..' not in path.parts
            and path.as_posix() == name and not any(c in name for c in '\\\0\r\n\t:'),
            f'Unsafe member path: {name!r}')
    return name


def signature(info):
    return {key: getattr(info, key) for key in
            ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')}


def file_record(path):
    expected = path.lstat()
    require(stat.S_ISREG(expected.st_mode), f'Not a regular file: {path}')
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        require(signature(expected) == signature(before), f'Input replaced before read: {path}')
        digest = file_digest(stream, 'sha256').hexdigest()
        require(signature(before) == signature(os.fstat(stream.fileno())), f'Input changed while hashing: {path}')
    require(signature(expected) == signature(path.lstat()), f'Input replaced after read: {path}')
    return {'bytes': expected.st_size, 'sha256': digest, 'mode': stat.S_IMODE(expected.st_mode),
            'signature': signature(expected)}


def inventory(root):
    files, directories, folded = {}, {}, set()

    def walk(directory):
        relative = directory.relative_to(root).as_posix()
        info = directory.lstat()
        require(stat.S_ISDIR(info.st_mode), f'Not a real directory: {directory}')
        directories[relative] = signature(info)
        with os.scandir(directory) as entries:
            paths = sorted((Path(entry.path) for entry in entries), key=lambda path: path.name)
        for path in paths:
            name = safe_name(path.relative_to(root).as_posix())
            require(name.casefold() not in folded, f'Case-insensitive input collision: {name}')
            folded.add(name.casefold())
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                walk(path)
            else:
                require(stat.S_ISREG(mode), f'Linked or special input is forbidden: {path}')
                files[name] = file_record(path)
        require(signature(info) == signature(directory.lstat()), f'Directory changed during scan: {directory}')

    walk(root)
    return {'files': files, 'directories': directories}


def public_record(row):
    return {key: row[key] for key in ('bytes', 'sha256', 'mode')}


def read_sealed_text(root, name, files):
    require(name in files, f'Seal input is missing: {name}')
    data = (root / name).read_bytes()
    require(len(data) == files[name]['bytes'] and sha256(data).hexdigest() == files[name]['sha256'],
            f'Seal input changed: {name}')
    return data.decode('utf-8-sig')


def verify_seal(root, files):
    manifest = json.loads(read_sealed_text(root, MANIFEST, files))
    rows = manifest['files']
    require(isinstance(rows, list), 'Manifest files must be a list')
    names = [safe_name(row['path']) for row in rows]
    require(len(names) == len(set(names)), 'Duplicate manifest member')
    require(set(files) == set(names) | {MANIFEST, CRITICAL}, 'Sealed package member set differs')
    for row in rows:
        actual = files[row['path']]
        require(row['bytes'] == actual['bytes'] and row['sha256'] == actual['sha256'],
                f'Sealed byte identity differs: {row["path"]}')
    critical = {}
    for line in read_sealed_text(root, CRITICAL, files).splitlines():
        fields = line.split('\t')
        require(len(fields) == 2 and re.fullmatch('[0-9a-f]{64}', fields[0]), 'Bad critical inventory syntax')
        digest, name = fields
        safe_name(name)
        require(name not in critical and name in files and files[name]['sha256'] == digest,
                f'Critical inventory differs: {name}')
        critical[name] = digest
    require(set(critical) == set(files) - {CRITICAL}, 'Critical inventory is incomplete')
    runtime = []
    for line in read_sealed_text(root, RUNTIME, files).splitlines():
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        require(len(fields) == 3, 'Bad runtime inventory syntax')
        destination, digest, source = fields
        safe_name(destination)
        safe_name(source)
        require(source in files and files[source]['sha256'] == digest, f'Runtime source differs: {source}')
        runtime.append({'destination': destination, 'sha256': digest, 'source': source})
    require(runtime == manifest['runtime'], 'Runtime inventory and manifest disagree')
    require(len({row['destination'].casefold() for row in runtime}) == len(runtime), 'Runtime destination collision')
    return {'source_revision': manifest.get('source_revision'), 'release_build': manifest.get('release_build'),
            'files': len(files), 'manifest_sha256': files[MANIFEST]['sha256'],
            'critical_sha256': files[CRITICAL]['sha256'], 'runtime_sha256': files[RUNTIME]['sha256'],
            'path_size_sha256_seal_verified': True}


def write_archive(helper, api, output, members):
    ordered = sorted(members, key=lambda name: (members[name]['bytes'], members[name]['sha256'], name))
    with helper.archive_handle(api, 'write') as archive:
        helper.check(api, archive, api.archive_write_set_format_7zip(archive), 'Select standard 7z')
        # libarchive's 7z writer uses one solid data stream. Keep identical inputs adjacent.
        for key, value in ((b'compression', b'lzma2'), (b'compression-level', b'6')):
            helper.check(api, archive, api.archive_write_set_format_option(archive, b'7zip', key, value),
                         f'Set {key.decode()}')
        helper.check(api, archive, api.archive_write_open_filename(archive, os.fsencode(output)), 'Open 7z output')
        bytes_done = 0
        for index, name in enumerate(ordered, start=1):
            row = members[name]
            path = Path(row['source'])
            require(signature(path.lstat()) == row['signature'], f'Input changed before compression: {path}')
            entry = api.archive_entry_new()
            require(entry, 'Cannot allocate archive header')
            try:
                api.archive_entry_set_pathname_utf8(entry, name.encode('utf-8'))
                api.archive_entry_set_mode(entry, stat.S_IFREG | row['mode'])
                api.archive_entry_set_size(entry, row['bytes'])
                seconds, nanoseconds = divmod(row['signature']['st_mtime_ns'], 1_000_000_000)
                api.archive_entry_set_mtime(entry, seconds, nanoseconds)
                helper.check(api, archive, api.archive_write_header(archive, entry), f'Write header {name}')
            finally:
                api.archive_entry_free(entry)
            if row['bytes'] >= 50 * CHUNK:
                print(f'Compressing {row["bytes"]:,} bytes from {name}', flush=True)
            digest, count = sha256(), 0
            with path.open('rb') as stream:
                require(signature(os.fstat(stream.fileno())) == row['signature'], f'Input replaced: {path}')
                for data in iter(lambda: stream.read(CHUNK), b''):
                    digest.update(data)
                    count += len(data)
                    written = helper.check(api, archive, api.archive_write_data(archive, data, len(data)), f'Write {name}')
                    require(written == len(data), f'Short archive write: {name}')
                require(signature(os.fstat(stream.fileno())) == row['signature'], f'Input changed while streaming: {path}')
            require(signature(path.lstat()) == row['signature'], f'Input replaced after streaming: {path}')
            require(count == row['bytes'] and digest.hexdigest() == row['sha256'], f'Input bytes changed: {path}')
            helper.check(api, archive, api.archive_write_finish_entry(archive), f'Finish {name}')
            bytes_done += count
            if index == len(ordered) or index % 500 == 0:
                print(f'Wrote {index}/{len(ordered)} members and {bytes_done:,} input bytes', flush=True)
        helper.check(api, archive, api.archive_write_close(archive), 'Finish 7z container')
    return ordered


def build(args):
    started = monotonic()
    roots = []
    for label, prefix, candidate in (('package', PACKAGE_PREFIX, args.package),
                                      ('validation', VALIDATION_PREFIX, args.validation)):
        if candidate is None:
            continue
        require(not candidate.is_symlink(), f'Source directory is linked: {candidate}')
        root = candidate.resolve(strict=True)
        require(root.is_dir(), f'Source is not a directory: {root}')
        for _, _, other in roots:
            require(not root.is_relative_to(other) and not other.is_relative_to(root), 'Source trees overlap')
        roots.append((label, prefix, root))
    output, receipt = args.output.absolute(), args.receipt.absolute()
    require(output.suffix == '.7z' and output.resolve() != receipt.resolve(), 'Use distinct .7z and receipt outputs')
    for path in (output, receipt):
        require(not path.exists() and not path.is_symlink(), f'Output already exists: {path}')
        parent = path.parent.resolve(strict=True)
        require(parent.is_dir(), f'Output parent is not a directory: {parent}')
        require(all(not parent.is_relative_to(root) for _, _, root in roots), 'Output must be outside both input trees')
    require(len(roots) == 2, 'Final archive requires sealed-package installer validation')
    helper_identity = file_record(Path(__file__))
    transcoder_identity = file_record(TRANSCODER)
    helper = load_transcoder()
    snapshots, members = {}, {}
    for label, prefix, root in roots:
        snapshots[label] = inventory(root)
        for name, row in snapshots[label]['files'].items():
            members[f'{prefix}/{name}'] = {**row, 'source': str(root / name)}
    require(members and snapshots['package']['files'], 'Package contains no files')
    require(len({name.casefold() for name in members}) == len(members), 'Archive member collision')
    seal = verify_seal(roots[0][2], snapshots['package']['files'])
    from integration_evidence import verify
    package_root, validation_root = roots[0][2], roots[1][2]
    validation_files = snapshots['validation']['files']

    def read_validation(name):
        return json.loads(read_sealed_text(validation_root, name, validation_files))

    source_snapshot = json.loads(read_sealed_text(package_root, 'evidence/1.1.2/source-manifest.json',
                                                 snapshots['package']['files']))
    integration = verify(read_validation('results.json'), seal, source_snapshot,
                         snapshots['package']['files']['installer/h024/install.ps1']['sha256'],
                         validation_files, read_validation)
    records = {name: public_record(row) for name, row in sorted(members.items())}
    canonical = json.dumps(records, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    api = helper.bindings()
    print(f'Starting {api.archive_version_string().decode()} 7z LZMA2 level 6 for {len(members)} files', flush=True)
    with tempfile.TemporaryDirectory(prefix='.carrier-7z-', dir=output.parent) as temporary, \
            tempfile.TemporaryDirectory(prefix='.carrier-receipt-', dir=receipt.parent) as receipt_dir:
        stage = Path(temporary) / output.name
        ordered = write_archive(helper, api, stage, members)
        converted = helper.identity(stage, output.name)
        require(converted['bytes'] <= MAX_BYTES, f'7z exceeds {MAX_BYTES:,}-byte delivery limit')
        print(f'7z written: {converted["bytes"]:,} bytes; starting complete reader pass', flush=True)
        helper.verify_archive(api, stage, records)
        for label, _, root in roots:
            require(inventory(root) == snapshots[label], f'Source tree changed during archiving: {root}')
        require(file_record(Path(__file__)) == helper_identity and file_record(TRANSCODER) == transcoder_identity,
                'Archive helper changed during execution')
        require(helper.identity(stage, output.name) == converted, '7z changed during readback')
        report = {
            'schema': 1, 'passed': True, 'method': 'lzma2', 'compression_level': 6,
            'libarchive': api.archive_version_string().decode(),
            'solid_mode': 'libarchive-7zip-default',
            'member_order': 'size, SHA-256, path; equal bytes adjacent',
            'archive_order_sha256': sha256(json.dumps(ordered, ensure_ascii=False).encode('utf-8')).hexdigest(),
            'source_trees': [{'kind': label, 'directory': str(root), 'archive_prefix': prefix,
                              'files': len(snapshots[label]['files'])} for label, prefix, root in roots],
            'package_seal': seal, 'installer_validation': integration,
            'delivery_7z': {**converted, 'files': len(records), 'standard_7z_signature': True},
            'member_manifest_sha256': sha256(canonical).hexdigest(),
            'member_bytes_total': sum(row['bytes'] for row in records.values()),
            'members': records,
            'all_member_paths_sizes_modes_sha256_verified': True,
            'directory_member_count': 0,
            'source_file_signatures_content_and_tree_membership_unchanged': True,
            'byte_limit': MAX_BYTES, 'zip_intermediate_created': False,
            'helpers': {'directory_writer': {'path': str(Path(__file__).resolve()), **public_record(helper_identity)},
                        'transcoder': {'path': str(TRANSCODER), **public_record(transcoder_identity)}},
            'windows_executed': False, 'gpu_executed': False, 'observed_5060_dx9_fixed': False,
            'elapsed_seconds': round(monotonic() - started, 3),
        }
        stage_receipt = Path(receipt_dir) / receipt.name
        stage_receipt.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        os.link(stage, output)
        try:
            os.link(stage_receipt, receipt)
        except OSError:
            output.unlink()
            raise
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--validation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build(args)
    except (OSError, ValueError) as error:
        raise SystemExit(f'Delivery 7z blocked: {error}') from error
    print(json.dumps({key: value for key, value in report.items() if key != 'members'}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
