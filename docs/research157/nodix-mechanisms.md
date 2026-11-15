# NODIX MFG SUPER MOTION: focused read-only review

Pinned commit: 65d80dec85644a1cda9288253d260516864a8936. Scope: supplied 8 engine/source/docs files and issue 41. No product changes, no source copied to product.

## What the source actually does

- lf_estimate_shader.h implements pyramidal bidirectional image matching. It keeps texture evidence separate from the vector, compares still vs moving costs, uses neighboring textured matches to fill weak areas, and checks current->previous plus previous->current displacement round trips. Where no consistent match exists (including disocclusion), it does not claim a perfect correspondence. This is a source mechanism; source comments' speed/quality figures are author's measurements.
- msm_fg.h is its own image-pair generator, with motion search, occlusion reasoning, static-screen marks and synthesis. Internal masks and frame selection are available because it owns the synthesis loop.
- sm_hud.h runs an ONNX/DirectML HUD detector and applies a mask AFTER synthesis. Its output replacement chooses the nearer real image by generated-frame phase. This is a separate output-stage overlay; it does not train XeFG or send a HUD segmentation tensor to the Intel SDK.
- xe_mfg.inl supplies matched-size motion/depth textures, current frame IDs, MV scale=1, resetHistory, synthetic stationary-camera matrices and flat depth for its captured-image route. The external estimate is carried through the standard motion-vector resource. Using flat depth is a fallback approximation, not superior game depth.
- Adaptive Motion Learning learns input-to-camera gain/delay and estimates search location for MSM's own search. Its docs explicitly exclude learned expectation hints from XeSS/DLSS; with those generators the switch learns but does not provide that hint.
- The optional learned HUD cells are used by MSM's own marks, while the docs say DLSS/XeSS still handling does not consume those cells. Learned marks are not semantically equivalent to an SDK HUDless image.
- msm_tri.h is an alternative interpolation rendering strategy over triangles with its own overlap ordering; no corresponding ANR/XeFG option exists.

## Independent ideas applicable to our code

1. Test final-image estimated guides with two repeated-look objects crossing, thin foreground against a panning background, newly uncovered texture, and fast-pan+fixed HUD. Our OpticalFlow is single-direction and TrustMask compares temporal FlowBefore, not a same-pair reverse field. Same-pair round-trip validation is a distinct possible future estimator improvement. It requires independent implementation, GPU cost evaluation and genuinely mapped rejection policy; do not inject a confidence mask into an undocumented SDK channel.
2. Extend FG-only input-contract tests to assert that guide dimensions, motion scale, direction, jitter state and source serial still match the finished image after any resampling. This is transferable without changing a closed interpolation core.
3. Test false static-screen classification separately from genuine stationary HUD. Flat sky/road and repeated patterns cannot prove zero motion merely because two pixel colors are similar. Our own still-age and zero-margin logic already exists; test it before adding more gates.
4. Output HUD restoration could affect any generator only if we own each generated output and exact interpolation phase. Native XeFG owns its presentation internally; no published SDK feature accepts this detector map. Do not add an apparently universal switch that has no such seam. Prefer valid game HUDless/UI inputs and existing Intel composition modes.
5. Preserve real depth/camera when supplied by native games. NODIX's flat-depth/stationary-camera route must not replace valid native inputs.

## Findings not supported

- No proof that adaptive learning retrains Intel/NVIDIA/ANR interpolation networks.
- No proof source-reported synthetic benchmark percentages predict Phantom Blade or this package's quality.
- No claim current branch is trained on only six scenes: issue 41 is a historical SMFG1.1 report (Oct 22-25), and owner replies six scenes on Oct23 then states training applies only SMFG. The pinned current source labels SMFG1.3 and contains later changes.
- No ready-to-port closed-core ghosting fix; supplying better supported inputs is real, modifying internal occlusion/inpainting policies is unavailable in Intel/ANR APIs.
- Original files are source-available under the repository's PolyForm Strict notice. Reviewed for mechanisms only; no copied product code.

Primary issue: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/issues/41
License: https://github.com/NODIX-TECH/MFG-SUPER-MOTION/blob/65d80dec85644a1cda9288253d260516864a8936/LICENSE

See nodix-source-manifest.json for pinned source URLs and blob IDs.
