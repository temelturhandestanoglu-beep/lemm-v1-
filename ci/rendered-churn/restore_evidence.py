#!/usr/bin/env python3
"""Verify and restore the lossless R7 text transport from a single GitHub job log."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zlib

# The soak JSONL is larger than the captures. Limit both disk usage and record count.
MAX_FILE = 512 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
MAX_FILES = 512
CHUNK = 3000
SUFFIXES = {'.json', '.jsonl', '.log', '.ppm'}
MARKER = re.compile(
    rb'^(?:[^\t\r\n]+\t[^\t\r\n]+\t)?(?:\d{4}-\d\d-\d\dT[0-9:.]+Z )?'
    rb'(R7_FILE_BEGIN|R7_DATA|R7_FILE_END|R7_EXPORT) (.*)$'
)
RESERVED = re.compile(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)', re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def obj(raw, fields):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    result = json.loads(raw, object_pairs_hook=unique)
    require(type(result) is dict and set(result) == set(fields), 'Invalid transport fields')
    return result


def safe_path(name):
    require(type(name) is str and 0 < len(name) <= 260, 'Invalid path')
    for part in name.split('/'):
        require(re.fullmatch(r'[a-zA-Z0-9_-][a-zA-Z0-9._-]*', part)
                and not part.endswith('.') and not RESERVED.match(part), 'Unsafe path')
    require(Path(name).suffix in SUFFIXES, 'Unsupported file type')
    return Path(name)


def size(value, maximum):
    require(type(value) is int and 0 <= value <= maximum, 'Invalid byte count')
    return value


def records(log):
    with log.open('rb') as stream:
        while line := stream.readline(1024 * 1024 + 1):
            require(len(line) <= 1024 * 1024, 'Oversized log line')
            match = MARKER.fullmatch(line.rstrip(b'\r\n'))
            if match:
                yield match.groups()


def unpack(iterator, record, output):
    raw_hash, gzip_hash = hashlib.sha256(), hashlib.sha256()
    raw_count = gzip_count = 0
    remaining = 4 * ((record['gzipBytes'] + 2) // 3)
    decoder = zlib.decompressobj(zlib.MAX_WBITS | 16)
    with output.open('xb') as handle:
        for tag, data in iterator:
            if tag == b'R7_FILE_END':
                require(data == record['path'].encode('ascii'), 'Mismatched file end')
                break
            require(tag == b'R7_DATA' and remaining and len(data) == min(CHUNK, remaining),
                    'Unexpected, missing or invalid chunk')
            packed = base64.b64decode(data, validate=True)
            require(base64.b64encode(packed) == data, 'Noncanonical chunk')
            remaining -= len(data)
            gzip_hash.update(packed)
            gzip_count += len(packed)
            require(gzip_count <= record['gzipBytes'], 'Excess gzip data')
            raw = decoder.decompress(packed, record['bytes'] - raw_count + 1)
            raw_count += len(raw)
            require(raw_count <= record['bytes'] and not decoder.unused_data, 'Excess gzip output')
            raw_hash.update(raw)
            handle.write(raw)
        else:
            raise ValueError('Missing file end')
    require(remaining == 0 and decoder.eof and gzip_count == record['gzipBytes']
            and gzip_hash.hexdigest() == record['gzipSha256'], 'Gzip length or SHA256 mismatch')
    require(raw_count == record['bytes'] and raw_hash.hexdigest() == record['sha256'],
            'Raw length or SHA256 mismatch')


def empty_destination(out):
    require(not out.is_symlink() and (not out.exists() or out.is_dir() and not any(out.iterdir())),
            'Destination must be absent or an empty directory')


def restore(log, out):
    empty_destination(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / 'verified'
        stage.mkdir()
        paths, dirs = set(), {}
        total = 0
        footer = None
        iterator = records(log)
        for tag, data in iterator:
            require(footer is None, 'Transport data after footer')
            if tag == b'R7_EXPORT':
                footer = obj(data, ('files', 'totalBytes'))
                require(size(footer['files'], MAX_FILES) == len(paths) > 0
                        and size(footer['totalBytes'], MAX_TOTAL) == total, 'Export counts mismatch')
                continue
            require(tag == b'R7_FILE_BEGIN' and len(paths) < MAX_FILES, 'Unexpected transport record')
            rec = obj(data, ('path', 'bytes', 'gzipBytes', 'sha256', 'gzipSha256'))
            path = safe_path(rec['path'])
            key = rec['path'].casefold()
            require(key not in paths and key not in dirs, 'Duplicate or colliding path')
            for parent in path.parents:
                parent_name = parent.as_posix()
                folded = parent_name.casefold()
                require(folded not in paths and dirs.setdefault(folded, parent_name) == parent_name,
                        'Colliding directory name')
            paths.add(key)
            total += size(rec['bytes'], MAX_FILE)
            require(total <= MAX_TOTAL, 'Export too large')
            require(size(rec['gzipBytes'], rec['bytes'] + rec['bytes'] // 100 + 65536) > 0,
                    'Empty gzip record')
            for key in ('sha256', 'gzipSha256'):
                require(type(rec[key]) is str and re.fullmatch('[a-f0-9]{64}', rec[key]),
                        'Invalid SHA256')
            destination = stage / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            unpack(iterator, rec, destination)
        require(footer is not None, 'Missing export footer')
        empty_destination(out)
        if out.exists():
            out.rmdir()  # Windows rename also requires an absent destination directory.
        stage.rename(out)
    return footer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(restore(args.log, args.out)))
    except (OSError, ValueError, zlib.error) as error:
        parser.exit(1, f'R7 restore failed: {error}\n')


if __name__ == '__main__':
    main()
