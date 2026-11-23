import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import unittest

SPEC_SEED = "Lemmylevni-2.3.6-log-probe-2026-11-23:v1"
FIXTURE = bytes.fromhex("ec0e78ba3e719c3524e066289312563a88a5e6566d7ca780dff1fa4a8b9be36bf00dfbc78653db5c6c86dce01111b1bd514462e70729fed9a27e676ba7710e5c")
EXPECTED = dict(schema=1, algorithm="sha256-seed-nul-u64be-counter-v1", seed=SPEC_SEED,
                bytes=64, sha256=hashlib.sha256(FIXTURE).hexdigest(), chunk_bytes=24,
                repository="temelturhandestanoglu-beep/lemm-v1-",
                ref="refs/heads/work/v236-log-probe-20261123", job="transport-probe")
CONTEXT = dict(repository=EXPECTED["repository"], ref=EXPECTED["ref"], job=EXPECTED["job"],
               revision="1"*40, run_id="12345", run_attempt="1")
SOURCE = "a"*64
STAMP = "2026-11-23T00:00:00.1234567Z "
path = Path(__file__).with_name("log_codec.py")
codec = None
if path.exists():
    spec = importlib.util.spec_from_file_location("log_codec", path)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)


class CodecBoundaries(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(codec, "log codec implementation is not present")

    def encoded(self, context=None):
        stream = io.StringIO()
        codec.emit(FIXTURE, EXPECTED, context or CONTEXT, SOURCE, stream)
        return stream.getvalue().splitlines(keepends=True)

    def decoded(self, lines, context=None, expected=None):
        sink = io.BytesIO()
        report = codec.decode(lines, expected or EXPECTED, context or CONTEXT, SOURCE, sink)
        return sink.getvalue(), report

    def rejects(self, lines):
        with self.assertRaises(ValueError):
            self.decoded(lines)

    def test_counter_vector_and_partial_final_block(self):
        self.assertEqual(codec.deterministic_bytes(SPEC_SEED, 64), FIXTURE)
        self.assertEqual(codec.deterministic_bytes(SPEC_SEED, 33), FIXTURE[:33])

    def test_public_probe_full_size_fixed_digest(self):
        data = codec.deterministic_bytes(SPEC_SEED, 7026992)
        self.assertEqual(len(data), 7026992)
        self.assertEqual(hashlib.sha256(data).hexdigest(), "57ff94c66c280362017c9be8ce83b2d5c1f201fabcf39a0c6932a614f9f8d567")

    def test_raw_and_github_timestamp_roundtrip(self):
        lines = self.encoded()
        for form in (lines, [STAMP+x for x in lines], ["\ufeff"+STAMP+lines[0].rstrip()+"\r\n"]+[STAMP+x.rstrip()+"\r\n" for x in lines[1:]]):
            with self.subTest(form=form[0][:35]):
                prefix = [] if form[0].startswith("\ufeff") else ["runner setup\n"]
                actual, report = self.decoded([*prefix, *form, "runner cleanup\n"])
                self.assertEqual(actual, FIXTURE)
                self.assertEqual(report["sha256"], EXPECTED["sha256"])
                self.assertEqual(report["bytes"], 64)
                self.assertEqual(report["chunks"], 3)

    def test_unrelated_line_inside_transfer_does_not_drop_payload(self):
        lines = self.encoded()
        data, _ = self.decoded(lines[:2]+[STAMP+"ordinary runner notice\n"]+lines[2:])
        self.assertEqual(data, FIXTURE)

    def test_truncated_missing_duplicate_or_reordered_frames_are_rejected(self):
        rows = self.encoded()
        for bad in (rows[:-1], rows[:2]+rows[3:], rows[:2]+[rows[1]]+rows[2:], [rows[0], rows[2], rows[1], *rows[3:]], rows[:2]+[rows[2][:30]], rows[1:]):
            with self.subTest(prefix=str(bad[-1])[:50]):
                self.rejects(bad)

    def test_valid_base64_corruption_fails_digest(self):
        rows = self.encoded()
        fields = rows[1].strip().split(" ")
        chunk = bytearray(base64.b64decode(fields[-1]));chunk[0] ^= 1
        fields[-1] = base64.b64encode(chunk).decode("ascii")
        self.rejects([rows[0], " ".join(fields)+"\n", *rows[2:]])

    def test_masked_base64_and_changed_last_chunk_size_are_rejected(self):
        rows = self.encoded()
        for data in ("***", base64.b64encode(b"too short").decode("ascii")):
            fields = rows[1].strip().split(" ");fields[-1] = data
            self.rejects([rows[0], " ".join(fields)+"\n", *rows[2:]])

    def test_wrong_run_or_control_revision_rejected_before_output(self):
        for key, value in (("revision", "2"*40), ("run_id", "99999"), ("run_attempt", "2")):
            with self.subTest(key=key):
                sink = io.BytesIO()
                with self.assertRaises(ValueError):
                    codec.decode(self.encoded(), EXPECTED, dict(CONTEXT, **{key:value}), SOURCE, sink)
                self.assertEqual(sink.getvalue(), b"")

    def test_cross_run_frame_mix_rejected_even_with_identical_public_bytes(self):
        first = self.encoded(); second = self.encoded(dict(CONTEXT, run_id="99999"))
        self.rejects([first[0], second[1], *first[2:]])

    def test_header_metadata_or_source_identity_change_rejected(self):
        rows = self.encoded();head=json.loads(rows[0].split(" ", 2)[2])
        for key, value in (("bytes", True), ("bytes", 65), ("sha256", "0"*64), ("source_manifest_sha256", "b"*64), ("chunk_bytes", 3)):
            with self.subTest(key=key, value=value):
                changed=dict(head, **{key:value})
                self.rejects(["LMVLOG1 BEGIN "+json.dumps(changed,separators=(",",":"))+"\n", *rows[1:]])
        changed=dict(head, extra="unknown")
        self.rejects(["LMVLOG1 BEGIN "+json.dumps(changed)+"\n", *rows[1:]])

    def test_duplicate_json_keys_rejected(self):
        rows=self.encoded();raw=rows[0].rstrip()
        self.rejects([raw[:-1]+',"bytes":64}\n',*rows[1:]])

    def test_wrong_footer_and_second_transfer_rejected(self):
        rows=self.encoded()
        fields=rows[-1].strip().split(" ");fields[-1]="0"*64
        self.rejects([*rows[:-1]," ".join(fields)+"\n"])
        self.rejects([*rows,rows[-1]])
        self.rejects([*rows,rows[0]])
        self.rejects([*rows,rows[1]])

    def test_noncanonical_frame_sequence_and_base64_rejected(self):
        rows=self.encoded();fields=rows[1].strip().split(" ")
        for index in ("0", "+0000000", "00000001"):
            bad=fields.copy();bad[-2]=index
            self.rejects([rows[0]," ".join(bad)+"\n",*rows[2:]])
        bad=fields.copy();bad[-1]+="="
        self.rejects([rows[0]," ".join(bad)+"\n",*rows[2:]])

    def test_log_line_and_total_input_budgets_enforced(self):
        with self.assertRaisesRegex(ValueError, "line limit"):
            self.decoded(["x"*(codec.MAX_LINE_BYTES+1)])
        with self.assertRaisesRegex(ValueError, "byte limit"):
            self.decoded(("x"*1000+"\n" for _ in range(codec.MAX_LOG_BYTES//1000+2)))

    def test_zero_negative_or_oversized_expected_payload_rejected(self):
        for length in (0,-1,codec.MAX_PAYLOAD_BYTES+1,True):
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    self.decoded(self.encoded(),expected=dict(EXPECTED,bytes=length))

    def test_emitter_rejects_wrong_payload_before_writing_header(self):
        sink=io.StringIO()
        with self.assertRaises(ValueError):
            codec.emit(FIXTURE[:-1], EXPECTED, CONTEXT, SOURCE, sink)
        self.assertEqual(sink.getvalue(), "")

    def test_emitter_rejects_other_repository_or_branch(self):
        for field,value in (("repository","someone/else"),("ref","refs/heads/main"),("job","release")):
            with self.assertRaises(ValueError):
                codec.emit(FIXTURE,EXPECTED,dict(CONTEXT,**{field:value}),SOURCE,io.StringIO())


if __name__ == "__main__":
    unittest.main(verbosity=2)
