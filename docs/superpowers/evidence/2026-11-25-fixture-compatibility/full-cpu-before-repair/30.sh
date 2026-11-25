set -euo pipefail
python3 -B tests/test_release_source23.py
python3 -B packaging/v23/test_builder.py
python3 -B packaging/v23/test_daniel_setup.py
python3 -B packaging/v23/test_mfg172.py
python3 -B packaging/v23/test_source_archive.py
