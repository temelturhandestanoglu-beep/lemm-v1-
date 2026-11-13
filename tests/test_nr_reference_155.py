"""CPU fixtures only: exercise real reference metrics and benchmark admission."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('nr_compare', ROOT / 'tools/nr-compare-136.py')
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


class ReferenceMetrics(unittest.TestCase):
    def metrics(self, a, b, fmt, pixels=1):
        self.assertTrue(callable(getattr(compare, 'image_metrics', None)), 'Numeric image comparison is missing')
        return compare.image_metrics(a, b, dict(width=pixels, height=1, format=fmt, bytes=len(a)))

    def test_half_rgb_and_alpha_are_separate(self):
        r = self.metrics(struct.pack('<4e', 0, 1, 2, 1), struct.pack('<4e', 1, 3, 4, 0), 10)
        self.assertEqual(r['rgb']['samples'], 3)
        self.assertEqual(r['rgb']['mae'], 5 / 3)
        self.assertAlmostEqual(r['rgb']['rmse'], 3 ** .5)
        self.assertEqual(r['rgb']['max_abs'], 2)
        self.assertEqual(r['alpha']['mae'], 1)

    def test_unorm_and_packed_rgb(self):
        for fmt, a, b, delta in ((28, bytes([0, 10, 20, 255]), bytes([255, 10, 20, 255]), 1),
                                 (87, bytes([0, 10, 20, 255]), bytes([0, 10, 255, 255]), 235 / 255),
                                 (24, struct.pack('<I', 3 << 30), struct.pack('<I', (3 << 30) | 1023), 1)):
            with self.subTest(fmt=fmt):
                r = self.metrics(a, b, fmt)
                self.assertAlmostEqual(r['rgb']['max_abs'], delta)
                self.assertAlmostEqual(r['rgb']['mae'], delta / 3)
                self.assertEqual(r['alpha']['mae'], 0)

    def test_float_hdr_values_are_not_clipped(self):
        r = self.metrics(struct.pack('<4f', -2, 8, 1, 1), struct.pack('<4f', -1, 4, 1, 1), 2)
        self.assertEqual(r['rgb']['max_abs'], 4)

    def test_nonfinite_never_reports_zero_error(self):
        for value in (float('nan'), float('inf'), -float('inf')):
            raw = struct.pack('<4f', value, 0, 0, 1)
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'sonlu'):
                self.metrics(raw, raw, 2)

    def test_bad_layout_and_unknown_formats_fail_closed(self):
        for fmt, raw, pixels in ((10, b'1234567', 1), (999, b'1234', 1), (28, b'1234', 0), (28, b'1234', 2)):
            with self.subTest(fmt=fmt, pixels=pixels), self.assertRaises(ValueError):
                self.metrics(raw, raw, fmt, pixels)


class RepeatedBenchmark(unittest.TestCase):
    def benchmark(self):
        path = ROOT / 'tools/nr-benchmark-155.py'
        self.assertTrue(path.is_file(), 'Repeated benchmark harness is missing')
        spec = importlib.util.spec_from_file_location('nr_benchmark', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def fixture(self, root):
        # Synthetic reports test admission/statistics; they are not GPU evidence.
        pairs = []
        for run in range(3):
            paths = []
            for label, factor in (('A', 1), ('B', 2)):
                path = root / f'{run}-{label}'
                path.mkdir()
                frames = []
                for i in range(8):
                    pixels = struct.pack('<4e', .5, 1, 2, 1)
                    (path / f'cikti-{i}.bin').write_bytes(pixels)
                    frames.append(dict(index=i, input_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
                        output_sha256=hashlib.sha256(pixels).hexdigest(), cpu_wall_ms=factor * (run + 1),
                        texture=dict(width=1, height=1, format=10, bytes=8), model_sha256='c' * 64,
                        real_passes=1, fast_requested_settings='eşleşiyor'))
                report = dict(schema=1, gpu_executed=True, capture_sha256='a' * 64,
                              runtime_sha256=('d' if label == 'A' else 'e') * 64, frames=frames)
                (path / 'sonuc.json').write_text(json.dumps(report), encoding='utf-8')
                paths.append(path)
            pairs.append(paths)
        return pairs

    def test_known_percentiles_and_separate_frame_populations(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            result = m.summarize(self.fixture(Path(tmp)))
            self.assertEqual(len(result['kareler']), 8)
            self.assertEqual(result['kareler'][0]['A_cpu_gonderim_gpu_bekleme_ms'],
                             dict(n=3, p50=2, p95=3, p99=3, min=1, max=3))
            self.assertEqual(result['kareler'][7]['B_cpu_gonderim_gpu_bekleme_ms']['p50'], 4)
            self.assertTrue(result['tum_ciktilar_birebir'])
            self.assertFalse(result['oyun_fps_olculdu'])
            self.assertFalse(result['gpu_stage_olculdu'])

    def test_invalid_or_changed_identity_and_timings_are_rejected(self):
        m = self.benchmark()
        mutations = [lambda r: r.update(gpu_executed=False),
            lambda r: r.update(runtime_sha256='f' * 64),
            lambda r: r.update(capture_sha256='f' * 64),
            lambda r: r['frames'][0].update(model_sha256='f' * 64),
            lambda r: r['frames'][0].update(real_passes=2),
            lambda r: r['frames'][0].update(fast_requested_settings='farklı'),
            lambda r: r['frames'][0].update(cpu_wall_ms=float('nan')),
            lambda r: r['frames'][0].update(cpu_wall_ms=-1),
            lambda r: r['frames'][0].pop('model_sha256')]
        for mutate in mutations:
            with self.subTest(mutation=mutations.index(mutate)), tempfile.TemporaryDirectory() as tmp:
                pairs = self.fixture(Path(tmp)); path = pairs[1][1] / 'sonuc.json'
                report = json.loads(path.read_text()); mutate(report); path.write_text(json.dumps(report))
                with self.assertRaises(ValueError):
                    m.summarize(pairs)

    def test_tampered_output_rejected(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            pairs = self.fixture(Path(tmp)); (pairs[0][0] / 'cikti-0.bin').write_bytes(b'12345678')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                m.summarize(pairs)

    def test_missing_executable_leaves_no_output(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = argparse.Namespace(tekrar=root / 'missing.exe', kayit=root / 'capture',
                a=root / 'a.dll', b=root / 'b.dll', cikti=root / 'output', cift=3)
            with self.assertRaisesRegex(ValueError, 'bulunamadı'):
                m.run(args)
            self.assertFalse(args.cikti.exists())

    def test_capture_exposure_change_breaks_input_identity(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            pairs = self.fixture(Path(tmp)); path = pairs[1][1] / 'sonuc.json'
            report = json.loads(path.read_text())
            # input_sha256 covers the complete .lmr, including exposure/controls.
            report['frames'][0]['input_sha256'] = 'f' * 64
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'Girdi'):
                m.summarize(pairs)

    def test_real_output_comparison_reports_difference_and_instability(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            pairs = self.fixture(Path(tmp)); path = pairs[1][1]
            pixels = struct.pack('<4e', 1.5, 1, 2, 1)
            (path / 'cikti-0.bin').write_bytes(pixels)
            report = json.loads((path / 'sonuc.json').read_text())
            report['frames'][0]['output_sha256'] = hashlib.sha256(pixels).hexdigest()
            (path / 'sonuc.json').write_text(json.dumps(report))
            result = m.summarize(pairs)
            self.assertFalse(result['tum_ciktilar_birebir'])
            self.assertFalse(result['kareler'][0]['tekrarlar_arasi_B_bayt_esligi'])
            metrics = result['karsilastirmalar'][1]['kareler'][0]['kanal_hatasi']
            self.assertEqual(metrics['rgb']['max_abs'], 1)
            self.assertEqual(metrics['alpha']['max_abs'], 0)

    def test_interleaved_configuration_only_whitelisted_keys_can_change(self):
        m = self.benchmark()
        self.assertTrue(callable(getattr(m, 'config_policy', None)), 'Configuration comparability policy missing')
        a = b'[Network]\nFast Passes=0\nOptimized=0\nInterleaved Passes=0\nInterleaved Preset=1\n[Other]\nValue=x\n'
        b = a.replace(b'Interleaved Passes=0', b'Interleaved Passes=3')
        result = m.config_policy(a, b, 'interleaved')
        self.assertEqual(result['izinli_farklar'], ['network.interleavedpasses'])
        for wrong in (b.replace(b'Value=x', b'Value=y'), b.replace(b'Fast Passes=0', b'Fast Passes=1'),
                      b + b'[Network]\nOptimized=0\n', b.replace(b'Passes=3', b'Passes=99')):
            with self.assertRaises(ValueError):
                m.config_policy(a, wrong, 'interleaved')
        with self.assertRaises(ValueError):
            m.config_policy(a, b, 'same')

    def test_optimized_only_quality_is_supported(self):
        m = self.benchmark()
        self.assertTrue(callable(getattr(m, 'config_policy', None)), 'Configuration comparability policy missing')
        for level in ('Balanced', 'Performance', 'Ultra Performance', '2', 'unknown'):
            raw = f'[Network]\nOptimized=1\nOptimized Layers={level}\n'.encode()
            with self.subTest(level=level), self.assertRaises(ValueError):
                m.config_policy(raw, raw, 'same')
        result = m.config_policy(b'[Network]\nOptimized=1\n', b'[Network]\nOptimized=1\n', 'same')
        self.assertEqual(result['optimized_destek'], 'Quality yalnız; gerçek etkinlik GPU raporuyla ayrıca doğrulanmalıdır')

    def test_declared_interleaved_comparison_retains_per_side_pass_identity(self):
        m = self.benchmark()
        self.assertIn('interleaved', __import__('inspect').signature(m.summarize).parameters)
        with tempfile.TemporaryDirectory() as tmp:
            pairs = self.fixture(Path(tmp))
            for pair in pairs:
                for side, path in enumerate(pair):
                    report = json.loads((path / 'sonuc.json').read_text())
                    report['interleaved_comparison'] = True
                    for frame in report['frames']:
                        frame['real_passes'] = 3 if side == 0 else 1
                    (path / 'sonuc.json').write_text(json.dumps(report))
            result = m.summarize(pairs, interleaved=True)
            self.assertEqual(result['kareler'][0]['A_gercek_gecis'], 3)
            self.assertEqual(result['kareler'][0]['B_gercek_gecis'], 1)
            with self.assertRaises(ValueError):
                m.summarize(pairs)

    def test_interleaved_requires_captured_motion_and_roi_matches_capture_geometry(self):
        m = self.benchmark()
        self.assertTrue(callable(getattr(m, 'capture_policy', None)), 'Capture guide/ROI admission missing')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(8):
                header = bytearray(160)
                struct.pack_into('<4IQ', header, 88, 1, 1, 16, 8, 8)
                struct.pack_into('<4IQ', header, 136, 2, 1, 10, 16, 16)
                (root / f'kare-{i}.lmr').write_bytes(header)
            profile = dict(texture=dict(width=2, height=1, format=10, bytes=16))
            m.capture_policy(root, 'interleaved', profile)
            profile['texture']['width'] = 3
            with self.assertRaisesRegex(ValueError, 'ROI'):
                m.capture_policy(root, 'interleaved', profile)
            header = bytearray((root / 'kare-1.lmr').read_bytes()); header[88:112] = bytes(24)
            (root / 'kare-1.lmr').write_bytes(header)
            with self.assertRaisesRegex(ValueError, 'hareket'):
                m.capture_policy(root, 'interleaved', None)

    def test_roi_profile_is_applied_to_verified_output_files(self):
        m = self.benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); pairs = self.fixture(root)
            profile = dict(schema=1, capture_sha256='a' * 64,
                texture=dict(width=1, height=1, format=10, bytes=8),
                regions=[dict(id='manual_hud', role='hud', rect=[0, 0, 1, 1])])
            path = root / 'roi.json'; path.write_text(json.dumps(profile))
            result = m.summarize(pairs, roi_profile=compare.load_rois(path, 'a' * 64))
            roi = result['karsilastirmalar'][0]['kullanici_roi'][0]
            self.assertEqual(roi['id'], 'manual_hud')
            self.assertEqual(roi['zamansal_artik_degisim']['rgb']['max'], 0)


class DeclaredRegions(unittest.TestCase):
    def test_roi_rectangles_and_temporal_residual_are_exact(self):
        self.assertTrue(callable(getattr(compare, 'roi_sequence', None)), 'Declared ROI comparison missing')
        texture = dict(width=2, height=1, format=10, bytes=16)
        rois = [dict(id='hud', role='hud', rect=[0, 0, 1, 1]), dict(id='face', role='ten', rect=[1, 0, 1, 1])]
        a = [struct.pack('<8e', 0, 0, 0, 1, 2, 2, 2, 1)] * 8
        b = [struct.pack('<8e', i % 2, 0, 0, 1, 2, 2, 2, 1) for i in range(8)]
        result = compare.roi_sequence(a, b, texture, rois)
        self.assertEqual(result[0]['kareler'][1]['rgb']['max_abs'], 1)
        self.assertEqual(result[0]['zamansal_artik_degisim']['rgb']['p50'], 0)
        self.assertEqual(result[0]['zamansal_artik_degisim']['rgb']['p95'], 1)
        self.assertEqual(result[0]['zamansal_artik_degisim']['alpha']['p99'], 0)
        self.assertEqual(result[1]['zamansal_artik_degisim']['rgb']['max'], 0)
        self.assertEqual(result[0]['zamansal_artik_degisim']['gecis_sayisi'], 7)

    def test_roi_manifest_pins_capture_and_rejects_invalid_or_implicit_regions(self):
        self.assertTrue(callable(getattr(compare, 'load_rois', None)), 'ROI identity validation missing')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'roi.json'
            valid = dict(schema=1, capture_sha256='a' * 64,
                         texture=dict(width=2, height=1, format=10, bytes=16),
                         regions=[dict(id='hud', role='hud', rect=[0, 0, 1, 1])])
            path.write_text(json.dumps(valid))
            result = compare.load_rois(path, 'a' * 64)
            self.assertEqual(result['manifest_sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
            for rect in ([0, 0, 0, 1], [-1, 0, 1, 1], [1, 0, 2, 1], [0, 0, 1.5, 1]):
                valid['regions'][0]['rect'] = rect; path.write_text(json.dumps(valid))
                with self.subTest(rect=rect), self.assertRaises(ValueError):
                    compare.load_rois(path, 'a' * 64)
            valid['regions'][0]['rect'] = [0, 0, 1, 1]; path.write_text(json.dumps(valid))
            with self.assertRaises(ValueError):
                compare.load_rois(path, 'b' * 64)

    def test_roi_alpha_temporal_changes_are_separate_from_rgb(self):
        texture = dict(width=1, height=1, format=87, bytes=4)
        regions = [dict(id='subtitle', role='hud', rect=[0, 0, 1, 1])]
        a = [bytes([0, 0, 0, 0])] * 8
        b = [bytes([0, 0, 0, 255 * (i % 2)]) for i in range(8)]
        result = compare.roi_sequence(a, b, texture, regions)[0]
        self.assertEqual(result['zamansal_artik_degisim']['alpha']['p50'], 1)
        self.assertEqual(result['zamansal_artik_degisim']['rgb']['max'], 0)


if __name__ == '__main__':
    unittest.main()
