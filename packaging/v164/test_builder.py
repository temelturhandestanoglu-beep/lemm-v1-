"""Executable release-contract tests. Synthetic images are never release inputs."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def pe(machine=0x8664, dll=True):
    data = bytearray(load('package_fixture164', ROOT / 'packaging/v11/tests/fixtures.py').pe_bytes([], machine))
    characteristics = struct.unpack_from('<H', data, 0x96)[0]
    struct.pack_into('<H', data, 0x96, characteristics | 0x2000 if dll else characteristics & ~0x2000)
    return bytes(data)


class ReleaseContract(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE / 'build.py').is_file(), '1.6.4 release builder is missing')
        self.b = load('release164_tested', HERE / 'build.py')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.revision = 'a' * 40

    def test_version_uses_shared_header_and_rejects_ambiguous_or_old_version(self):
        header = self.work / 'resource.h'
        header.write_text('#define VER_FORK_VERSION "1.6.4"\n')
        self.assertEqual(self.b.release_version(header), '1.6.4')
        for content in ('#define VER_FORK_VERSION "1.6.3"\n', '',
                        '#define VER_FORK_VERSION "1.6.4"\n#define VER_FORK_VERSION "1.6.4"\n'):
            header.write_text(content)
            with self.subTest(content=content), self.assertRaisesRegex(RuntimeError, 'version'):
                self.b.release_version(header)

    def test_actual_core_requires_current_banner_and_current_menu_title(self):
        good = b'\x00Lemmylevni 1.6.4\x00' + b'1.6.4-lemmylevni\x00'
        self.b.validate_core_version(good)
        for data in (b'Lemmylevni 1.6.4', b'1.6.4-lemmylevni', good + b'Lemmylevni 1.4.0',
                     good.replace(b'1.6.4', b'1.6.3')):
            with self.subTest(data=data), self.assertRaisesRegex(RuntimeError, 'version|title'):
                self.b.validate_core_version(data)

    def baseline(self):
        root = self.work / 'base'
        put(root / 'runtime.dat', b'base asset\x00\xff')
        manifest = dict(version='1.6.3', source_revision=self.b.BASE_REVISION, package_kind='full',
                        files=[dict(path='runtime.dat', bytes=12, sha256=digest(b'base asset\x00\xff'))])
        data = (json.dumps(manifest) + '\n').encode()
        put(root / 'installer/release-manifest.json', data)
        critical = (digest(data) + '\tinstaller/release-manifest.json\n' +
                    digest(b'base asset\x00\xff') + '\truntime.dat\n').encode()
        put(root / 'installer/critical-files.txt', critical)
        return root, digest(data), digest(critical)

    def test_complete_pinned_baseline_rejects_changed_missing_extra_and_linked_assets(self):
        base, manifest_pin, critical_pin = self.baseline()
        with patch.multiple(self.b, BASE_MANIFEST_SHA256=manifest_pin, BASE_CRITICAL_SHA256=critical_pin):
            self.assertEqual(self.b.verify_base(base)['version'], '1.6.3')
            (base / 'runtime.dat').write_bytes(b'tampered')
            with self.assertRaisesRegex(RuntimeError, 'baseline asset'):
                self.b.verify_base(base)
            (base / 'runtime.dat').unlink()
            with self.assertRaisesRegex(RuntimeError, 'inventory'):
                self.b.verify_base(base)
            (base / 'runtime.dat').write_bytes(b'base asset\x00\xff')
            (base / 'extra').write_text('unlisted')
            with self.assertRaisesRegex(RuntimeError, 'inventory'):
                self.b.verify_base(base)
            (base / 'extra').unlink()
            (base / 'runtime.dat').unlink()
            outside = self.work / 'outside'; outside.write_bytes(b'base asset\x00\xff')
            (base / 'runtime.dat').symlink_to(outside)
            with self.assertRaisesRegex(RuntimeError, 'linked'):
                self.b.verify_base(base)

    def test_wrong_baseline_manifest_or_critical_pin_rejects_before_copy(self):
        base, _, _ = self.baseline()
        with self.assertRaisesRegex(RuntimeError, 'baseline manifest'):
            self.b.verify_base(base)
        with patch.object(self.b, 'BASE_MANIFEST_SHA256', digest((base / 'installer/release-manifest.json').read_bytes())):
            with self.assertRaisesRegex(RuntimeError, 'critical'):
                self.b.verify_base(base)

    def regression(self):
        cases = []
        for index, name in enumerate(sorted(self.b.REQUIRED_REGRESSIONS)):
            log = f'{index}.log'; data = ('executed ' + name + '\n').encode()
            put(self.work / log, data)
            cases.append(dict(name=name, passed=True, exit_code=0, expected_exit=0,
                              command=['python3', name + '.py'], log=log, log_sha256=digest(data)))
        return dict(version='1.6.4', passed=True, source_revision=self.revision, source_unchanged=True,
                    fixture_payload=False, cases=cases)

    def test_regression_rejects_stale_fixture_missing_cases_and_forged_success(self):
        good = self.regression()
        self.b.validate_regression(good, self.revision, self.work)
        deltas = [dict(passed=False), dict(version='1.6.3'), dict(source_revision='b' * 40),
                  dict(source_unchanged=False), dict(fixture_payload=True), dict(fixture_build=True), dict(cases=[]),
                  dict(cases=good['cases'][:-1]), dict(cases=good['cases'] + [good['cases'][0]])]
        for delta in deltas:
            with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'regression'):
                self.b.validate_regression({**good, **delta}, self.revision, self.work)
        forged = copy.deepcopy(good); forged['cases'][0]['exit_code'] = 1
        with self.assertRaisesRegex(RuntimeError, 'regression'):
            self.b.validate_regression(forged, self.revision, self.work)
        (self.work / good['cases'][0]['log']).write_text('changed evidence')
        with self.assertRaisesRegex(RuntimeError, 'regression'):
            self.b.validate_regression(good, self.revision, self.work)

    def test_mandatory_positive_cannot_be_relabelled_as_expected_failure(self):
        good = self.regression()
        for name in sorted(self.b.REQUIRED_REGRESSIONS):
            forged = copy.deepcopy(good)
            case = next(row for row in forged['cases'] if row['name'] == name)
            case.update(command=['false'], exit_code=1, expected_exit=1, negative_control=True)
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, 'regression'):
                self.b.validate_regression(forged, self.revision, self.work)

    def test_separate_explicit_negative_control_keeps_its_expected_failure(self):
        report = self.regression()
        command = [sys.executable, '-c', 'print("expected rejection"); raise SystemExit(3)']
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, 3)
        log = 'explicit-negative.log'
        put(self.work / log, result.stdout + result.stderr)
        report['cases'].append(dict(name='separate-negative-control', passed=True,
                                    command=command, exit_code=result.returncode, expected_exit=3,
                                    negative_control=True, log=log, log_sha256=digest(result.stdout + result.stderr)))
        self.b.validate_regression(report, self.revision, self.work)

    def test_bridge_trace_and_canvas_lifetime_evidence_are_required(self):
        complete = self.regression()
        for name in ('test_bridge_trace_162', 'test_canvas_lifetime162'):
            if not any(row['name'] == name for row in complete['cases']):
                data = ('executed ' + name + '\n').encode()
                log = name + '.log'; put(self.work / log, data)
                complete['cases'].append(dict(name=name, passed=True, exit_code=0, expected_exit=0,
                                              command=['python3', name + '.py'], log=log, log_sha256=digest(data)))
        self.b.validate_regression(complete, self.revision, self.work)
        for name in ('test_bridge_trace_162', 'test_canvas_lifetime162'):
            incomplete = copy.deepcopy(complete)
            incomplete['cases'] = [row for row in incomplete['cases'] if row['name'] != name]
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, 'regression'):
                self.b.validate_regression(incomplete, self.revision, self.work)

    def test_current_and_previous_release_gates_are_all_required(self):
        previous = load('release163_previous_gates', ROOT / 'packaging/v163/build.py')
        required = previous.REQUIRED_REGRESSIONS | {
            'test_f5_recovery_report', 'test_f5_recovery_vulkan', 'full-package-164-builder',
            'test_release_source164', 'test-turkish-ui', 'test_presentation_observer',
            'model-identity', 'test_nr_model_producer_identity', 'test_nr_build_contract164', 'f5-copy-sm5', 'test_mochizuki_fast_status',
            'native_vulkan', 'native_vulkan_negative_scale',
            'test_dlssg_present_packets', 'test_dlssg_present_intervals', 'test_smooth_region163', 'test_f5_guide_safety',
            'test_dlssg_output_rate', 'test_overlay_1471', 'full-package-163-builder',
            'test_smooth_region163_vulkan',
            'test_f5_smooth_bytecode163',
            'test_game_test_report',
            'test_daniel_ngx_bridge', 'test_daniel_runtime', 'test_daniel_bootstrap',
            'test_daniel_input_hooks', 'test_daniel_selection', 'test_daniel_provider_session',
            'test_daniel_vulkan_gate', 'test_daniel_init_routes', 'test_daniel_shutdown_routes',
            'test_daniel_game_flow', 'test_daniel_loader_routes',
            'test_custom_fg_runtime', 'test_custom_fg_display_count', 'test_host_fg_switch',
            'test_anr_routes', 'test_fg_menu_policy', 'test_bridge_anr_shortcut',
            'test_fsr4_anr_input', 'test_fsr30_anr_adapter',
        }
        complete = self.regression()
        present = {row['name'] for row in complete['cases']}
        for name in sorted(required - present):
            data = ('executed ' + name + '\n').encode()
            log = name + '.log'; put(self.work / log, data)
            complete['cases'].append(dict(name=name, passed=True, exit_code=0, expected_exit=0,
                                          command=['python3', name + '.py'], log=log, log_sha256=digest(data)))
        self.b.validate_regression(complete, self.revision, self.work)
        for name in sorted(required):
            incomplete = copy.deepcopy(complete)
            incomplete['cases'] = [row for row in incomplete['cases'] if row['name'] != name]
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, 'regression'):
                self.b.validate_regression(incomplete, self.revision, self.work)

    def test_b18_lock_is_exactly_the_delivered_162_lock(self):
        self.assertEqual((HERE / 'anr-b18.json').read_bytes(),
                         (ROOT / 'packaging/v162/anr-b18.json').read_bytes())

    def binary_report(self, role='dxgi', machine=0x14c, dll=True):
        binary = self.work / ('OptiScalerDx9Host.exe' if role == 'host' else role + '.dll')
        binary.write_bytes(pe(machine, dll))
        sources = {'source.cpp': digest(b'actual source'), 'dependency.h': digest(b'actual header')}
        report = dict(passed=True, source_revision=self.revision, sha256=digest(binary.read_bytes()),
                      bytes=binary.stat().st_size, source_matches_revision=True, source_unchanged=True,
                      source_sha256=sources, source_sha256_after=sources, proxy_kind=role)
        return binary, report, sources

    def test_binary_report_rejects_stale_wrong_kind_incomplete_or_changed_sources(self):
        binary, good, sources = self.binary_report()
        identity = self.b.validate_binary(binary, good, self.revision, 'dxgi', sources)
        self.assertEqual(identity['architecture'], 'x86')
        deltas = [dict(passed=False), dict(fixture=True), dict(fixture_build=True), dict(source_revision='b' * 40),
                  dict(sha256='0' * 64), dict(bytes=0), dict(source_matches_revision=False),
                  dict(source_unchanged=False), dict(proxy_kind='d3d9'),
                  dict(source_sha256={'source.cpp': sources['source.cpp']}),
                  dict(source_sha256_after={'source.cpp': sources['source.cpp']}),
                  dict(source_sha256={**sources, 'extra.h': '0' * 64})]
        for delta in deltas:
            with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'build|source|kind'):
                self.b.validate_binary(binary, {**good, **delta}, self.revision, 'dxgi', sources)

    def test_binary_machine_role_and_abi_are_enforced(self):
        for role, machine, dll in [('dxgi', 0x8664, True), ('dxgi', 0x14c, False), ('host', 0x14c, False)]:
            binary, report, sources = self.binary_report(role, machine, dll)
            with self.subTest(role=role, machine=machine, dll=dll), self.assertRaisesRegex(RuntimeError, 'architecture|role'):
                self.b.validate_binary(binary, report, self.revision, role, sources)
        binary, report, sources = self.binary_report()
        with self.assertRaisesRegex(RuntimeError, 'export'):
            self.b.validate_binary(binary, report, self.revision, 'dxgi', sources,
                                   baseline_exports='0' * 64)

    def test_three_proxy_pins_change_atomically_and_unknown_layout_rejects(self):
        path = self.work / 'layout.ps1'
        old = {'d3d9': 'a' * 64, 'dxgi': 'b' * 64, 'opengl32': 'c' * 64}
        new = {'d3d9': 'd' * 64, 'dxgi': 'e' * 64, 'opengl32': 'f' * 64}
        original = ("$pins=@{'d3d9.dll'='" + 'a' * 64 + "';'dxgi.dll'='" + 'b' * 64 +
                    "';'opengl32.dll'='" + 'c' * 64 + "'}\r\n# intact\r\n").encode()
        path.write_bytes(original)
        self.b.refresh_proxy_pins(path, old, new)
        expected = original.replace(b'a' * 64, b'd' * 64).replace(b'b' * 64, b'e' * 64).replace(b'c' * 64, b'f' * 64)
        self.assertEqual(path.read_bytes(), expected)
        with self.assertRaisesRegex(RuntimeError, 'pin'):
            self.b.refresh_proxy_pins(path, old, new)
        self.assertEqual(path.read_bytes(), expected)
        path.write_bytes(original.replace(b'c' * 64, b'x' * 64))
        before = path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, 'pin'):
            self.b.refresh_proxy_pins(path, old, new)
        self.assertEqual(path.read_bytes(), before)

    def addon(self):
        routes = json.loads((ROOT / 'packaging/v158/anr-b16.json').read_text())
        lock = copy.deepcopy(routes); lock['artifact']['version'] = 'V.B18'
        archive = self.work / 'addon.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            for row in lock['files'] + lock['licenses']:
                member = row['source'].removeprefix('anr-addon/')
                data = pe() if member.endswith('.dll') else ('B18 fixture ' + member).encode()
                row['sha256'] = digest(data); row['bytes'] = len(data)
                z.writestr(member, data)
            z.writestr('install.ps1', b'must never be deployed')
        lock['artifact']['sha256'] = digest(archive.read_bytes())
        lock['artifact']['bytes'] = archive.stat().st_size
        return archive, lock

    def test_whole_addon_mapping_and_hashes_reject_mixed_provider_set(self):
        archive, lock = self.addon()
        assets = self.b.read_addon(archive, lock)
        self.assertEqual(len(assets), 21)
        self.assertNotIn('install.ps1', assets)
        for bad in (lambda v: v['files'].pop(),
                    lambda v: v['files'][0].update(sha256='0' * 64),
                    lambda v: v['files'][0].update(destination='OptiScaler/streamline/nvngx_dlssg.dll'),
                    lambda v: v['files'].append(copy.deepcopy(v['files'][0]))):
            changed = copy.deepcopy(lock); bad(changed)
            with self.subTest(changed=changed['files'][0]), self.assertRaisesRegex(RuntimeError, 'ANR|B18'):
                self.b.read_addon(archive, changed)
        archive.write_bytes(archive.read_bytes() + b'mixed')
        with self.assertRaisesRegex(RuntimeError, 'B18'):
            self.b.read_addon(archive, lock)

    def test_addon_stages_all_21_routes_preserving_standard_provider_and_installer(self):
        archive, lock = self.addon()
        assets = self.b.read_addon(archive, lock)
        root = self.work / 'stage'
        catalog = {'components': [{'id': 'anr', 'version': 'V.B18', 'files': []}]}
        for row in lock['files'] + lock['licenses']:
            source = 'bundled/' + row['destination']; data = assets[row['destination']]
            put(root / source, data)
            catalog['components'][0]['files'].append(dict(path=row['destination'], source=source,
                                                         sha256=digest(data), bytes=len(data)))
        put(root / 'bundled/OptiScaler/streamline/nvngx_dlssg.dll', b'STANDARD KEEP')
        put(root / 'installer/h024/install.ps1', b'PROJECT KEEP')
        self.b.stage_anr_assets(root, catalog, lock, assets)
        self.assertEqual(catalog['components'][0]['version'], 'V.B18')
        for row in catalog['components'][0]['files']:
            self.assertEqual((root / row['source']).read_bytes(), assets[row['path']])
            self.assertEqual(row['sha256'], digest(assets[row['path']]))
        self.assertEqual((root / 'bundled/OptiScaler/streamline/nvngx_dlssg.dll').read_bytes(), b'STANDARD KEEP')
        self.assertEqual((root / 'installer/h024/install.ps1').read_bytes(), b'PROJECT KEEP')
        self.assertFalse((root / 'install.ps1').exists())


    def test_b18_preservation_rejects_older_version_and_changed_starting_assets(self):
        archive, lock = self.addon()
        assets = self.b.read_addon(archive, lock)
        root = self.work / 'b18-preservation'
        catalog = {'components': [{'id': 'anr', 'version': 'V.B18', 'files': []}]}
        for row in lock['files'] + lock['licenses']:
            source = 'bundled/' + row['destination']; data = assets[row['destination']]
            put(root / source, data)
            catalog['components'][0]['files'].append(dict(path=row['destination'], source=source,
                                                         sha256=digest(data), bytes=len(data)))
        original = {name: (root / ('bundled/' + name)).read_bytes() for name in assets}
        catalog['components'][0]['version'] = 'V.B16'
        with self.assertRaisesRegex(RuntimeError, 'ANR|B18'):
            self.b.stage_anr_assets(root, catalog, lock, assets)
        catalog['components'][0]['version'] = 'V.B18'
        row = catalog['components'][0]['files'][-1]
        changed = b'different inherited provider bytes'
        (root / row['source']).write_bytes(changed)
        row.update(sha256=digest(changed), bytes=len(changed))
        before = {name: (root / ('bundled/' + name)).read_bytes() for name in assets}
        with self.assertRaisesRegex(RuntimeError, 'ANR|B18'):
            self.b.stage_anr_assets(root, catalog, lock, assets)
        self.assertEqual({name: (root / ('bundled/' + name)).read_bytes() for name in assets}, before)
        (root / row['source']).write_bytes(original[row['path']])
        row.update(sha256=digest(original[row['path']]), bytes=len(original[row['path']]))
        self.b.stage_anr_assets(root, catalog, lock, assets)
        self.assertEqual({name: (root / ('bundled/' + name)).read_bytes() for name in assets}, original)

    def test_installer_checks_all_unchanged_b18_files_in_both_packages(self):
        installer_path = HERE / 'test_install.py'
        self.assertTrue(installer_path.is_file(), '1.6.4 installer matrix is missing')
        installer = load('installer164_anr_check', installer_path)
        archive, lock = self.addon()
        assets = self.b.read_addon(archive, lock)
        package, baseline = self.work / 'new-package', self.work / 'old-package'
        for root in (package, baseline):
            for dest, data in assets.items():
                put(root / 'bundled' / dest, data)
        evidence = installer.verify_unchanged_anr(package, baseline, lock)
        self.assertEqual(evidence, dict(version='V.B18', files=21, bytes_unchanged=True))
        for root in (package, baseline):
            for row in lock['files'] + lock['licenses']:
                with self.subTest(root=root.name, path=row['destination']):
                    path = root / 'bundled' / row['destination']; data = path.read_bytes()
                    path.write_bytes(data + b'changed')
                    with self.assertRaisesRegex(AssertionError, 'ANR|B18'):
                        installer.verify_unchanged_anr(package, baseline, lock)
                    path.unlink()
                    with self.assertRaisesRegex(AssertionError, 'ANR|B18'):
                        installer.verify_unchanged_anr(package, baseline, lock)
                    path.write_bytes(data)
        installer.verify_unchanged_anr(package, baseline, lock)

    def test_installer_exposes_mixed_controls_for_six_rebuilt_components(self):
        installer_path = HERE / 'test_install.py'
        self.assertTrue(installer_path.is_file(), '1.6.4 installer matrix is missing')
        result = subprocess.run([sys.executable, '-B', str(installer_path), '--help'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for role in ('core', 'host', 'runtime', 'proxy', 'd3d9-proxy', 'opengl-proxy'):
            self.assertIn('mixed-' + role, result.stdout)
        for role in ('anr-provider', 'anr-adapter'):
            self.assertNotIn('mixed-' + role, result.stdout)
            self.assertIn('tampered-' + role, result.stdout)
            self.assertIn('missing-' + role, result.stdout)

    def test_installer_records_identical_rebuilt_transport_without_fake_rejection(self):
        installer = load('installer164_identical_transport', HERE / 'test_install.py')
        archive, lock = self.addon()
        assets = self.b.read_addon(archive, lock)
        package, baseline = self.work / 'new-package', self.work / 'old-package'
        for root, version in ((package, '1.6.4'), (baseline, '1.6.3')):
            for dest, data in assets.items():
                put(root / 'bundled' / dest, data)
            put(root / 'BUILD-INFO.json', json.dumps(dict(product_version=version,
                source_revision=self.revision)).encode())
            put(root / 'installer/release-manifest.json', json.dumps(dict(version=version)).encode())
            for kind, name in (('host', 'OptiScalerDx9Host.exe'), ('proxy', 'dxgi.dll'),
                               ('d3d9-proxy', 'd3d9.dll'), ('opengl-proxy', 'opengl32.dll')):
                put(root / 'opennr/x86' / name, pe(0x8664 if kind == 'host' else 0x14c, kind != 'host'))
        fixture_script = self.work / 'recipe/test_install.py'
        put(fixture_script.parent / 'anr-b18.json', json.dumps(lock).encode())
        evidence_dir = self.work / 'installer-evidence'
        names = ['mixed-' + role for role in ('host', 'proxy', 'd3d9-proxy', 'opengl-proxy')]
        argv = [str(fixture_script), '--package', str(package), '--base', str(baseline),
                '--pwsh', str(self.work / 'must-not-execute'), '--out', str(evidence_dir),
                '--cases', *names]
        with patch.object(installer, '__file__', str(fixture_script)), patch.object(sys, 'argv', argv):
            installer.main()
        result = json.loads((evidence_dir / 'results.json').read_text())
        self.assertTrue(result['passed'])
        self.assertEqual(result['commands'], [])
        self.assertFalse(result['powershell_executed'])
        self.assertEqual([row['name'] for row in result['cases']], names)
        for row in result['cases']:
            self.assertFalse(row['applicable'])
            self.assertTrue(row['byte_identical_to_baseline'])
            self.assertFalse(row['previous_release_binary_rejected'])

    def replacement_fixture(self):
        root = self.work / 'replacement-tree'
        catalog = {'source_revision': 'b' * 40, 'components': [
            {'id': 'core', 'version': '1.6.3', 'files': []},
            {'id': 'bridges', 'version': '1.4.1', 'files': []},
            {'id': 'mochi', 'version': 'historical', 'files': []}]}
        info = {'mochi_runtime_source_revision': 'c' * 40, 'mochi_build': {'sha256': 'd' * 64},
                'base_package_sha256': 'e' * 64, 'x86_transport': []}
        replacements = {}
        for role, relative in self.b.ROUTES.items():
            image = pe(0x14c if role in ('dxgi', 'd3d9', 'opengl32') else 0x8664, role != 'host')
            put(root / relative, image)
            identity = self.b.common.file_identity(root / relative)
            row = dict(source=relative, path='@host' if role == 'core' else Path(relative).name,
                       scope='game' if role in self.b.PROXIES else 'runtime', **identity)
            catalog['components'][0 if role == 'core' else (2 if role == 'nr-runtime' else 1)]['files'].append(row)
            if role not in ('core', 'nr-runtime'):
                info['x86_transport'].append(dict(path=relative, inherited_pinned_binary=True,
                    rebuilt=False, inherited_from_package_sha256='e' * 64, **identity))
            candidate = self.work / 'candidates' / Path(relative).name
            put(candidate, image + b'new production image ' + role.encode())
            new = self.b.common.file_identity(candidate)
            report = dict(passed=True, source_revision=self.revision, sha256=new['sha256'], bytes=new['bytes'])
            replacements[role] = (candidate, report, new)
        old = {kind: next(r['sha256'] for c in catalog['components'] for r in c['files']
                         if r['source'] == f'opennr/x86/{kind}.dll') for kind in self.b.PROXIES}
        put(root / 'installer/h024/layout.ps1', ("$pins=@{" + ';'.join(
            "'" + kind + ".dll'='" + old[kind] + "'" for kind in self.b.PROXIES) + "}\r\n").encode())
        return root, catalog, info, replacements

    def test_all_six_rebuilt_bytes_and_provenance_replace_only_their_roles(self):
        self.assertTrue(hasattr(self.b, 'replace_binaries'), 'six-binary staging is missing')
        root, catalog, info, replacements = self.replacement_fixture()
        self.b.replace_binaries(root, catalog, info, replacements, self.revision)
        self.assertEqual(catalog['source_revision'], self.revision)
        bridges = catalog['components'][1]
        for role, (candidate, report, identity) in replacements.items():
            relative = self.b.ROUTES[role]
            self.assertEqual((root / relative).read_bytes(), candidate.read_bytes())
            row = next(r for c in catalog['components'] for r in c['files'] if r['source'] == relative)
            self.assertEqual(row['sha256'], identity['sha256'])
            if role not in ('core', 'nr-runtime'):
                record = next(r for r in info['x86_transport'] if r['path'] == relative)
                self.assertEqual(record['source_revision'], self.revision)
                self.assertTrue(record['rebuilt']); self.assertFalse(record['inherited_pinned_binary'])
                self.assertNotIn('inherited_from_package_sha256', record)
                self.assertEqual(record['build'], report)
        self.assertEqual(info['helper_host'], bridges['helper_host'])
        self.assertEqual(info['helper_host']['source_revision'], self.revision)
        self.assertEqual(info['mochi_runtime_source_revision'], self.revision)
        self.assertEqual(info['mochi_build'], replacements['nr-runtime'][1])
        self.assertTrue(info['mochi_runtime_rebuilt'])
        self.assertFalse(info['mochi_runtime_inherited_pinned_binary'])
        mochi = next(c for c in catalog['components'] if c['id'] == 'mochi')
        self.assertEqual(mochi['runtime_build']['build'], replacements['nr-runtime'][1])
        self.assertEqual(info['base_package_sha256'], 'e' * 64)
        for kind in ('dxgi', 'd3d9', 'opengl32'):
            self.assertEqual(bridges[kind + '_proxy']['build'], replacements[kind][1])

    def test_missing_rebuilt_role_or_changed_export_contract_cannot_partially_replace(self):
        self.assertTrue(hasattr(self.b, 'replace_binaries'), 'six-binary staging is missing')
        root, catalog, info, replacements = self.replacement_fixture()
        before = {relative: (root / relative).read_bytes() for relative in self.b.ROUTES.values()}
        with self.assertRaisesRegex(RuntimeError, 'six|role'):
            self.b.replace_binaries(root, catalog, info,
                                    {k: v for k, v in replacements.items() if k != 'host'}, self.revision)
        catalog['components'][1]['files'][-1]['exports_sha256'] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'export'):
            self.b.replace_binaries(root, catalog, info, replacements, self.revision)
        self.assertEqual({relative: (root / relative).read_bytes() for relative in self.b.ROUTES.values()}, before)

    def test_seal_covers_every_file_runtime_route_and_new_metadata(self):
        self.assertTrue(hasattr(self.b, 'seal'), 'package sealing is missing')
        root = self.work / 'seal'
        put(root / 'runtime.bin', b'current bytes')
        put(root / 'evidence/build.json', b'{"passed": true}\n')
        manifest = dict(version='1.6.4', source_revision=self.revision,
                        runtime=[dict(destination='installed.bin', source='runtime.bin', sha256='0' * 64)])
        self.b.seal(root, manifest)
        result = self.b.verify_seal(root)
        self.assertEqual(result['version'], '1.6.4')
        self.assertEqual(result['runtime'][0]['sha256'], digest(b'current bytes'))
        self.assertIn('evidence/build.json', {r['path'] for r in result['files']})
        self.assertIn('installed.bin\t' + digest(b'current bytes') + '\truntime.bin',
                      (root / 'installer/runtime-files.txt').read_text())
        (root / 'runtime.bin').write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError, 'identity|hash'):
            self.b.verify_seal(root)


    def test_core_full_clean_snapshot_identity_is_required(self):
        shader_tool = load('release164_smooth_test', ROOT / 'tools/build-f5-smooth-shader.py')
        shader, bytecode = shader_tool.read_checked(ROOT)
        binary = self.work / 'OptiScaler.dll'
        prefix = pe() + b'Lemmylevni 1.6.4\x00' + b'1.6.4-lemmylevni\x00'
        binary.write_bytes(prefix + bytecode)
        snapshot = dict(schema=1, revision=self.revision, files={'OptiScaler/source.cpp': 'b' * 64})
        snapshot_sha = digest(json.dumps(snapshot, sort_keys=True, separators=(',', ':'),
                                          ensure_ascii=False).encode())
        report = dict(passed=True, source_revision=self.revision, sha256=digest(binary.read_bytes()),
                      bytes=binary.stat().st_size, source_matches_revision=True, source_unchanged=True,
                      source_manifest_sha256=snapshot_sha, source_manifest_sha256_after=snapshot_sha,
                      source_file_count=1, full_clean_build=True,
                      f5_smooth_shader=dict(passed=True, shader_compiled=True, source_unchanged=True,
                          **{key: shader[key] for key in ('profile', 'entrypoint', 'bytecode_sha256', 'bytes', 'compiler')}))
        try:
            identity = self.b.validate_binary(binary, report, self.revision, 'core', snapshot)
        except RuntimeError as exc:
            self.fail('clean core snapshot contract rejected: ' + str(exc))
        self.assertEqual(identity['architecture'], 'x64')
        for delta in (dict(full_clean_build=False), dict(source_file_count=0),
                      dict(source_manifest_sha256='0' * 64), dict(source_manifest_sha256_after='0' * 64)):
            with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'source|clean'):
                self.b.validate_binary(binary, {**report, **delta}, self.revision, 'core', snapshot)
        for delta in ({}, {**report['f5_smooth_shader'], 'shader_compiled': False},
                      {**report['f5_smooth_shader'], 'bytecode_sha256': '0' * 64}):
            with self.subTest(shader=delta), self.assertRaisesRegex(RuntimeError, 'Smooth'):
                self.b.validate_binary(binary, {**report, 'f5_smooth_shader': delta}, self.revision, 'core', snapshot)
        binary.write_bytes(prefix)
        report.update(bytes=len(prefix), sha256=digest(prefix))
        with self.assertRaisesRegex(RuntimeError, 'Smooth'):
            self.b.validate_binary(binary, report, self.revision, 'core', snapshot)


    def test_nr_runtime_requires_full_same_commit_snapshot_six_units_and_clean_report(self):
        binary = self.work / 'MochizukiNrRuntime.dll'
        binary.write_bytes(pe())
        snapshot = dict(schema=1, revision=self.revision, files={'OptiScaler/runtime.cpp': 'b' * 64})
        source_recipe = load('release164_nr_snapshot', ROOT / 'packaging/h025/rebuild/source_identity.py')
        snapshot_sha = source_recipe.snapshot_digest(snapshot)
        report = dict(passed=True, source_revision=self.revision, source_commit=self.revision,
            sha256=digest(binary.read_bytes()), bytes=binary.stat().st_size,
            source_matches_revision=True, source_unchanged=True, full_clean_build=True,
            source_manifest_sha256=snapshot_sha, source_manifest_sha256_after=snapshot_sha,
            source_file_count=1, compiled_translation_units=6, native_runtime_dll_only=True)
        self.b.validate_binary(binary, report, self.revision, 'nr-runtime', snapshot)
        deltas = [dict(passed=False), dict(fixture=True), dict(source_revision='c' * 40),
            dict(source_matches_revision=False), dict(source_unchanged=False), dict(full_clean_build=False),
            dict(source_manifest_sha256='0' * 64), dict(source_manifest_sha256_after='0' * 64),
            dict(source_file_count=0), dict(compiled_translation_units=5), dict(native_runtime_dll_only=False),
            dict(source_commit='c' * 40)]
        for delta in deltas:
            with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'build|source|six'):
                self.b.validate_binary(binary, {**report, **delta}, self.revision, 'nr-runtime', snapshot)
        old = dict(passed=True, source_revision=self.revision, source_commit=self.revision,
            sha256=report['sha256'], bytes=report['bytes'], compiled_translation_units=6,
            native_runtime_dll_only=True, source_manifest_sha256=snapshot_sha)
        with self.assertRaisesRegex(RuntimeError, 'build'):
            self.b.validate_binary(binary, old, self.revision, 'nr-runtime', snapshot)
        with self.assertRaisesRegex(RuntimeError, 'export'):
            self.b.validate_binary(binary, report, self.revision, 'nr-runtime', snapshot, baseline_exports='0' * 64)
        binary.write_bytes(pe(0x14c))
        x86_report = {**report, 'sha256': digest(binary.read_bytes()), 'bytes': binary.stat().st_size}
        with self.assertRaisesRegex(RuntimeError, 'architecture'):
            self.b.validate_binary(binary, x86_report, self.revision, 'nr-runtime', snapshot)
        binary.write_bytes(pe())
        binary.write_bytes(binary.read_bytes()+b'modified runtime')
        with self.assertRaisesRegex(RuntimeError, 'build'):
            self.b.validate_binary(binary, report, self.revision, 'nr-runtime', snapshot)
        binary.unlink()
        with self.assertRaisesRegex(RuntimeError, 'missing'):
            self.b.validate_binary(binary, report, self.revision, 'nr-runtime', snapshot)

    def test_nr_build_recipe_rejects_old_missing_or_modified_recipe_hashes(self):
        report = dict(source_commit=self.revision,
            build_script_sha256=self.b.sha(ROOT / 'packaging/h025/rebuild/build-mochizuki-cross.py'),
            upstream_recipe_sha256=self.b.sha(ROOT / 'tools/build-mochizuki-runtime.cmd'))
        self.b.validate_build_recipe(report, self.revision, 'nr-runtime')
        for key in ('build_script_sha256', 'upstream_recipe_sha256', 'source_commit'):
            bad = dict(report); bad.pop(key)
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, 'recipe|commit'):
                self.b.validate_build_recipe(bad, self.revision, 'nr-runtime')
            bad = {**report, key: '0' * (40 if key == 'source_commit' else 64)}
            with self.subTest(changed=key), self.assertRaisesRegex(RuntimeError, 'recipe|commit'):
                self.b.validate_build_recipe(bad, self.revision, 'nr-runtime')

    def test_nr_source_sidecar_rejects_missing_linked_stale_or_incomplete_snapshot(self):
        directory = self.work / 'runtime-build'; directory.mkdir()
        snapshot = dict(schema=1, revision=self.revision, files={'source.cpp': 'c' * 64, 'header.h': 'd' * 64})
        path = directory / 'source-manifest.json'
        with self.assertRaisesRegex(RuntimeError, 'missing'):
            self.b.validate_source_sidecar(directory, snapshot, 'nr-runtime')
        for bad in ({}, {**snapshot, 'revision': 'b' * 40}, {**snapshot, 'files': {'source.cpp': 'c' * 64}}):
            path.write_text(json.dumps(bad))
            with self.subTest(bad=bad), self.assertRaisesRegex(RuntimeError, 'sidecar'):
                self.b.validate_source_sidecar(directory, snapshot, 'nr-runtime')
        path.write_text(json.dumps(snapshot))
        self.b.validate_source_sidecar(directory, snapshot, 'nr-runtime')
        target = self.work / 'linked-source.json'; target.write_bytes(path.read_bytes())
        path.unlink(); path.symlink_to(target)
        with self.assertRaisesRegex(RuntimeError, 'linked'):
            self.b.validate_source_sidecar(directory, snapshot, 'nr-runtime')

    def test_installer_r4_cli_exposes_all_four_routes_and_rejects_unpinned_input_before_writes(self):
        installer = load('release164_r4_installer_contract', HERE / 'test_install.py')
        self.assertEqual(installer.R4_CASES,
            ['r4-upgrade-64', 'r4-upgrade-32', 'r4-upgrade-32-dxgi', 'r4-upgrade-32-opengl'])
        result = subprocess.run([sys.executable, '-B', str(HERE / 'test_install.py'), '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--r4-core', result.stdout)
        for name in installer.R4_CASES:
            self.assertIn(name, result.stdout)
        output = self.work / 'must-not-exist-r4'
        argv = [str(HERE / 'test_install.py'), '--package', str(self.work / 'unused-new'),
            '--base', str(self.work / 'unused-old'), '--pwsh', str(self.work / 'must-not-run'),
            '--out', str(output), '--cases', installer.R4_CASES[0]]
        for mode in ('missing', 'wrong', 'linked'):
            args = argv[:]
            if mode != 'missing':
                candidate = self.work / ('r4-' + mode + '.dll')
                if mode == 'linked':
                    candidate.symlink_to(self.work / 'r4-wrong.dll')
                else:
                    candidate.write_bytes(pe())
                args += ['--r4-core', str(candidate)]
            with self.subTest(mode=mode), patch.object(sys, 'argv', args), self.assertRaisesRegex(AssertionError, 'pinned R4'):
                installer.main()
            self.assertFalse(output.exists())

    def test_preserve_history_keeps_exact_r3_metadata_and_older_restoration_story(self):
        tree = self.work / 'history-tree'
        names = ('BUILD-INFO.json', 'TEST-SONUCLARI.json', 'SOURCE_REVISION.txt',
            'installer/release-manifest.json', 'installer/components.json', 'installer/critical-files.txt',
            'installer/runtime-files.txt', 'installer/h024/payload.json', 'installer/h024/layout.ps1',
            '1.6.3-OKU.md', 'OKU-BENI.md', 'KULLANIM.md', 'OLCUM.md', 'BLACK-FLAG-OLCUM.md', *self.b.LABELS)
        original = {}
        for name in set(names):
            original[name] = ('R3 exact historical bytes ' + name + '\n').encode()
            put(tree / name, original[name])
        put(tree / 'Tarihsel/1.6.2/BUILD-INFO.json', b'original 1.6.2 restoration story')
        self.b.preserve_history(tree)
        for name, data in original.items():
            self.assertEqual((tree / 'Tarihsel/1.6.3' / name).read_bytes(), data)
        self.assertEqual((tree / 'Tarihsel/1.6.2/BUILD-INFO.json').read_bytes(), b'original 1.6.2 restoration story')
        self.assertFalse((tree / '1.6.3-OKU.md').exists())
        with self.assertRaisesRegex(RuntimeError, 'already exists'):
            self.b.preserve_history(tree)

    def test_cli_requires_sixth_runtime_input(self):
        result = subprocess.run([sys.executable, '-B', str(HERE / 'build.py'), '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--nr-runtime-build', result.stdout)
        args = [sys.executable, '-B', str(HERE / 'build.py')]
        for name in ('base', 'core', 'host-build', 'dxgi-proxy-build', 'd3d9-proxy-build',
                     'opengl32-proxy-build', 'addon', 'tests', 'out'):
            args += ['--'+name, str(self.work / name)]
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--nr-runtime-build', result.stderr)

    def test_cli_rejects_bad_baseline_without_creating_output(self):
        base, _, _ = self.baseline(); output = self.work / 'must-not-exist'
        command = [sys.executable, '-B', str(HERE / 'build.py'), '--base', str(base),
                   '--out', str(output)]
        for argument in ('core', 'host-build', 'dxgi-proxy-build', 'd3d9-proxy-build',
                         'opengl32-proxy-build', 'nr-runtime-build', 'addon', 'tests'):
            command += ['--' + argument, str(self.work / 'unused')]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, 'unverified full-package input was accepted')
        self.assertIn('baseline manifest', result.stderr)
        self.assertFalse(output.exists())

    def test_source_archive_cli_preserves_exact_committed_bytes_and_release_version(self):
        repo = self.work / 'source-repo'; repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        (repo / 'note.txt').write_bytes(b'exact source\x00\xff')
        subprocess.run(['git', '-C', str(repo), 'add', 'note.txt'], check=True)
        subprocess.run(['git', '-C', str(repo), '-c', 'user.name=fixture', '-c',
                        'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture'], check=True)
        revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
        output = self.work / 'source.zip'
        proc = subprocess.run([sys.executable, '-B', str(HERE / 'build.py'), 'source', '--repo', str(repo),
                               '--revision', revision, '--out', str(output)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(output.is_file(), 'portable 1.6.4 source archive was not created')
        with zipfile.ZipFile(output) as z:
            prefix = 'Lemmylevni-1.6.4-Kaynak/'
            self.assertEqual(z.read(prefix + 'note.txt'), b'exact source\x00\xff')
            self.assertEqual(z.read(prefix + 'SOURCE_REVISION.txt'), (revision + '\n').encode())
            identity = json.loads(z.read(prefix + 'SOURCE-IDENTITY.json'))
            self.assertEqual(identity['version'], '1.6.4')
            self.assertEqual(identity['source_revision'], revision)


if __name__ == '__main__':
    unittest.main()
