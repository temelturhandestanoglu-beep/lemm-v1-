set -euo pipefail
python3 -B tests/test_release_source231.py
python3 -B packaging/v231/test_builder.py
python3 -B packaging/v231/test_daniel_setup.py
python3 -B packaging/v231/test_mfg172.py
python3 -B packaging/v231/test_source_archive.py
