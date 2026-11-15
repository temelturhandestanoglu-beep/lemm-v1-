"""Exercise the collector's production suite boundary with real child processes."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CompletionEvidenceTests(unittest.TestCase):
    def run_suite(self, payload, exit_code):
        # Extract the nested function so the child can supply a controlled evidence
        # payload without replacing subprocess or starting every production suite.
        collector = ROOT / 'tools/test-completion.py'
        tree = ast.parse(collector.read_text(encoding='utf-8'))
        functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        boundary = ast.Module(body=[functions[name] for name in ('utc_now', 'write_json', 'run_suite')],
                              type_ignores=[])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            driver = output / 'fixture.py'
            driver.write_text(
                'import pathlib, sys\n'
                'target = pathlib.Path(sys.argv[1])\n'
                'target.parent.mkdir()\n'
                'target.write_text(sys.argv[2])\n'
                'sys.exit(int(sys.argv[3]))\n',
                encoding='utf-8',
            )
            scope = dict(globals(), out=output, env=os.environ.copy())
            exec(compile(boundary, str(collector), 'exec'), scope)
            name = 'fast-single-140'
            evidence = output / name / 'evidence/results.json'
            row = scope['run_suite']((name, [str(driver), str(evidence), json.dumps(payload), str(exit_code)], {}))
            self.assertEqual(row['exit_code'], exit_code)
            self.assertEqual(json.loads((output / name / 'invocation.json').read_text()), row)
            return row

    def test_list_form_evidence_keeps_success(self):
        row = self.run_suite([{'name': 'shader-build', 'status': 0}], 0)
        self.assertEqual(row['status'], 'passed')

    def test_list_form_evidence_keeps_child_failure(self):
        row = self.run_suite([{'name': 'shader-build', 'status': 0}], 9)
        self.assertEqual(row['status'], 'failed')

    def test_object_evidence_keeps_missing_dependency_metadata(self):
        row = self.run_suite({'status': 'skipped_missing_dependency', 'reason': 'fixture dependency',
                              'cases_prepared': 4}, 0)
        self.assertEqual(row['status'], 'skipped_missing_dependency')
        self.assertEqual(row['skip_reason'], 'fixture dependency')
        self.assertEqual(row['prepared_but_not_executed'], 4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
