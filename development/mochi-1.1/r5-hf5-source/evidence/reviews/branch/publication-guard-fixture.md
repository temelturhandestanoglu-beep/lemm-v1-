# Publication guard reproduction fixture

Original path: `build/publication-guard/test-checkpoint.py`. SHA-256: `b9fc17827020874648219f3e6b115ec7e95bf3c1144f368f8b794e3f4068385e`.

This fixture calls the actual external helper in isolated roots. Its synthesized delivery receipts are not build or game acceptance evidence.

```python
#!/usr/bin/env python3
"""Exercise the planning entry point without write access to a release or a publication endpoint."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEALED = ROOT / 'delivery/source-checkpoint'
HF4 = ROOT.with_name('lemmylevni-r5-hf4-20261129') / 'delivery/source-checkpoint'
CORE = 'OptiScaler64/OptiScaler.dll'

def load(path):
    return json.loads(path.read_bytes())

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')

def exercise(helper, case, fixture):
    checkpoint = fixture / 'delivery/source-checkpoint'
    shutil.copytree(HF4 if case == 'foreign-hf4' else SEALED, checkpoint)
    final = load(SEALED / 'checkpoint.json')
    manifest = {key: final[key] for key in ('base_source_commit', 'source_commit', 'source_tree')}
    manifest['payload'] = {CORE: {}}
    write(fixture / 'delivery/manifest.json', manifest)
    write(fixture / 'build/cpu/results.json', {'source_commit': final['source_commit'], 'passed': True,
                                              'steps': [{'exit': 0}] * 48})
    for rel in ('build/core/build-result.json', 'build/core-execution.json', 'build/workflow-source-freeze.json',
                'evidence/independent-review.json', 'evidence/abi-comparison.json', 'evidence/hf4-game-analysis.json',
                'evidence/input-manifest.json'):
        write(fixture / rel, {'fixture': True})
    (fixture / 'evidence/task-reports').mkdir()
    (fixture / 'notes').mkdir()
    (fixture / 'notes/expected-commit.txt').write_text(final['source_commit'] + '\n')
    for name in ('build-core.py', 'run-workflow.py', 'cpu_parallel_hf5.py', 'validate-delivery.py',
                 'make-source-checkpoint.py', 'workflow-config.json', 'analyze-hf4-inputs.py'):
        shutil.copyfile(ROOT / 'notes' / name, fixture / 'notes' / name)
    runner = fixture / 'notes/prepare-publication.py'
    original = helper.read_text()
    binding = f"ROOT = Path('{ROOT}')"
    assert original.count(binding) == 1
    runner.write_text(original.replace(binding, f'ROOT = Path({str(fixture)!r})'))
    record_path = checkpoint / 'checkpoint.json'
    record = load(record_path)
    verify_path = checkpoint / 'verification.json'
    verify = load(verify_path)
    if case not in ('valid', 'foreign-hf4'):
        steps = record['commit_chain']
        whole = checkpoint / 'r5-hf4-to-r5-hf5.patch'
        step = checkpoint / steps[0]['patch']
        raw = checkpoint / (steps[0]['revision'] + '.commit')
        if case == 'empty':
            for p in checkpoint.iterdir():
                p.unlink()
        elif case == 'missing-record':
            record_path.unlink()
        elif case == 'missing-verification':
            verify_path.unlink()
        elif case == 'verification-failed':
            verify['passed'] = False
            write(verify_path, verify)
        elif case == 'verification-foreign-tree':
            verify['reconstructed_tree'] = '0' * 40
            write(verify_path, verify)
        elif case == 'verification-count':
            verify['reconstructed_commits'] -= 1
            write(verify_path, verify)
        elif case == 'missing-combined':
            whole.unlink()
        elif case == 'missing-step':
            step.unlink()
        elif case == 'missing-raw':
            raw.unlink()
        elif case == 'changed-combined':
            whole.write_bytes(whole.read_bytes() + b'changed\n')
        elif case == 'changed-step':
            step.write_bytes(step.read_bytes() + b'changed\n')
        elif case == 'rehashed-step':
            step.write_bytes(whole.read_bytes())
            steps[0]['patch_sha256'] = hashlib.sha256(step.read_bytes()).hexdigest()
            write(record_path, record)
        elif case == 'rehashed-raw':
            raw.write_bytes(raw.read_bytes() + b'changed\n')
            steps[0]['raw_commit_sha256'] = hashlib.sha256(raw.read_bytes()).hexdigest()
            write(record_path, record)
        elif case == 'out-of-order-chain':
            steps.reverse()
            write(record_path, record)
        elif case == 'wrong-base':
            record['base_source_commit'] = '0' * 40
            write(record_path, record)
        elif case == 'false-intermediate-tree':
            steps[0]['tree'] = steps[1]['tree']
            write(record_path, record)
        else:
            raise ValueError(case)

    completed = subprocess.run([sys.executable, '-B', str(runner)], capture_output=True, text=True, timeout=30)
    plan_path = fixture / 'evidence/github-publication/upload-plan.json'
    check = completed.returncode != 0 and not plan_path.exists()
    if case == 'valid' and completed.returncode == 0:
        plan = load(plan_path)
        files = {r['local']: r for r in plan['files']}
        actual_sources = {'delivery/source-checkpoint/' + p.name for p in SEALED.iterdir()}
        self_entry = files.get('notes/prepare-publication.py', {})
        check = (plan['source_commit'] == final['source_commit'] and plan['source_tree'] == final['source_tree'] and
                 {k for k in files if k.startswith('delivery/source-checkpoint/')} == actual_sources and
                 all(files[k]['sha256'] == hashlib.sha256((fixture/k).read_bytes()).hexdigest() for k in actual_sources) and
                 self_entry.get('sha256') == hashlib.sha256(runner.read_bytes()).hexdigest() and
                 self_entry.get('path') == 'development/mochi-1.1/r5-hf5-source/reproduction/prepare-publication.py' and
                 all(r['path'].startswith('development/mochi-1.1/r5-hf5-source/') for r in files.values()) and
                 plan['branch'] == 'work/mochi-1.1-r5-hf5-' + final['source_commit'][:7] + '-20261129')
    elif case == 'valid':
        check = False
    return {'case': case, 'exit': completed.returncode, 'plan_written': plan_path.exists(),
            'passed': check, 'output': (completed.stderr or completed.stdout).strip().splitlines()[-1:]}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('helper', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    cases = ('valid', 'empty', 'foreign-hf4', 'missing-record', 'missing-verification', 'verification-failed',
             'verification-foreign-tree', 'verification-count', 'missing-combined', 'missing-step', 'missing-raw',
             'changed-combined', 'changed-step', 'rehashed-step', 'rehashed-raw', 'out-of-order-chain',
             'wrong-base', 'false-intermediate-tree')
    rows = []
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        for i, case in enumerate(cases):
            row = exercise(args.helper, case, Path(temp) / str(i))
            rows.append(row)
            print(json.dumps(row), flush=True)
    write(args.output, {'helper_sha256': hashlib.sha256(args.helper.read_bytes()).hexdigest(), 'cases': rows})
    sys.exit(0 if all(r['passed'] for r in rows) else 1)

```
