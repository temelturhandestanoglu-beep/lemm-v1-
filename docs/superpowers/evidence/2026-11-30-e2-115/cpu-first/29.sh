set -euo pipefail
python3 -B tests/test_release_source22.py
python3 -B packaging/v22/test_builder.py
python3 -B packaging/v22/test_daniel_setup.py
python3 -B packaging/v22/test_source_archive.py
