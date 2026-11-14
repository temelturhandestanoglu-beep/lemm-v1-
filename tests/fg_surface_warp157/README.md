# D3D12 software WARP verification

Run from a Windows machine with Visual Studio C++ tools and Windows SDK installed:

```powershell
powershell -ExecutionPolicy Bypass -File tools/run-fg-warp157.ps1 -OutDir evidence157/warp
```

The runner imports the installed MSVC environment, extracts the exact production
`GuideResources` raw shader body, verifies the pinned pre-change shader hash,
builds this standalone executable, and runs real D3D12 commands on WARP. Shader
compilation uses the same D3DCompile `cs_5_0`, flags 0 as production. No third-party
runtime downloads, model execution, ANR calls, or XeFG calls are involved.

The executable uploads RG16F motion and R32F depth textures, binds the production
12-float constants/root signature, dispatches the shader, waits for a real queue
fence, and reads the RG16F/R32F UAVs back. It checks both motion components and
nearest depth at every output pixel. Analytic fixtures preserve the original
bilinear sampler arithmetic (opposite +/-8 motion gives +/-8 at the two inner
columns of a 2-to-4 expansion, and +/-16 at the outer columns), both depth polarities, flat depth, disabled
real depth, the in-place padded layout, native 1x, odd extents, and NaN fallback.
Sloped affine motion and a curved single surface also require preservation of
the bilinear result. The pinned original shader is a positive control on all
eleven cases. Pinned provenance is recorded in `baseline-source.json`.

If `docs/experiments/fg-depth-weighted157.hlsl` is present (or `-CandidateShader`
is supplied), that deferred research candidate runs separately. It must fail
the sloped affine preservation case; it is an expected-rejection control, never
a claimed image-quality improvement. It is not used as the production shader.

Results include adapter software status, runtime compiler details, optional debug
layer availability/errors, checked pixel components, and research-control
differences. Adapter/device/compile/dispatch failure is a test failure; it is never
a successful skip. `-EnableGraphicsTools` optionally requests the built-in Windows
Graphics Tools capability when the runner environment needs it.

WARP checks shader/runtime/resource behavior. It does not establish physical GPU
performance, game behavior, ANR interpolation quality, or XeFG interpolation quality.
