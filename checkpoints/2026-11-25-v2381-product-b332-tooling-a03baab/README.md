# Frozen b332 product, separate a03 packaging tools

This checkpoint stores the reviewed packaging tools, their exact prerequisites, and source recovery delta. It does not publish a product build or claim installer success.

The product remains b3327ed3adf1a177d1e7f2fe4b363a048979b1f5 with CI3 run 45625292108 attempt 1. Restore that product using the stage3 source record and immutable control references in CHECKPOINT.json. Preserve its original seven native build receipts and 41-group CPU report.

Restore the separate tooling prerequisite 8c2b0df8844597ed96a42302412389263c241d1c using the stage4 source record and immutable control references. Decode source-delta parts in their listed order; verify every encoded/decoded size and SHA256 and the complete Git bundle before importing its HEAD a03baab2ba8935a52dd3ee2ff70901336cab694d. Use a separate clean Git tooling checkout. The driver checks both its exact commit and the accessible 8c2 prerequisite.

Do not apply the prerequisite's recipe or DEF changes to the frozen b332 product. The driver supplies only the reviewed exact NR export contract at packaging time. The existing CI3 NR DLL already exports PrepareModel at ordinal 9 and retains ordinals 1 through 8.

See tooling/packaging/v2381/RECOVERY-TOOLING.md for the eight positional inputs and seven full phases. The matrix uses all 34 original cases. Product ZIP and original delivery receipt are never rewritten by the tool receipt.

No .github directory or workflow is present in this checkpoint tree. Its parent is a historical carrier only; the tree is explicitly assembled from empty.
