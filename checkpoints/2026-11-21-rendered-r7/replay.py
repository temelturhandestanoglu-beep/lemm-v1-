#!/usr/bin/env python3
"""Reassemble sealed R7 job logs and reproduce the successful native evidence report offline."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

PRODUCTION = '0682aaf702b94386e37fbe94720b37cd69c7f7ad'
PRODUCTION_TREE = 'f644d8640f68550d35feaeda20dc6502c3995261'
TOOLS = 'ci/rendered-churn'
CHUNK = 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value, digits=64):
    require(isinstance(value, str) and re.fullmatch(f'[a-f0-9]{{{digits}}}', value), 'Invalid digest')
    return value


def integer_id(value):
    require(type(value) in (int, str) and re.fullmatch(r'[1-9][0-9]*', str(value)), 'Invalid run or job ID')
    return str(value)


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f'Duplicate JSON key {key}')
            result[key] = value
        return result
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def checked_file(base, relative):
    require(type(relative) is str and relative and all(part not in ('', '.', '..') for part in relative.split('/'))
            and ':' not in relative and '\\' not in relative and not PurePosixPath(relative).is_absolute(),
            'Unsafe checkpoint or source path')
    path = base
    for part in relative.split('/'):
        path = path / part
        require(not path.is_symlink(), f'Symlink in {relative}')
    require(path.is_file(), f'Missing {relative}')
    return path


def hash_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        while chunk := f.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def match_record(record, n, digest, label):
    require(type(record['bytes']) is int and record['bytes'] == n and sha(record['sha256']) == digest,
            f'Length or SHA256 mismatch: {label}')


def source_files(repo):
    pin_path = checked_file(repo, TOOLS + '/source-pin.json')
    pin = read_json(pin_path)
    require(pin['schema'] == 1 and pin['production'] == PRODUCTION and pin['productionTree'] == PRODUCTION_TREE,
            'Source identity mismatch')
    for tool in ('restore_evidence.py', 'verify.py', 'build_report.py'):
        require(f'{TOOLS}/{tool}' in pin['files'], f'Unsealed replay tool {tool}')
    total = 0
    for relative, record in pin['files'].items():
        p = checked_file(repo, relative)
        n = p.stat().st_size
        match_record(record, n, hash_file(p), relative)
        total += n
    return {'files': len(pin['files']), 'bytes': total, 'pinSha256': hash_file(pin_path)}


def join_log(checkpoint, attempt, out):
    """Read each byte once while checking both per-part and reassembled hashes."""
    number = attempt['number']
    record = attempt['log']
    parts = record['parts']
    require(isinstance(parts, list) and parts, 'Missing log parts')
    combined = hashlib.sha256()
    total = 0
    with out.open('xb') as dest:
        for i, part in enumerate(parts, 1):
            name = f'logs/attempt-{number}/job-{i:04d}.log'
            require(part['path'] == name, f'Unexpected part name or order: {name}')
            current = hashlib.sha256()
            n = 0
            with checked_file(checkpoint, name).open('rb') as f:
                while chunk := f.read(CHUNK):
                    n += len(chunk)
                    current.update(chunk)
                    combined.update(chunk)
                    dest.write(chunk)
            require(n > 0, f'Empty log part: {name}')
            match_record(part, n, current.hexdigest(), name)
            total += n
    digest = combined.hexdigest()
    match_record(record, total, digest, out.name)
    return {'parts': len(parts), 'bytes': total, 'sha256': digest}


def derive_transport(original, derived):
    """Remove only BOMs immediately before timestamped R7 records in a separate byte stream."""
    bom = b'\xef\xbb\xbf'
    timestamp = rb'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{7}Z '
    marker = re.compile(timestamp + rb'(?:R7_FILE_BEGIN|R7_DATA|R7_FILE_END|R7_EXPORT) ')
    offsets, digest = [], hashlib.sha256()
    position = total = 0
    with original.open('rb') as src, derived.open('xb') as dst:
        for line in src:
            raw_size = len(line)
            if line.startswith(bom) and marker.match(line[len(bom):]):
                offsets.append(position)
                line = line[len(bom):]
                require(bom not in line, 'Unexpected BOM inside a transport record')
            elif bom in line:
                # Keep the regular log's initial UTF-8 signature byte-for-byte.
                require(position == 0 and line.startswith(bom) and bom not in line[len(bom):]
                        and re.match(timestamp, line[len(bom):]) and b'R7_' not in line,
                        'Unexpected BOM location in the job log')
            dst.write(line)
            digest.update(line)
            total += len(line)
            position += raw_size
    return dict(bytes=total, sha256=digest.hexdigest(), removedBOMCount=len(offsets), removedBOMOffsets=offsets)


def log_identity(path, commit, export_expected):
    checkout = re.compile(rb'(?:^|[ \t])' + commit.encode() + rb'$')
    footer = re.compile(rb'(?:^|[ \t])R7_EXPORT \{')
    seen_commit = seen_export = False
    with path.open('rb') as f:
        for line in f:
            if not seen_commit and checkout.search(line.rstrip(b'\r\n')):
                seen_commit = True
            if footer.search(line):
                seen_export = True
    require(seen_commit and seen_export == export_expected, f'Checkout or export mismatch: {path.name}')


def run_tool(repo, name, *args):
    cli = [sys.executable, '-B', str(repo / TOOLS / name), *map(str, args)]
    return subprocess.run(cli, check=True, stdout=subprocess.PIPE, text=True).stdout


def empty_output(path):
    require(not path.is_symlink() and (not path.exists() or path.is_dir() and not any(path.iterdir())),
            'Use an absent or empty output directory')


def run(checkpoint, repo, work, expected_manifest_sha=None):
    manifest_path = checked_file(checkpoint, 'manifest.json')
    manifest_sha = hash_file(manifest_path)
    if expected_manifest_sha:
        require(sha(expected_manifest_sha) == manifest_sha, 'Manifest SHA256 mismatch')
    manifest = read_json(manifest_path)
    require(type(manifest['schema']) is int and manifest['schema'] == 1 and manifest['production'] == PRODUCTION,
            'Invalid checkpoint schema or lineage')
    final_commit = sha(manifest['finalCiCommit'], 40)
    attempts = manifest['attempts']
    require(type(attempts) is list and attempts and attempts[-1]['conclusion'] == 'success'
            and attempts[-1]['ciCommit'] == final_commit, 'Missing final successful attempt')
    sources = source_files(repo)
    attempts_result = []
    used_parts = set()
    jobs = set()
    for number, attempt in enumerate(attempts, 1):
        require(type(attempt['number']) is int and attempt['number'] == number, 'Attempt numbering mismatch')
        conclusion = attempt['conclusion']
        expected = attempt['exportExpected']
        require(type(expected) is bool and (conclusion == 'failure' or
                conclusion == 'success' and expected and number == len(attempts)), 'Unexpected attempt conclusion')
        commit = sha(attempt['ciCommit'], 40)
        run_id, job_id = integer_id(attempt['run']), integer_id(attempt['job'])
        require(job_id not in jobs, 'Duplicate GitHub job')
        jobs.add(job_id)
        directory = work / 'attempts' / f'attempt-{number}'
        directory.mkdir(parents=True)
        path = directory / 'job.log'
        log = join_log(checkpoint, attempt, path)
        used_parts.update(part['path'] for part in attempt['log']['parts'])
        log_identity(path, commit, expected)
        actual = dict(number=number, run=run_id, job=job_id, ciCommit=commit, conclusion=conclusion, log=log)
        derived = directory/'derived-transport.log'
        actual['derivedTransport'] = dict(path=derived.relative_to(work).as_posix(), **derive_transport(path, derived))
        if expected:
            dest = work/'evidence' if conclusion == 'success' else directory/'partial-evidence'
            actual['transport'] = json.loads(run_tool(repo, 'restore_evidence.py', '--log', derived, '--out', dest))
        attempts_result.append(actual)
    available = {p.relative_to(checkpoint).as_posix() for p in (checkpoint/'logs').rglob('*') if p.is_file()}
    require(available == used_parts, 'Unlisted or missing checkpoint log parts')

    evidence = work/'evidence'
    build = read_json(evidence/'build.json')
    require(build['workflowCommit'] == final_commit and integer_id(build['workflowRun']) == attempts_result[-1]['run']
            and build['production'] == PRODUCTION, 'Windows build disagrees with checkpoint')
    require(hash_file(evidence/'source-pin.json') == sources['pinSha256']
            and hash_file(evidence/'production-manifest.json') == hash_file(repo/'ci/game-simulation/source-manifest.json'),
            'Local source manifests disagree with the Windows export')
    cases = {}
    for mode in ('smoke', 'soak'):
        record = work / f'{mode}-rechecked.json'
        run_tool(repo, 'verify.py', '--mode', mode, '--events', evidence/mode/f'{mode}.jsonl', '--record', record)
        verified = read_json(record)
        cases[mode] = {k: verified[k] for k in ('traceSha256','cycles','groups','images','generated',
                                               'completedGroupWorkUs','acceptedNonTest','destroyedInstanceContinuations')}
        cases[mode]['captures'] = len(verified['captures'])
    report = work/'report.html'
    run_tool(repo, 'build_report.py', '--evidence', evidence, '--out', report)
    return dict(schema=1, manifestSha256=manifest_sha, production=PRODUCTION, finalCiCommit=final_commit,
                source=sources, attempts=attempts_result, cases=cases, binaryVerification='runner-receipts-only',
                report={'path': report.name, 'bytes': report.stat().st_size, 'sha256': hash_file(report)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--manifest-sha256', help='optional trusted manifest digest')
    args = parser.parse_args()
    out = args.out.absolute()
    script = Path(__file__).resolve()
    try:
        empty_output(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp)/'verified'
            stage.mkdir()
            receipt = run(script.parent, script.parents[2], stage, args.manifest_sha256)
            (stage/'REPLAY.json').write_text(json.dumps(receipt, indent=2)+'\n', encoding='utf-8')
            empty_output(out)
            if out.exists():
                out.rmdir()
            stage.rename(out)
        print(json.dumps(receipt, separators=(',', ':')))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'R7 replay failed: {error}\n')


if __name__ == '__main__':
    main()
