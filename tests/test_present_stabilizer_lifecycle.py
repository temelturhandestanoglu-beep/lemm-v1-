#!/usr/bin/env python3
"""Run actual Mochizuki Present Context sections across NR/guide transitions.

A guides-only path may have an input without a residual stabilizer. Disabled,
zero-strength and resumed NR must never dereference null. The first actual
positive-strength result creates its owner once. Production branches are copied
verbatim; only GPU/provider boundaries are modeled. No Windows/GPU is executed.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import re
import subprocess


CASES = [
    'existing-input-guides-only', 'fresh-input-guides-only',
    'existing-stabilizer-nr-off', 'mochi-guide-reset-without-stabilizer',
    'mochi-positive-without-stabilizer', 'mochi-positive-reuse',
    'mochi-zero-without-stabilizer', 'mochi-zero-existing-stabilizer',
    'mochi-upper-strength-clamped', 'mochi-zero-to-positive',
    'mochi-record-off-resume', 'mochi-refused-record-invalidates', 'missing-observed-proof',
    'synthetic-depth-no-confidence', 'synthetic-depth-with-confidence',
    'synthetic-depth-foreign-mask', 'synthetic-depth-old-epoch', 'synthetic-depth-old-serial',
    'synthetic-depth-wrong-geometry', 'synthetic-depth-wrong-mask-extent', 'synthetic-depth-writable-mask',
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def block(text, marker, start=0):
    begin = text.index(marker, start)
    opening = text.index('{', begin)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[begin:end]


def extract_sections(source, residual):
    frame = source.index('    bool Frame(ID3D12Resource* back,')
    common = source.index('        auto desc = back->GetDesc();', frame)
    consumer=source.index('        const auto finishConsumer =', common)
    decision=source[source.index('            modelAdmitted=applyModel',consumer):source.index('            if (foveated && result)',consumer)]
    result=source[source.index('            if (modified && applyModel',consumer):source.index('            if (modified)\n            {',consumer)]
    return {
        'continuity': '',
        'input': block(source, '        if (!input)', common),
        'guide_reset': block(source, '        if ((mochizuki || daniel) && neural && !lastNeural)', common),
        'decision': decision,
        'refusal': block(source, '            if (neural && !modified)',consumer),
        'commit': source[source.index('        residualHistory.Commit(preparedIdentity,',consumer):source.index('        return historyGuard.kept;',consumer)],
        'result': result,
        'rejection': block(source, '    ID3D12Resource* CurrentRejectionMask('),
        'residual_reset': block(source, '    void InvalidateResidualHistory('),
        'neural_reset': block(source, '    void InvalidateNeuralHistory('),
        'invalidate': block(residual, '    void Invalidate()'),
        'idle': block(residual, '    void Idle()'),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cases', nargs='+', choices=CASES, default=CASES)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    production = root / 'OptiScaler/dlssnr/amd/PresentExperimental.h'
    residual = root / 'OptiScaler/dlssnr/amd/ResidualStabilizer.h'
    fixture = Path(__file__).with_name('present_stabilizer_lifecycle_fixture.cpp.in')
    # Continuity now executes through this real header and the result/commit
    # sections; the legacy continuity insertion point intentionally has no body.
    helpers = [root / 'OptiScaler/dlssnr/amd/PresentContinuity.h',
               root / 'OptiScaler/dlssnr/amd/LegacyGuideSafety.h',
               root / 'OptiScaler/dlssnr/amd/NrColourGuardState.h',
               root / 'OptiScaler/dlssnr/amd/DanielOutputPolicy.h',
               root / 'OptiScaler/dlssnr/amd/NrSourceDetailLifetime.h',
               root / 'OptiScaler/dlssnr/backend/NrFrameReceipt.h']
    before = {str(p.relative_to(root)): sha(p) for p in (production, residual, *helpers)}
    sections = extract_sections(production.read_text(), residual.read_text())
    unit_text = fixture.read_text()
    for name, section in sections.items():
        token = '// @@PRODUCTION_' + name.upper() + '@@'
        if unit_text.count(token) != 1:
            raise RuntimeError('Ambiguous fixture insertion point: ' + name)
        unit_text = unit_text.replace(token, section)
        (out / (name + '.cpp.txt')).write_text(section + '\n')
    unit, binary = out / 'stabilizer-lifecycle.cpp', out / 'stabilizer-lifecycle'
    unit.write_text(unit_text)
    command = ['c++', '-include', str(root/'tests/present_progress_fixture.h'), '-std=c++20', '-O1', '-g', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', '-I' + str(root / 'OptiScaler'), str(unit), '-o', str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    records = []
    if compiled.returncode == 0:
        for case in args.cases:
            call = [str(binary), case]
            run = subprocess.run(call, capture_output=True, text=True)
            (out / (case + '.log')).write_text(run.stdout + run.stderr)
            records.append({'case': case, 'command': call, 'exit_code': run.returncode,
                            'stdout': run.stdout, 'stderr': run.stderr})
            print(case, 'exit=' + str(run.returncode), (run.stdout + run.stderr).strip(), flush=True)
    unchanged = all(sha(root / name) == value for name, value in before.items())
    revision, revision_source = 'unknown', 'unavailable'
    if (root / '.git').exists():
        lookup = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True)
        if lookup.returncode == 0 and re.fullmatch(r'[0-9a-fA-F]{40}', lookup.stdout.strip()):
            revision, revision_source = lookup.stdout.strip(), 'own_git'
    elif (root / 'SOURCE_REVISION.txt').is_file():
        marker = (root / 'SOURCE_REVISION.txt').read_text(encoding='utf-8').strip()
        if re.fullmatch(r'[0-9a-fA-F]{40}', marker):
            revision, revision_source = marker, 'archive_marker'
    report = {
        'passed': compiled.returncode == 0 and bool(records) and all(r['exit_code'] == 0 for r in records),
        'source_revision': revision, 'source_revision_source': revision_source,
        'production_source_sha256': before, 'production_source_unchanged': unchanged,
        'production_sections_sha256': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sections.items()},
        'test_sha256': sha(Path(__file__)), 'fixture_sha256': sha(fixture),
        'compile_command': command, 'compile_exit_code': compiled.returncode,
        'case_count': len(records), 'passed_cases': sum(r['exit_code'] == 0 for r in records), 'cases': records,
        'actual_production_sections_executed': [name for name, body in sections.items() if body],
        'empty_section_placeholders': [name for name, body in sections.items() if not body],
        'modeled_boundaries': ['GPU textures and command list', 'NR provider output', 'stabilizer GPU Record and constructor device retention'],
        'scope': 'Actual Frame allocation/reset/result branches and actual stabilizer Invalidate/Idle; not the full Frame or GPU pipeline.',
        'windows_executed': False, 'provider_executed': False, 'gpu_executed': False,
        'completed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('passed', 'compile_exit_code', 'case_count', 'passed_cases', 'production_source_unchanged')}))
    if compiled.returncode:
        print(compiled.stderr)
    return 0 if report['passed'] and unchanged else 1


if __name__ == '__main__':
    raise SystemExit(main())
