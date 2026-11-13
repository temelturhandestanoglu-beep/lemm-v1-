#!/usr/bin/env python3
"""Additional real-PowerShell manifest/path rejection gates for the H024 joiner."""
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
    parser.add_argument('--pwsh', required=True, type=Path)
    parser.add_argument('--template', type=Path, default=Path(__file__).with_name('Join-H024.ps1.in'))
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    template = template_snapshot(args.template)
    tool = powershell_identity(args.pwsh)
    results = []
    scenarios = ['part-traversal', 'part-absolute', 'part-duplicate', 'part-order',
                 'output-traversal', 'existing-good-duplicate', 'existing-good-parts-total',
                 'version-boolean', 'part-symlink', 'dangling-part-link', 'output-symlink', 'manifest-symlink']
    with tempfile.TemporaryDirectory(prefix='joiner-edges-', dir=args.out) as temporary:
        root = Path(temporary)
        content = b'PK\x03\x04PRIVATE INTEGRITY FIXTURE\n' * 10
        chunks = [content[:111], content[111:]]
        for name in scenarios:
            folder = root / name
            folder.mkdir()
            outside = root / (name + '-protected')
            outside.write_bytes(content)
            parts = []
            for number, block in enumerate(chunks, 1):
                filename = f'H024.part{number:03d}'
                (folder / filename).write_bytes(block)
                parts.append({'name': filename, 'bytes': len(block), 'sha256': digest(block)})
            manifest = {'version': 1, 'output': 'Lemmylevni-H024-Mega-Paket.zip',
                        'total_bytes': len(content), 'sha256': digest(content), 'parts': parts}
            output = folder / manifest['output']
            if name == 'part-traversal':parts[0]['name'] = '../' + outside.name
            if name == 'part-absolute':parts[0]['name'] = str(outside.resolve())
            if name in ('part-duplicate', 'existing-good-duplicate'):parts[1]['name'] = parts[0]['name']
            if name == 'part-order':parts.reverse()
            if name == 'output-traversal':manifest['output'] = '../' + outside.name
            if name == 'existing-good-parts-total':parts[0]['bytes'] += 1
            if name.startswith('existing-good-'):output.write_bytes(content)
            if name == 'version-boolean':manifest['version'] = True
            if name in ('part-symlink', 'dangling-part-link'):
                part = folder / 'H024.part001'
                part.unlink()
                part.symlink_to(outside if name == 'part-symlink' else root / 'missing-target')
            if name == 'output-symlink':output.symlink_to(outside)
            raw = (json.dumps(manifest, indent=2) + '\n').encode()
            manifest_path = folder / 'download-manifest.json'
            if name == 'manifest-symlink':
                separate = root / (name + '-manifest')
                separate.write_bytes(raw)
                manifest_path.symlink_to(separate)
            else:manifest_path.write_bytes(raw)
            script = folder / 'Join-H024.ps1'
            script.write_bytes(render_joiner(template, digest(raw)))
            originals = {p.name: digest(p.read_bytes()) for p in folder.iterdir() if p.is_file() and not p.is_symlink()}
            run = subprocess.run([tool['executable'], '-NoProfile', '-NonInteractive', '-File', str(script)],
                                 capture_output=True, text=True, timeout=20)
            unchanged = all((folder / p).is_file() and digest((folder / p).read_bytes()) == value
                            for p, value in originals.items())
            clean = not list(folder.glob('H024-join-*.tmp'))
            protected = outside.read_bytes() == content
            output_safe = (output.read_bytes() == content if name.startswith('existing-good-')
                           else output.is_symlink() if name == 'output-symlink' else not output.exists())
            passed = run.returncode != 0 and unchanged and clean and protected and output_safe
            result = {'scenario': name, 'passed': passed, 'status': 'passed' if passed else 'failed', 'returncode': run.returncode,
                      'inputs_unchanged': unchanged, 'temporary_output_cleaned': clean,
                      'protected_target_unchanged': protected, 'output_preserved_or_absent': output_safe,
                      'stdout': run.stdout, 'stderr': run.stderr}
            results.append(result)
            print(('PASS ' if passed else 'FAIL ') + name, flush=True)
    stable = file_sha256(args.template) == digest(template) and powershell_identity(args.pwsh) == tool
    report = {'schema_version': 2, 'suite': 'edge',
              'status': 'passed' if stable and all(r['passed'] for r in results) else 'failed',
              'template_sha256': digest(template), 'powershell': tool['executable'],
              'powershell_tool': tool, 'windows_cmd_executed': False, 'cases': results}
    (args.out / 'joiner-edge-tests.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
