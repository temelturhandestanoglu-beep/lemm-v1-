set -euo pipefail
python3 tests/test_release_source20.py
python3 packaging/v20/test_builder.py
python3 packaging/v20/test_model_aliases.py --out "$RUNNER_TEMP/model-aliases"
python3 packaging/v20/test_model_selection.py --out "$RUNNER_TEMP/model-selection"
python3 packaging/v20/test_user_files.py --out "$RUNNER_TEMP/user-files"
