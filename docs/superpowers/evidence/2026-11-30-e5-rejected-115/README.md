# E5 — exact candidate rejected; must be reverted
+
+This commit records the specified E5.1–E5.5 candidate and its mandatory fixtures so that the rejection and subsequent git revert remain reviewable. It is not an accepted release feature. No alternative implementation or sanitizer suppression was introduced. Hello case braces supply only the lexical C++ scope required by the specified helloOk variable.
+
+Before E5, all three actual Bridge/baseline Bridge/Host fixture binaries compiled. Baseline RED: 16/46 passing controls and 30 expected missing-feature failures; closed wire bytes matched in nine DXGI/D3D9/OpenGL scenarios, with three additional absent-capability equalities.
+
+Both actual candidate attempts compiled all three binaries and produced 32/46 sanitizer-clean passing controls. The same 14 Host controls were rejected for UBSan diagnostics. No production byte changed between attempts. Each of the nine closed wire comparisons and all three absent-capability comparisons still matched. The underlying processes returned zero and printed behavior PASS, but the harness deliberately fails any sanitizer diagnostic (exit_code 66 while retaining process_exit_code 0); it does not hide those errors.
+
+The copied real Host member declaration has lifecycle at offset 386 and packed LifecycleFrame::softDeadline at offset 92: the live softDeadline address is 6 modulo 8. The independent input Frame is aligned (0 modulo 8). The exact requested std::min in tools/dx9-x86/host.cpp binds a reference to the packed field; UBSan reports reference binding and a load through an unaligned uint64_t reference. Full source locations, layout and exact original output are recorded. This is an observed CPU fixture rejection, not a Windows/game crash claim.
+
+Reproduction: python3 tests/test_game_fence115.py --repo /workspace/lemmylevni-src --out <fresh-dir>. Real Bridge Ensure/DrainControl/Control/Drop/Present/Answer/Receipt/Exchange and Host Hello/Run/Reply/Frame/Release/DecodeDepth/CompleteFrame/ResumeFrame/TakeGameFence/WaitGameFence bodies are exercised; only boundary APIs are mocked. Existing HostProgress is included without a new Call wrapper.
+
+The two-attempt cap is exhausted. The specified next actions are a git revert and a separate E4 cleanup of DxgiX86SharedFence storage/read/write and the DX11-32 summary suffix. The rejected candidate was not advanced to full CPU or native cross-build acceptance. Windows, physical GPU and game execution were not performed.
+