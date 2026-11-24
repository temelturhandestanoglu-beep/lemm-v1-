# 2.3.8 — Daniel NR in the single Lemmylevni installer

The user explicitly requires one KUR.bat flow, with no separate NeuralHub setup,
manual model import, or separate repair script. The earlier 3072792 candidate
passed its source-bound gates but is superseded and was not delivered.

## Required behavior

- Reuse a SHA-verified compatible NeuralHub runtime when already installed.
- Otherwise KUR verifies and runs the unchanged original pre.1 installer already
  supplied by this user, silently, and invokes the verified official manager's
  runtime-deployment mode if needed. No guessed download or version substitution.
- Provision the private NR model/index during the normal durable game transaction.
  Use the existing canonical NVIDIA 310.9.16.0 payload; do not duplicate it in ZIP.
- Own the composite dataset at OptiScaler/DanielMFG/lemmylevni-data, under the
  existing managed runtime root, including OptiScaler64 for 32-bit games.
- Explicit RuntimePath/DataPath remain authoritative and are not silently replaced.
  Existing external stores remain read-only. Automatic setup copies verified NR/FG
  records into one private dataset, preserving the old record identities.
- Runtime discovery may complete an automatic partial NR/FG selection from that
  managed dataset only when its existing requested records match the old selection.
  A loaded host still owns one immutable DataDirectory.
- Recognize the user's exact standalone pre.1 winmm stub by size and SHA, not name.
  Migrate it through the same snapshots/journal/rollback as the installed game.
  Preserve unrelated DLLs and required OptiScaler winmm transport. Never attach a
  second host or remove the foreign-host guard.
- Keep NR/FG provider and user settings, model files, and rollback semantics.
  File verification must not erase a terminal host-start failure message.

## Ownership

- Installer implementation and transactional fault tests: combination_tests agent.
- Verified official prerequisite orchestration and package wiring: daniel_latency agent.
- C++ discovery, status preservation, integration coordination and release gates: root.
- Independent design/code/package review: combination_review agent.

## Evidence and acceptance

The supplied Space Marine sessions show a standalone winmm host running before
the managed host. The newer session also shows spoofed RTX 5090 identity reaching
that foreign host; its compute/FG availability fails. ANR's DLL availability probe
does not prove an ANR FG session was initialized. Tests must distinguish selected,
installed, started, and observed work.

Use real temporary filesystem and PowerShell transactions for fresh installation,
upgrade, repair, repeated install, rollback, uninstall, interrupted publication,
known/unknown stub, x64/x86, and existing explicit NR/FG model configurations.
Exercise production discovery and bootstrap with controlled OS/SDK boundaries.
Rebuild the seven product roles and run the complete defined CPU workflow at the
new frozen commit. Package and installer evidence must bind that same commit.
Windows installer/manager execution and physical game/GPU/scanout remain separate
from Linux boundary tests; never claim their successful execution without evidence.
