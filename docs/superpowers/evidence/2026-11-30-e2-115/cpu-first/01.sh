set -e
INC="-I. -Iexternal/vulkan/include -Ithird_party/mochizuki/windows/src/core -IOptiScaler/dlssnr/backend -IOptiScaler/dlssnr/backend/mochizuki_runtime -IOptiScaler"
fail=0
for t in lemmylevni_page_reset lemmylevni_settings_store nr_fast_single_140 mochizuki_named_profiles mochizuki_profile_transaction; do
  if g++ -std=c++20 $INC tests/$t.cpp -o "$RUNNER_TEMP/$t" && "$RUNNER_TEMP/$t" > "$RUNNER_TEMP/$t.out" 2>&1; then
    echo "PASS $t"
  else
    echo "FAIL $t"; tail -5 "$RUNNER_TEMP/$t.out" || true; fail=1
  fi
done
exit $fail
