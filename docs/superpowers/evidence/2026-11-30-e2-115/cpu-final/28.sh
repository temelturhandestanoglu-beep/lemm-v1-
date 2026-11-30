set -euo pipefail
python3 -B tests/test_release_source21.py
python3 -B packaging/v21/test_builder.py
python3 -B packaging/v21/test_source_archive.py
