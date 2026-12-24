// Lemmylevni 2.1.19: the SDR black-level restore's Auto, decided by the pixel instead of by the block.
//
// The model lifts near-black. legacy_reduce / legacy_apply take that lift back from a 32 x 32 block when the block's
// brightest pixel is near-black, and from nothing else. Where the interpolated maximum crosses that gate the whole amount
// (4 to 6 codes of 255 on a surface at 5) comes and goes between two neighbouring pixels: a stair-shaped edge on a dark
// sleeve, moving with whatever bright thing passes its blocks (Call of Duty 2).
//
// Here legacy_dark_reduce measures the lift on the near-black pixels alone, and legacy_dark_decode takes it back from each
// pixel by how dark the game drew that pixel. A bright neighbour changes neither. The amount goes off the pixel's
// luminance and its colour stays the model's own, so a surface that crosses the gate does not change its tint on the way.
// It is taken before the result is rounded to the frame's 8 bits (legacy_apply took it off the rounded value, one more
// rounding and its own contour lines), and in the decode itself: one pass over the frame less than before.
//
// Several real passes: once, after the last of them, against the game's own frame (Original, t0; OutputOriginal, t3, is the
// picture that pass started from; with one pass they are the same). Taken after every pass, the next one read a darker
// picture and answered with other bright parts too: 8 codes at the brightest behind a silhouette, with three.
#include "legacy_common.hlsli"

// The gate of the block rule (0.061 of the encoded luminance, 15.6 / 255) stays: nothing above it changes. The whole lift
// goes from black, nothing at the gate, and between them the gentlest ramp there is room for: a steeper one is seen as
// contrast the picture did not have.
static const float DarkGate = 0.061;
// As legacy_apply's: the most that is ever taken back, for each pass that lifted. Also the most one pixel can tell the
// block's measure. Padding.x: the passes (0: one).
float DarkCap() {
  return 0.025 * max(Padding.x, 1.0);
}
// Fewer near-black pixels around than this share of a block measure too little: what they say fades out with them.
static const float DarkShare = 1.0 / 16.0;
// The most one channel gives, as a multiple of what the luminance gives.
static const float DarkChannel = 1.5;
// A pixel is never taken further below the game's own than one code.
static const float DarkSlack = 1.0 / 255.0;

float DarkWeight(float untouched) {
  return 1.0 - smoothstep(0.0, DarkGate, untouched);
}
