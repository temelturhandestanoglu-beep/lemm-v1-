#!/usr/bin/env python3
"""Repack a sealed ZIP as standard 7z and verify every member against the ZIP."""

import argparse
import calendar
from contextlib import contextmanager
import ctypes as c
from ctypes.util import find_library
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile
from time import monotonic
from zipfile import BadZipFile, ZipFile

ARCHIVE_EOF = 1
CHUNK = 1024 * 1024
SIGNATURE = b'7z\xbc\xaf\x27\x1c'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bindings():
    name = find_library('archive')
    require(name, 'libarchive was unavailable')
    api = c.CDLL(name)
    pointer, string, size, number = c.c_void_p, c.c_char_p, c.c_size_t, c.c_int
    functions = {
        'archive_version_string': (string, ()),
        'archive_error_string': (string, (pointer,)),
        'archive_write_new': (pointer, ()),
        'archive_write_set_format_7zip': (number, (pointer,)),
        'archive_write_set_format_option': (number, (pointer, string, string, string)),
        'archive_write_open_filename': (number, (pointer, string)),
        'archive_write_header': (number, (pointer, pointer)),
        'archive_write_data': (c.c_ssize_t, (pointer, string, size)),
        'archive_write_finish_entry': (number, (pointer,)),
        'archive_write_close': (number, (pointer,)),
        'archive_write_free': (number, (pointer,)),
        'archive_entry_new': (pointer, ()),
        'archive_entry_free': (None, (pointer,)),
        'archive_entry_set_pathname_utf8': (None, (pointer, string)),
        'archive_entry_set_mode': (None, (pointer, c.c_uint)),
        'archive_entry_set_size': (None, (pointer, c.c_int64)),
        'archive_entry_set_mtime': (None, (pointer, c.c_long, c.c_long)),
        'archive_entry_pathname_utf8': (string, (pointer,)),
        'archive_entry_filetype': (c.c_uint, (pointer,)),
        'archive_entry_perm': (c.c_uint, (pointer,)),
        'archive_entry_size': (c.c_int64, (pointer,)),
        'archive_read_new': (pointer, ()),
        'archive_read_support_format_7zip': (number, (pointer,)),
        'archive_read_support_filter_none': (number, (pointer,)),
        'archive_read_open_filename': (number, (pointer, string, size)),
        'archive_read_next_header': (number, (pointer, c.POINTER(pointer))),
        'archive_read_data': (c.c_ssize_t, (pointer, pointer, size)),
        'archive_read_close': (number, (pointer,)),
        'archive_read_free': (number, (pointer,)),
    }
    for function, (result, arguments) in functions.items():
        symbol = getattr(api, function)
        symbol.restype = result
        symbol.argtypes = arguments
    return api


def check(api, handle, result, operation):
    if result < 0:
        explanation = api.archive_error_string(handle)
        raise ValueError(f'{operation}: {explanation.decode(errors="replace") if explanation else result}')
    return result


@contextmanager
def archive_handle(api, direction):
    handle = getattr(api, f'archive_{direction}_new')()
    require(handle, f'Could not allocate libarchive {direction} handle')
    try:
        yield handle
    finally:
        getattr(api, f'archive_{direction}_free')(handle)


def identity(path, source=None):
    with path.open('rb') as stream:
        count = os.fstat(stream.fileno()).st_size
        digest = file_digest(stream, 'sha256').hexdigest()
    return {'name': source or path.name, 'bytes': count, 'sha256': digest}


def inventory(zip_file):
    rows = {}
    for entry in zip_file.infolist():
        name = entry.filename
        relative = PurePosixPath(name)
        require(not relative.is_absolute() and relative.parts and '..' not in relative.parts and '\\' not in name
                and '\0' not in name and relative.as_posix() == name and name not in rows,
                f'Unsafe or duplicate source member: {name!r}')
        mode = entry.external_attr >> 16 if entry.create_system == 3 else 0
        require(not entry.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG), f'Unexpected non-file ZIP member: {name}')
        rows[name] = (entry, stat.S_IMODE(mode) or 0o644)
    require(rows, 'Source ZIP has no regular files')
    return rows


