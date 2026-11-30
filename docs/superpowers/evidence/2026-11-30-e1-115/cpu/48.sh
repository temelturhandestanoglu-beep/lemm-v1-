set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release110-hf4"
mkdir -p "$EVIDENCE"
python3 -B tests/test_host_progress_hf4.py --out "$EVIDENCE/host-progress"
python3 -B tests/test_fault_evidence_hf6.py --out "$EVIDENCE/fault-evidence"
python3 -B tests/test_fault_evidence_integration_hf6.py --out "$EVIDENCE/fault-integration"
