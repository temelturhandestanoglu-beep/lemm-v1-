# Historical NR export fixture repair

Only test fixture inputs changed in the separate repair worktree. No production build contract, export definition, accepted digest or negative test was changed.

The 2.2 / 2.3 / 2.3.1 release fixtures previously derived their synthetic baseline/replacement from the current nine-export .def, unintentionally testing an 8-to-9 transition against historical 7-to-8 production gates. The historical fixture now explicitly supplies its eight names in ordinal order; exports[:-1] produces the pinned original seven.

RED: the three unchanged tests failed with 5, 6 and 6 baseline export errors, respectively. GREEN: the exact canonical workflow groups 29 / 30 / 31 completed all 32 / 45 / 49 tests (126 total). The current 2.3.8.2 NR export contract suite also passed all 11 tests, including pinned ordinal 9, original 1–8 preservation, invalid export rejection and historical recipe isolation. git diff --check passed.

Frozen CPU source commit: `5d8ff6536853d50e0c98cc30ca799e74e1b45197`. Main checkout was not edited by this repair. No commits or pushes were made.

## Files

- `tests/test_release_source22.py` — SHA-256 `1032ea934e5285931860f504cdfeb9b3bfba04254a43172104367984903146d4`
- `tests/test_release_source23.py` — SHA-256 `cb109596597793acff3165a23e32ba03353abd0212f4fc385a3570cf1bc0c01d`
- `tests/test_release_source231.py` — SHA-256 `1b9c33e3b6831fac5d0f787e7271039a2c53fe4129cf556aea287db5b98a207c`

The red/green JSON receipts identify source hashes, exact workflow script hashes and evidence log hashes. These targeted results do not relabel the earlier failed 41-group run as passing. A fresh full run on the integrated repair commit is still required.
