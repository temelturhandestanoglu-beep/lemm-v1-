#!/usr/bin/env python3
"""Copy and verify text evidence after the frozen E2 CPU run has completed."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import yaml

BASE = Path('/tmp/lemmylevni-115-new')
REPO = Path('/workspace/lemmylevni-src')
SCRATCH = Path('/workspace/scratch/b6329d59e384')
OUT = BASE / 'e2-evidence'
CANDIDATE = '70a12e6dacd066bac0ab513c12480ed9a316cafe'
TREE = 'f8ef79534674bd021a60606a9420f2c048b61016'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    final = read(BASE / 'e2-cpu-3/results.json')
    assert final['passed'] and final['passed_groups'] == 53
    assert final['failed_groups'] == final['skipped_groups'] == 0
    assert final['source_unchanged'] and final['source_head'] == CANDIDATE
    assert final['workers'] == 2
    workflow = REPO / '.github/workflows/birim-testleri.yml'
    steps = [s for s in yaml.safe_load(workflow.read_bytes())['jobs']['test']['steps'] if 'run' in s]
    assert len(steps) == 53
    runs = [('e2-cpu', 'cpu-first'), ('e2-cpu-2', 'cpu-environment-abort'),
            ('e2-cpu-3', 'cpu-final')]
    script_checks = []
    snapshots = []
    for original, package in runs:
        source, dest = BASE / original, OUT / package
        dest.mkdir(parents=True, exist_ok=True)
        for path in sorted(source.iterdir()):
            if path.is_file() and path.suffix in {'.json', '.log', '.sh', '.yml'}:
                shutil.copyfile(path, dest / path.name)
        scripts = sorted(source.glob('[0-9][0-9].sh'))
        checks = [p.read_text() == steps[int(p.stem) - 1]['run'] for p in scripts]
        assert all(checks)
        if original != 'e2-cpu-2':
            assert len(scripts) == 53
        script_checks.append(dict(run=original, canonical_scripts=len(checks),
                                  all_exact=True))
        snapshots.append(read(source / 'source-before.json'))
    assert snapshots[0]['files'] == snapshots[1]['files'] == snapshots[2]['files']
    assert snapshots[2] == read(BASE / 'e2-cpu-3/source-after.json')
    assert snapshots[2]['head_tree'] == TREE and snapshots[2]['status'] == ''
    parity = read(BASE / 'e2-green-1/result.json')['closed_equality']
    assert len(parity) == 68
    for row in parity:
        baseline = OUT / 'green/parity/baseline' / (row['case'] + '.log')
        candidate = OUT / 'green/parity/candidate' / (row['case'] + '.log')
        assert baseline.read_bytes() == candidate.read_bytes()
        assert sha(baseline) == row['baseline_sha256']
        assert sha(candidate) == row['candidate_sha256']
    changed = read(OUT / 'review/implementation-files.json')['files']
    assert len(changed) == 28
    for row in changed:
        assert sha(REPO / row['path']) == row['sha256']
        blob = subprocess.check_output(['git', '-C', str(REPO), 'rev-parse',
                                         CANDIDATE + ':' + row['path']], text=True).strip()
        assert blob == row['git_blob']
    for original, package in [('e2-red', 'red'), ('e2-green-1', 'green')]:
        for side in ('baseline', 'candidate'):
            dest = OUT / 'fixtures' / package / side
            dest.mkdir(parents=True, exist_ok=True)
            for name in ('present-guide-safety.cpp', 'compile.log', 'results.json'):
                shutil.copyfile(BASE / original / side / name, dest / name)
    dest = OUT / 'fixtures/green/unit'
    dest.mkdir(parents=True, exist_ok=True)
    for name in ('policy.cpp', 'f5_requested.txt', 'provider_request.txt',
                 'cut_deadline.txt', 'cut_prefix_condition.txt'):
        shutil.copyfile(BASE / 'e2-green-1/unit' / name, dest / name)
    shutil.copyfile(SCRATCH / 'E2-independent-review.md', OUT / 'review/E2-independent-review.md')
    shutil.copyfile(BASE / 'e2-run-cpu-stage.py', OUT / 'run_cpu_stage.py')
    shutil.copyfile(BASE / 'assemble-e2-evidence.py', OUT / 'assemble_evidence.py')
    write(OUT / 'review/assembled-evidence-checks.json', dict(
        candidate=CANDIDATE, tree=TREE, canonical_cpu_passed=53,
        unchanged_source_files=len(snapshots[2]['files']),
        all_three_cpu_input_file_maps_equal=True,
        final_before_after_equal=True, code_and_test_blobs_equal_to_snapshot=28,
        raw_parity_pairs_rehashed_and_byte_equal=68,
        canonical_script_checks=script_checks,
        independent_review_sha256=sha(OUT / 'review/E2-independent-review.md'),
        compiled_during_assembly=False,
        source_or_test_mutated_during_assembly=False))
    print(json.dumps(dict(evidence=str(OUT), canonical_cpu_passed=53,
                          raw_parity_pairs=68, code_and_test_blobs=28), ensure_ascii=False))


if __name__ == '__main__':
    main()
