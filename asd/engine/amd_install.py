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
class Receipt:
    key: str
    digest: bytes


@dataclass(frozen=True)
class Owned:
    records: tuple
    receipt: Receipt
    path: Path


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
    # A snapshot cannot stand for a mutable SQLite database with pending writes.
    for ext in ('-wal','-journal'):
        side = Path(str(path)+ext)
        if side.is_symlink() or (side.exists() and (not side.is_file() or side.stat().st_size)):
            raise ValueError('pending PSDB changes')
    return _hash_file(path, 128 << 20)


def tool_digest(path):
    return _hash_file(path, 512 << 20)


def _validate(records):
    if (len(records) > 192 or any(type(r) is not bytes or not r for r in records) or
            4 + sum(4+len(r) for r in records) > 16*1024*1024):
        raise ValueError('invalid batch')


def _key(token, records):
    return sha256(token + b''.join(sha256(r).digest() for r in records)).hexdigest()


def confirmed(owned, token):
    """Compare a trusted producer's receipt to its still available private snapshot."""
    if isinstance(owned,Owned) and isinstance(owned.receipt,Receipt) and type(owned.records) is tuple:
        try:
            _validate(owned.records)
            if (owned.receipt.key == _key(token, owned.records) and
                    owned.receipt.digest == digest(owned.path)):
                return frozenset(owned.records)
        except (OSError, ValueError):
            pass
    return frozenset()


def install(home, gpu, pins, records, compile_checked, owned=None, previous=None):
    if not compatible(gpu):
        return None
    token = context(gpu, pins)
    _validate(records)
    done = confirmed(owned, token)
    todo = tuple(r for r in dict.fromkeys(records) if r not in done)
    if not todo:
        return None
    key = _key(token, todo)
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
        if done and confirmed(owned, token) != done:
            raise ValueError('prepared snapshot changed during compilation')
        # Publish on the same volume, only if no concurrent installer won.
        os.link(path, output)
        return receipt
