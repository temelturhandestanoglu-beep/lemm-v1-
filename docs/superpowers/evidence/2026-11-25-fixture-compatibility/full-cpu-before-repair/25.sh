set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release23/depth"
mkdir -p "$EVIDENCE"
python3 -B tests/test_depth_submission25.py --out "$EVIDENCE/provenance" 2>&1 | tee "$EVIDENCE/provenance.log"
python3 -B tests/depth_submission25/test_recording_boundary.py --out "$EVIDENCE/recording" 2>&1 | tee "$EVIDENCE/recording.log"
python3 -B tests/depth_submission25/test_missing_metadata.py --out "$EVIDENCE/metadata" 2>&1 | tee "$EVIDENCE/metadata.log"
python3 -B tests/depth_submission25/test_export.py 2>&1 | tee "$EVIDENCE/export.log"
python3 -B tests/depth_submission25/test_oracles.py 2>&1 | tee "$EVIDENCE/oracles.log"
python3 -B tests/test_depth_barrier_reentry23.py --out "$EVIDENCE/barrier-reentry" 2>&1 | tee "$EVIDENCE/barrier-reentry.log"
