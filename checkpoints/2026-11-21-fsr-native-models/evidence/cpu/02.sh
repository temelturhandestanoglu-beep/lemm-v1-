set -e
python3 tools/generate-turkish-catalogue.py --check
for t in xefg_upscaler_projection_145 pre_sr_parkable_147 pre_sr_recycle_reentry_145 test_turkish_localization; do
  python3 tests/$t.py > "$RUNNER_TEMP/$t.out" 2>&1 && echo "PASS $t" || { echo "FAIL $t"; tail -5 "$RUNNER_TEMP/$t.out"; exit 1; }
done
