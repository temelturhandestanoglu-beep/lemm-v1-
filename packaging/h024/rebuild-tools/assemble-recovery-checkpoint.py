#!/usr/bin/env python3
"""Create a fresh cumulative H024 checkpoint without modifying its predecessor."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import runpy
import shutil
import subprocess

TEXT = {'.py', '.h', '.hpp', '.cpp', '.inc', '.inl', '.md', '.txt', '.json', '.log', '.diff', '.patch', '.ps1', '.tsv', '.in'}

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def git(repo, *args):
    return subprocess.check_output(['git', *args], cwd=repo)

def copy_text(source, target):
    if not source.exists():
        return
    for p in sorted(source.rglob('*')):
        if p.is_symlink() or not p.is_file() or p.suffix not in TEXT:
            continue
        if any(part.casefold() in {'.git', '__pycache__'} for part in p.relative_to(source).parts):
            continue
        if p.name in {'download-inputs.json', 'h023-download.json', 'h023-download-result.json'}:
            continue
        parts = p.relative_to(source).parts
        if 'feature-audit' in parts:
            tail = parts[parts.index('feature-audit')+1:]
            if tail and tail[0] in {'private', 'python', 'tools'}:
                continue
        out = target/p.relative_to(source)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)

def put_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')

def export_delta(repo, base, head, target, ignored_unchanged=None):
    ignored_unchanged = ignored_unchanged or {}
    files = {}
    for row in git(repo, 'diff', '--name-status', '--no-renames', base, head).decode().splitlines():
        status, name = row.split('\t', 1)
        if status not in {'A', 'M'}:
            raise ValueError('Unsupported cumulative source delta: '+row)
        data = git(repo, 'show', head+':'+name)
        current = hashlib.sha256(data).hexdigest()
        if name in ignored_unchanged:
            if current != ignored_unchanged[name]:
                raise ValueError('Upstream binary input unexpectedly changed: '+name)
            continue
        before = hashlib.sha256(git(repo, 'show', base+':'+name)).hexdigest() if status == 'M' else None
        dst = target/'source'/name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        files[name] = {'before_sha256': before, 'sha256': current}
    return files

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--baseline', default='7beb08b2a201dbf4e8d16ed7fd45dc8e0d9523ab')
    p.add_argument('--version', required=True, type=int)
    p.add_argument('--previous', type=Path,
                   help='Previous verified checkpoint directory; never modified')
    a = p.parse_args()
    w, output = a.workspace.resolve(), a.output.resolve()
    if output.exists():
        raise ValueError('Output must be new; the previous checkpoint is immutable')
    repo, previous = w/'source', (a.previous.resolve() if a.previous else w/'checkpoint')
    # Authenticate inherited executable bytes before importing any predecessor
    # code, using the current trusted restorer's pinned parent-chain verifier.
    helper = runpy.run_path(str(w/'checkpoint-tools/restore-source-h024.py'))
    old = helper['verified_parent'](previous)
    if git(repo, 'status', '--porcelain', '--untracked-files=no', '--ignore-submodules=all').strip():
        raise ValueError('Freeze the main source before assembly')
    head = git(repo, 'rev-parse', 'HEAD').decode().strip()
    shutil.copytree(previous, output)
    overlay = output/'progress/H024-Mega'
    # Preserve the prior milestone metadata while replacing only its current
    # declared source overlay. Historical H019 through H023 trees stay unchanged.
    previous_version = json.loads((previous/'checkpoint-info.json').read_text())['version']
    if a.version <= previous_version:
        raise ValueError('New checkpoint version must exceed its predecessor')
    shutil.copy2(overlay/'evidence/source-snapshot.json',
                 overlay/'evidence'/('source-snapshot-v'+str(previous_version)+'.json'))
    shutil.rmtree(overlay/'source')
    ignored = {r['path']: r['sha256'] for r in json.loads((w/'recovery/upstream-ignored-files.json').read_text())}
    files = export_delta(repo, a.baseline, head, overlay, ignored)
    snapshot = {'schema_version': 1, 'release': 'H024', 'parent_release': 'H023',
                'base_commit': 'a3125ac97f6ca1af797c755b472019d1129d2988',
                'recovered_base_commit': a.baseline, 'source_commit': head,
                'milestone_only': True, 'files': files}
    put_json(overlay/'evidence/source-snapshot.json', snapshot)
    env = w/'environment'
    env_files = helper['regular_files'](env)
    put_json(overlay/'environment-inputs.json', {'environment_version': 39,
        'archive_sha256_observed': '3c8e519a3fd955146637c7a0edc4811b00d848d8cba6987a92aef5a3510d9af2',
        'files': {name: sha(path) for name, path in env_files.items()}})
    shutil.copy2(w/'checkpoint-tools/restore-source-h024.py', overlay/'restore-source-h024.py')
    copy_text(w/'checkpoint-tools', overlay/'checkpoint-tools')
    copy_text(w/'rebuild-tools', overlay/'rebuild-tools')
    copy_text(w/'recovery', overlay/'recovery')
    # Transient transfer requests and separately installed audit tools are not
    # source/rebuild evidence. The original input hashes and audit outputs remain.
    for name in ('download-inputs.json', 'h023-download.json', 'h023-download-result.json'):
        (overlay/'recovery'/name).unlink(missing_ok=True)
    for name in ('private', 'python', 'tools'):
        path=overlay/'recovery/feature-audit'/name
        if path.exists():
            shutil.rmtree(path)
    copy_text(w/'research', overlay/'research-current')
    copy_text(w/'reviews', overlay/'reviews-current')
    copy_text(w/'buildenv/provenance', overlay/'recovery/toolchain-provenance')
    copy_text(w/'buildenv/smoke', overlay/'recovery/toolchain-smoke')
    copy_text(w/'buildenv/shader-tools', overlay/'recovery/shader-tools')
    copy_text(w/'mochi-build', overlay/'recovery/mochi-build')
    copy_text(w/'integration-pre-fast', overlay/'recovery/integration-pre-fast')
    copy_text(w/'package-fixtures/_evidence', overlay/'recovery/package-fixtures/evidence')
    copy_text(w/'package-fixtures/provenance', overlay/'recovery/package-fixtures/provenance')
    for name in ('manifest.json', 'manifest.sha256'):
        if (w/'package-fixtures'/name).is_file():
            destination=overlay/'recovery/package-fixtures'/name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(w/'package-fixtures'/name,destination)
    for name in ('initialize.log', 'verification.json'):
        if (w/'source-initialization-replay'/name).is_file():
            destination=overlay/'recovery/source-initialization-replay'/name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(w/'source-initialization-replay'/name,destination)
    if (w/'buildenv/shader-tools-replayed/restoration.json').is_file():
        shutil.copy2(w/'buildenv/shader-tools-replayed/restoration.json',
                     overlay/'recovery/shader-tools-replay.json')
    for name in ['recovery-status.json', 'run-with-toolchain.py']:
        shutil.copy2(w/'buildenv'/name, overlay/'recovery'/name)
    # Preserve committed pending feature branches as exact deltas and source
    # copies. Pending reviews never imply integration into the canonical tree.
    branches = []
    for name, folder, base in [
        ('fg', 'fg-source', '2b6bccfa7b71ea5eaa50858bc6dc122da129adde'),
        ('owned-effects', 'daniel-fast-source', 'b1051259c5b83a5d2fd3726a9f0c35c744185c13'),
        ('native-controls', 'native-controls-source', '2b6bccfa7b71ea5eaa50858bc6dc122da129adde'),
        ('gpu-fast', 'daniel-gpu-fast-source', '1e24c9903fdfead61f076ffcca7abf9f0115d8ec'),
        ('sdr-effects', 'daniel-sdr-effects-source', '66e9a07dc297de437b07b7ae7bc94a4f504bec67'),
        ('sdr-integrated', 'daniel-sdr-integrated-source', 'd04df9a1ea8811dcbf314abd3ff2b6b5b7397d16'),
        ('native-advanced', 'native-advanced-source', '66e9a07dc297de437b07b7ae7bc94a4f504bec67')]:
        branch_repo = w/folder
        if not (branch_repo/'.git').exists():
            continue
        branch_head = git(branch_repo, 'rev-parse', 'HEAD').decode().strip()
        destination = overlay/'recovery/pending-branches'/name
        destination.mkdir(parents=True, exist_ok=True)
        delta = export_delta(branch_repo, base, branch_head, destination)
        (destination/'changes.patch').write_bytes(git(branch_repo, 'diff', '--binary', base, branch_head))
        state = {'name': name, 'base_commit': base, 'source_commit': branch_head,
                 'integration_or_review_status': 'Consult the latest SDD ledger and independent reviews.', 'files': delta}
        put_json(destination/'source-snapshot.json', state)
        branches.append({'name': name, 'base_commit': base, 'source_commit': branch_head, 'files': len(delta)})
        copy_text(branch_repo/'recovery', destination/'evidence')
    copy_text(w/'fg-tests', overlay/'recovery/fg-tests')
    ledger = repo/'.superpowers/sdd/2026-11-04-h024-mega/progress.md'
    shutil.copy2(ledger, overlay/'sdd/progress.md')
    info = json.loads((output/'checkpoint-info.json').read_text())
    same_verified_source = (info.get('current_source_commit') == head and
                            info.get('current_source_restore_verified') is True)
    if not same_verified_source:
        info['current_source_restore_verified'] = False
        info.pop('current_source_restore_files', None)
    info.update(version=a.version, release='H024-Mega-development-checkpoint',
                restoration_entry='progress/H024-Mega/restore-source-h024.py',
                required_source_overlay='progress/H024-Mega/restore-source-h024.py',
                current_source_commit=head, game_gpu_verified=False, release_ready=False)
    info['source_overlay_order'] = [x for x in info['source_overlay_order'] if not x.startswith('H024')] + ['H024 verified source snapshot']
    info['work_in_progress'].update(phase='gpu-fast-independent-review-and-sdr-effects-integration',
        integrated_source_commit=head, task3a_review='Approved R2 (historical frozen patches recovered)',
        task4a_recovery='Exact HLSL/DXIL pins and fresh tests/Windows TU compile passed',
        task5='Native controls, selective FG and owned LUT approved R2 and integrated; real GPU Fast source frozen for independent review; SDR composition and native advanced controls in progress',
        pending_branch_snapshots=branches)
    put_json(output/'checkpoint-info.json', info)
    (overlay/'STATUS.md').write_text(
        '# H024 ongoing complete-package development\n\n'
        'This is a source and continuation checkpoint, not a finished game package.\n'
        'Canonical integrated source: '+head+'\n'
        'The prior scratch workspace was lost; see recovery/source-restoration.json and the SDD ledger.\n'
        'Pending committed feature trees are preserved under recovery/pending-branches.\n'
        'Do not confuse recorded CPU/cross-compile results with Windows/GPU execution.\n'
        'Continue the autonomous full-package goal; do not ask the user to perform acceptance QA.\n'
        'Current steps: review real owned Daniel Fast, finish SDR effects/native advanced controls, '\
        'integrate approved changes, clean-build, test final payload and complete source/ZIP verification.\n')
    old['write_manifest'](output)
    helper['verified_parent'](output)
    helper['verify_environment'](output, env)
    result = {'version': a.version, 'checkpoint': str(output), 'source_commit': head,
              'overlay_files': len(files), 'pending_branches': branches,
              'checkpoint_files': len(old['verify_checkpoint'](output)),
              'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'real_restore_pending': True, 'release_ready': False}
    put_json(w/'recovery/checkpoint-assembly.json', result)
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
