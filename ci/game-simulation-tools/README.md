# Native simulation transport

The controller prepares a generated source tree with the native `prepare.py`,
executed from a fresh snapshot containing only Git objects at the selected
simulation commit (working-tree and untracked inputs are excluded),
freezes every file's size and SHA-256 into `payload-manifest.json`, and places
the tree at `ci/game-simulation` on a unique private CI branch. The workflow
checks source bytes before compiling; smoke must pass its independent oracle
before the sustained profile starts. The hosted source commit is distinct
from the production source commit.

`emit_evidence.py` exports only bounded UTF-8 text: JSON, JSONL, logs, CSV and
optional ASCII PPM samples. Native executables stay on the runner; their
hashes may be recorded in text evidence. The compressed transport uses gzip
only to keep job logs manageable. It is not a product archive.

`restore_evidence.py --log job.log --out NEW_DIRECTORY` requires complete
manifest, unique ordered parts, footer, compressed and uncompressed hashes,
safe paths, UTF-8 and bounded sizes. It validates the entire transport before
writing files. Transport validity is separate from semantic native evidence
validity: both native profiles must still be passed to `verify.py` locally.
The smoke checkpoint uses a separate transport channel before the sustained
session. If the runner is terminated later, recover it with `--channel smoke`;
that partial result must not be reported as a completed sustained session.

GitHub runner software WARP, private Daniel inference, physical RX 9070 XT,
Windows 11 gaming and display scan-out are separate scopes. A successful
workflow does not close the last four scopes.
