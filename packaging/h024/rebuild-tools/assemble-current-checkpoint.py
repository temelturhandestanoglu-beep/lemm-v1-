#!/usr/bin/env python3
"""Assemble an authenticated cumulative source checkpoint from explicit local inputs.

This prepares a new checkpoint with pending restore/release state. Actual final
source replay, binary gates, sealing and publication are separate controller jobs.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PROGRESS = 'progress/H024-Mega'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.PIPE)


def plain_path(path):
    """Reject aliases before resolving, including linked ancestor components."""
    absolute = Path(os.path.abspath(path))
    for part in [absolute, *absolute.parents]:
        require(not part.is_symlink(), 'Linked input/output path: ' + str(part))
    return absolute


def disjoint_output(path, roots):
    for root in roots:
        require(not path.is_relative_to(root) and not root.is_relative_to(path),
                'Output overlaps an input: ' + str(path))


def commit(repo, supplied):
    require(re.fullmatch('[0-9a-f]{40}', supplied) is not None, 'Full local commit required')
    actual = git(repo, 'rev-parse', '--verify', supplied+'^{commit}').decode().strip()
    require(actual == supplied, 'Commit object does not match supplied identity')
    return actual


def tree(repo, revision, helper):
    """Read actual local Git objects; retain gitlinks rather than dereferencing SDKs."""
    blobs, links, folded = {}, {}, set()
    for entry in git(repo, 'ls-tree', '-r', '-z', revision).split(b'\0'):
        if not entry:
            continue
        metadata, raw_name = entry.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        name = raw_name.decode('utf-8')
        helper['relative'](name)
        require(name.casefold() not in folded, 'Case-colliding Git path: '+name)
        folded.add(name.casefold())
        if kind == 'commit' and mode == '160000':
            links[name] = oid
        else:
            require(kind == 'blob' and mode in {'100644', '100755'}, 'Unsupported Git entry: '+name)
            blobs[name] = {'mode': mode, 'oid': oid}
    return blobs, links


def verify_working_blobs(repo, blobs, helper):
    for name, row in blobs.items():
        path = helper['checked'](repo, name)
        require(path.is_file(), 'Missing source blob: '+name)
        data = path.read_bytes()
        observed = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        require(observed == row['oid'], 'Working source differs from Git blob: '+name)


def export_cumulative(objects, base, head, overlay):
    files = {}
    records = git(objects, 'diff', '--name-status', '-z', '--no-renames', base, head).split(b'\0')
    for index in range(0, len(records)-1, 2):
        status, name = records[index].decode(), records[index+1].decode('utf-8')
        require(status in {'A', 'M'}, 'Unsupported cumulative source delta: '+status+' '+name)
        data = git(objects, 'show', head+':'+name)
        before = hashlib.sha256(git(objects, 'show', base+':'+name)).hexdigest() if status == 'M' else None
        destination = overlay/'source'/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        files[name] = {'before_sha256': before, 'sha256': hashlib.sha256(data).hexdigest()}
    return files


def put_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def assemble(args):
    # The sibling restorer and legacy text selector are canonical trusted tools;
    # inherited executable helpers are not imported until their pins are checked.
    helper = runpy.run_path(str(HERE/'restore-source-h024.py'))
    legacy = runpy.run_path(str(HERE/'assemble-recovery-checkpoint.py'))
    previous = helper['physical_directory'](plain_path(args.previous))
    output = plain_path(args.output)
    require(not output.exists(), 'Output must be new; predecessor is immutable')
    report = plain_path(args.report)
    require(not report.exists(), 'Report must be new')
    require(not report.is_relative_to(output) and not output.is_relative_to(report),
            'Report and checkpoint outputs overlap')
    parent = helper['verified_parent'](previous)
    environment = helper['physical_directory'](plain_path(args.environment))
    helper['verify_environment'](previous, environment)
    repo = helper['physical_directory'](plain_path(args.source_repo))
    base_repo = helper['physical_directory'](plain_path(args.base_repo))
    ledger = plain_path(args.ledger)
    require(ledger.is_file(), 'Continuation ledger is missing')
    selection_path = plain_path(args.evidence)
    require(selection_path.is_file(), 'Evidence selection is missing')
    selection = helper['read_json'](selection_path)
    require(isinstance(selection, dict), 'Evidence selection must map labels to paths')
    selected = {}
    for label, value in selection.items():
        relative_label = helper['relative'](label)
        require(len(relative_label.parts) == 1 and '/' not in label and isinstance(value, str), 'Evidence label must be one path component')
        require(label.casefold() not in {x.casefold() for x in selected}, 'Case-colliding evidence label')
        path = plain_path(value)
        require(path.is_file() or path.is_dir(), 'Declared evidence missing: '+value)
        require(path != previous and not path.is_relative_to(previous),
                'Do not recopy predecessor as continuation evidence')
        selected[label] = path
    disjoint_output(output, [previous, environment, repo, base_repo, ledger, selection_path, HERE,
                             *selected.values()])
    for root in [previous, environment, repo, base_repo, ledger, selection_path, HERE, *selected.values()]:
        require(not report.is_relative_to(root) and not root.is_relative_to(report),
                'Report overlaps an input: '+str(root))
    head = commit(repo, args.source_commit)
    base = commit(base_repo, args.base_commit)
    require(git(repo, 'rev-parse', 'HEAD').decode().strip() == head, 'Final HEAD does not match source checkout')
    require(not git(repo, 'status', '--porcelain', '--untracked-files=all', '--ignore-submodules=all').strip(),
            'Source checkout is modified or contains untracked files')
    blobs, links = tree(repo, head, helper)
    _, base_links = tree(base_repo, base, helper)
    require(len(base_links) == 9 and links == base_links, 'SDK gitlinks changed or expected nine pins absent')
    verify_working_blobs(repo, blobs, helper)
    old_info = helper['read_json'](previous/'checkpoint-info.json')
    version = old_info.get('version')
    require(type(version) is int and args.version > version, 'New checkpoint version must exceed predecessor')
    require(args.phase.strip() and args.task_status.strip(), 'Current phase and task status required')
    old_snapshot = helper['read_json'](previous/PROGRESS/'evidence/source-snapshot.json')
    previous_inventory = {name: sha(path) for name, path in helper['regular_files'](previous).items()}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='h024-checkpoint-assembly-', dir=output.parent) as temporary:
        temporary = Path(temporary)
        objects = temporary/'objects.git'
        subprocess.run(['git', 'init', '--bare', '-q', str(objects)], check=True)
        for source, revision in [(base_repo, base), (repo, head)]:
            git(objects, 'fetch', '--quiet', '--no-tags', str(source), revision)
        payload = temporary/'validated-overlay'
        files = export_cumulative(objects, base, head, payload)
        snapshot = {'schema_version': 1, 'release': 'H024', 'parent_release': 'H023',
            'base_commit': helper['BASE'], 'recovered_base_commit': base, 'source_commit': head,
            'base_tree': git(base_repo, 'rev-parse', base+'^{tree}').decode().strip(),
            'source_tree': git(repo, 'rev-parse', head+'^{tree}').decode().strip(),
            'source_gitlinks': links, 'milestone_only': False, 'files': files}
        put_json(payload/'evidence/source-snapshot.json', snapshot)
        helper['load_overlay'](payload)  # Existing paths/suffixes/model/hash rules.
        candidate = temporary/'checkpoint'
        shutil.copytree(previous, candidate)
        overlay = candidate/PROGRESS
        backup = overlay/'evidence'/('source-snapshot-v'+str(version)+'.json')
        require(not backup.exists(), 'Historical snapshot backup already exists')
        shutil.copy2(overlay/'evidence/source-snapshot.json', backup)
        put_json(overlay/'evidence'/('checkpoint-info-v'+str(version)+'.json'), old_info)
        shutil.rmtree(overlay/'source')
        shutil.copytree(payload/'source', overlay/'source')
        shutil.copy2(payload/'evidence/source-snapshot.json', overlay/'evidence/source-snapshot.json')
        # Preserve the authenticated environment lock and every historical ledger.
        shutil.copy2(HERE/'restore-source-h024.py', overlay/'restore-source-h024.py')
        legacy['copy_text'](HERE, overlay/'checkpoint-tools')
        continuation = overlay/'continuation'
        require(not continuation.exists(), 'Continuation destination already exists; preserve it explicitly')
        continuation.mkdir()
        shutil.copy2(ledger, continuation/'active-ledger.md')
        evidence_rows = {}
        # Keep recovered selector bytes and tool-copy policy untouched. A fresh
        # namespace extends only continuation evidence to the restorer's source
        # text formats plus .cc, matching the reviewed host identity contract.
        # Its existing VCS/cache/link/transient/tool-payload filters still apply.
        evidence_selector = runpy.run_path(str(HERE/'assemble-recovery-checkpoint.py'))
        evidence_selector['TEXT'].update(helper['SOURCE_SUFFIXES'] | {'.cc'})
        for label, source in selected.items():
            destination = continuation/'evidence'/label
            if source.is_dir():
                evidence_selector['copy_text'](source, destination)
            else:
                require(source.suffix in evidence_selector['TEXT'], 'Unsupported evidence text: '+str(source))
                destination.mkdir(parents=True)
                shutil.copy2(source, destination/source.name)
            copied = helper['regular_files'](destination) if destination.exists() else {}
            require(copied, 'Evidence selection produced no supported text: '+label)
            evidence_rows[label] = {'source': str(source), 'files': {name: sha(path) for name, path in copied.items()}}
        provenance = {'previous_version': version, 'previous_source_commit': old_snapshot['source_commit'],
            'honest_local_base_commit': base, 'source_commit': head, 'source_gitlinks': links,
            'predecessor_manifest_sha256': sha(previous/'CHECKPOINT-MANIFEST.sha256'),
            'ledger_sha256': sha(ledger), 'evidence': evidence_rows,
            'entry_sha256': sha(Path(__file__)), 'restorer_sha256': sha(HERE/'restore-source-h024.py'),
            'real_restore_pending': True, 'release_ready': False, 'game_gpu_verified': False}
        put_json(continuation/'provenance.json', provenance)
        info = dict(old_info)
        info.update(version=args.version, current_source_commit=head, current_source_restore_verified=False,
                    release_ready=False, game_gpu_verified=False,
                    restoration_entry=PROGRESS+'/restore-source-h024.py',
                    required_source_overlay=PROGRESS+'/restore-source-h024.py')
        info.pop('current_source_restore_files', None)
        info['source_overlay_order'] = [x for x in old_info.get('source_overlay_order', [])
                                       if not x.startswith('H024')] + ['H024 cumulative source snapshot; restore pending']
        work = dict(old_info.get('work_in_progress', {}))
        work.update(phase=args.phase, task5=args.task_status, integrated_source_commit=head,
                    final_runtime_input_comparison_pending=True)
        if 'runtime_dll_sha256' in work:
            work['previous_runtime_dll_sha256'] = work.pop('runtime_dll_sha256')
        work['historical_branch_snapshots'] = work.get('historical_branch_snapshots', []) + work.get('pending_branch_snapshots', [])
        work['pending_branch_snapshots'] = []
        info['work_in_progress'] = work
        put_json(candidate/'checkpoint-info.json', info)
        status = ('# H024 cumulative source checkpoint\n\nSource commit: '+head+'\n\nPhase: '+args.phase+
                  '\n\n'+args.task_status+'\n\nActual cumulative restore and final binary/package verification remain pending.\n'
                  'Historical ledgers and predecessor evidence are preserved. No Windows/GPU/game execution is claimed.\n')
        for target in (candidate/'STATUS.md', overlay/'STATUS.md'):
            target.write_text(status, encoding='utf-8')
        parent['write_manifest'](candidate)
        helper['verified_parent'](candidate)
        helper['verify_environment'](candidate, environment)
        require(git(repo, 'rev-parse', 'HEAD').decode().strip() == head, 'Final HEAD changed during assembly')
        verify_working_blobs(repo, blobs, helper)
        require(not git(repo, 'status', '--porcelain', '--untracked-files=all', '--ignore-submodules=all').strip(),
                'Source checkout changed during assembly')
        require(previous_inventory == {name: sha(path) for name, path in helper['regular_files'](previous).items()},
                'Predecessor changed during assembly')
        require(not output.exists(), 'Output must be new')
        result = dict(provenance, version=args.version, checkpoint=str(output), overlay_files=len(files),
                      checkpoint_files=len(parent['verify_checkpoint'](candidate)),
                      created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        candidate.rename(output)
    put_json(report, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('previous', 'source-repo', 'base-repo', 'environment', 'output', 'ledger', 'evidence', 'report'):
        parser.add_argument('--'+name, required=True, type=Path)
    for name in ('source-commit', 'base-commit', 'phase', 'task-status'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--version', required=True, type=int)
    args = parser.parse_args()
    try:
        result = assemble(args)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print('H024 assembly refused: '+str(error), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
