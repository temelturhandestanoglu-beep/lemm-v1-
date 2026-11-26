#!/usr/bin/env python3
"""Run production Present/Follow/BeforeReset continuity with CPU-only API doubles."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
AMD = ROOT / "OptiScaler/dlssnr/amd"
PRESENT = (AMD / "PresentExperimental.h").read_text()
MENU = (ROOT / "OptiScaler/menu/menu_overlay_dx.cpp").read_text()
DX11 = (ROOT / "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp").read_text()
DX9 = (ROOT / "OptiScaler/with_dx12/dx9_with_dx12.cpp").read_text()
FG = (ROOT / "OptiScaler/hooks/FG_Hooks.cpp").read_text()
COLOUR = (AMD / "NrColourGuardDx12.h").read_text()


def between(source, start, end):
    left = source.index(start)
    return source[left:source.index(end, left)]


def function(source, start):
    left = source.index(start)
    opening = source.index("{", left)
    depth = 1
    for position in range(opening + 1, len(source)):
        depth += (source[position] == "{") - (source[position] == "}")
        if depth == 0:
            return source[left:position + 1]
    raise ValueError(start)


def optional_function(source, start):
    return function(source, start) if start in source else ""


# Preserve the actual depth copy vs clear decision. The descriptor/device calls
# below the branch are irrelevant to this CPU fixture.
depth_copy = between(PRESENT, "for (auto r : { motion.Get(), depth.Get() })", "D3D12_UNORDERED_ACCESS_VIEW_DESC u")
depth_function = function(PRESENT, "GuideFrame PrepareGuides(")
depth_validation = optional_function(depth_function.split("ID3D12DescriptorHeap* heaps")[0], "if (realDepth)")
depth_hold = re.search(r"const bool holdDepth = [^;]*;", PRESENT)
depth_result = re.search(r"^        (?:if \(realDepth\)\s*depthHeld = true;\s*)?lastDepthReal = [^;]*;", depth_function, re.M)

# Run the real fallback lambda and both-off/copy entry points without a GPU.
dx11_drop = function(DX11, "const auto presentReal =")
dx11_test = between(function(DX11, "HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present("),
                    "if ((Flags & DXGI_PRESENT_TEST)", "// Bounded drop recording")
# Continuity owns the exact TEST guard, bypass lambda and health/deferred helper.
# Trace serialization is a separate sink, covered by test_bridge_trace_162.py;
# its callback below returns the real helper result without changing it.
dx11_failure = function(DX11, "HRESULT Dx11wDx12SC::_BridgeFailure(").replace(
    "HRESULT Dx11wDx12SC::_BridgeFailure(", "HRESULT _BridgeFailure(", 1)
dx11_end = between(DX11, "// The game-facing DX11 swapchain", "LOG_DEBUG(\"frame")
native = between(MENU, "const bool wantGuides = xefg && fgEnabled;", "if (!xefg)")
native_guard = between(function(MENU, "void MenuOverlayDx::FinalImageFrameGen("),
                       "// The game's queue:", "DXGI_SWAP_CHAIN_DESC desc {};")
native = native_guard + native[:native.index("{")] + "{ ready = true; }" + native[native.rindex("else"):]
fg = between(FG, "// Final-image NR on the game's frame", "IFGFeature* fg = state.currentFG;")
overlay_start = ("const auto interop = State::Instance().swapchainInteropApi;"
                 if "const auto interop = State::Instance().swapchainInteropApi;" in MENU else "const bool bridgeOwnedSource")
overlay = between(MENU, overlay_start, "// The frame as it goes to the screen")
dx9_entry = function(DX9, "bool Present(IDirect3DDevice9* device, IDirect3DSwapChain9* chain, HWND overrideWindow)")
dx9_skip = function(DX9, "void Skip(")
dx9_delivery = between(DX9, "AmdPresentExperimental::Guides guides;", "const double renderMs")

# For the original regression run, execute the original residual decision.
legacy_continuous = re.search(r"stabilizer->Record\(cmd.Get\(\), f, result, ([^,]+),", PRESENT)
legacy_residual = bool(legacy_continuous and "previousStable" in legacy_continuous[1])

with tempfile.TemporaryDirectory() as temporary:
    tmp = Path(temporary)
    snippets = {
        "guide.inc": "\n".join((optional_function(PRESENT, "void AdvanceSourceEpoch()"),
                                  optional_function(PRESENT, "void InvalidateNeuralHistory()"),
                                  optional_function(PRESENT, "void InvalidateResidualHistory()"),
                                  function(PRESENT, "void FollowGuideSource("),
                                  function(PRESENT, "void BypassSource(DlssNr::LegacyFrame::SourceStamp"))),
        "depth.inc": depth_validation + "\n" + (depth_hold[0] if depth_hold else "") + "\n" + depth_copy +
                     "if (r == depth.Get()) r->value = 50; }\n" + depth_result[0],
        "native.inc": native,
        "fg.inc": fg,
        "overlay.inc": overlay,
        "dx11_test.inc": dx11_test,
        "dx11_drop.inc": dx11_drop + ";\nreturn presentReal(\"copy\", Drop::Failure::Copy);",
        "dx11_failure.inc": dx11_failure,
        "dx11_end.inc": dx11_end,
        "dx9_skip.inc": dx9_skip,
        "dx9_entry.inc": dx9_entry,
        "dx9_owner.inc": between(DX9, "    // The device and window followed.", "    ULONGLONG lastPresent"),
        "dx9_input.inc": "\n".join((optional_function(DX9, "void ForgetInput()"),
                                      optional_function(DX9, "static std::uintptr_t DeviceIdentity("),
                                      optional_function(DX9, "bool IsFollowedDevice("),
                                      optional_function(DX9, "void InvalidateInputHistory()"),
                                      function(DX9, "bool Follow(IDirect3DDevice9*"),
                                      function(DX9, "void BeforeReset(IDirect3DDevice9*"))),
        "dx9_delivery.inc": dx9_delivery,
        "colour_poll.inc": function(COLOUR, "void PollCapture("),
        "colour_invalidate.inc": optional_function(COLOUR, "void InvalidateReference()"),
        "dx9_depth.inc": between(DX9, "const bool depthFrame =", "// Without the frame"),
        "residual.inc": ("#define LEGACY_RESIDUAL\n#define LEGACY_CONTINUOUS (" + legacy_continuous[1] +
                         ")\n" if legacy_residual else ""),
        "hud.inc": between(PRESENT, "if(useLayers!=lastLayerInput)", "namespace Telemetry"),
        "grid.inc": between(PRESENT, "if (lastFoveationGrid.Valid()", "ID3D12Resource* result"),
    }
    for filename, content in snippets.items():
        (tmp / filename).write_text(content)
    exe = tmp / "source-continuity"
    subprocess.run([
        os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined",
        "-fno-omit-frame-pointer", "-no-pie", "-I", str(tmp), "-I", str(AMD),
        "-I", str(ROOT / "OptiScaler"),
        str(ROOT / "tests/source_continuity_140.cpp"), "-o", str(exe),
    ], check=True)
    subprocess.run([exe], check=True)
