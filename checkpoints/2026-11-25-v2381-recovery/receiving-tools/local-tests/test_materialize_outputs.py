import base64
import contextlib
import io
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import collect
import common
import materialize_outputs as receive
import transfer


CONTEXT = dict(repository=common.REPOSITORY, ref='refs/heads/' + common.BRANCH,
               revision='1' * 40, product_revision='2' * 40, run_id='1234', run_attempt='1', job=common.JOB)
JOB = dict(id=5678, run_id=1234, run_attempt=1, head_sha='1' * 40, head_branch=common.BRANCH,
           name=common.JOB, status='completed', conclusion='success')
SPEC = dict(schema=1, finalized=True, product_version='2.3.8.1',
            product=dict(revision='2' * 40, canonical_manifest_sha256='a' * 64),
            expected_cpu_groups=1, cpu_workflow_sha256='b' * 64)


def file_record(raw, encoding='base64'):
    return dict(sha=common.git_blob(raw), encoding=encoding,
                content=raw.decode() if encoding == 'utf-8' else base64.b64encode(raw).decode())


def transfer_fixture(raw, summary, kind='build'):
    manifest, parts = transfer.make_manifest(raw, CONTEXT)
    manifest_bytes = receive.encoded_json(manifest)
    summary_bytes = receive.encoded_json(summary)
    receipt = dict(passed=True, context=CONTEXT, output_commit='3' * 40, output_tree='4' * 40,
                   output_ref=receive.receipt_ref(kind, CONTEXT), bytes=len(raw), sha256=common.sha(raw),
                   fragments=len(parts), manifest_sha256=common.sha(manifest_bytes),
                   summary_sha256=common.sha(summary_bytes))
    files = {'manifest.json': manifest_bytes, 'summary.json': summary_bytes}
    files.update({row['path']: part for row, part in zip(manifest['parts'], parts)})
    return receipt, files


def init(receipts):
    return dict(op='init', context=CONTEXT, job=JOB, receipts=receipts,
                source_file=file_record(receive.encoded_json(SPEC), 'utf-8'))


def pe(architecture):
    raw = bytearray(256)
    raw[:2] = b'MZ'
    struct.pack_into('<I', raw, 60, 128)
    raw[128:132] = b'PE\0\0'
    struct.pack_into('<H', raw, 132, 0x8664 if architecture == 'x64' else 0x14c)
    return bytes(raw)