def write_member(api, archive, source_zip, info, mode):
    entry = api.archive_entry_new()
    require(entry, 'Could not allocate a 7z file header')
    try:
        api.archive_entry_set_pathname_utf8(entry, info.filename.encode())
        api.archive_entry_set_mode(entry, stat.S_IFREG | mode)
        api.archive_entry_set_size(entry, info.file_size)
        api.archive_entry_set_mtime(entry, calendar.timegm(info.date_time), 0)
        check(api, archive, api.archive_write_header(archive, entry), f'Write header {info.filename}')
    finally:
        api.archive_entry_free(entry)
    digest = sha256()
    count = 0
    with source_zip.open(info) as stream:
        for data in iter(lambda: stream.read(CHUNK), b''):
            digest.update(data)
            count += len(data)
            done = check(api, archive, api.archive_write_data(archive, data, len(data)), f'Write data {info.filename}')
            require(done == len(data), f'Short 7z write: {info.filename}')
    require(count == info.file_size, f'Short ZIP member read: {info.filename}')
    check(api, archive, api.archive_write_finish_entry(archive), f'Finish {info.filename}')
    return {'bytes': count, 'sha256': digest.hexdigest(), 'mode': mode}


def write_archive(api, source_zip, output, rows, method, level):
    # Exact duplicate size/CRC pairs stay adjacent in the solid coder. All entries still keep their own names and bytes.
    ordered = sorted(rows.values(), key=lambda row: (row[0].file_size, row[0].CRC, row[0].filename))
    source_members = {}
    with archive_handle(api, 'write') as archive:
        check(api, archive, api.archive_write_set_format_7zip(archive), 'Select standard 7z format')
        for key, value in ((b'compression', method.encode()), (b'compression-level', str(level).encode())):
            check(api, archive, api.archive_write_set_format_option(archive, b'7zip', key, value), f'Set 7z {key.decode()}')
        check(api, archive, api.archive_write_open_filename(archive, os.fsencode(output)), 'Open 7z output')
        bytes_done = 0
        for index, (info, mode) in enumerate(ordered, start=1):
            if info.file_size >= 50 * CHUNK:
                print(f'Compressing {info.file_size:,} bytes from {info.filename}', flush=True)
            record = write_member(api, archive, source_zip, info, mode)
            source_members[info.filename] = record
            bytes_done += record['bytes']
            if index == len(ordered) or index % 500 == 0:
                print(f'Wrote input {index}/{len(ordered)} members and {bytes_done:,} bytes', flush=True)
        check(api, archive, api.archive_write_close(archive), 'Finish 7z container')
    return source_members


def verify_archive(api, path, expected):
    with path.open('rb') as stream:
        require(stream.read(len(SIGNATURE)) == SIGNATURE, 'Output does not have a standard 7z signature')
    seen = set()
    buffer = c.create_string_buffer(CHUNK)
    view = memoryview(buffer).cast('B')
    with archive_handle(api, 'read') as archive:
        check(api, archive, api.archive_read_support_format_7zip(archive), 'Enable 7z reader')
        check(api, archive, api.archive_read_support_filter_none(archive), 'Enable unwrapped 7z')
        check(api, archive, api.archive_read_open_filename(archive, os.fsencode(path), CHUNK), 'Open 7z for complete readback')
        entry = c.c_void_p()
        while True:
            status = check(api, archive, api.archive_read_next_header(archive, c.byref(entry)), 'Read 7z header')
            if status == ARCHIVE_EOF:
                break
            raw_name = api.archive_entry_pathname_utf8(entry)
            require(raw_name is not None, '7z entry has no UTF-8 pathname')
            name = raw_name.decode()
            require(name in expected and name not in seen and api.archive_entry_filetype(entry) == stat.S_IFREG,
                    f'Unexpected, non-file or duplicate 7z member: {name}')
            record = expected[name]
            require(api.archive_entry_size(entry) == record['bytes'] and api.archive_entry_perm(entry) == record['mode'],
                    f'Changed size or permissions in 7z header: {name}')
            digest = sha256()
            count = 0
            while True:
                length = check(api, archive, api.archive_read_data(archive, buffer, CHUNK), f'Read {name}')
                if length == 0:
                    break
                count += length
                digest.update(view[:length])
            require(count == record['bytes'] and digest.hexdigest() == record['sha256'], f'7z member payload differs: {name}')
            seen.add(name)
            if len(seen) == len(expected) or len(seen) % 500 == 0:
                print(f'Read and hashed {len(seen)}/{len(expected)} 7z members', flush=True)
        require(seen == set(expected), f'7z omitted {len(set(expected) - seen)} source files')
        check(api, archive, api.archive_read_close(archive), 'Close verified 7z reader')


