# Lemmylevni 1.4.0 — equivalent SDR input borrowing

The shipping D3D12/Vulkan bridge uploads colour into a Vulkan image with TRANSFER_SRC, TRANSFER_DST and SAMPLED usage. RenoDX currently copies this image to its own `original` image even when it can sample identical UNORM bits and writes the frame only after all input reads. Removing that one copy changes resource binding, not network/codec arithmetic.

The binding experiment in `work140/research/perf-renodx-followup.md` compares 12 scenarios ×4 frames. Typed test-only SPIR-V variants on SwiftShader produced identical 4,258,288 captured bytes; actual retained shader binaries fail this software device's unsupported formatless-storage-read capability. These are distinct facts. The experiment does not prove physical GPU speed or model output.

## Binding contract

- Enable only for an explicitly marked owned runtime bridge frame, active NR, non-Present Stage configuration, SDR, source=output, identical full W×H extent, GENERAL before/after, identity view swizzle, one mip/layer/sample and the known owned queue family.
- Allow only real Vulkan R8G8B8A8_UNORM and B8G8R8A8_UNORM, exactly equal to the Stage original format. A DXGI sRGB source already mapped to bridge UNORM is valid; a real Vulkan SRGB view is not. No mutable-format reinterpretation is introduced.
- Require sampled input and transfer-dst output, no scaling, no active look/temporal/detail shaping, and no alias of first export/motion/exposure. Unknown capability/lifetime returns to the old copy path before any new dispatch. The new Fast neural method remains excluded until its full original-source read lifetime is separately verified.
- Keep `original` allocation and old fallback path. Preserve all codec, network, preprocessor, first-export, subsequent pass and final copy/blit work exactly.
- First-pass encode, decode reference and optional reduce/apply sample the borrowed input. Later passes use existing decoded ping-pong. Original input must stay unchanged until the final transfer; the last transition includes compute shader read → transfer write.
- Borrowed views and descriptors never enter the Stage `S()` persistent cache. Preallocate/validate all required sets before selecting the optimized path. Use the current native `nr::gpu::Recording` ticket (non-age-fallback) or exact slot-fence ownership for destruction/reuse. No age-only 66-recording reuse for this new path, no in-flight pool reset, no descriptor reuse after source handle replacement.
- Failure during optional view/pool/set preparation releases only unrecorded owned objects and selects the old copy path. Once recorded, references survive actual submission, retry, cancellation and geometry/runtime retirement according to the native ticket. No new CPU/GPU waits or public ABI changes.

One removed RGBA/BGRA8 copy has useful payload4×W×H: 8,294,400 bytes at1080p and33,177,600 at4K. Read+write traffic nominally doubles that; real bandwidth/time is unmeasured. Upload, output readback and final Stage copy continue.

## Acceptance

Production-invoked admission and ownership tests cover all gates, first/last pass, preprocess, same-size source replacement, allocation/set failures, abandoned recording, incomplete/complete proof, reset/retirement and old native callers with no bridge opt-in. Execute actual Stage old/new paired shader fixture with test-only typed adaptation clearly labeled; compare proxy bytes, original before each network callback, first result and final output. Original-payload hardware execution remains unverified. Compile touched runtime source and retain normal Fast0/3 behavior.
