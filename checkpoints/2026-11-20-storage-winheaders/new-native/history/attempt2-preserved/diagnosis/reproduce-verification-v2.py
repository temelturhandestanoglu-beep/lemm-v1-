#!/usr/bin/env python3
"""Exercise the exact source-verification block; never execute native/GPU code."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parents[1]
OUT = BASE / 'diagnosis/verification-block-v2'
OUT.mkdir(exist_ok=False)
REPO = OUT / 'repo'
REPO.mkdir()
source = BASE / 'frozen-upload-attempt1/files'
for path in source.rglob('*'):
    if path.is_file():
        target = REPO / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
for relative in ['.github/workflows/lemmylevni-20-storage-roots.yml',
                 'ci/storage-roots-native/run-native.ps1', 'ci/storage-roots-native/README.md']:
    (REPO / relative).write_bytes((BASE / 'template' / relative).read_bytes())
package = REPO / 'ci/storage-roots-native'
manifest = json.loads((package / 'source-manifest.json').read_text())
for entry in manifest['harness_files']:
    data = (package / entry['package_path']).read_bytes()
    entry.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
(package / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
text = (BASE / 'template/ci/storage-roots-native/run-native.ps1').read_text()
function = text[text.index('function Invoke-GitDiagnostic('):text.index('function Invoke-Compiler(')]
block = text[text.index('    $sourceManifestPath ='):text.index('    $workflowCommit =')]
(OUT / 'exact-verification-block.ps1').write_text(block)
script = '''[CmdletBinding()]
param([string]$RootDir,[string]$EvidenceDir)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference=$false
$PSStyle.OutputRendering='PlainText'
$root=$RootDir
$OutDir=$EvidenceDir
if(Test-Path -LiteralPath $OutDir){throw 'fresh output required'}
[IO.Directory]::CreateDirectory($OutDir) | Out-Null
$utf8=[Text.UTF8Encoding]::new($false)
function Write-Text([string]$Path,[string]$Content){[IO.File]::WriteAllText($Path,$Content,$utf8)}
function Write-Json([string]$Path,$Value){Write-Text $Path ($Value | ConvertTo-Json -Depth 30)}
$summary=[ordered]@{source_hashes_verified=$false; native_windows_executed=$false}
''' + function + 'try {\n' + block + '''
Write-Json (Join-Path $OutDir 'verification-result.json') ([ordered]@{pass=$true;source_hashes_verified=$summary.source_hashes_verified;native_windows_executed=$false})
exit 0
} catch {
Write-Json (Join-Path $OutDir 'verification-result.json') ([ordered]@{pass=$false;source_hashes_verified=$summary.source_hashes_verified;native_windows_executed=$false;error=$_.Exception.Message})
exit 17
}
'''
(OUT / 'exercise-verification.ps1').write_text(script)
commands = []


def run(command):
    result = subprocess.run(command, capture_output=True, text=True)
    commands.append(dict(command=list(map(str, command)), exit_code=result.returncode,
                         stdout=result.stdout, stderr=result.stderr))
    return result


def git(*args):
    result = run(['git', '-C', str(REPO), *args])
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


git('init', '-q', '-b', 'ci/lemmylevni-20-storage-roots-20261120-r2')
git('-c', 'core.autocrlf=false', 'add', '--all')
git('-c', 'user.name=Local checkout fixture', '-c', 'user.email=fixture@example.invalid',
    'commit', '--no-gpg-sign', '-q', '-m', 'Local source-only checkout verification fixture')
local_hosting_commit = git('rev-parse', 'HEAD')
tracked = git('ls-files').splitlines()
records = []
for label, autocrlf, tamper, expected_code in [('crlf-red', 'true', False, 17),
        ('lf-green', 'false', False, 0), ('tampered-lf-rejected', 'false', True, 17)]:
    git('config', '--local', 'core.autocrlf', autocrlf)
    for relative in tracked:
        (REPO / relative).unlink()
    git('checkout-index', '-f', '-a')
    if tamper:
        header = package / 'production/MochizukiStorageRoots.h'
        header.write_bytes(header.read_bytes() + b'// controlled tamper\n')
    caseout = OUT / label
    result = run([str(ROOT / 'build-tools/pwsh-7.4.6/pwsh'), '-NoProfile', '-File',
                  str(OUT / 'exercise-verification.ps1'), '-RootDir', str(package),
                  '-EvidenceDir', str(caseout)])
    verification = json.loads((caseout / 'verification-result.json').read_text())
    diagnostic = json.loads((caseout / 'checkout-source-diagnostics.json').read_text())
    for row in diagnostic['files']:
        assert row['committed_blob']['exit_code'] == 0, row
        assert row['raw_worktree_blob']['exit_code'] == 0, row
        if expected_code == 0:
            assert row['committed_blob']['output'].strip() == row['raw_worktree_blob']['output'].strip(), row
        else:
            assert row['committed_blob']['output'].strip() != row['raw_worktree_blob']['output'].strip(), row
    record = dict(case=label, exit_code=result.returncode, expected_exit_code=expected_code,
        result=verification, diagnostic_files=len(diagnostic['files']), first_input=diagnostic['files'][0])
    assert result.returncode == expected_code, (record, result.stdout, result.stderr)
    if expected_code:
        assert verification['error'].startswith('Pinned input differs: production/MochizukiStorageRoots.h'), verification
    else:
        verified = json.loads((caseout / 'verified-source-files.json').read_text())
        assert all(set(item) == {'path', 'sha256', 'bytes'} for item in verified)
        assert len(verified) == 6 and len(diagnostic['files']) == 6
    records.append(record)
result = dict(schema=1, performed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    scope='Exact updated PowerShell verification block with preserved attempt-1 header and controlled Git checkout; no native Windows cases',
    production_header_from_attempt1=True, source_script_sha256=hashlib.sha256(text.encode()).hexdigest(),
    verification_block_sha256=hashlib.sha256(block.encode()).hexdigest(), native_windows_executed=False,
    verified_source_record_schema_unchanged=True, committed_blob_diagnostics_verified=True,
    local_hosting_commit=local_hosting_commit, local_fixture_commit_only=True, records=records)
result['pass'] = True
(OUT / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
(OUT / 'COMMANDS.json').write_text(json.dumps(commands, indent=2) + '\n')
print(json.dumps({'pass': True, 'cases': [dict(case=item['case'], exit_code=item['exit_code'],
    diagnostic_files=item['diagnostic_files']) for item in records], 'record_schema_unchanged': True}, indent=2))
