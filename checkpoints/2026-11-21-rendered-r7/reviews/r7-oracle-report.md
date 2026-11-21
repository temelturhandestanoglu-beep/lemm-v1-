# R7 oracle verification

Local commit `d9d76e1c16b64441046c92ce9af107b545289417` contains only the R7 verifier, its tests and its synthetic fixture module. Earlier product and oracle files are unchanged.

The smoke test failed before the verifier existed, raising the expected explicit assertion. After implementation all eight R7 test methods passed, including 32 individual rehashed trace mutations, dropped/reordered markers, submillisecond bounds, invalid elapsed/idle spans and a corrupt unsampled pixel in the tenth PPM. R4's 13 tests and R6's positive fixture with 14 negative controls also passed. The staged diff passed Git whitespace checks.

The independent 12-cycle synthetic schedule produced 40 groups (A 21, B 19), 157 images, 117 generated images, 172 native-call records, 157 accepted non-TEST records, four A instances and one B instance, six A resizes and four B resizes, three survivor continuations and ten uniquely named pixel captures. These are test fixture counts, not native results.

Replay command: `python -B ci/rendered-churn/verify.py --events CASE/CASE.jsonl --mode smoke|soak --record NEW-REPORT.json`. The report includes trace SHA256. The runner separately binds its case and process receipt, and requires the external file checksums. A trace alone cannot establish Windows execution or externally measure elapsed wall time. Actual native replay is pending the parent team's Windows run.

## Independent review corrections

Follow-up commit `304d609ff4e1fc650e57e499f5ee4baf9c21c0f9`. Earlier oracle accepted each of ten independently replayed timing/ownership corruptions. These included adding 300 seconds inside a 4-second fixture without additional rendering and coherently changing B's open and packet command list to A's live list. After correction all 15 R7 test methods pass. A 20-second measured lifecycle delay can coexist with adequate rendering coverage and adds no group work. A case with 308 seconds total group work and only 292.6 after the first completed cycle fails.

A passing soak now requires 300 seconds both between completed cycles and inside verified render groups after cycle one. The total over all groups must match the native final counter. Wall duration spent doing image/render/readback/Present work is distinct from GPU utilization. The oracle rejects a group beginning before its preceding observation, long in-group observation gaps and padded group tails. Smoke cap is 180 seconds. Simultaneously live command-list, source and backbuffer identities must be distinct. The trace has no readback resource pointer, so readback identity itself cannot be compared across chains.
