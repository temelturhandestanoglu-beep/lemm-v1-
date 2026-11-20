# 2.0 reproducible full-package assembly

The installer engine derives from the hash-pinned full1.6.4 D1 package. Two narrow transaction hunks retain private models and current user settings on undo/uninstall; existing snapshot, journal and integrity checks remain. The six customized binaries must be freshly built from one immutable final source commit. Dependencies use committed official artifact/byte locks.

Three pinned asset-discovery hunks recognize the unchanged Small/Classic model weights under their official CC filenames, preserving existing legacy-file priority and SHA256 validation. NR-on installation normalizes these names to the existing layout. The exact historical script is retained as a test fixture and in package history. Model-alias tests execute this real PowerShell logic with an explicitly controlled model-hash boundary; no vendor model execution is claimed.

Run the current CPU gate with Python3 and PyYAML available:

```sh
ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 python3 packaging/v20/run_cpu.py --repo /absolute/repo --out /absolute/new/cpu
```

The leak option is required only for the documented ptrace-limited executor. It is not a substitute for native leak testing.

Build the six targets using the pinned cross-build recipes already in packaging/h025/rebuild and tools. Then call build.py with --base, --core, --nr-runtime-build, --host-build, --dxgi-proxy-build, --d3d9-proxy-build, --opengl32-proxy-build, --addon, --tests and --out. The build directories each contain their actual build-result.json. --addon is the official locked ANR B20 addon; vendor installer scripts are never executed.

Run test_install.py --package FINAL_TREE --base VERIFIED_164_TREE --pwsh POWERSHELL --out NEW_EVIDENCE. The34 cases use actual package bytes and actual PowerShell transactions, with synthetic nonexecuted game PEs. Keep the input package immutable after this matrix. Deliver its logs alongside the package.

The isolated import of v164/build.py reuses source/PE/ABI/shader and inventory validation; it does not change the historical builder's defaults. The current2.0 contract is tests/test_release_source20.py; the historical1.6.4 test is explicitly fixture-based.

This package is a candidate pending Windows/GPU/vendor/game acceptance. Private Daniel host and model files are never bundled. The official ANR notices are preserved; do not infer an additional license grant from metadata filenames.
