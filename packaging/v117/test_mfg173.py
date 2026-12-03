"""MFG Unlocker 1.7.3 archive and package update contract (CPU, synthetic archives
plus the real official archive when LEMMYLEVNI_MFG173 points to it)."""
import copy, hashlib, io, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mfg173


class FakeCommon:
    @staticmethod
    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    @staticmethod
    def file_identity(path):
        data = Path(path).read_bytes()
        return {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'architecture': 'x64',
                'exports_sha256': mfg173.PIN['exports_sha256']}


def archive(tmp, members):
    path = Path(tmp) / 'MFGUnlocker-v1.7.3.zip'
    with zipfile.ZipFile(path, 'w') as z:
        for name, data in members:
            z.writestr(name, data)
    return path


class Mfg173(unittest.TestCase):
    def test_synthetic_archive_is_rejected_by_identity(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(RuntimeError, 'archive identity differs'):
                mfg173.read_archive(archive(t, [('MFGUnlocker.dll', b'x')]))
            for members in ([('MFGUnlocker.dll', b'x'), ('extra.ini', b'y')], [('../MFGUnlocker.dll', b'x')]):
                with self.assertRaises(RuntimeError):
                    mfg173.read_archive(archive(t, members))

    def test_apply_updates_every_pin_and_keeps_route(self):
        with tempfile.TemporaryDirectory() as t:
            stage = Path(t)
            (stage / 'mfg').mkdir()
            old = b'old'
            (stage / mfg173.DLL).write_bytes(old)
            saved = dict(mfg173.PREVIOUS)
            mfg173.PREVIOUS['dll_sha256'] = hashlib.sha256(old).hexdigest()
            new = b'new 1.7.3 dll'
            pin = dict(mfg173.PIN)
            mfg173.PIN.update(dll_sha256=hashlib.sha256(new).hexdigest(), dll_bytes=len(new))
            try:
                catalog = {'components': [{'id': 'mfg', 'version': '1.7.2', 'files': [
                    {'source': mfg173.DLL, 'path': mfg173.ROUTE, 'scope': 'runtime', 'sha256': 'old'}]}]}
                manifest = {'runtime': [{'source': mfg173.DLL, 'destination': mfg173.ROUTE, 'sha256': 'old'}]}
                info = {'upstream': {'components': [{'id': 'mfg', 'package_files': [{'path': mfg173.DLL}],
                                                     'legal_verification': [{'version': '1.7.2'}]}],
                                     'official': {'mfg': {'tag': 'v1.7.2', 'api_url': 'x'}}},
                        'mfg_upgrade': {'version': '1.7.2'}, 'inherited_components': {'mfg': {'version': '1.7.2'}}}
                record = mfg173.apply(stage, catalog, manifest, info, new, FakeCommon)
                digest = hashlib.sha256(new).hexdigest()
                self.assertEqual((stage / mfg173.DLL).read_bytes(), new)
                self.assertEqual(catalog['components'][0]['files'][0]['sha256'], digest)
                self.assertEqual(catalog['components'][0]['files'][0]['path'], mfg173.ROUTE)
                self.assertEqual(catalog['components'][0]['version'], '1.7.3')
                self.assertEqual(manifest['runtime'][0]['sha256'], digest)
                self.assertEqual(info['upstream']['official']['mfg']['tag'], 'v1.7.3')
                self.assertNotIn('api_url', info['upstream']['official']['mfg'])
                self.assertEqual(info['inherited_components']['mfg']['version'], '1.7.3')
                self.assertEqual(record['previous_version'], '1.7.2')
                self.assertEqual(info['upstream']['components'][0]['legal_verification'][0]['version'], '1.7.3')
                # A DLL that is not the pinned 1.7.2 is never overwritten silently.
                (stage / mfg173.DLL).write_bytes(b'unexpected')
                with self.assertRaisesRegex(RuntimeError, 'not the pinned 1.7.2'):
                    mfg173.apply(stage, copy.deepcopy(catalog), copy.deepcopy(manifest), copy.deepcopy(info), new, FakeCommon)
            finally:
                mfg173.PIN.clear(); mfg173.PIN.update(pin)
                mfg173.PREVIOUS.clear(); mfg173.PREVIOUS.update(saved)

    @unittest.skipUnless(os.environ.get('LEMMYLEVNI_MFG173'), 'official archive not supplied')
    def test_official_archive(self):
        data = mfg173.read_archive(os.environ['LEMMYLEVNI_MFG173'])
        self.assertEqual(hashlib.sha256(data).hexdigest(), mfg173.PIN['dll_sha256'])


if __name__ == '__main__':
    unittest.main()
