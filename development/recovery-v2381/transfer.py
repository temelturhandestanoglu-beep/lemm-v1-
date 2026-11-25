"""Transfer bounded native build output to a new branch in the same private repository."""
from __future__ import annotations

import argparse
import base64
from email.utils import parsedate_to_datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

from common import BRANCH, JOB, REPOSITORY, git_blob, require, sha, sanitize_json, write_json

CHUNK_BYTES = 192 * 1024
MAX_BYTES = 64 * 1024 * 1024


def validate_context(context):
    require(type(context) is dict and set(context) == {
        'repository', 'ref', 'revision', 'product_revision', 'run_id', 'run_attempt', 'job'} and
        all(type(value) is str for value in context.values()), 'Unexpected transfer context')
    require(context['repository'] == REPOSITORY and context['ref'] == 'refs/heads/' + BRANCH and
            context['job'] == JOB, 'Transfer scope differs')
    require(all(re.fullmatch('[0-9a-f]{40}', context[key]) for key in ('revision', 'product_revision')) and
            all(re.fullmatch('[1-9][0-9]{0,19}', context[key]) for key in ('run_id', 'run_attempt')),
            'Invalid transfer identity')


def make_manifest(data, context):
    validate_context(context)
    require(type(data) is bytes and 0 < len(data) <= MAX_BYTES, 'Output archive exceeds the reviewed bound')
    parts = [data[i:i + CHUNK_BYTES] for i in range(0, len(data), CHUNK_BYTES)]
    rows = [dict(path=f'payload/{index:04d}.bin', offset=index * CHUNK_BYTES, bytes=len(part),
                 sha256=sha(part), git_blob=git_blob(part)) for index, part in enumerate(parts)]
    return dict(schema=1, context=dict(context), bytes=len(data), sha256=sha(data),
                chunk_bytes=CHUNK_BYTES, parts=rows), parts


