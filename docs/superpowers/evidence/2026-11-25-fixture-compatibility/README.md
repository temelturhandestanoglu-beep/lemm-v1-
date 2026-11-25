# 2.3.8.2 — full workflow fixture compatibility repair

The complete CPU workflow on source `5d8ff6536853d50e0c98cc30ca799e74e1b45197` attempted all 41 command groups: 30 passed and 11 failed. Source remained unchanged; canonical manifest `909d926598312833d4d6e2a0c22d1c1555c0b010313eb77129527057121c4a08`. This failed run is preserved unchanged under `full-cpu-before-repair/`; individual command groups stop at their first failing subtest.

Eight failures were test scaffolding/extraction or historical export-fixture incompatibilities, repaired in eleven test files. The actual runtime and packaging production code, existing negative assertions, export ordinal 9, native export hashes, sanitizer switches and warning gates were not weakened. Root reviewed the complete combined patch before applying it.

Three other failures concerned the local invocation environment: portable PowerShell was missing from PATH, the explicit DXC path did not exist, and no software Vulkan ICD was supplied. These are not product failures or proof of permanently unavailable tools. The pinned DXC, PowerShell and official Debian Lavapipe runtime were subsequently prepared for a new full run; the old run is not relabelled.

Targeted RED/GREEN evidence is retained in `runtime-fixtures/` and `historical-export-fixtures/`. The latter includes exact canonical groups 29–31 (32 + 45 + 49 tests) and the current 2.3.8.2 NR ABI contract (11 tests). Runtime fixture results: 14 presenter cases, three wrapper interface groups, 11 provider retirement cases, 38 native Vulkan admission cases and 50 depth cases. These counts overlap broader workflow groups and must not be summed into a new aggregate pass count.

Raw receipts retain their original absolute execution paths and pre-integration descriptions. Files copied here are their unchanged text evidence; generated ELF binaries are not included. The next release acceptance must run the unchanged seven-role build recipe and all 41 workflow groups on the new clean commit, followed by installer checks. No Windows game or physical GPU validation is asserted here.
