"""Emit or restore bounded, lossless W1 evidence in a GitHub Actions job log."""
import argparse
import base64
import binascii
import gzip
import hashlib
import io
from pathlib import Path
import re
import stat
import sys
import tempfile
import zlib

MIB = 1024 * 1024
MAX_FILES = 128
MAX_FILE = 4 * MIB
MAX_PACKED_FILE = 2 * MIB
MAX_RAW_SET = 24 * MIB
MAX_PACKED_SET = 6 * MIB
MAX_LOG = 18 * MIB
CHUNK = 3000
PREFIX = b"W1_EVIDENCE_"
TIMESTAMP = re.compile(rb"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?Z ")
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}")
WINDOWS_RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.I)
HEX_HASH = re.compile(rb"[0-9a-f]{64}")
CHUNK_DATA = re.compile(rb"[A-Za-z0-9+/]+={0,2}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_path(path, seen):
    parts = path.split("/")
    require(len(path) <= 240 and len(parts) <= 12 and all(
        SAFE_SEGMENT.fullmatch(part) and not part.endswith(".")
        and not WINDOWS_RESERVED.fullmatch(part.partition(".")[0]) for part in parts
    ), f"unsafe path: {path!r}")
    key = path.lower()
    require(all(key != other and not key.startswith(other + "/") and not other.startswith(key + "/")
                for other in seen), f"duplicate or conflicting path: {path!r}")
    seen.add(key)


def plain_stat(path):
    result = path.lstat()
    require(not stat.S_ISLNK(result.st_mode) and not getattr(result, "st_file_attributes", 0) & 0x400,
            f"evidence links and reparse points are forbidden: {path}")
    return result


def packed(data):
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", filename="", mtime=0, compresslevel=9) as writer:
        writer.write(data)
    return output.getvalue()


def emit(root):
    require(stat.S_ISDIR(plain_stat(root).st_mode), "evidence input must be a directory")
    files = []
    seen = set()
    total = packed_total = 0
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            info = plain_stat(path)
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
                continue
            require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_FILE, f"unsupported evidence file: {path}")
            relative = path.relative_to(root).as_posix()
            safe_path(relative, seen)
            with path.open("rb") as source:
                raw = source.read(MAX_FILE + 1)
            require(len(raw) == info.st_size, f"evidence file changed while reading: {path}")
            compressed = packed(raw)
            total += len(raw)
            packed_total += len(compressed)
            require(len(compressed) <= MAX_PACKED_FILE and total <= MAX_RAW_SET
                    and packed_total <= MAX_PACKED_SET and len(files) < MAX_FILES, "evidence budget exceeded")
            files.append((relative, raw, compressed))
    require(files, "empty evidence archive")
    print(f"W1_EVIDENCE_BEGIN 1 {len(files)} {total}")
    manifest = hashlib.sha256()
    for index, (name, raw, compressed) in enumerate(sorted(files)):
        encoded = base64.b64encode(compressed).decode("ascii")
        chunks = [encoded[offset:offset + CHUNK] for offset in range(0, len(encoded), CHUNK)]
        header = f"W1_EVIDENCE_FILE {index} {name} {len(raw)} {sha(raw)} {len(compressed)} {sha(compressed)} {len(chunks)}"
        manifest.update(header.encode("ascii") + b"\n")
        print(header)
        for chunk_index, chunk in enumerate(chunks):
            print(f"W1_EVIDENCE_CHUNK {index} {chunk_index} {chunk}")
        print(f"W1_EVIDENCE_END {index}")
    print(f"W1_EVIDENCE_COMPLETE {len(files)} {total} {manifest.hexdigest()}")


def log_records(log):
    require(log.stat().st_size <= MAX_LOG, "job log exceeds evidence limit")
    with log.open("rb") as stream:
        while line := stream.readline(MAX_LOG + 1):
            line = TIMESTAMP.sub(b"", line, count=1)
            if line.startswith(PREFIX):
                require(line.endswith(b"\n") and len(line) <= CHUNK + 512, "invalid evidence record line")
                yield line.rstrip(b"\r\n")


def fields(records, tag, count, error):
    line = next(records, None)
    require(line is not None, f"incomplete archive: {error}")
    tokens = line.split(b" ")
    require(tokens[0] == PREFIX + tag and len(tokens) == count + 1 and all(tokens), error)
    return line, tokens[1:]


