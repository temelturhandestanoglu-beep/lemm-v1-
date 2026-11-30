# E5 reverted; E4 fence-only storage and reporting removed

The exact candidate is recorded at 2c0f3bcf97ff03763f65b6d6f23a6b64855c8596 and backed up as patch 0007. Both mandatory CPU fixture attempts yielded 32/46 sanitizer-clean controls: the same 14 Host cases were rejected for reference binding and loads through the specified std::min on packed LifecycleFrame::softDeadline. All three fixture binaries compiled; closed DXGI/D3D9/OpenGL wire equality passed 9/9 and absent-host-capability equality 3/3 in both attempts. The behavior processes returned zero; each sanitizer-bearing case was classified exit_code 66 and the overall runner exited 1. This is a CPU fixture acceptance rejection, not evidence of a Windows/game crash or a separate copy-order failure.

git revert --no-commit was used and committed as 352bdbeb45d2d97b4d0713a4aed2c7ffef1659f5. Its tree exactly equals the accepted E4 tree d8fab99289192a010777de9cad01fba1030da5f0. Patch 0008, the remote source commits, trees and complete remote patch bytes were checked. The rejected production code, menu and protocol were fully restored; no partial E5 is retained.

This separate cleanup commit follows the work order: remove DxgiX86SharedFence declaration, INI read, INI save and the DX11-32 measurement suffix introduced by E4. No alternate fence design is supplied. The remaining 1.1.5 measurement is still seven lines.

Before cleanup the explicit --without-dxgi-fence test was RED: 15 legacy cases and 15 existing-data equalities passed, all six remaining experimental settings cases failed, and the source contract correctly rejected the still-present field/suffix. After the exact four removals: 3/3 source contracts, 15/15 legacy cases, 6/6 experimental cases and 15/15 equality passed. The full 53 canonical CPU groups then passed with source bytes unchanged during execution.

Reproduction: python3 tests/test_measure_experimental115.py --repo /workspace/lemmylevni-src --without-dxgi-fence --out <fresh-dir>. CPU runner is the compact runner committed with E3, --stage E5-rollback-cleanup --workers 6. Raw original target logs are losslessly aggregated; compressed release archives identified here retain the complete rejected-attempt and cleanup CPU/test evidence.

The independent read-only review compared candidate source hashes, regenerated fixture text and ten preserved Host method hashes; it confirmed the rejection is supported by the recorded CPU evidence. Exact object offsets are Linux fixture ABI measurements, not Windows layout measurements. No third E5 acceptance attempt was made.

Only E1–E4 enter D. Windows, physical GPU and game execution were not performed.
