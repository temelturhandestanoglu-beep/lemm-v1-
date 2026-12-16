"""Read-only driver-change audit for trusted SDK 621 lab snapshots.

The receipt must come from the original checked compiler, not a file beside
the PSDB. Current build/tool pins, ordered records and the one D3DSCR target
profile for this application are independent caller inputs. The result never
authorizes registration, changes a receipt or skips an installer validation.
"""
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path
import sqlite3
import sys

import amd_install as amd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from phase11 import Snapshot, fixture_fits
from phase13 import compatible as fits_target


@dataclass(frozen=True)
class Target:
    adapter: amd.Adapter
    profile: int  # ApplicationProfileVersion from a query for this exact app
    build: bytes  # Pin associated with that query by the trusted caller


def _metadata(path):
    # No sidecar creation. The private, closed, already hash-verified snapshot
    # has no pending writes. Recheck the digest after reading it as well.
    uri = path.resolve().as_uri() + '?mode=ro&immutable=1'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.row_factory = sqlite3.Row
        app, = db.execute('SELECT * FROM app_id LIMIT 2')
        compiler, = db.execute('SELECT * FROM compiler_id LIMIT 2')
        return Snapshot(dict(app), dict(compiler), set(), {})


def _adapter(gpu):
    return (type(gpu) is amd.Adapter and type(gpu.vendor) is type(gpu.device) is int
            and amd.compatible(gpu))


def candidate(owned, original, pins, records, targets):
    """True only for a known, complete and still intact candidate for review."""
    if type(targets) is not tuple or len(targets) != 1 or type(targets[0]) is not Target:
        return False
    target = targets[0]
    gpu = target.adapter
    if (not _adapter(original) or not _adapter(gpu) or type(target.profile) is not int
            or type(pins) is not tuple or len(pins) != 3
            or type(target.build) is not bytes or target.build != pins[0]
            or type(records) is not tuple or not records
            or type(owned) is not amd.Owned or type(owned.receipt) is not amd.Receipt
            or not isinstance(owned.path, Path) or type(owned.records) is not tuple
            or owned.records != records or any(type(r) is not bytes for r in records)):
        return False
    try:
        # Bind the old receipt against today's source and tool pins, changing
        # only the device facts back to the ones used by the producer.
        token = amd.context(original, pins)
        if len(amd.confirmed(owned, token)) != len(records):
            return False
        item = _metadata(owned.path)
        app, compiler = item.app, item.compiler
        if any(type(value) is not int for value in (
                compiler['abi'], compiler['version'], app['app_profile_version'],
                app['app_version'], app['engine_version'])):
            return False
        return (fixture_fits(item, 'RDNA4')
                and fits_target(compiler['family'], compiler['abi'], app['app_profile_version'],
                                (gpu.family, gpu.minimum, gpu.maximum, target.profile))
                and amd.digest(owned.path) == owned.receipt.digest)
    except (ValueError, KeyError, OSError, sqlite3.Error):
        return False


def simulate(owned, original, pins, records):
    """Exercise the real compiler output against hypothetical target reports."""
    # 26.12.1 driver store version is just a label. Neither ABI nor application
    # profile can be inferred from it. No driver is installed or queried here.
    gpu = replace(original, driver='32.0.32031.5009')
    new = Target(gpu, 0, pins[0])
    tests = [
        ((new,), True),
        ((replace(new, adapter=replace(gpu, maximum=amd.ABI+1), profile=2**32-1),), True),
        ((replace(new, profile=2**32),), False),
        ((replace(new, adapter=replace(gpu, minimum=amd.ABI+1, maximum=amd.ABI+1)),), False),
        ((replace(new, adapter=replace(gpu, maximum=amd.ABI-1, minimum=amd.ABI-1)),), False),
        ((replace(new, adapter=replace(gpu, family='AMD_NAVI31:gfx1100')),), False),
        ((new, new), False), ((), False),
    ]
    if (not all(candidate(owned, original, pins, records, facts) == expected
                for facts, expected in tests)
            or candidate(owned, original, pins, records[::-1], (new,))
            or amd.confirmed(owned, amd.context(gpu, pins))):
        raise ValueError('driver compatibility or strict receipt isolation')
    print(f'AMD_COMPAT PASS states={len(records)} simulated_driver={gpu.driver} '
          'simulated_properties=1 candidates=2 rejected=7 strict_reuse=0 registration=0')
