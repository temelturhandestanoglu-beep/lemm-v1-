"""Driver update audit for the lab fixture. No real GPU or registration."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import amd_compat as compat
import amd_install as amd


GPU = amd.Adapter(0x1002, 0x7550, 'AMD Radeon RX 9070 XT', '32.0.32029.2010',
                  amd.FAMILY, amd.ABI, amd.ABI)
PINS = (b'a'*32, b'b'*32, b'c'*32)
STATES = (b'vs+ps depth24', b'vs+ps depth32')
TARGET = compat.Target(replace(GPU, driver='32.0.32031.5009'), 0, PINS[0])


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.owned = self.produce()

    def produce(self, change=None):
        # SDK 621 metadata types and values observed in kanit/49644102140-K.txt.
        # Emulate the original producer even for malformed metadata controls.
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        def build(work, records):
            with closing(sqlite3.connect(work/'local.psdb')) as db:
                db.execute('CREATE TABLE compiler_id(id, abi, version, family)')
                db.execute('INSERT INTO compiler_id VALUES (0, ?, ?, ?)',
                           (amd.ABI, 9007201353795546, amd.FAMILY))
                db.execute('CREATE TABLE app_id(id, exe_path, app_name, engine_name, '
                           'app_version, engine_version, app_profile_version)')
                db.execute("INSERT INTO app_id VALUES (0,'lab.exe','LemmylevniASD','Lab',?,?,0)",
                           (1 << 48, 1 << 48))
                if change:
                    db.execute(change)
                db.commit()
        receipt = amd.install(home, GPU, PINS, STATES, build)
        return amd.Owned(STATES, receipt, home/(receipt.key+'.psdb'))

    def audit(self, targets=(TARGET,), source=GPU, pins=PINS, records=STATES, owned=None):
        return compat.candidate(self.owned if owned is None else owned, source,
                                pins, records, targets)

    def test_separate_from_strict_install(self):
        before = self.owned.path.read_bytes()
        self.assertTrue(self.audit())
        self.assertFalse(amd.confirmed(self.owned, amd.context(TARGET.adapter, PINS)))
        self.assertEqual(before, self.owned.path.read_bytes())
        self.assertEqual(list(self.owned.path.parent.iterdir()), [self.owned.path])

    def test_current_profile_and_inclusive_abi(self):
        for offset in (-1, 0, 1):
            for other in (-1, 0, 1):
                gpu = replace(TARGET.adapter, minimum=amd.ABI+offset, maximum=amd.ABI+other)
                for profile in (0, 2**32-1, 2**32, 2**64-1):
                    self.assertEqual(self.audit((replace(TARGET, adapter=gpu, profile=profile),)),
                                     offset <= 0 <= other and profile < 2**32)

    def test_missing_or_ambiguous_target(self):
        for targets in [None, (), (None,), (TARGET, TARGET), (replace(TARGET, adapter=None),)]:
            self.assertFalse(self.audit(targets))
        for unknown in [None, False, -1, '0', 0., 2**64]:
            self.assertFalse(self.audit((replace(TARGET, profile=unknown),)))
        for change in [dict(device=0x7551), dict(vendor=0x1002+0.), dict(family='gfx1201'),
                       dict(minimum=float(amd.ABI)), dict(maximum=2**64), dict(driver='unknown')]:
            self.assertFalse(self.audit((replace(TARGET, adapter=replace(TARGET.adapter, **change)),)))

    def test_source_revision_toolchain_and_order(self):
        self.assertFalse(self.audit((replace(TARGET, build=b"x"*32),)))
        for i in range(3):
            self.assertFalse(self.audit(pins=PINS[:i]+(bytes(32),)+PINS[i+1:]))
        for records in [STATES[::-1], STATES[:-1], STATES*2, (), (b'vs+ps',)]:
            self.assertFalse(self.audit(records=records))
        self.assertFalse(self.audit(source=TARGET.adapter))
        self.assertFalse(self.audit(owned=replace(self.owned, records=STATES[::-1]), records=STATES[::-1]))

    def test_other_identity_or_ambiguous_metadata(self):
        for table, cols in [('compiler_id', ('family', 'abi', 'version')),
                            ('app_id', ('exe_path', 'app_name', 'app_version', 'engine_name',
                                        'engine_version', 'app_profile_version'))]:
            for sql in ([f'UPDATE {table} SET {key}=7' for key in cols] +
                        [f'DELETE FROM {table}', f'INSERT INTO {table} SELECT * FROM {table}',
                         f'DROP TABLE {table}']):
                with self.subTest(change=sql):
                    self.assertFalse(self.audit(owned=self.produce(sql)))

    def test_mutation_before_and_during_check(self):
        path = self.owned.path
        wal = Path(str(path)+'-wal')
        wal.write_bytes(b'pending')
        self.assertFalse(self.audit())
        wal.unlink()
        original = compat._metadata
        def changed(*args):
            data = original(*args)
            path.write_bytes(b'changed')
            return data
        with patch.object(compat, '_metadata', changed):
            self.assertFalse(self.audit())
        self.assertFalse(self.audit())
        path.unlink()
        self.assertFalse(self.audit())


if __name__ == '__main__':
    unittest.main()
