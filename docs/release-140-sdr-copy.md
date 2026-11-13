# Lemmylevni 1.4.0: owned SDR input copy removal

The native owned bridge can now sample its uploaded SDR image directly for RenoDX's first pass. Its existing private `original` allocation remains available, and unsupported frames keep the original copy path. Neural calculations, codec arithmetic, shader payload, model settings and exported ABI are unchanged.

Admission requires explicit internal `StageFrame::owned_sdr_input`, the matching known host queue family, active NR outside Present, SDR, matching full input/output/network extent, identical source/output image, GENERAL before/after, and real RGBA8/BGRA8 UNORM matching the original format. The opt-in certifies the owned image's existing 2D/optimal/one mip/layer/sample contract. Stage creates an identity view. Sampled input and transfer-destination output usage must be known; first export, motion and exposure must not alias it. Active look, temporal/detail shaping, scaling, actual Vulkan sRGB and unknown/new Fast methods retain the copy. Fast methods 0 and 3 keep their existing behavior. DXGI sRGB already mapped to bridge UNORM remains eligible; no mutable-format reinterpretation is added.

A current native recording ticket with `allow_fallback=false`, a completion callback and an open recording is required. Every recording creates its own view, pool and two or four descriptor sets before choosing the path. These descriptors never enter Stage's persistent cache. Preparation failure destroys only unrecorded objects and falls back. Collection requires the actual ticket proof and seal; recording count and elapsed time cannot authorize reuse. Stage destruction uses the owner's existing external retirement proof, including the native replacement worker's finished fence. Lost or unresolved native sessions retain their runtime. No new wait is added.

First-pass encode, decode reference, reduce and apply use the immutable borrowed view. Later passes retain existing decoded ping-pong. Preprocess and first export are unchanged. The final destination transition includes compute shader read → transfer write before overwriting the source.

One removed copy saves `4 × W × H` useful bytes per eligible frame: 8,294,400 bytes at 1920×1080 or 33,177,600 bytes at 3840×2160. Nominal read-plus-write transfer volume is twice that. Upload, output readback and the final Stage transfer continue. Actual bandwidth, GPU duration and FPS were not measured.

## Verification and limits

`tests/renodx_sdr_copy_140.py` runs the production admission/resource helpers under CPU allocation spies and executes actual Stage code on software Vulkan. Its optional `--sanitize-ownership` applies ASAN/UBSAN to the CPU helper fixture. The Vulkan link wrappers inject view, pool and all four set allocation failures and check sampled-only bindings, complete preflight, private pool ownership and the final shader-read barrier.

The paired shader fixture executes 23 scenarios × four frames. Source captures before every synthetic network callback, proxies, first exports and final output match across 6,409,008 bytes, SHA-256 `3cffc5d633946be84e6bd4075acdcacf83fa8cc269587c52cbb6579cf12c5b26`. Eligible input copies go from four to zero per scenario; final transfers remain four. Separate actual Stage recording stress retains 70 delayed/abandoned tickets across source replacement, callback failure and artificial age, then verifies partial/full cancellation collection and owner retirement.

This is explicitly **test-only typed SPIR-V on SwiftShader**. Storage descriptor types are adapted because this software device lacks formatless storage reads; arithmetic instructions remain unchanged. BGRA uses the existing FP16 intermediate plus final blit in both compared paths. The active-look GPU case is separately skipped because its 140-byte push exceeds the device's 128-byte limit; shaping rejection is covered by the admission helper. The callback writes deterministic synthetic neural values, not model output. Unmodified shipping shaders, model quality, D3D12 interop and physical GPU performance remain unverified. The Windows cross-build compiles all six runtime translation units and links the DLL; it is not Windows execution evidence.

Example from the repository root, with a retained shader payload directory:

```sh
PYTHONDONTWRITEBYTECODE=1 ASAN_OPTIONS=detect_leaks=0 \
python tests/renodx_sdr_copy_140.py \
  --shaders ../research/renodx-followup/shaders \
  --out ../research/sdr140-verified --sanitize-ownership
```
