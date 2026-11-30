# E3 — OpenGL input wait (default 0)

The attached 1.1.5 work order is the design. The production change follows E3 exactly. Only Wanted passes the bounded wait; Process, PresentGenerated and Vulkan remain unchanged. Counter order is Stall, F5AutoFfx, GlInputWait, GlInputLate, Count. Existing retirement logic owns the event lifetime.

RED and GREEN run real extracted CanWrite/Pause/Present/Release bodies against mocked OS/D3D boundaries. Baseline is 9ae86940869b3f30f6a79b954d5558e576a3ef60. GREEN has 4 contracts, 24 runtime cases and 10 byte-identical closed traces. raw-logs.json contains the original log filenames, SHA-256 values and exact UTF-8 content. No algorithm is replaced by a test implementation.

First full CPU attempt: 52/53. Group 17 failed to compile because its pre-existing Config mock did not declare the newly read field. The one-line fixture correction adds zero-initialized GlFgInputWaitMs; no production code changed for this correction. Isolated verification: 19 scenarios, 340 assertions. Second full CPU attempt: 53/53, source bytes unchanged during the run. Targeted existing B6: 9/9. Existing E2: 5 contracts, 7 unit cases, 68/68 closed equality.

Reproduction: `python3 tests/test_gl_input_wait115.py --repo /workspace/lemmylevni-src --out <fresh-dir>`; full CPU uses the included run_cpu115.py with --repo, --out, --stage E3-final and --workers 6. It executes all 53 unchanged canonical workflow groups. Large combined JSON/log evidence is preserved in the compressed release attachment identified by external-evidence.json, not as a source-tree hash dump.

Source recovery independently checked the authenticated GitHub commit/tree and every tracked blob before checkout-index rehydration. Original archive and freshly re-extracted SDK contents were independently compared to installed tools. Archive, SDK and source-recovery summaries are included. These are environment checks, not Windows/GPU/game validation.

Windows, physical GPU and game execution were not performed. CPU software Vulkan groups do not establish physical GPU behavior.