class MaterializationTests(unittest.TestCase):
    def test_receipt_scope_blob_hash_and_repeated_bytes_fail_closed(self):
        raw = b'transport-proof\n' * 16000
        receipt, files = transfer_fixture(raw, {'passed': False})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receiver = receive.Receiver(root)
            wrong = init({'build': receipt})
            wrong['job'] = dict(JOB, head_sha='9' * 40)
            with self.assertRaisesRegex(ValueError, 'job identity'):
                receiver.initialize(wrong)
            receiver.initialize(init({'build': receipt}))
            for path, data in files.items():
                message = dict(op='file', kind='build', path=path, commit=receipt['output_commit'], **file_record(data))
                self.assertTrue(receiver.accept(message)['created'])
                self.assertFalse(receiver.accept(message)['created'])
            self.assertEqual(receiver.missing('build')['missing'], [])
            actual, _, _ = receive.recover_kind(root, receiver.state, 'build')
            self.assertEqual(actual, raw)
            bad = dict(message, commit='refs/heads/mutable')
            with self.assertRaisesRegex(ValueError, 'commit'):
                receiver.accept(bad)
            bad = dict(message, path='../escape')
            with self.assertRaisesRegex(ValueError, 'output file'):
                receiver.accept(bad)
            bad = dict(message, content=base64.b64encode(b'changed').decode())
            with self.assertRaisesRegex(ValueError, 'blob identity'):
                receiver.accept(bad)

    def test_seven_role_layout_keeps_exact_json_bytes_and_cpu_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / 'original'
            common.write_json(original / 'status.json', {'passed': True})
            receipts = {}
            for role, (filename, architecture) in common.BINARIES.items():
                directory = original / 'build' / role
                directory.mkdir(parents=True)
                binary = pe(architecture)
                (directory / filename).write_bytes(binary)
                receipt = dict(passed=True, source_matches_revision=True, source_unchanged=True,
                               source_revision=CONTEXT['product_revision'], full_clean_build=True,
                               bytes=len(binary), sha256=common.sha(binary),
                               **{key: {'passed': True} for key in
                                  ('f5_smooth_shader', 'f5_match_shader', 'daniel_fast_shaders')})
                raw = json.dumps(receipt, indent='\t').encode() + b'\n\n'
                (directory / 'build-result.json').write_bytes(raw)
                receipts[role] = raw
            common.write_json(original / 'build/cpu/results.json', dict(passed=True, source_unchanged=True,
                source_commit=CONTEXT['product_revision'], source_manifest_sha256='a' * 64,
                workflow_sha256='b' * 64, steps=[{'exit': 0}]))
            common.write_json(original / 'package-sources/results.json', dict(passed=True, scripts=['installer.ps1']))
            with contextlib.redirect_stdout(io.StringIO()):
                summary = collect.collect(original, SPEC)
            raw = (original / 'delivery/build-output.tar.gz').read_bytes()
            members = receive.read_build_archive(raw, summary, SPEC)
            mapped = receive.merge_build(root / 'restored', members, SPEC)
            self.assertTrue(mapped['acceptance']['passed'])
            self.assertEqual(len(mapped['acceptance']['roles']), 7)
            for role, receipt in receipts.items():
                self.assertEqual((root / 'restored/build' / role / 'build-result.json').read_bytes(), receipt)
            members['evidence/build/cpu/results.json'] = receive.encoded_json({'passed': False})
            with self.assertRaises(ValueError):
                receive.merge_build(root / 'rejected', members, SPEC)

    def test_unsafe_tar_and_transformed_accepted_receipt_are_rejected_but_failed_logs_survive(self):
        for name, kind in [('../escape', tarfile.REGTYPE), ('evidence/link', tarfile.SYMTYPE),
                           ('evidence/hardlink', tarfile.LNKTYPE)]:
            output = io.BytesIO()
            with tarfile.open(fileobj=output, mode='w:gz') as archive:
                info = tarfile.TarInfo(name)
                info.type, info.linkname = kind, 'outside'
                archive.addfile(info, io.BytesIO())
            with self.assertRaises(ValueError):
                receive.read_build_archive(output.getvalue(), {}, SPEC)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            common.write_json(root / 'status.json', {'passed': False})
            (root / 'build').mkdir()
            (root / 'build/failure.log').write_text('begin\nGITHUB_TOKEN=ghp_private\nend\n')
            with contextlib.redirect_stdout(io.StringIO()):
                summary = collect.collect(root, SPEC)
            raw = (root / 'delivery/build-output.tar.gz').read_bytes()
            members = receive.read_build_archive(raw, summary, SPEC)
            self.assertIn(b'begin\n', members['evidence/build/failure.log'])
            self.assertNotIn(b'ghp_private', members['evidence/build/failure.log'])
            self.assertFalse(summary['passed'])
        changed = b'{"passed": true}\n'
        summary = dict(passed=True, evidence_files=1, native_binaries={})
        row = dict(path='evidence/build/core/build-result.json', bytes=len(changed), sha256=common.sha(changed),
                   original_bytes=len(changed) + 1, original_sha256='a' * 64, normalized_or_redacted=True)
        raw = collect.make_archive({'summary.json': receive.encoded_json(summary),
            'source-specification.json': receive.encoded_json(SPEC),
            'evidence-inventory.json': receive.encoded_json([row]), row['path']: changed})
        summary['archive'] = dict(bytes=len(raw), sha256=common.sha(raw))
        with self.assertRaisesRegex(ValueError, 'evidence was transformed'):
            receive.read_build_archive(raw, summary, SPEC)

    def test_powershell_extraction_requires_pin_and_rejects_escaping_links(self):
        def archive(name, kind=tarfile.REGTYPE):
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode='w:gz') as stream:
                item = tarfile.TarInfo(name)
                item.type, item.mode, item.linkname = kind, 0o644, '../../outside'
                item.size = 4 if kind == tarfile.REGTYPE else 0
                stream.addfile(item, io.BytesIO(b'\x7fELF') if item.size else None)
            return raw.getvalue()
        for raw, accepted in [(archive('./pwsh'), True), (archive('escape', tarfile.SYMTYPE), False)]:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                (root / 'archives').mkdir()
                (root / 'archives' / receive.ARCHIVE).write_bytes(raw)
                with self.assertRaises(ValueError):
                    receive.extract_powershell(root)
                with patch.object(receive, 'PIN', dict(bytes=len(raw), sha256=common.sha(raw))):
                    if accepted:
                        result = receive.extract_powershell(root)
                        self.assertTrue(result['passed'])
                        self.assertEqual((root / 'pwsh/pwsh').read_bytes(), b'\x7fELF')
                        self.assertTrue((root / 'pwsh/pwsh').stat().st_mode & 0o111)
                    else:
                        with self.assertRaises((ValueError, tarfile.FilterError)):
                            receive.extract_powershell(root)
                        self.assertFalse((root / 'pwsh').exists())

    def test_two_power_shell_slices_join_only_to_pinned_complete_archive(self):
        archive = b'original official tar bytes, ordered once'
        pin = dict(bytes=len(archive), sha256=common.sha(archive))
        half = 24
        receipts, groups = {}, {}
        for index, raw in enumerate((archive[:half], archive[half:])):
            summary = dict(schema=1, passed=True, artifact='powershell-7.4.6-linux-x64',
                payload_format='original-tar-slice', index=index, parts=2,
                original_archive=dict(name=receive.ARCHIVE, **pin),
                slice=dict(offset=index * half, bytes=len(raw), sha256=common.sha(raw)),
                product_revision=CONTEXT['product_revision'])
            kind = 'pwsh-' + str(index)
            receipts[kind], groups[kind] = transfer_fixture(raw, summary, kind)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            receiver = receive.Receiver(root)
            receiver.initialize(init(receipts))
            for kind, files in groups.items():
                for path, data in files.items():
                    receiver.accept(dict(kind=kind, path=path, commit=receipts[kind]['output_commit'], **file_record(data)))
            with patch.object(receive, 'PIN', pin), patch.object(receive, 'HALF', half), \
                    patch.object(receive, 'verify_identity', return_value=SPEC['product']):
                result = receive.materialize(root, root / 'not-used-by-this-transport-test')
            self.assertTrue(result['powershell_ready'])
            self.assertFalse(result['build_ready'])
            self.assertEqual((root / 'archives' / receive.ARCHIVE).read_bytes(), archive)

    def test_real_pty_accepts_full_192k_chunk_without_echo_or_line_truncation(self):
        run_root = HERE / 'recovered-runs'
        run_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='receiver-test-', dir=run_root) as temporary:
            master, slave = pty.openpty()
            process = subprocess.Popen([sys.executable, '-B', '-u', str(HERE / 'materialize_outputs.py'),
                'receive', '--out', temporary], stdin=slave, stdout=slave, stderr=slave)
            os.close(slave)
            def line():
                data = b''
                while not data.endswith(b'\n'):
                    self.assertTrue(select.select([master], [], [], 5)[0], 'PTY acknowledgement timeout')
                    data += os.read(master, 65536)
                    self.assertLess(len(data), 2000, 'Receiver echoed payload')
                return json.loads(data)
            def send(value):
                raw = (json.dumps(value) + '\n').encode()
                while raw:
                    raw = raw[os.write(master, raw):]
                return line()
            try:
                self.assertTrue(line()['ready'])
                raw = bytes(range(256)) * 768
                receipt, files = transfer_fixture(raw, {'passed': False})
                self.assertTrue(send(init({'build': receipt}))['ok'])
                for path, data in files.items():
                    ack = send(dict(op='file', kind='build', path=path, commit=receipt['output_commit'], **file_record(data)))
                    self.assertTrue(ack['ok'])
                self.assertTrue(send({'op': 'close'})['closed'])
                self.assertEqual(process.wait(timeout=5), 0)
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)
                os.close(master)


if __name__ == '__main__':
    unittest.main()
