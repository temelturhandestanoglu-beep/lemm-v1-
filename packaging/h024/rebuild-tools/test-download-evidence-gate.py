#!/usr/bin/env python3
"""Exercise prepare-download's evidence gate with real reports and a verified ZIP fixture."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import shutil
import subprocess
import sys


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh', type=Path, required=True)
    parser.add_argument('--basic-results', type=Path, required=True)
    parser.add_argument('--edge-results', type=Path, required=True)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--verification', type=Path, required=True)
    parser.add_argument('--prepare', type=Path, default=Path(__file__).with_name('prepare-download.py'))
    parser.add_argument('--template', type=Path, default=Path(__file__).with_name('Join-H024.ps1.in'))
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--legacy-cli', action='store_true', help='RED only: exercise the two R1 counterexamples using the old single-report CLI')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    basic = json.loads(args.basic_results.read_text())
    edge = json.loads(args.edge_results.read_text())
    template = args.template.read_bytes()
    scenarios = [('status-only-zero-cases', 'basic', 'status-only', 'basic fixture') ,
                 ('stale-evidence-mutated-negative-path', None, 'template', 'template SHA256')]
    if not args.legacy_cli:
        scenarios += [('edge-status-only-zero-cases', 'edge', 'status-only', 'edge fixture')]
        for suite in ('basic', 'edge'):
            scenarios += [(f'{suite}-{kind}', suite, kind, reason) for kind, reason in (
                ('missing-case', 'case set'), ('duplicate-case', 'case set'),
                ('unexpected-case', 'case set'), ('failed-case', 'case failed'),
                ('wrong-returncode', 'returncode'), ('false-invariant', 'invariant'),
                ('missing-tool', 'PowerShell tool'), ('tool-version', 'PowerShell tool'),
                ('tool-sha256', 'PowerShell tool'), ('tool-path', 'PowerShell tool'))]
    results = []
    for name, suite, mutation, reason in scenarios:
        root = args.out / name
        tools = root / 'tools'
        tools.mkdir(parents=True)
        shutil.copy2(args.prepare, tools / 'prepare-download.py')
        helper = args.prepare.with_name('download_joiner_evidence.py')
        if helper.is_file():
            shutil.copy2(helper, tools / helper.name)
        copied_template = template
        reports = {'basic': copy.deepcopy(basic), 'edge': copy.deepcopy(edge)}
        if mutation == 'template':
            before = b"throw 'A different ZIP already exists. Preserve or move it before retrying / Farkli ZIP mevcut; uzerine yazilmadi.'"
            after = b"Write-Host 'REVIEW MUTANT: incorrectly accepting a different existing ZIP.'; exit 0"
            if copied_template.count(before) != 1:
                raise RuntimeError('The reviewed negative-path branch changed; update this counterexample explicitly')
            copied_template = copied_template.replace(before, after)
        elif mutation == 'status-only':
            reports[suite] = {'status': 'passed'}
        elif mutation == 'missing-case':
            reports[suite]['cases'].pop()
        elif mutation == 'duplicate-case':
            reports[suite]['cases'][-1] = copy.deepcopy(reports[suite]['cases'][0])
        elif mutation == 'unexpected-case':
            reports[suite]['cases'][0]['scenario'] = 'unreviewed-case'
        elif mutation == 'failed-case':
            reports[suite]['cases'][0]['status'] = 'failed'
            reports[suite]['cases'][0]['passed'] = False
        elif mutation == 'wrong-returncode':
            reports[suite]['cases'][0]['returncode'] = 1 if suite == 'basic' else 0
        elif mutation == 'false-invariant':
            reports[suite]['cases'][0]['temporary_output_cleaned'] = False
        elif mutation == 'missing-tool':
            reports[suite].pop('powershell_tool')
        elif mutation == 'tool-version':
            reports[suite]['powershell_tool']['version'] = '0.0.0-stale'
        elif mutation == 'tool-sha256':
            reports[suite]['powershell_tool']['executable_sha256'] = '0' * 64
        elif mutation == 'tool-path':
            reports[suite]['powershell_tool']['executable'] += '.other'
        (tools / 'Join-H024.ps1.in').write_bytes(copied_template)
        report_paths = {}
        for report_suite, report in reports.items():
            report_paths[report_suite] = root / (report_suite + '.json')
            report_paths[report_suite].write_text(json.dumps(report, indent=2) + '\n')
        out = root / 'download'
        command = [sys.executable, str((tools / 'prepare-download.py').resolve()),
                   '--zip', str(args.zip.resolve()), '--verification', str(args.verification.resolve()),
                   '--fixture-results', str(report_paths['basic'].resolve()),
                   '--out', str(out.resolve()), '--pwsh', str(args.pwsh.resolve())]
        if not args.legacy_cli:
            command += ['--edge-fixture-results', str(report_paths['edge'].resolve())]
        run = subprocess.run(command, capture_output=True, text=True, timeout=90)
        no_parts = (not out.exists() or not any(out.iterdir())) and not (root / 'download-verification.json').exists()
        passed = run.returncode != 0 and no_parts and reason in run.stderr
        result = {'scenario': name, 'passed': passed, 'command': command,
                  'returncode': run.returncode, 'rejected_before_parts': no_parts,
                  'expected_reason': reason, 'stdout': run.stdout, 'stderr': run.stderr,
                  'used_template_sha256': digest(tools / 'Join-H024.ps1.in')}
        if args.legacy_cli and mutation == 'template' and run.returncode == 0:
            output = out / args.zip.name
            output.write_bytes(b'preexisting different ZIP review fixture\n')
            original_hash = digest(output)
            negative_command = [str(args.pwsh.resolve()), '-NoProfile', '-File', str((out / 'Join-H024.ps1').resolve())]
            negative = subprocess.run(negative_command, capture_output=True, text=True, timeout=30)
            result.update({'negative_command': negative_command, 'negative_returncode': negative.returncode,
                           'negative_stdout': negative.stdout, 'negative_stderr': negative.stderr,
                           'different_zip_preserved': digest(output) == original_hash})
        results.append(result)
        print(('PASS ' if passed else 'FAIL ') + name, flush=True)
    if not args.legacy_cli:
        root = args.out / 'valid-current-reports'
        out = root / 'download'
        command = [sys.executable, str(args.prepare.resolve()), '--zip', str(args.zip.resolve()),
                   '--verification', str(args.verification.resolve()), '--fixture-results', str(args.basic_results.resolve()),
                   '--edge-fixture-results', str(args.edge_results.resolve()), '--out', str(out.resolve()),
                   '--pwsh', str(args.pwsh.resolve())]
        run = subprocess.run(command, capture_output=True, text=True, timeout=90)
        proof_path = root / 'download-verification.json'
        proof = json.loads(proof_path.read_text()) if proof_path.is_file() else {}
        passed = (run.returncode == 0 and proof.get('status') == 'passed'
                  and proof.get('actual_powershell_join_passed') is True
                  and proof.get('exact_payload_repeat_passed') is True
                  and proof.get('sha256') == digest(args.zip)
                  and proof.get('template_sha256') == digest(args.template)
                  and proof.get('joiner_sha256') == digest(out / 'Join-H024.ps1')
                  and proof.get('manifest_sha256') == digest(out / 'download-manifest.json')
                  and proof.get('powershell_tool') == basic['powershell_tool'] == edge['powershell_tool']
                  and proof.get('fixture_reports', {}).get('basic', {}).get('sha256') == digest(args.basic_results)
                  and proof.get('fixture_reports', {}).get('edge', {}).get('sha256') == digest(args.edge_results)
                  and proof.get('fixture_case_count') == 20
                  and proof.get('windows_cmd_executed') is False)
        results.append({'scenario': 'valid-current-reports', 'passed': passed, 'command': command,
                        'returncode': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr,
                        'download_verification': str(proof_path.resolve())})
        print(('PASS ' if passed else 'FAIL ') + 'valid-current-reports', flush=True)
    report = {'status': 'passed' if all(r['passed'] for r in results) else 'failed',
              'legacy_cli_red_probe': args.legacy_cli, 'fixture_only': True,
              'full_final_distribution_tested': False, 'windows_cmd_executed': False,
              'gpu_executed': False, 'cases': results}
    (args.out / 'evidence-gate-tests.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
