#!/usr/bin/env python3
"""Record and replay exact unsigned linear commits using verified format-patches.

This helper never pushes, resets a branch, writes raw Git commit objects, or
creates a bundle. It requires the already verified 1.1.2 base. Default recovery
creates a new work branch; --resume permits only forward application from a
verified prefix of the same manifest on that branch.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

BASE = '13618158c033429e921c77a0c854d4480dc97499'
TREE = 'cf584044f5ad3ef16dec8ff52d8df3239967a99b'
BRANCH = 'work/lemmylevni-1.1.3'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def git(repo, *args, env=None, check=True):
    command = ['git', '-C', str(repo), *args]
    result = subprocess.run(command, capture_output=True, env=env)
    if check and result.returncode:
        raise RuntimeError('Git command failed: ' + repr(command) + '\n'
                           + (result.stdout + result.stderr).decode('utf-8', 'replace'))
    return result


def text(repo, *args):
    return git(repo, *args).stdout.decode('utf-8').strip()


def actor(value):
    match = re.fullmatch(r'([^\r\n<>]+) <([^\r\n<>]*)> (\d+) ([+-]\d{4})', value)
    require(match is not None, 'Unsupported author/committer identity')
    name, email, seconds, offset = match.groups()
    return {'name': name, 'email': email, 'date': seconds + ' ' + offset}


def commit_bytes(row):
    return ('tree ' + row['tree'] + '\nparent ' + row['parent'] + '\nauthor '
            + row['author_line'] + '\ncommitter ' + row['committer_line'] + '\n\n'
            + row['message']).encode('utf-8')


def object_id(data):
    return hashlib.sha1(b'commit ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()


def metadata(repo, commit, patch, number, item):
    raw = git(repo, 'cat-file', 'commit', commit).stdout
    head, boundary, message = raw.partition(b'\n\n')
    require(boundary and head.decode('utf-8').splitlines()[0].startswith('tree '), 'Malformed commit')
    lines = head.decode('utf-8').splitlines()
    require([line.split(' ', 1)[0] for line in lines] == ['tree', 'parent', 'author', 'committer'],
            'Only unsigned single-parent commits without extra headers are supported: ' + commit)
    row = {'number': number, 'item': item, 'patch': patch.name,
           'patch_bytes': patch.stat().st_size, 'patch_sha256': sha(patch.read_bytes()),
           'commit': commit, 'tree': lines[0][5:], 'parent': lines[1][7:],
           'author_line': lines[2][7:], 'committer_line': lines[3][10:],
           'message': message.decode('utf-8'), 'commit_object_sha256': sha(raw)}
    row['author'], row['committer'] = actor(row['author_line']), actor(row['committer_line'])
    require(commit_bytes(row) == raw and object_id(raw) == commit, 'Metadata cannot reproduce exact commit bytes')
    return row


def checked_rows(manifest, patch_dir):
    require(manifest.get('schema') == 1 and manifest.get('base_commit') == BASE
            and manifest.get('base_tree') == TREE and manifest.get('branch') == BRANCH,
            'Unexpected recovery base/schema/branch')
    rows = manifest.get('commits', [])
    require(isinstance(rows, list) and rows, 'Empty recovery series')
    parent = BASE
    for number, row in enumerate(rows, 1):
        require(row.get('number') == number and row.get('parent') == parent,
                'Commit sequence is not an ordered linear continuation')
        for key in ('commit', 'parent', 'tree'):
            require(re.fullmatch('[0-9a-f]{40}', str(row.get(key, ''))) is not None,
                    'Invalid ' + key + ' identity')
        name = row.get('patch', '')
        require(re.fullmatch(r'\d{4}-[A-Za-z0-9_.-]+\.patch', name) is not None
                and Path(name).name == name, 'Unsafe patch filename')
        patch = patch_dir / name
        require(patch.is_file() and not patch.is_symlink(), 'Missing or linked patch: ' + name)
        data = patch.read_bytes()
        require(len(data) == row.get('patch_bytes') and sha(data) == row.get('patch_sha256'),
                'Patch bytes differ: ' + name)
        require(actor(row['author_line']) == row.get('author')
                and actor(row['committer_line']) == row.get('committer'), 'Actor fields disagree')
        raw = commit_bytes(row)
        require(sha(raw) == row.get('commit_object_sha256') and object_id(raw) == row['commit'],
                'Commit identity does not match recorded text metadata')
        parent = row['commit']
    require(manifest.get('last_commit') == parent and manifest.get('last_tree') == rows[-1]['tree'],
            'Manifest terminal identity differs')
    return rows


def capture(args):
    repo, patches, output = args.repo.resolve(), args.patch_dir.resolve(), args.manifest.resolve()
    require(not output.is_relative_to(repo), 'Recovery metadata must remain outside the source checkout')
    names = (patches / 'series').read_text(encoding='utf-8').splitlines()
    require(names and all(name and name.strip() == name for name in names), 'Malformed series file')
    rows = []
    found = args.through is None
    for number, name in enumerate(names, 1):
        require(Path(name).name == name and re.fullmatch(r'\d{4}-[A-Za-z0-9_.-]+\.patch', name),
                'Unsafe series filename')
        patch = patches / name
        info = read(patches / (name + '.json'))
        require(info['number'] == number and info['filename'] == name
                and info['base_commit'] == BASE and info['base_tree'] == TREE,
                'Patch sidecar sequence/base differs')
        require(patch.is_file() and not patch.is_symlink() and patch.stat().st_size == info['bytes']
                and sha(patch.read_bytes()) == info['sha256'], 'Patch sidecar hash differs')
        row = metadata(repo, info['source_commit'], patch, number, info['item'])
        require(row['parent'] == info['source_parent'] and row['tree'] == info['source_tree'],
                'Patch sidecar original commit/tree differs')
        rows.append(row)
        if row['commit'] == args.through:
            found = True
            break
    require(found, '--through commit was not present in the checkpoint series')
    manifest = {'schema': 1, 'purpose': 'Exact original unsigned Git commit recovery using format-patch and git am',
                'base_commit': BASE, 'base_tree': TREE, 'branch': BRANCH,
                'source_asset_id': 810202138,
                'source_zip_sha256': '55f5ac8e07412828261726a72ff0319c7b02ab5baf5e22f4afa3ae6e4054660c',
                'commits': rows, 'last_commit': rows[-1]['commit'], 'last_tree': rows[-1]['tree']}
    checked_rows(manifest, patches)
    if output.exists():
        old = read(output)
        previous = checked_rows(old, patches)
        require(len(rows) >= len(previous) and rows[:len(previous)] == previous,
                'Existing metadata may only be preserved or appended, never rewritten')
        if manifest == old:
            print(json.dumps({'unchanged': True, 'commits': len(rows), 'manifest_sha256': sha(output.read_bytes())}))
            return
    save(output, manifest)
    print(json.dumps({'commits': len(rows), 'last_commit': rows[-1]['commit'],
                      'manifest_sha256': sha(output.read_bytes())}))


def refs(repo):
    return dict(line.split(' ', 1)[::-1] for line in text(repo, 'for-each-ref', '--format=%(objectname) %(refname)').splitlines())


def apply(args):
    require(os.name == 'posix', 'This verified recovery helper targets the POSIX work environment')
    repo, patches, manifest_path, receipt_path = (path.resolve() for path in
                                                 (args.repo, args.patch_dir, args.manifest, args.receipt))
    require(not receipt_path.exists() and not receipt_path.is_relative_to(repo),
            'Receipt must be new and outside the target checkout')
    require(text(repo, 'rev-parse', '--show-toplevel') == str(repo), 'Use the target repository root')
    require(text(repo, 'rev-parse', BASE + '^{tree}') == TREE, 'Exact restored 1.1.2 base is required')
    require(not text(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Target checkout must be clean')
    git_dir = Path(text(repo, 'rev-parse', '--absolute-git-dir'))
    require(not (git_dir / 'rebase-apply').exists() and not (git_dir / 'rebase-merge').exists(),
            'An existing Git operation must not be overwritten')
    rows = checked_rows(read(manifest_path), patches)
    original_refs = refs(repo)
    head_result = git(repo, 'rev-parse', '--verify', 'HEAD', check=False)
    head = head_result.stdout.decode().strip() if head_result.returncode == 0 else None
    branch_ref = 'refs/heads/' + BRANCH
    start = 0
    if args.resume:
        require(text(repo, 'branch', '--show-current') == BRANCH, '--resume requires the existing recovery work branch')
        identities = [BASE] + [row['commit'] for row in rows]
        require(head in identities, 'HEAD is not an exact verified prefix; no reset or rewrite will be attempted')
        start = identities.index(head)
        for row in rows[:start]:
            require(git(repo, 'cat-file', 'commit', row['commit']).stdout == commit_bytes(row),
                    'Existing prefix commit bytes differ')
    else:
        require(branch_ref not in original_refs, 'Target branch already exists; default recovery never overwrites it')
        require(head in (None, BASE), 'Default recovery requires an unborn or exact-base checkout')
        git(repo, 'checkout', '-b', BRANCH, BASE)
    result = {'schema': 1, 'passed': False, 'base_commit': BASE, 'base_tree': TREE,
              'manifest_sha256': sha(manifest_path.read_bytes()), 'repo': str(repo),
              'git_version': subprocess.check_output(['git', '--version'], text=True).strip(),
              'resume_prefix_count': start, 'commands': [], 'records': [],
              'no_push': True, 'no_reset': True, 'no_new_bundle': True, 'no_raw_commit_write': True}
    save(receipt_path, result)
    try:
        for row in rows[start:]:
            require(text(repo, 'rev-parse', 'HEAD') == row['parent'], 'Current parent differs; stopping before git am')
            env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
            for kind in ('author', 'committer'):
                for field in ('name', 'email', 'date'):
                    env['GIT_' + kind.upper() + '_' + field.upper()] = row[kind][field]
            command = ['-c', 'core.hooksPath=/dev/null', '-c', 'core.autocrlf=false',
                       '-c', 'core.attributesFile=/dev/null', '-c', 'commit.gpgSign=false',
                       '-c', 'commit.cleanup=verbatim', '-c', 'i18n.commitEncoding=UTF-8',
                       'am', '--no-3way', '--no-gpg-sign', '--no-message-id', '--no-scissors',
                       '--whitespace=nowarn', str(patches / row['patch'])]
            when = datetime.now(timezone.utc).isoformat()
            done = git(repo, *command, env=env, check=False)
            result['commands'].append({'patch': row['patch'], 'argv': ['git', '-C', str(repo), *command],
                                       'started_utc': when, 'exit_code': done.returncode,
                                       'stdout': done.stdout.decode('utf-8', 'replace'),
                                       'stderr': done.stderr.decode('utf-8', 'replace'),
                                       'original_author': row['author'], 'original_committer': row['committer']})
            require(done.returncode == 0, 'git am failed; repository was left for inspection, never reset')
            current = text(repo, 'rev-parse', 'HEAD')
            tree = text(repo, 'rev-parse', 'HEAD^{tree}')
            raw = git(repo, 'cat-file', 'commit', current).stdout
            record = {'number': row['number'], 'expected_commit': row['commit'], 'actual_commit': current,
                      'expected_tree': row['tree'], 'actual_tree': tree,
                      'commit_equal': current == row['commit'], 'tree_equal': tree == row['tree'],
                      'commit_bytes_equal': raw == commit_bytes(row)}
            result['records'].append(record)
            save(receipt_path, result)
            require(all(record[key] for key in ('commit_equal', 'tree_equal', 'commit_bytes_equal')),
                    'Recovered identity differs; no history rewrite will be attempted')
        require(not text(repo, 'status', '--porcelain=v1', '--untracked-files=all'), 'Recovered checkout is dirty')
        after = refs(repo)
        require({key: value for key, value in original_refs.items() if key != branch_ref}
                == {key: value for key, value in after.items() if key != branch_ref},
                'A pre-existing unrelated reference changed')
        require(text(repo, 'rev-parse', 'HEAD') == rows[-1]['commit'], 'Recovered final commit differs')
        result.update(passed=True, exact_commits=len(rows), last_commit=rows[-1]['commit'],
                      last_tree=rows[-1]['tree'], unrelated_refs_unchanged=True)
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        save(receipt_path, result)
    print(json.dumps({key: value for key, value in result.items() if key not in ('commands', 'records')}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('capture', 'apply'):
        command = sub.add_parser(name)
        command.add_argument('--repo', type=Path, required=True)
        command.add_argument('--patch-dir', type=Path, default=Path(__file__).resolve().parent)
        command.add_argument('--manifest', type=Path, default=Path(__file__).with_name('RECOVERY-COMMITS.json'))
        if name == 'capture':
            command.add_argument('--through', help='Optional final original commit already present in series')
        else:
            command.add_argument('--receipt', type=Path, required=True)
            command.add_argument('--resume', action='store_true', help='Append only from an exact known prefix on the existing work branch')
    args = parser.parse_args()
    (capture if args.command == 'capture' else apply)(args)


if __name__ == '__main__':
    main()
