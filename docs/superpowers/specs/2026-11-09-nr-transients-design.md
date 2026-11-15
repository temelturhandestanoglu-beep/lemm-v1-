# NR during smoke/fog/flash — bounded scene-cut guard

User asks for the NR visual issue to be addressed in the same package as preview2's
D3D9 scheduling change. Existing F5 scene-cut is a nine-tile log-histogram test;
its flag both zeros optical flow on this frame and invalidates NR on readback.
It compensates multiplicative exposure, not additive fog/veil. A blind NR-reset
bypass would leave zero/corrupt guides feeding history. No game recording proves
which individual reported effects generated the 53 cut flags.

Builder choice within the user's authorized repair: supplement the F5 final-image
path's existing detector with spatial evidence, before flow/trust/NR consume it.
Two GPU dispatches, on the existing list/root, sample 16x16 positions in each of
nine tiles. Persistent samples are about9KiB. Suppress an existing histogram cut
only when at least8/9 tiles AND the aggregate retain a strongly positive affine
luma relationship (squared correlation>=.985, positive slope .25..4, previous
variance>=.0004, current variance>=.0001, finite values in0..4). Flat/clipped,
unrelated, invalid, first/changed-size/disabled-history cases preserve the old
cut result. Local TrustMask rejection remains active. No frame buffering or
CPU/GPU readback/wait is added. Shader creation failure retains old cut logic.

Alternatives rejected: disable reset (bad motion persists); raise global threshold
(misses unrelated hard cuts); retrain model (no training data/weights authorization
or evidence of that being the first failing layer). This repairs a narrow failure
class, not the model's understanding of smoke or an engine reactive-mask source.

No public setting/model/API name or menu design changes. Enable only F5LegacyFlow
used by the existing final-image NR route; other SceneCut callers default off.
Tests must distinguish CPU policy, compiled shader, package checks from actual
GPU/game validation. Visual/FPS improvement is not claimed without game evidence.
