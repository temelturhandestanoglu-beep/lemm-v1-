set -e
for test in test_fg_projection158 test_anr_tag_state158 test_fg_spacing158 test_xefg_pacing158 test_xefg_resume158 test_fg_hud_alpha158 test_fg_temporal_camera158 test_fg_motion_scale158 xefg_streamline_input_140 test_xefg_guides158; do
  python3 "tests/$test.py"
done
