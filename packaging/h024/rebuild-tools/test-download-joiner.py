#!/usr/bin/env python3
"""Exercise actual PowerShell joiner on Linux fixtures; does not run Windows cmd.exe."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import tempfile

from download_joiner_evidence import file_sha256, powershell_identity, render_joiner, template_snapshot


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pwsh', type=Path, required=True)
    parser.add_argument('--template', type=Path, default=Path(__file__).with_name('Join-H024.ps1.in'))
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    template = template_snapshot(args.template)
    tool = powershell_identity(args.pwsh)
    cases = []
    with tempfile.TemporaryDirectory(prefix='h024-join-test-') as temp:
        root = Path(temp)
        content = b'PK\x03\x04H024-fixture-payload' * 31
        chunks = [content[i:i + 101] for i in range(0, len(content), 101)]
        for scenario in ['success', 'missing', 'corrupt', 'wrong-size', 'existing-good', 'existing-bad', 'fullhash-bad', 'manifest-bad']:
            folder = root / scenario
            folder.mkdir()
            parts = []
            for i, data in enumerate(chunks, 1):
                name = f'H024.part{i:03d}'
                (folder / name).write_bytes(data)
                parts.append(dict(name=name, bytes=len(data), sha256=digest(data)))
            manifest = dict(version=1, output='Lemmylevni-H024-Mega-Paket.zip', total_bytes=len(content), sha256=digest(content), parts=parts)
            if scenario == 'fullhash-bad':
                manifest['sha256'] = '0' * 64
            raw = (json.dumps(manifest, indent=2) + '\n').encode()
            (folder / 'download-manifest.json').write_bytes(raw)
            (folder / 'Join-H024.ps1').write_bytes(render_joiner(template, digest(raw)))
            output = folder / manifest['output']
            if scenario == 'missing':
                (folder / parts[-1]['name']).unlink()
            if scenario == 'corrupt':
                part = folder / parts[0]['name']
                part.write_bytes(b'x' + part.read_bytes()[1:])
            if scenario == 'wrong-size':
                (folder / parts[0]['name']).write_bytes(b'x')
            if scenario == 'existing-good':
                output.write_bytes(content)
                (folder / parts[0]['name']).unlink()
            if scenario == 'existing-bad':
                output.write_bytes(b'keep-this-file')
            if scenario == 'manifest-bad':
                (folder / 'download-manifest.json').write_bytes(raw + b' ')
            originals = {p.name: file_sha256(p) for p in folder.iterdir() if p.is_file()}
            run = subprocess.run([tool['executable'], '-NoProfile', '-NonInteractive', '-File', str(folder / 'Join-H024.ps1')],
                                 capture_output=True, text=True, timeout=30)
            good = scenario in ['success', 'existing-good']
            clean = not list(folder.glob('H024-join-*.tmp'))
            unchanged = all((folder / name).is_file() and file_sha256(folder / name) == sha
                            for name, sha in originals.items())
            if good:
                output_safe = output.is_file() and output.read_bytes() == content
            elif scenario == 'existing-bad':
                output_safe = output.is_file() and output.read_bytes() == b'keep-this-file'
            else:
                output_safe = not output.exists()
            passed = (run.returncode == 0) == good and clean and unchanged and output_safe
            cases.append(dict(scenario=scenario, returncode=run.returncode, passed=passed,
                              status='passed' if passed else 'failed', inputs_unchanged=unchanged,
                              temporary_output_cleaned=clean, output_preserved_or_absent=output_safe,
                              stdout=run.stdout, stderr=run.stderr))
            print(('PASS ' if passed else 'FAIL ') + scenario, flush=True)
    stable = file_sha256(args.template) == digest(template) and powershell_identity(args.pwsh) == tool
    result = dict(schema_version=2, suite='basic', status='passed' if stable and all(c['passed'] for c in cases) else 'failed',
                  template_sha256=digest(template), powershell=tool['executable'], powershell_tool=tool,
                  windows_cmd_executed=False, cases=cases)
    (args.out / 'download-joiner-tests.json').write_text(json.dumps(result, indent=2) + '\n')
    return int(result['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
