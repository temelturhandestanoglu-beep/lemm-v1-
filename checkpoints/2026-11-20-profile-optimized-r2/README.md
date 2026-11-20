# Lemmylevni 2.0 — Optimized named-profile R2 independent evidence

NOT A PRODUCT RELEASE. NOT INTEGRATED INTO CURRENT SOURCE.

Current owner active source: 7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c, tree 4b461b7fdaf33e1ca570855036d7604fad0df491. Its CPU/build/installer validation is independent and must not be credited to this experiment.

Isolated experiment base: 1005060dda55b2422bcc6be60dca8e52fd9b04e8 (8,543 files); candidate commit 225908e35b348d4920dab915a92f91d2a10540f8, tree 8dd8ea06dc6364abd5ee4e70e20d3f881766e324, six changed files, branch automation/profile-optimized-r2. Production-header-linked C++ RED test compiled exit 0 and ran exit 17 (Capture loses Optimized=true). Narrow candidate adds Options.optimizedWanted, reads it from parsed settings, includes Optimized=1/0 in full/changed delta updates, recognizes Boolean Optimized in named-profile Network schema and updates regression fixtures. It retains old model defaults, INT4, Model/Fast/Interleaved logic and legacy partial profiles.

Test evidence reported for isolated candidate: new 42-check portable C++ contract GREEN under UBSan and -O2 -ffast-math; independently git-am-restored tree matched and 42 checks passed; 24/24 compile+run invocations for six existing programs in two modes; shared settings store test passed; nr_fast_single_contract_140.py 84 host combinations passed; git diff --check and git fsck --full --strict passed. Original git-format-patch SHA256 11c531cc7f514902383fab5768581d32287ed37c123f93c4a05cf1ced0cde1f0. Generated evidence ZIP SHA256 86a3bc6ebe021409b929fd96aa4885c8bb3a3eae67b5e62043f23342e7a75b55 could NOT be uploaded to Library (AccessDeny); only this summary is persisted here.

NEXT: Port only after current owner's independent gate to a NEW branch from latest verified source; validate Capture/Serialize/Parse/Prepare/Persist/Restore and old full/partial profiles, Optimized aliases, explicit Optimized=0, Original/INT4 precedence, atomic rollback, then full CPU, PE, installer and Windows/device acceptance. Neither current source nor main/workflow/release/Daniel host/models altered. No physical RX9070XT/Windows11/vendor/game/first Evaluate/displayed frame/FPS/ghosting claim.
