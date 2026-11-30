set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release236"
mkdir -p "$EVIDENCE"
for test in test_nr_engine_dual236 test_nr_engine_menu236 test_nr_seam_selection236 test_nr_evaluate_work236 test_daniel_output_policy test_f5_native_recovery_reset; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
openssl_probe() {
  printf '%s\n' '#include <openssl/sha.h>' 'int main(){unsigned char digest[SHA256_DIGEST_LENGTH]; return SHA256(nullptr, 0, digest) ? 0 : 1;}' |
    c++ -x c++ - -lcrypto -o "$EVIDENCE/openssl-probe" && "$EVIDENCE/openssl-probe"
}
if ! openssl_probe; then
  sudo apt-get update
  sudo apt-get install -y libssl-dev
  openssl_probe
fi
python3 -B tests/test_nr_asset_check_hf6.py --out "$EVIDENCE/nr-assets-hf6"
for test in daniel_nr_shared236 daniel_nr_receipt236; do
  c++ -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all \
    -IOptiScaler -Iexternal/simpleini "tests/$test.cpp" -o "$EVIDENCE/$test"
done
"$EVIDENCE/daniel_nr_shared236" "$EVIDENCE/daniel-nr-shared-data" 2>&1 | tee "$EVIDENCE/daniel_nr_shared236.log"
"$EVIDENCE/daniel_nr_receipt236" 2>&1 | tee "$EVIDENCE/daniel_nr_receipt236.log"
python3 -B -m unittest discover -s packaging/v236 -p 'test_*.py' -v 2>&1 | tee "$EVIDENCE/package.log"
