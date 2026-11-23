#!/usr/bin/env python3
"""Exercise DX12 FFX module detection and raw export fallback across hook transactions."""

from test_fsr_hook_status import HERE, fsr_fragments, run


SCENARIOS = (
    "failed-commit-before-empty-fsr2",
    "failed-commit-keeps-raw-export",
    "success-publishes-after-commit",
    "failure-preserves-fsr2-discovery",
    "disabled-input-keeps-raw-export",
    "no-module",
    "missing-create-context",
    "owned-daniel-carrier-is-not-a-game-provider",
)


def fragments(read):
    production = fsr_fragments(read)
    header = read("OptiScaler/proxies/FfxApi_Proxy.h")
    for marker, signature in (("INSTALL", "static void TryInstallFfxModuleHooksDx12("),
                              ("LOAD", "static bool LoadFfxModuleDx12(")):
        start = header.index("    " + signature)
        end = header.index("\n    }", start) + len("\n    }")
        production[marker] = header[start:end]
    return production


def main():
    shared = (HERE / "fsr_hook_status.cpp.in").read_bytes()
    fixture = (HERE / "ffx_hook_transaction.cpp.in").read_bytes()
    template = b"#define FSR_HOOK_FIXTURE_ONLY\n" + shared + fixture
    return run(SCENARIOS, "ffx-hook-transaction", fragments, template, __file__)


if __name__ == "__main__":
    raise SystemExit(main())