def transcode(args):
    source = args.source.resolve(strict=True)
    output, receipt = (path.absolute() for path in (args.output, args.receipt))
    require(output.suffix == '.7z' and len({source, output.resolve(), receipt.resolve()}) == 3,
            'Use a distinct .7z destination and a distinct receipt')
    require(all(not path.exists() and not path.is_symlink() for path in (output, receipt)), 'Output or receipt already exists')
    started = monotonic()
    before = identity(source)
    require(args.expect_source_sha256 is None or before['sha256'] == args.expect_source_sha256, 'Source ZIP SHA-256 differs')
    api = bindings()
    with tempfile.TemporaryDirectory(prefix='.7z-repack-', dir=output.parent) as temporary, \
            tempfile.TemporaryDirectory(prefix='.7z-receipt-', dir=receipt.parent) as receipt_dir:
        stage = Path(temporary) / output.name
        with ZipFile(source) as source_zip:
            rows = inventory(source_zip)
            require(args.expect_members is None or len(rows) == args.expect_members, 'Source ZIP member count differs')
            print(f'Starting {api.archive_version_string().decode()} 7z {args.method} level {args.level} for {len(rows)} files', flush=True)
            records = write_archive(api, source_zip, stage, rows, args.method, args.level)
        converted = identity(stage)
        print(f'7z written: {converted["bytes"]:,} bytes; starting complete independent reader pass', flush=True)
        verify_archive(api, stage, records)
        require(identity(source) == before, 'Source ZIP changed during transcode')
        if args.byte_limit is not None:
            require(converted['bytes'] <= args.byte_limit,
                    f'Verified 7z is {converted["bytes"]:,} bytes, over the {args.byte_limit:,}-byte limit')
        canonical = json.dumps(records, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
        report = {
            'schema': 1,
            'passed': True,
            'method': args.method,
            'compression_level': args.level,
            'libarchive': api.archive_version_string().decode(),
            'source_zip': {**before, 'files': len(records), 'all_member_crc_verified': True},
            'delivery_7z': {**converted, 'files': len(records), 'standard_7z_signature': True},
            'member_manifest_sha256': sha256(canonical).hexdigest(),
            'member_bytes_total': sum(row['bytes'] for row in records.values()),
            'all_member_paths_sizes_modes_sha256_verified': True,
            'directory_member_count': 0,
            'source_zip_unchanged': True,
            'byte_limit': args.byte_limit,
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
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--expect-source-sha256')
    parser.add_argument('--expect-members', type=int)
    parser.add_argument('--byte-limit', type=int)
    parser.add_argument('--method', choices=('lzma2', 'lzma1'), default='lzma2')
    parser.add_argument('--level', type=int, choices=range(1, 10), default=9)
    args = parser.parse_args()
    try:
        report = transcode(args)
    except (OSError, ValueError, BadZipFile) as error:
        raise SystemExit(f'Delivery 7z blocked: {error}') from error
    print(json.dumps(report, indent=2, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
