set -euo pipefail
python3 -B packaging/hf7full/test_release.py
python3 -B packaging/hf7full/test_installer_helpers.py
