# 1.6.2 release assembly

Run from a clean committed source tree after all implementation and review changes. The builder accepts only five same-revision production builds, a passing current regression report with its original logs, the complete pinned 1.6.1 tree, and the pinned official B18 addon. It does not create placeholder binaries or fetch vendor files.

```bash
source /workspace/scratch/033455ad17cf/v162-toolchain/environment.sh
python3 -B packaging/v162/test_builder.py
python3 -B packaging/v162/build.py \
  --base /workspace/scratch/033455ad17cf/v162-stage/baseline \
  --core /path/to/final-core-build \
  --host-build /path/to/final-host-build \
  --dxgi-proxy-build /path/to/final-dxgi-build \
  --d3d9-proxy-build /path/to/final-d3d9-build \
  --opengl32-proxy-build /path/to/final-opengl32-build \
  --addon /workspace/scratch/033455ad17cf/anr-upstream-review/package-diff/anr-fg-V.B18-addon.zip \
  --tests /path/to/final-regression/results.json \
  --out /path/to/new/Lemmylevni-1.6.2
python3 -B packaging/v162/test_install.py \
  --package /path/to/new/Lemmylevni-1.6.2 \
  --base /workspace/scratch/033455ad17cf/v162-stage/baseline \
  --pwsh /workspace/scratch/033455ad17cf/v162-toolchain/pwsh-7.4.6/pwsh \
  --out /path/to/new/installer-evidence
python3 -B packaging/v162/build.py source \
  --repo /workspace/scratch/033455ad17cf/work-162 \
  --revision FINAL_40_CHARACTER_COMMIT \
  --out /path/to/new/Lemmylevni-1.6.2-Kaynak.zip
```

The proxy directories must contain `<kind>.dll` and `build-result.json`, built by `tools/build-dxgi-proxy-cross.py --kind dxgi|d3d9|opengl32`. The host directory must contain `OptiScalerDx9Host.exe` and its report from `tools/build-dx9-host-cross.py`. Core output must include `OptiScaler.dll`, `build-result.json` and the complete `source-manifest.json` from a clean `packaging/h025/rebuild/build-optiscaler-cross.py` build.

Do not rename an old report or run assembly before the final commit. `--tests` must retain its case log files in the same directory. The builder records regression/package verification honestly; full installer success is separate evidence produced after assembly. Keep that `results.json` and all installer command logs in the delivery evidence, then archive the verified package directory without editing it.

The standard regression runner is `packaging/v155/run-tests.py --version 1.6.2`; its full invocation and tool/shader inputs are controller-owned. Mandatory focused cases are enforced in `REQUIRED_REGRESSIONS`.
