"""Bounded, context-bound text framing for a public deterministic log probe."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re

ALGORITHM = "sha256-seed-nul-u64be-counter-v1"
MAX_PAYLOAD_BYTES = 16 * 1024 * 1024
MAX_LOG_BYTES = 24 * 1024 * 1024
MAX_LINE_BYTES = 4096
MAX_LOG_LINES = 65536
MARKER = "LMVLOG1"
TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z ")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
REVISION = re.compile(r"[0-9a-f]{40}\Z")
POSITIVE_ID = re.compile(r"[1-9][0-9]{0,19}\Z")
SPEC_KEYS = {"schema", "algorithm", "seed", "bytes", "sha256", "chunk_bytes", "repository", "ref", "job"}
CONTEXT_KEYS = {"repository", "ref", "job", "revision", "run_id", "run_attempt"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def read_json(text):
    try:
        return json.loads(text, object_pairs_hook=unique_object)
    except (json.JSONDecodeError, RecursionError) as error:
        raise ValueError("Malformed JSON") from error


def validate_spec(spec):
    require(type(spec) is dict and set(spec) == SPEC_KEYS, "Probe spec fields differ")
    require(type(spec["schema"]) is int and spec["schema"] == 1 and spec["algorithm"] == ALGORITHM,
            "Unsupported probe schema or algorithm")
    seed = spec["seed"]
    require(type(seed) is str and 0 < len(seed) <= 128 and seed.isascii() and
            all(32 <= ord(character) <= 126 for character in seed), "Invalid public seed")
    require(type(spec["bytes"]) is int and 0 < spec["bytes"] <= MAX_PAYLOAD_BYTES, "Payload byte limit")
    require(type(spec["sha256"]) is str and SHA256.fullmatch(spec["sha256"]), "Invalid expected digest")
    require(type(spec["chunk_bytes"]) is int and 0 < spec["chunk_bytes"] <= 1536 and
            spec["chunk_bytes"] % 3 == 0, "Invalid chunk bound")
    for key in ("repository", "ref", "job"):
        require(type(spec[key]) is str and 0 < len(spec[key]) <= 200 and spec[key].isascii() and
                all(33 <= ord(character) <= 126 for character in spec[key]), "Invalid workflow scope")


def validate_context(spec, context):
    require(type(context) is dict and set(context) == CONTEXT_KEYS and
            all(type(value) is str for value in context.values()), "Context fields differ")
    require(all(context[key] == spec[key] for key in ("repository", "ref", "job")),
            "Workflow repository, ref or job differs")
    require(REVISION.fullmatch(context["revision"]) and POSITIVE_ID.fullmatch(context["run_id"]) and
            POSITIVE_ID.fullmatch(context["run_attempt"]), "Invalid revision or run identity")


def deterministic_bytes(seed, length):
    require(type(seed) is str and seed.isascii() and 0 < len(seed) <= 128, "Invalid public seed")
    require(type(length) is int and 0 < length <= MAX_PAYLOAD_BYTES, "Payload byte limit")
    prefix = seed.encode("ascii") + b"\x00"
    result = bytearray()
    for counter in range((length + 31) // 32):
        result.extend(hashlib.sha256(prefix + counter.to_bytes(8, "big")).digest())
    return bytes(result[:length])


def header_for(spec, context, source_manifest_sha256):
    validate_spec(spec)
    validate_context(spec, context)
    require(type(source_manifest_sha256) is str and SHA256.fullmatch(source_manifest_sha256),
            "Invalid source manifest digest")
    header = {key: spec[key] for key in ("schema", "algorithm", "seed", "bytes", "sha256", "chunk_bytes")}
    header.update(chunks=(spec["bytes"] + spec["chunk_bytes"] - 1) // spec["chunk_bytes"],
                  context=dict(context), source_manifest_sha256=source_manifest_sha256)
    header["transfer_id"] = hashlib.sha256(canonical(header).encode("ascii")).hexdigest()
    return header


def footer_for(header):
    return (f'{MARKER} END {header["transfer_id"]} {header["chunks"]:08d} '
            f'{header["bytes"]} {header["sha256"]}')


def emit(data, spec, context, source_manifest_sha256, stream):
    header = header_for(spec, context, source_manifest_sha256)
    require(type(data) is bytes and len(data) == spec["bytes"] and
            hashlib.sha256(data).hexdigest() == spec["sha256"], "Probe payload identity differs")
    wire_bytes = 0

    def line(value):
        nonlocal wire_bytes
        encoded = value + "\n"
        require(len(encoded.encode("ascii")) <= MAX_LINE_BYTES, "Log line limit")
        wire_bytes += len(encoded)
        require(wire_bytes <= MAX_LOG_BYTES, "Log byte limit")
        stream.write(encoded)

    line(MARKER + " BEGIN " + canonical(header))
    stream.flush()
    for sequence, offset in enumerate(range(0, len(data), spec["chunk_bytes"])):
        payload = base64.b64encode(data[offset:offset + spec["chunk_bytes"]]).decode("ascii")
        line(f'{MARKER} DATA {header["transfer_id"]} {sequence:08d} {payload}')
        if sequence % 128 == 127:
            stream.flush()
    line(footer_for(header))
    stream.flush()
    return dict(bytes=header["bytes"], sha256=header["sha256"], chunks=header["chunks"],
                transfer_id=header["transfer_id"], wire_bytes=wire_bytes)


def decode(lines, spec, context, source_manifest_sha256, stream):
    expected = header_for(spec, context, source_manifest_sha256)
    state, count, size, log_bytes = "before", 0, 0, 0
    digest = hashlib.sha256()
    for line_number, raw in enumerate(lines, 1):
        require(line_number <= MAX_LOG_LINES, "Log line count limit")
        require(type(raw) is str, "Log must be decoded UTF-8 text")
        line_size = len(raw.encode("utf-8"))
        require(line_size <= MAX_LINE_BYTES, "Log line limit")
        log_bytes += line_size
        require(log_bytes <= MAX_LOG_BYTES, "Log byte limit")
        if line_number == 1 and raw.startswith("\ufeff"):
            raw = raw[1:]
        raw = raw.rstrip("\r\n")
        require("\r" not in raw and "\n" not in raw, "Embedded log line break")
        line = TIMESTAMP.sub("", raw, count=1)
        if not line.startswith(MARKER):
            continue
        if line.startswith(MARKER + " BEGIN "):
            require(state == "before", "Duplicate transfer header")
            actual = read_json(line[len(MARKER + " BEGIN "):])
            require(canonical(actual) == canonical(expected), "Transfer header or context differs")
            state = "data"
        elif line.startswith(MARKER + " DATA "):
            require(state == "data" and count < expected["chunks"], "Unexpected data frame")
            fields = line.split(" ")
            require(len(fields) == 5 and fields[2] == expected["transfer_id"], "Frame transfer id differs")
            require(fields[3] == f"{count:08d}", "Missing, duplicate or reordered frame")
            try:
                chunk = base64.b64decode(fields[4], validate=True)
            except (ValueError, binascii.Error) as error:
                raise ValueError("Invalid or masked base64") from error
            require(base64.b64encode(chunk).decode("ascii") == fields[4], "Noncanonical base64")
            expected_size = min(spec["chunk_bytes"], spec["bytes"] - size)
            require(len(chunk) == expected_size and size + len(chunk) <= spec["bytes"], "Frame byte count differs")
            stream.write(chunk)
            digest.update(chunk)
            count += 1
            size += len(chunk)
        elif line.startswith(MARKER + " END "):
            require(state == "data" and line == footer_for(expected), "Transfer footer differs")
            require(count == expected["chunks"] and size == spec["bytes"] and
                    digest.hexdigest() == spec["sha256"], "Incomplete or corrupt payload")
            state = "done"
        else:
            raise ValueError("Malformed transfer marker")
    require(state == "done", "Missing complete transfer")
    return dict(passed=True, bytes=size, sha256=digest.hexdigest(), chunks=count,
                log_bytes=log_bytes, transfer_id=expected["transfer_id"], context=dict(context),
                source_manifest_sha256=source_manifest_sha256)
