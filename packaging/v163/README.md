# 1.6.3 release assembly

Run from a clean committed source tree after implementation and review changes. The builder accepts five same-revision production builds, a passing current regression report with its original logs, the complete pinned 1.6.2 tree, and the pinned official B18 addon. It does not create placeholder binaries or fetch vendor files.

```bash
source /workspace/scratch/033455ad17cf/v163-toolchain/environment.sh
python3 -B packaging/v163/test_builder.py
python3 -B tests/test_release_source163.py
python3 -B packaging/v163/build.py \
  --base /workspace/scratch/033455ad17cf/fps163-restored/Lemmylevni-1.6.2 \
  --core /path/to/final-core-build \
  --host-build /path/to/final-host-build \
  --dxgi-proxy-build /path/to/final-dxgi-build \
  --d3d9-proxy-build /path/to/final-d3d9-build \
  --opengl32-proxy-build /path/to/final-opengl32-build \
  --addon /workspace/scratch/033455ad17cf/fps163-inputs/anr-fg-V.B18-addon.zip \
  --tests /path/to/final-regression/results.json \
  --out /path/to/new/Lemmylevni-1.6.3
python3 -B packaging/v163/test_install.py \
  --package /path/to/new/Lemmylevni-1.6.3 \
  --base /workspace/scratch/033455ad17cf/fps163-restored/Lemmylevni-1.6.2 \
  --pwsh /workspace/scratch/033455ad17cf/v163-toolchain/pwsh-7.4.6/pwsh \
  --out /path/to/new/installer-evidence
python3 -B packaging/v163/build.py source \
  --repo /workspace/scratch/033455ad17cf/work-163 \
  --revision FINAL_40_CHARACTER_COMMIT \
  --out /path/to/new/Lemmylevni-1.6.3-Kaynak.zip
```

The proxy directories must contain `<kind>.dll` and `build-result.json`, built by `tools/build-dxgi-proxy-cross.py --kind dxgi|d3d9|opengl32`. The host directory must contain `OptiScalerDx9Host.exe` and its report from `tools/build-dx9-host-cross.py`. Core output must include `OptiScaler.dll`, `build-result.json` and the complete `source-manifest.json` from a clean `packaging/h025/rebuild/build-optiscaler-cross.py` build. Transport behavior is unchanged, but its four binaries are built afresh from the same final revision as core.

The core cross-build additionally requires explicit `--shader-compiler` and `--windows-runner` paths. It recompiles the exact expanded Smooth HLSL with Microsoft D3DCompile `cs_5_0 /O3`, compares the checked-in runtime array and compiler/source identity, and rejects a linked DLL that lacks those verified bytes. `tools/build-f5-smooth-shader.py` writes reviewed generation candidates outside the shader source directories; builds never refresh checked-in shader bytes implicitly. Native MSBuild also verifies the committed source/bytecode manifest. Keep its compiler logs and `obj/f5-smooth/results.json` in delivery evidence.

The ANR B18 lock is byte-identical to `packaging/v162/anr-b18.json`. All 19 runtime files and two license/version documents remain byte-identical to the 1.6.2 baseline. The official addon is verified without executing its installer. The installer matrix defines 31 cases, including five mixed rebuilt-binary controls, and still rejects missing or corrupt ANR provider/adapter files. Reproducibly identical rebuilt transport bytes are recorded as `applicable=false`, `byte_identical_to_baseline=true`, with no claimed rejection or PowerShell transaction; a different older binary must be rejected. Its preflight also verifies all 21 unchanged ANR assets in both packages; identical B18 bytes are not labelled a mixed-version failure.

Do not rename an old report or run assembly before the final commit. `--tests` must retain its case log files in the same directory. The builder records regression/package verification; full installer success is separate evidence produced after assembly. Keep `results.json` and all installer command logs in the delivery evidence, then archive the verified package directory without editing it.

The complete extended regression runner is `packaging/v155/run-tests.py --version 1.6.3 --extended`; its full invocation and tool/shader inputs are controller-owned. The R3 diagnostic delivery uses the 22 cases in `REQUIRED_REGRESSIONS` plus the source-identity, Turkish UI and presentation-observer checks, each executed from the new final commit with original logs. Its evidence explicitly identifies this as 25 current release gates, not a rerun of every historical extended timing/model suite. The controller's exact invocation is included in the delivery evidence. Builds and these non-wallclock checks may run independently; assembly still validates all five completed builds and all required passing regressions before sealing a package.

`REQUIRED_REGRESSIONS` preserves all 1.6.2 mandatory cases and the Present-packet, CPU and software Vulkan SmoothRegion, F5 guide safety, output-rate, overlay and 1.6.3 builder gates. R3 additionally requires `test_game_test_report`. Fixture contract tests exercise real validation and rejection paths but do not produce release binaries. A successful cross-build or software test does not establish physical RX 9070 XT game FPS. The same-version installer matrix for this delivery uses the actual delivered R2 package as baseline and records its R3 upgrade/rollback counts separately.

The pinned no-CRT compiler host is reproducible with `tools/build-f5-sm5-compiler.py --toolchain <windows-cross> --d3dcompiler <official-x86-d3dcompiler_47.dll> --out <new-directory>`. The shader tool requires its successful source/binary/DLL build identity. Its API is the genuine Microsoft `D3DCompile`, profile `cs_5_0`, primary flags `0x8000`, secondary flags zero. Wibo runs this offline compiler on the CPU; no GPU or Windows game is run. The official x86 compiler DLL remains unchanged.
