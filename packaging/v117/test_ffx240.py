"""FidelityFX SDK 2.4.0 frame generation package update contract (CPU)."""
import hashlib, os, sys, tempfile, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ffx240


class FakeCommon:
    @staticmethod
    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    @staticmethod
    def file_identity(path):
        data = Path(path).read_bytes()
        return {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'architecture': 'x64',
                'exports_sha256': ffx240.EXPORTS}


class Ffx240(unittest.TestCase):
    def test_wrong_sdk_bytes_are_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            for name in ffx240.FILES:
                (Path(t) / name).write_bytes(b'not the signed binary')
            with self.assertRaisesRegex(RuntimeError, 'identity differs'):
                ffx240.read_sdk(t)

    def test_apply_updates_routes_and_refuses_unexpected_base(self):
        saved = {k: dict(v) for k, v in ffx240.FILES.items()}
        try:
            with tempfile.TemporaryDirectory() as t:
                stage = Path(t); (stage / ffx240.ROOT_DIR).mkdir(parents=True)
                data, catalog, manifest = {}, {'components': [{'id': 'optiscaler', 'files': []}]}, {'runtime': []}
                for name, pin in ffx240.FILES.items():
                    old, new = b'old ' + name.encode(), b'new ' + name.encode()
                    (stage / ffx240.ROOT_DIR / name).write_bytes(old)
                    pin.update(previous_sha256=hashlib.sha256(old).hexdigest(), sha256=hashlib.sha256(new).hexdigest())
                    data[name] = new
                    catalog['components'][0]['files'].append({'source': ffx240.ROOT_DIR + name, 'path': 'OptiScaler/' + name})
                    manifest['runtime'].append({'source': ffx240.ROOT_DIR + name, 'destination': 'OptiScaler/' + name})
                info = {}
                record = ffx240.apply(stage, catalog, manifest, info, data, FakeCommon)
                for name, pin in ffx240.FILES.items():
                    self.assertEqual((stage / ffx240.ROOT_DIR / name).read_bytes(), data[name])
                self.assertTrue(all(r['sha256'] == ffx240.FILES[r['path'][11:]]['sha256'] for r in catalog['components'][0]['files']))
                self.assertTrue(all(r['sha256'] == ffx240.FILES[r['destination'][11:]]['sha256'] for r in manifest['runtime']))
                self.assertTrue(record['vulkan_unchanged'])
                with self.assertRaisesRegex(RuntimeError, 'not the pinned'):
                    ffx240.apply(stage, catalog, manifest, {}, data, FakeCommon)
        finally:
            for k, v in saved.items():
                ffx240.FILES[k].clear(); ffx240.FILES[k].update(v)

    @unittest.skipUnless(os.environ.get('LEMMYLEVNI_FFX240'), 'SDK checkout not supplied')
    def test_official_sdk(self):
        data = ffx240.read_sdk(os.environ['LEMMYLEVNI_FFX240'])
        self.assertEqual(set(data), set(ffx240.FILES))


if __name__ == '__main__':
    unittest.main()
