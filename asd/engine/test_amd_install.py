"""Host-independent installation tests. No SDK, hardware or driver access."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import amd_install as amd


GPU = amd.Adapter(0x1002, 0x7550, 'AMD Radeon RX 9070 XT', '32.0.32029.2010',
                  amd.FAMILY, amd.ABI - 1, amd.ABI + 1)
PINS = (b'a'*32, b'b'*32, b'c'*32)


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.calls = []

    def compile(self, directory, records):
        self.calls.append(records)
        (directory/'local.psdb').write_bytes(b''.join(records))

    def prebuilt(self, record):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Path(temp.name)
        def build(directory, records):
            (directory/'local.psdb').write_bytes(b'prebuilt:'+b''.join(records))
        receipt = amd.install(store, GPU, PINS, [record], build)
        return amd.Owned((record,), receipt, store/(receipt.key+'.psdb'))

    def test_ownership_needs_current_file_and_exact_receipt(self):
        owned = self.prebuilt(b'A')
        for other in (replace(owned,records=(b'B',)),
                      replace(owned,receipt=replace(owned.receipt,digest=bytes(32))),
                      replace(owned,path=self.home/'missing')):
            self.assertFalse(amd.confirmed(other,amd.context(GPU,PINS)))
        self.assertEqual(amd.confirmed(owned,amd.context(GPU,PINS)), {b'A'})
        wal = Path(str(owned.path)+'-wal')
        wal.write_bytes(b'pending')
        self.assertFalse(amd.confirmed(owned,amd.context(GPU,PINS)))
        wal.unlink()
        owned.path.write_bytes(b'changed')
        amd.install(self.home,GPU,PINS,[b'A',b'B'],self.compile,owned)
        self.assertEqual(self.calls,[(b'A',b'B')])

    def test_changed_ownership_during_compile_never_publishes_partial_set(self):
        owned = self.prebuilt(b'A')
        def changed(directory, records):
            self.compile(directory, records)
            owned.path.unlink()
        with self.assertRaisesRegex(ValueError,'changed'):
            amd.install(self.home,GPU,PINS,[b'A',b'B'],changed,owned)
        self.assertEqual(self.calls,[(b'B',)])
        self.assertFalse(list(self.home.iterdir()))

    def test_tool_digest_does_not_relax_output_limit(self):
        binary = self.home/'compiler.dll'
        with binary.open('wb') as f:
            f.truncate((128 << 20) + 1)
        with self.assertRaises(ValueError):
            amd.digest(binary)
        self.assertEqual(amd.tool_digest(binary).hex(),
                         '7ea6ce492b9f2e83db0190808df466a16da53a11f25ba786f46c26821243c687')

    def test_unknown_and_incompatible_targets_never_compile(self):
        bad = [dict(device=0x7551), dict(vendor=1), dict(name='AMD Radeon RX 9070'),
               dict(driver='0.0.0.0'), dict(driver='1.2.3.65536'), dict(family='gfx1201'),
               dict(minimum=amd.ABI + 1), dict(maximum=amd.ABI - 1),
               dict(minimum=float(amd.ABI)), dict(maximum=2**64)]
        for adapter in [None] + [replace(GPU, **d) for d in bad]:
            self.assertIsNone(amd.install(self.home, adapter, PINS, [b'a'], self.compile))
        self.assertEqual(self.calls, [])
        self.assertFalse(list(self.home.iterdir()))

    def test_exact_ownership_dedup_and_reuse(self):
        owned = self.prebuilt(b'PS:24')
        data = [b'PS:24', b'PS:32', b'PS:32', b'CS']
        receipt = amd.install(self.home, GPU, PINS, data, self.compile, owned)
        self.assertEqual(amd.install(self.home, GPU, PINS, data, self.compile,
                                     owned, receipt), receipt)
        self.assertIsNone(amd.install(self.home, GPU, PINS, [b'PS:24'], self.compile, owned))
        self.assertEqual(self.calls, [(b'PS:32', b'CS')])
        self.assertEqual(len(list(self.home.iterdir())), 1)

    def test_changed_context_invalidates_ownership_and_reuse(self):
        owned = self.prebuilt(b'A')
        receipt = amd.install(self.home, GPU, PINS, [b'A', b'B'], self.compile, owned)
        for gpu,pins in [(replace(GPU, driver='32.0.32029.2011'), PINS)] + [
                (GPU, PINS[:i] + (bytes(32),) + PINS[i+1:]) for i in range(3)]:
            new = amd.install(self.home, gpu, pins, [b'A', b'B'], self.compile, owned, receipt)
            self.assertNotEqual(new.key, receipt.key)
            self.assertEqual(self.calls[-1], (b'A', b'B'))
        self.assertEqual(len(self.calls), 5)

    def test_no_unverified_reuse_or_overwrite(self):
        args = (self.home, GPU, PINS, [b'X'], self.compile)
        receipt = amd.install(*args)
        dest = self.home/(receipt.key + '.psdb')
        with self.assertRaises(ValueError):
            amd.install(*args)
        dest.write_bytes(b'Y')
        with self.assertRaises(ValueError):
            amd.install(*args, previous=receipt)
        self.assertEqual(dest.read_bytes(), b'Y')
        self.assertEqual(len(self.calls), 1)

    def test_failed_validation_does_not_publish(self):
        def fail(directory, records):
            self.compile(directory, records)
            raise ValueError('validation failed')
        with self.assertRaisesRegex(ValueError, 'validation failed'):
            amd.install(self.home, GPU, PINS, [b'X'], fail)
        self.assertFalse(list(self.home.iterdir()))


if __name__ == '__main__':
    unittest.main()
