"""One compatible AMD target per offline installation in a private lab directory.

The caller supplies trusted application, compiler and plugin SHA-256 pins, and
a compile callback that verifies its PSDB before returning. Receipts and the
application's exact finished records come from the caller, never from a cache
filename or a shader-only match. No registration and no global driver writes.
"""
from dataclasses import astuple, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

FAMILY = 'AMD_NAVI48:gfx1201'
ABI = 9007201353795546


@dataclass(frozen=True)
class Adapter:
    vendor: int
    device: int
    name: str
    driver: str
    family: str
    minimum: int
    maximum: int


@dataclass(frozen=True)
class Owned:
    context: bytes
    records: frozenset


@dataclass(frozen=True)
class Receipt:
    key: str
    digest: bytes


def compatible(gpu):
    if not isinstance(gpu, Adapter):
        return False
    if (gpu.vendor, gpu.device) != (0x1002, 0x7550) or gpu.name not in (
            'AMD Radeon RX 9070 XT', 'AMD Radeon(TM) RX 9070 XT'):
        return False
    if type(gpu.driver) is not str or not re.fullmatch(r'[0-9]{1,5}(\.[0-9]{1,5}){3}', gpu.driver):
        return False
    version = tuple(map(int, gpu.driver.split('.')))
    return (version[0] > 0 and max(version) <= 65535 and gpu.family == FAMILY and
            type(gpu.minimum) is type(gpu.maximum) is int and
            0 < gpu.minimum <= ABI <= gpu.maximum < 2**64)


def context(gpu, pins):
    if not compatible(gpu) or len(pins) != 3 or not all(type(p) is bytes and len(p) == 32 for p in pins):
        raise ValueError('unverified install context')
    tag = json.dumps(['amd-install-v1', ABI, *astuple(gpu)], separators=(',', ':'))
    return sha256(tag.encode('ascii') + b''.join(pins)).digest()


def _hash_file(path, limit):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError('invalid file size or type')
    h = sha256()
    with path.open('rb') as f:
        while chunk := f.read(1 << 20):
            limit -= len(chunk)
            if limit < 0:
                raise ValueError('file grew beyond limit')
            h.update(chunk)
    return h.digest()


def digest(path):
    return _hash_file(path, 128 << 20)


def tool_digest(path):
    return _hash_file(path, 512 << 20)


def install(home, gpu, pins, records, compile_checked, owned=None, previous=None):
    if not compatible(gpu):
        return None
    token = context(gpu, pins)
    if (len(records) > 192 or any(type(r) is not bytes or not r for r in records) or
            4 + sum(4+len(r) for r in records) > 16*1024*1024):
        raise ValueError('invalid batch')
    done = owned.records if owned and owned.context == token else frozenset()
    todo = tuple(r for r in dict.fromkeys(records) if r not in done)
    if not todo:
        return None
    key = sha256(token + b''.join(sha256(r).digest() for r in todo)).hexdigest()
    output = home/(key + '.psdb')
    if output.exists() or output.is_symlink():
        if not previous or previous.key != key or previous.digest != digest(output):
            raise ValueError('unverified installation')
        return previous
    with TemporaryDirectory(dir=home) as tmp:
        scratch = Path(tmp).resolve()
        compile_checked(scratch, todo)
        path = scratch/'local.psdb'
        receipt = Receipt(key, digest(path))
        # Publish on the same volume, only if no concurrent installer won.
        os.link(path, output)
        return receipt
