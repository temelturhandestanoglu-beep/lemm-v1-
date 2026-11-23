# Public deterministic job-log probe

This is a transport capacity probe, not a product build. It creates no release,
tag, installer, cache, artifact, or private binary. Root owns remote changes.

The sole workflow is `.github/workflows/v236-log-probe.yml`, with one push branch
`work/v236-log-probe-20261123` and its own two path filters. Create its initial
branch tree with only that workflow. Do not create the branch from an old
release-producing workflow tree and clean it up afterward. Source verification
rejects any additional workflow or unlisted probe input.

## Public byte identity

Seed: `Lemmylevni-2.3.6-log-probe-2026-11-23:v1`.
Algorithm: for counter 0, 1, ... hash `ASCII(seed) || 0x00 || uint64_be(counter)`
using SHA-256; concatenate the 32-byte blocks and keep the first 7,026,992 bytes.
Expected SHA-256: `57ff94c66c280362017c9be8ce83b2d5c1f201fabcf39a0c6932a614f9f8d567`.
There is no compression: these bytes model the compressed binary payload's size.
No binary blob needs to be uploaded to GitHub.

An independent root calculation, not importing this codec:

```python
import hashlib
seed = b'Lemmylevni-2.3.6-log-probe-2026-11-23:v1'
length = 7_026_992
hasher = hashlib.sha256()
for position in range(0, length, 32):
    block = hashlib.sha256(seed + b'\0' + (position // 32).to_bytes(8, 'big')).digest()
    hasher.update(block[:min(32, length - position)])
assert hasher.hexdigest() == '57ff94c66c280362017c9be8ce83b2d5c1f201fabcf39a0c6932a614f9f8d567'
```

## Local checks

From the control checkout root:

```sh
python3 -B development/v236-log-probe/probe.py verify-source
python3 -B development/v236-log-probe/probe.py expected
python3 -B -m unittest discover -s development/v236-log-probe -p 'test_*.py' -v
```

The source manifest includes the workflow and all probe source/spec/test files.
Its own bytes are bound in every transfer header; root's reviewed Git commit and
local manifest determine the expected identity. The manifest is not a signature.

## Retrieve and decode

Root first checks the run/job metadata: exact branch, control commit, run ID and
attempt, successful source/test/emission steps. Read the completed job using the
connected `github_fetch_workflow_job_logs` operation. Keep the entire returned
`structuredContent.content` in code; do not print the approximately 10 MB base64
body into chat. Save it to a local UTF-8 file without truncation or editing.

Then run against the original reviewed payload:

```sh
python3 -B development/v236-log-probe/probe.py decode \
  --log /absolute/job.log --out /absolute/new-probe.bin \
  --control-revision CONTROL_COMMIT_40_HEX \
  --run-id RUN_ID --run-attempt ATTEMPT
```

All three identity arguments are required. Repository, ref and job come from the
pinned spec. The decoder requires exact header/footer/context, frame IDs, order,
counts, chunk sizes, canonical base64 and SHA-256. It accepts raw stdout or GitHub
UTC timestamp prefixes, first-line UTF-8 BOM, CRLF and unrelated surrounding
runner lines. It rejects incomplete, duplicate, reordered, masked, mixed-run,
malformed or oversized streams. Limits: 16 MiB output, 24 MiB input log, 4096-byte
line, 65536 log lines. Output is atomically published after complete verification;
an existing target is never overwritten and failed temporary output is removed.
The decoder does not unpack or execute the recovered bytes.

A passing local simulation proves codec correctness. Remote transport is proved
only when the actual connected log is retrieved and this decoder succeeds with
the independently known expected bytes and source/run identity. A workflow green
status or printed SHA alone is insufficient.
