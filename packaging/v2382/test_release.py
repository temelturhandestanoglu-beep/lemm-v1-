"""Behavioral checks for the 2.3.8.2 release and settings-retry gates."""

from pathlib import Path
import tempfile
import unittest

import recipe


class ReleaseTests(unittest.TestCase):
    def test_current_header_passes_and_previous_header_fails(self):
        validate = recipe.component('build').release.require_release_header
        with tempfile.TemporaryDirectory() as temporary:
            header = Path(temporary) / 'resource.h'
            header.write_text('#define VER_FORK_VERSION "2.3.8.1"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            with self.assertRaisesRegex(RuntimeError, '2.3.8.2'):
                validate(header)
            header.write_text('#define VER_FORK_VERSION "2.3.8.2"\n#define VER_FORK_RELEASE_BUILD "final"\n')
            self.assertEqual(validate(header), '2.3.8.2')
        current = Path(__file__).resolve().parents[2] / 'OptiScaler/resource.h'
        if '#define VER_FORK_VERSION \"2.3.8.2\"' in current.read_text():
            self.assertEqual(validate(current), '2.3.8.2')
        else:
            with self.assertRaisesRegex(RuntimeError, '2.3.8.2'):
                validate(current)

    def test_upgrade_lifecycle_uses_current_and_last_delivered_seals(self):
        current = recipe.component('test_nr_submit').release
        new_seal = '1' * 64
        previous_seal = 'd7cd4bafffdd5a51a2ad983be7a8ad00ff145d2143b0de9bdd2bfe53713bdf5e'
        upgrade = [('install-previous', previous_seal), ('update', new_seal), ('rollback', previous_seal),
                   ('reapply', new_seal), ('uninstall', None)]
        self.assertEqual(current.lifecycle_phases('x64', {'critical_sha256': new_seal}), {
            'fresh': [('install', new_seal), ('repair', new_seal), ('uninstall', None)], 'upgrade': upgrade,
        })
        self.assertEqual(current.lifecycle_phases('x86', {'critical_sha256': new_seal}), {'upgrade': upgrade})
        self.assertEqual(current.PREVIOUS_PRODUCT_VERSION, '2.3.8.1')
        self.assertEqual(current.PREVIOUS_SOURCE_MANIFEST, 'evidence/2.3.8.1/source-manifest.json')
        self.assertEqual(current.PREVIOUS_INSTALLER_REVISION, 'b3327ed3adf1a177d1e7f2fe4b363a048979b1f5')
        self.assertEqual(recipe.load('nr_submit').PREVIOUS_SOURCE_MANIFEST, 'evidence/2.3.6/source-manifest.json')

    def test_installer_receipt_relabels_only_exact_version_field(self):
        release = recipe.component('nr_submit')
        original = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.6'}\r\n"
        expected = b"# Earlier 2.3.6 behavior\r\n@{product_version='2.3.8.2'}\r\n"
        self.assertEqual(release.relabel_receipt(original, '2.3.6', release.builder.VERSION), expected)
        for invalid in (expected, original + original):
            with self.assertRaisesRegex(RuntimeError, 'version missing or ambiguous'):
                release.relabel_receipt(invalid, '2.3.6', release.builder.VERSION)


class SettingsRetryTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace

        import settings_retry

        self.fixture = settings_retry
        self.release = release = recipe.component('test_nr_submit').release
        self.arch = 'x86'
        self.ini_path = 'OptiScaler64/OptiScaler.ini'
        self.current = {'source_revision': 'current-source', 'critical_sha256': '1' * 64}
        prior = recipe.UPGRADE_PACKAGE_IDENTITY.copy()
        standard = {'source_revision': 'current-source', 'critical_sha256': '2' * 64}
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.lifecycle = Path(temporary.name) / 'results.json'
        identities = dict(package_identity=self.current, standard_package_identity=standard,
                          previous_package_identity=prior, input_immutable=True)
        release.write(self.lifecycle, dict(passed=True, arch=self.arch, source_revision='current-source',
                                          powershell_executed=True, windows_executed=False, **identities))
        self.source = Path(temporary.name) / 'settings-retry'
        self.source.mkdir()
        self.report = self.source / 'results.json'
        fixture_hash = release.sha(Path(settings_retry.__file__))
        self.layer = SimpleNamespace(standard_identity=standard, snapshot={'revision': 'current-source',
                                      'files': {'packaging/v238/settings_retry.py': fixture_hash}})
        game = Path(temporary.name) / 'nr-v238-retry-test' / 'Game with spaces'
        private = game / 'OptiScaler64/OptiScaler/PrivateNeuralHub'
        self.legacy = ('[DlssNr]\r\nNrBackend=daniel\r\nEnabled=true\r\nApplyAfterRR=auto\r\n'
                       'PresentWithoutUpscaler=true\r\nH024ProfileVersion=1\r\nDanielEnabled=true\r\n'
                       'DanielApplyAfterRR=false\r\nDanielPresentWithoutUpscaler=true\r\nDanielNrPasses=3\r\n'
                       'DanielNrQuality=fast\r\nDanielNrStructure=auto\r\nDanielNrTone=2.000000\r\n'
                       'MochiEnabled=false\r\nMochiApplyAfterRR=false\r\nMochiPresentWithoutUpscaler=false\r\n'
                       '[FrameGen]\r\nEnabled=true\r\nExternal=true\r\nFGNvngxReplacement=Daniel\r\n'
                       f'[DanielMFG]\r\nDataPath={private / "data"}\r\nRuntimePath={private / "runtime"}\r\n').encode()
        self.saved = self.legacy.replace(b'[FrameGen]', b'DanielNrFastEnabled=false\r\n'
                                         b'DanielNrFastStrength=2.3\r\n[FrameGen]')
        (self.source / 'legacy.ini').write_bytes(self.legacy)
        (self.source / 'saved.ini').write_bytes(self.saved)
        protected = {'Game.exe': 'cee685356752abc4288d376d03465e30be7d82a70751425d703b415971e34d53'}
        paths = {
            'DanielMFG/data/fg-original.bin': '16d4e3c81c02faa1d54d8c2ad0376eba12fe3ed6439677ad726ec4ad50089921',
            'DanielMFG/data/nr-original.bin': '8c7f68fdd32db230ba79e8008ebb53fd394cb9f0b6e8e1d06425d2e883c5aa01',
            'DanielMFG/data/index.ini': '0e7366f26d239589eaf01697803e26858cc180bdc6f5e3ae7f0f2823ac58472b',
            'DanielMFG/store/settings.ini': '82b2593cd5b70c2757930be8896d67e161b95b6fd0f0fa62d9a1e79fc26e4973',
            'OptiScaler/PrivateNeuralHub/data/fg-before-update.bin':
                'dbd6952debb6fa5c97e707ae139fe45367bfd2068e74548e22add01550398ca0',
            'OptiScaler/PrivateNeuralHub/data/nr-before-update.bin':
                '8c74dad98dd4ea870bcd2af99e2544dbf91e1b1c67961efd20bfba9bdb7fe8d2',
            'OptiScaler/PrivateNeuralHub/data/index.ini': '97748783aaf5702d5bb4a3ee0c3f54a177cba97cd753cb3c311e3c86600cdf2e',
            'OptiScaler/PrivateNeuralHub/runtime/neuralhub_host.dll':
                '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89',
            'dlssnr-amd.ini': '4d7daebbe65551a74c6cb30bea2a4bd3aa374f122c1bdb31c543fe0af89f6daf',
            'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini':
                '481572483cd93f94cc33395f6d28d0fe69d8457b27874da9285018c35463e172',
            'RTXMFG-Universal.json': '1d767b534187188f78467ff5319aa276fbe8e338218a4cade77f8ea4b88c8798',
            'OptiScaler/plugins/RTXMFG-Universal.json': '1d767b534187188f78467ff5319aa276fbe8e338218a4cade77f8ea4b88c8798',
        }
        protected.update({'OptiScaler64/' + relative: value for relative, value in paths.items()})
        rows = []
        for phase, package, version, prefs in (
            ('install-previous', prior, '2.3.8.1', self.legacy), ('upgrade', self.current, '2.3.8.2', self.legacy),
            ('retry', self.current, '2.3.8.2', self.saved), ('rollback', prior, '2.3.8.1', self.saved),
        ):
            log = self.source / (phase + '.log')
            log.write_text('installer output')
            rows.append(dict(phase=phase, version=version, seal=package['critical_sha256'],
                             source_revision=package['source_revision'], exit_code=0, path=log.name,
                             bytes=log.stat().st_size, sha256=release.sha(log),
                             protected_sha256={**protected, self.ini_path: release.digest(prefs)}))
        self.receipt = dict(schema=1, passed=True, arch=self.arch, source_revision='current-source',
                            fixture_sha256=fixture_hash, lifecycle_sha256=release.sha(self.lifecycle),
                            fixture_game=str(game), powershell_executed=True, windows_executed=False,
                            game_executed=False, gpu_executed=False, neuralhub_executed=False, phases=rows, **identities)

    def verify(self):
        self.release.write(self.report, self.receipt)
        return self.fixture.verify_report(self.source, self.lifecycle, self.release,
                                          self.layer, self.current, self.arch)

    def test_receipt_binds_upgrade_retry_rollback_and_profile_bytes(self):
        self.assertEqual(self.verify(), self.receipt)
        last = self.receipt['phases'][-1]
        seal = last['seal']
        last['seal'] = self.current['critical_sha256']
        with self.assertRaisesRegex(RuntimeError, 'phase'):
            self.verify()
        last['seal'] = seal
        last['protected_sha256'][self.ini_path] = self.release.digest(self.legacy)
        with self.assertRaisesRegex(RuntimeError, 'protected'):
            self.verify()
        last['protected_sha256'][self.ini_path] = self.release.digest(self.saved)
        (self.source / 'saved.ini').write_bytes(self.saved.replace(b'2.3', b'2.0'))
        with self.assertRaisesRegex(RuntimeError, 'Daniel preferences'):
            self.verify()
        (self.source / 'saved.ini').write_bytes(self.saved)
        (self.source / 'retry.log').write_text('altered installer output')
        with self.assertRaisesRegex(RuntimeError, 'log'):
            self.verify()

    def test_receipt_rejects_wrong_input_binding(self):
        for key in ('package_identity', 'standard_package_identity', 'previous_package_identity', 'input_immutable'):
            with self.subTest(key=key):
                original = self.receipt[key]
                self.receipt[key] = False
                try:
                    with self.assertRaisesRegex(RuntimeError, 'inputs'):
                        self.verify()
                finally:
                    self.receipt[key] = original

    def test_receipt_rejects_inactive_profile_and_changed_private_paths(self):
        for old, new in ((b'NrBackend=daniel', b'NrBackend=mochizuki'),
                         (b'FGNvngxReplacement=Daniel', b'FGNvngxReplacement=XeFG'),
                         (b'DataPath=', b'DataPath=other/'), (b'RuntimePath=', b'RuntimePath=other/')):
            with self.subTest(changed=old):
                for name, data in (('legacy.ini', self.legacy), ('saved.ini', self.saved)):
                    (self.source / name).write_bytes(data.replace(old, new))
                for index, row in enumerate(self.receipt['phases']):
                    changed = (self.legacy if index < 2 else self.saved).replace(old, new)
                    row['protected_sha256'][self.ini_path] = self.release.digest(changed)
                with self.assertRaisesRegex(RuntimeError, 'Daniel profile'):
                    self.verify()

    def test_receipt_rejects_extra_saved_profile_edits(self):
        changed = self.saved + b'; unrelated modification\r\n'
        (self.source / 'saved.ini').write_bytes(changed)
        for row in self.receipt['phases'][2:]:
            row['protected_sha256'][self.ini_path] = self.release.digest(changed)
        with self.assertRaisesRegex(RuntimeError, 'Daniel preferences'):
            self.verify()

    def test_receipt_rejects_wrong_model_bytes_consistent_across_all_phases(self):
        for row in self.receipt['phases']:
            row['protected_sha256']['OptiScaler64/DanielMFG/data/nr-original.bin'] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'protected'):
            self.verify()
