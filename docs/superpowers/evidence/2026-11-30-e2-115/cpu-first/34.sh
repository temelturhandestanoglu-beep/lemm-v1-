set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release237"
mkdir -p "$EVIDENCE"
python3 -B tests/test_legacy_fsr237.py --out "$EVIDENCE/legacy-fsr"
python3 -B tests/test_dxvk_factory_237.py --out "$EVIDENCE/dxvk-factory"
python3 -B tests/test_dx9_adapter_237.py --out "$EVIDENCE/dx9-adapter"
python3 -B tests/test_fsr_admission_1472.py
python3 -B tools/test-fsr-sdk141.py --sanitize --out "$EVIDENCE/sdk-dispatch"
python3 -B tools/test-fsr-sdk141.py --context --sanitize --out "$EVIDENCE/sdk-context"
python3 -B -m unittest discover -s packaging/v237 -p 'test_*.py' -v
