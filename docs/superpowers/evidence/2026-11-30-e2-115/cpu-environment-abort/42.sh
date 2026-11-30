set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release100"
mkdir -p "$EVIDENCE"
python3 -B tests/test_ngx_bootstrap_payload.py --out "$EVIDENCE/ngx-bootstrap-payload"
python3 -B tests/test_daniel_selection.py --mutations --out "$EVIDENCE/daniel-selection"
python3 -B -m unittest discover -s packaging/v2383 -p 'test_*.py' -v
python3 -B -m unittest discover -s packaging/v100 -p 'test_*.py' -v