def number(token, limit):
    require(re.fullmatch(rb"0|[1-9][0-9]{0,8}", token), "invalid evidence number")
    value = int(token)
    require(value <= limit, "evidence number exceeds budget")
    return value


def decoded_file(chunks, raw_size, raw_hash, gzip_size, gzip_hash):
    compressed = base64.b64decode(b"".join(chunks), validate=True)
    require(len(compressed) == gzip_size and sha(compressed).encode() == gzip_hash,
            "compressed SHA-256 or byte length mismatch")
    decoder = zlib.decompressobj(wbits=31)
    raw = decoder.decompress(compressed, raw_size + 1)
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, "invalid bounded gzip stream")
    require(len(raw) == raw_size and sha(raw).encode() == raw_hash, "original SHA-256 or byte length mismatch")
    return raw


def parse(log):
    records = iter(log_records(log))
    _, (version, count, total) = fields(records, b"BEGIN", 3, "missing archive start")
    require(version == b"1", "unsupported evidence version")
    file_count = number(count, MAX_FILES)
    declared_total = number(total, MAX_RAW_SET)
    require(file_count > 0, "empty evidence archive")
    actual_total = packed_total = 0
    manifest = hashlib.sha256()
    seen = set()
    originals = {}
    for index in range(file_count):
        header, (file_number, name, raw_len, raw_hash, gzip_len, gzip_hash, count) = fields(
            records, b"FILE", 7, "invalid file order or header"
        )
        require(number(file_number, MAX_FILES) == index, "invalid file order")
        path = name.decode("ascii")
        safe_path(path, seen)
        require(HEX_HASH.fullmatch(raw_hash) and HEX_HASH.fullmatch(gzip_hash), "invalid evidence hash")
        raw_size = number(raw_len, MAX_FILE)
        gzip_size = number(gzip_len, MAX_PACKED_FILE)
        actual_total += raw_size
        packed_total += gzip_size
        require(actual_total <= declared_total and packed_total <= MAX_PACKED_SET, "evidence set exceeds budget")
        encoded_size = 4 * ((gzip_size + 2) // 3)
        chunk_count = number(count, (4 * MAX_PACKED_FILE + 3 * CHUNK - 1) // (3 * CHUNK))
        require(gzip_size > 0 and chunk_count == (encoded_size + CHUNK - 1) // CHUNK, "invalid chunk count")
        chunks = []
        for chunk_index in range(chunk_count):
            _, (file_number, chunk_number, payload) = fields(records, b"CHUNK", 3, "invalid chunk order")
            require(number(file_number, MAX_FILES) == index and number(chunk_number, chunk_count) == chunk_index,
                    "invalid chunk order")
            expected_size = min(CHUNK, encoded_size - chunk_index * CHUNK)
            require(len(payload) == expected_size and CHUNK_DATA.fullmatch(payload), "invalid chunk payload")
            require(chunk_index == chunk_count - 1 or b"=" not in payload, "invalid intermediate chunk padding")
            chunks.append(payload)
        _, (end_number,) = fields(records, b"END", 1, "missing or duplicate file end")
        require(number(end_number, MAX_FILES) == index, "invalid file end")
        originals[path] = decoded_file(chunks, raw_size, raw_hash, gzip_size, gzip_hash)
        manifest.update(header + b"\n")
    _, (count, total, digest) = fields(records, b"COMPLETE", 3, "missing archive end")
    require(number(count, MAX_FILES) == file_count and number(total, MAX_RAW_SET) == declared_total == actual_total
            and manifest.hexdigest().encode() == digest, "archive count, length or manifest SHA-256 mismatch")
    require(next(records, None) is None, "unexpected record after archive end")
    return originals


def restore(log, target):
    require(not target.exists() and not target.is_symlink(), "restore output already exists")
    originals = parse(log)
    with tempfile.TemporaryDirectory(prefix=".w1-evidence-", dir=target.parent) as workspace:
        stage = Path(workspace) / "files"
        stage.mkdir()
        for name, original in originals.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original)
        require(not target.exists() and not target.is_symlink(), "restore output already exists")
        stage.rename(target)
    print(f"Restored {len(originals)} evidence files with verified byte lengths and SHA-256.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("emit").add_argument("evidence", type=Path)
    recovery = commands.add_parser("restore")
    recovery.add_argument("log", type=Path)
    recovery.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "emit":
            emit(args.evidence)
        else:
            restore(args.log, args.out)
    except (OSError, ValueError, binascii.Error, zlib.error) as exc:
        print(f"W1 evidence error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
