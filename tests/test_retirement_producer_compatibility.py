"""Current RetirementDiagnostics::Flush rows, including post-submit observations."""

import unittest

from test_retirement_stats import capture, row, stats


def producer_row(source="Record", outcome="recorded", **changes):
    # Flush writes these final two fields on every current producer row. Keep
    # the older schema-1 fixtures unchanged to check backward compatibility.
    return row(source=source, outcome=outcome, wait_iters=0,
               waited_before_done=0, **changes)


def wait_loop(outcome="done", **changes):
    # WaitAfterSubmitIfEveryFrame populates a separate local Event, not the
    # RetireSubmission snapshot: pending/submitted/native retain these defaults.
    values = dict(pending=0, submitted=0, native=1, done0=0, gpu_before=0,
                  recorded_at=0, submitted_at=0, every_frame=1)
    values.update(changes)
    return producer_row("EfWaitLoop", outcome, **values)


class ProducerCompatibilityTests(unittest.TestCase):
    def parse(self, rows):
        captures, warnings = stats.parse_captures(capture(10, rows))
        self.assertFalse(warnings)
        return stats.select_capture(captures)

    def test_completed_every_frame_loop_is_preserved_as_an_observation(self):
        selected = self.parse([wait_loop(wait_ms=3)])
        self.assertFalse(selected.warnings)
        self.assertEqual(len(selected.rows), 1)
        self.assertEqual(selected.rows[0]["outcome"], "done")
        self.assertEqual(selected.rows[0]["wait_iters"], 0)
        self.assertEqual(selected.rows[0]["waited_before_done"], 0)
        report = stats.summarize(selected)
        self.assertEqual(report["sources"], {"EfWaitLoop": 1})
        self.assertEqual(report["records"], [])

    def test_budget_exhausted_every_frame_loop_is_preserved(self):
        # An unfinished loop emits budget after the existing 80 ms bound.
        text = wait_loop("budget", wait_ms=80).replace(
            "wait_iters=0 waited_before_done=0", "wait_iters=75 waited_before_done=1")
        selected = self.parse([text])
        self.assertFalse(selected.warnings)
        self.assertEqual(len(selected.rows), 1)
        self.assertEqual(selected.rows[0]["outcome"], "budget")
        self.assertEqual(selected.rows[0]["wait_iters"], 75)
        self.assertEqual(selected.rows[0]["waited_before_done"], 1)

    def test_retry_retirement_poll_does_not_become_a_record_attempt(self):
        selected = self.parse([producer_row("Retry", "poll", retired=1)])
        self.assertFalse(selected.warnings)
        self.assertEqual(len(selected.rows), 1)
        report = stats.summarize(selected)
        self.assertEqual(report["sources"], {"Retry": 1})
        self.assertEqual(report["records"], [])
        self.assertEqual(report["retired_during_record"], 0)

    def test_post_submit_and_retry_observations_do_not_inflate_record_counts(self):
        selected = self.parse([
            producer_row(accepted=1, wait_ms=2),
            wait_loop(wait_ms=3),
            producer_row("EveryFrameWait", "poll", retired=1),
            wait_loop("budget", wait_ms=80),
            producer_row("Retry", "poll", retired=1),
            producer_row(outcome="pending_skip", attempt=2, wait_ms=1),
        ])
        self.assertFalse(selected.warnings)
        self.assertEqual(selected.raw_rows, 6)
        self.assertEqual(len(selected.rows), 6)
        report = stats.summarize(selected)
        self.assertEqual(len(report["records"]), 2)
        self.assertEqual(report["outcomes"], {"recorded": 1, "pending_skip": 1})
        self.assertEqual(report["sources"], {"EfWaitLoop": 2, "EveryFrameWait": 1, "Retry": 1})
        self.assertEqual(report["duplicate_attempts"], {})
        self.assertEqual(report["accepted_records"], 1)
        self.assertEqual(report["retired_during_record"], 0)
        self.assertEqual(report["waits"]["all Record"]["n"], 2)
        self.assertEqual(report["waits"]["all Record"]["max"], 2)
        rendered = stats.render_report(selected, report)
        self.assertIn("EfWaitLoop=2", rendered)
        self.assertIn("Retry=1", rendered)
        self.assertIn("Record=2", rendered)

    def test_source_specific_outcomes_remain_strict(self):
        for text in [
            producer_row("Unexpected", "poll"),
            producer_row("Retry", "recorded"),
            producer_row("Status", "done"),
            producer_row("Record", "done"),
            wait_loop("poll"),
            wait_loop("recorded"),
            wait_loop("unexpected"),
        ]:
            with self.subTest(row=text):
                selected = self.parse([text])
                self.assertEqual(selected.raw_rows, 1)
                self.assertEqual(selected.rows, [])
                self.assertEqual(len(selected.warnings), 1)
                self.assertIn("malformed row", selected.warnings[0])
                self.assertIn("WARNING:", stats.render_report(selected, stats.summarize(selected)))

    def test_malformed_current_observations_are_visible(self):
        for text in [
            producer_row("Retry", "poll", native="oops"),
            wait_loop(wait_ms="nan"),
            wait_loop().replace(" wait_iters=0", " wait_iters=-1"),
            wait_loop().replace(" wait_iters=0", " wait_iters=oops"),
            wait_loop().replace(" waited_before_done=0", " waited_before_done=2"),
            wait_loop().replace(" wait_iters=0", ""),
            wait_loop().replace(" waited_before_done=0", ""),
            wait_loop() + " wait_iters=1",
        ]:
            with self.subTest(row=text):
                selected = self.parse([text])
                self.assertEqual(selected.raw_rows, 1)
                self.assertEqual(selected.rows, [])
                self.assertEqual(len(selected.warnings), 1)
                self.assertIn("malformed row", selected.warnings[0])


if __name__ == "__main__":
    unittest.main()