def recover(manifest, parts, context, expected_bytes, expected_sha, sink):
    validate_context(context)
    require(type(manifest) is dict and set(manifest) == {
        'schema', 'context', 'bytes', 'sha256', 'chunk_bytes', 'parts'}, 'Unexpected manifest fields')
    require(type(manifest['schema']) is int and manifest['schema'] == 1 and manifest['context'] == context,
            'Manifest belongs to another run or source')
    require(type(expected_bytes) is int and 0 < expected_bytes <= MAX_BYTES and
            re.fullmatch('[0-9a-f]{64}', expected_sha), 'Invalid independent archive expectation')
    require(manifest['bytes'] == expected_bytes and manifest['sha256'] == expected_sha and
            manifest['chunk_bytes'] == CHUNK_BYTES, 'Archive expectation differs')
    require(type(parts) is list and len(parts) == len(manifest['parts']) ==
            (expected_bytes + CHUNK_BYTES - 1) // CHUNK_BYTES, 'Fragment inventory differs')
    digest = hashlib.sha256()
    for index, (row, part) in enumerate(zip(manifest['parts'], parts)):
        size = min(CHUNK_BYTES, expected_bytes - index * CHUNK_BYTES)
        require(set(row) == {'path', 'offset', 'bytes', 'sha256', 'git_blob'} and
                row['path'] == f'payload/{index:04d}.bin' and row['offset'] == index * CHUNK_BYTES and
                row['bytes'] == size and type(part) is bytes and len(part) == size,
                'Fragment position or size differs')
        require(sha(part) == row['sha256'] and git_blob(part) == row['git_blob'], 'Fragment bytes differ')
        digest.update(part)
    require(digest.hexdigest() == expected_sha, 'Complete archive differs')
    for part in parts:
        sink.write(part)
    return dict(passed=True, bytes=expected_bytes, sha256=expected_sha, parts=len(parts))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Unexpected GitHub API redirect')


def github_post(*, opener=None, clock=time.monotonic, wall_time=time.time, sleep=time.sleep):
    token = os.environ.get('GITHUB_TOKEN', '')
    require(bool(token), 'Missing scoped workflow credential')
    opener = opener or urllib.request.build_opener(NoRedirect())
    # Include the first request: the preceding transfer step may have just
    # created its output ref in another process. All writes here are serial.
    last_attempt = clock()

    def rate_wait(error, attempt):
        headers = error.headers
        delays = []
        retry_after = headers.get('Retry-After')
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                try:
                    delay = parsedate_to_datetime(retry_after).timestamp() - wall_time()
                except (TypeError, ValueError, OverflowError):
                    delay = 60 * 2 ** attempt
            delays.append(delay)
        if headers.get('X-RateLimit-Remaining') == '0' and headers.get('X-RateLimit-Reset'):
            try:
                delay = float(headers['X-RateLimit-Reset']) - wall_time() + 1
            except ValueError:
                delay = 60 * 2 ** attempt
            delays.append(delay)
        # A short secondary-limit hint cannot override the primary reset.
        require(all(math.isfinite(value) for value in delays), 'Invalid GitHub rate-limit wait')
        delay = max(delays) if delays else 60 * 2 ** attempt
        require(math.isfinite(delay) and delay <= 600, 'GitHub rate-limit wait exceeds the 600-second retry bound')
        return max(1, math.ceil(delay))

    def post(endpoint, body):
        nonlocal last_attempt
        require(endpoint in {'git/blobs', 'git/trees', 'git/commits', 'git/refs'}, 'Unexpected API mutation')
        request = urllib.request.Request('https://api.github.com/repos/' + REPOSITORY + '/' + endpoint,
            data=json.dumps(body, separators=(',', ':')).encode(), method='POST', headers={
                'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
                'Content-Type': 'application/json', 'X-GitHub-Api-Version': '2022-11-28',
                'User-Agent': 'Lemmylevni-private-recovery-build'})
        for attempt in range(4):
            remaining = 1.0 - (clock() - last_attempt)
            if remaining > 0:
                sleep(remaining)
            last_attempt = clock()
            try:
                with opener.open(request, timeout=60) as response:
                    raw = response.read(1024 * 1024 + 1)
                require(len(raw) <= 1024 * 1024, 'Oversized GitHub API response')
                return json.loads(raw)
            except urllib.error.HTTPError as error:
                # Read only the small error message to distinguish permission
                # denial from a secondary rate limit; never log body/headers.
                rate_limited = (error.code == 429 or (error.code == 403 and (
                    error.headers.get('Retry-After') is not None or
                    error.headers.get('X-RateLimit-Remaining') == '0' or
                    b'rate limit' in error.read(8192).lower())))
                if endpoint != 'git/refs' and attempt < 3 and rate_limited:
                    sleep(rate_wait(error, attempt))
                    continue
                if endpoint != 'git/refs' and error.code in (500, 502, 503, 504) and attempt < 3:
                    sleep(2 ** (attempt + 1))
                    continue
                raise ValueError('GitHub API HTTP ' + str(error.code)) from None
            except (TimeoutError, urllib.error.URLError):
                if endpoint != 'git/refs' and attempt < 3:
                    sleep(2 ** (attempt + 1))
                    continue
                raise ValueError('GitHub API transport failed') from None
    return post


def publish(data, context, summary, post=None, output_kind='build'):
    manifest, parts = make_manifest(data, context)
    require(output_kind in ('build', 'pwsh-0', 'pwsh-1'), 'Unreviewed output kind')
    post = post or github_post()
    entries = []
    def blob(path, raw):
        result = post('git/blobs', dict(encoding='base64', content=base64.b64encode(raw).decode('ascii')))
        require(result.get('sha') == git_blob(raw), 'Remote blob identity differs')
        entries.append(dict(path=path, mode='100644', type='blob', sha=result['sha']))
    for row, part in zip(manifest['parts'], parts):
        blob(row['path'], part)
    manifest_bytes = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    summary_bytes = (json.dumps(sanitize_json(summary), sort_keys=True, indent=2) + '\n').encode()
    require(len(summary_bytes) <= 64 * 1024, 'Summary exceeds reviewed bound')
    blob('manifest.json', manifest_bytes)
    blob('summary.json', summary_bytes)
    tree = post('git/trees', dict(tree=entries))
    require(re.fullmatch('[0-9a-f]{40}', tree.get('sha', '')), 'Invalid output tree')
    commit = post('git/commits', dict(message='Retain private recovery build ' + context['run_id'],
                                    tree=tree['sha'], parents=[context['revision']]))
    require(re.fullmatch('[0-9a-f]{40}', commit.get('sha', '')), 'Invalid output commit')
    prefix = 'v2381-recovery' if output_kind == 'build' else 'v2381-' + output_kind
    ref = 'refs/heads/build/' + prefix + '-' + context['run_id'] + '-' + context['run_attempt']
    result = post('git/refs', dict(ref=ref, sha=commit['sha']))
    require(result.get('ref') == ref and result.get('object', {}).get('sha') == commit['sha'],
            'Output reference identity differs')
    return dict(passed=True, context=context, output_ref=ref, output_commit=commit['sha'],
                output_tree=tree['sha'], manifest_sha256=sha(manifest_bytes), summary_sha256=sha(summary_bytes),
                bytes=len(data), sha256=sha(data), fragments=len(parts))


def publish_summary(context, summary, post=None):
    """Keep the small success/failure record even if the later binary transfer is interrupted."""
    validate_context(context)
    post = post or github_post()
    raw = (json.dumps(sanitize_json(summary), sort_keys=True, indent=2) + '\n').encode()
    require(0 < len(raw) <= 64 * 1024, 'Summary exceeds reviewed bound')
    blob = post('git/blobs', {'encoding': 'base64', 'content': base64.b64encode(raw).decode('ascii')})
    require(blob.get('sha') == git_blob(raw), 'Remote status blob identity differs')
    tree = post('git/trees', {'tree': [{'path': 'summary.json', 'mode': '100644', 'type': 'blob', 'sha': blob['sha']}]})
    require(re.fullmatch('[0-9a-f]{40}', tree.get('sha', '')), 'Invalid status tree')
    commit = post('git/commits', {'message': 'Retain private recovery status ' + context['run_id'],
                                 'tree': tree['sha'], 'parents': [context['revision']]})
    require(re.fullmatch('[0-9a-f]{40}', commit.get('sha', '')), 'Invalid status commit')
    ref = 'refs/heads/build/v2381-recovery-status-' + context['run_id'] + '-' + context['run_attempt']
    result = post('git/refs', {'ref': ref, 'sha': commit['sha']})
    require(result.get('ref') == ref and result.get('object', {}).get('sha') == commit['sha'],
            'Status reference identity differs')
    return dict(passed=True, output_ref=ref, output_commit=commit['sha'], bytes=len(raw), sha256=sha(raw))


def workflow_context(product_revision):
    context = {key: os.environ.get(name, '') for key, name in dict(repository='GITHUB_REPOSITORY',
        ref='GITHUB_REF', revision='GITHUB_SHA', run_id='GITHUB_RUN_ID',
        run_attempt='GITHUB_RUN_ATTEMPT', job='GITHUB_JOB').items()}
    context['product_revision'] = product_revision
    validate_context(context)
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    require(event.get('repository', {}).get('full_name') == REPOSITORY and
            event['repository'].get('private') is True, 'Output repository must remain private')
    return context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    summary = json.loads((root / 'delivery/summary.json').read_text())
    context = workflow_context(summary['product_revision'])
    archive = (root / 'delivery/build-output.tar.gz').read_bytes()
    expected = summary['archive']
    require(len(archive) == expected['bytes'] and sha(archive) == expected['sha256'], 'Archive changed before transfer')
    post = github_post()
    status = publish_summary(context, summary, post=post)
    print('LEMMYLEVNI_PRIVATE_STATUS ' + json.dumps(status, sort_keys=True), flush=True)
    result = publish(archive, context, summary, post=post)
    write_json(root / 'delivery/transfer-receipt.json', result)
    print('LEMMYLEVNI_PRIVATE_BUILD ' + json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        # HTTP implementation deliberately does not include request/response headers.
        raise SystemExit(type(error).__name__ + ': ' + str(error))
