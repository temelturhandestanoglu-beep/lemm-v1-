"""Replay the OpenFG D3D12 HUD gate against the real input ABI, without a GPU."""
import os
from pathlib import Path
import subprocess
import tempfile


folder = Path(__file__).resolve().parents[2] / "OptiScaler/framegen/openfg"
source = (folder / "OpenFG_Bridge.cpp").read_text(encoding="utf-8-sig")
header = (folder / "OpenFG_Bridge.h").read_text(encoding="utf-8-sig")


def section(start, end, text=source):
    offset = text.index(start)
    return text[offset:text.index(end, offset)]


# Use the production lifetime boundaries, frame packing and call to the runtime.
# Omit the build worker, DLL loading, and the hardware-specific command list.
cpp = r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include <mutex>
#define OPENFG_STATIC
#include "openfg_api.h"
using ID3D12Device = int;
using ID3D12Resource = int;
using DXGI_FORMAT = int;
using D3D12_RESOURCE_STATES = uint32_t;
constexpr auto D3D12_RESOURCE_STATE_COMMON = 0;
enum class Phase { Idle };
Phase s_phase{};
uint32_t s_width{}, s_refusedInRow{}, s_buildId{};
std::mutex s_mutex;
struct OfgContext {} ctx;
OfgContext* s_ctx = &ctx;
void s_destroy(OfgContext*) {}
namespace DlssNr::Submission { void* InteropList(void* p) { return p; } }
OfgResult reply = OFG_OK;
OfgFrameInputs offered{};
OfgResult s_inputs(OfgContext*, void*, uint32_t, const OfgFrameInputs* frame) {
    offered = *frame;
    return reply;
}
""" + section("struct FrameInputs", "// Generated frames", header) + section(
    "bool s_slotReady[", "// A/B timing:"
) + section("void StartBuild(", "    s_preset = PresetFor(height);") + "}\n" + section(
    "void Shutdown()", "// ---- Vulkan"
) + r"""
bool record(const FrameInputs& in) {
    void* list = nullptr;
    constexpr uint32_t slot = 0;
    s_slotReady[slot] = false;
""" + section("    OfgFrameInputs fi {};", "    if (result == OFG_ERROR)") + r"""
    return false;
}
int main() {
    int errors = 0;
    ID3D12Resource image{}, ui{};
    FrameInputs in{};
    in.ui = &ui;
    in.uiState = 9;
    in.hudlessState = 7;
    auto send = [&](bool present, OfgResult result = OFG_OK) {
        in.hudless = present ? &image : nullptr;
        reply = result;
        bool ok = record(in);
        assert(ok == (result == OFG_OK) && s_slotReady[0] == ok);
        assert(offered.ui.resource == &ui && offered.ui.state == 9);
        if (offered.hudless.resource)
            assert(present && offered.hudless.resource == &image && offered.hudless.state == 7);
        return offered.hudless.resource != nullptr;
    };
    auto require = [&](bool condition, const char* message) {
        if (!condition) { std::fprintf(stderr, "%s\n", message); ++errors; }
    };
    auto warm = [&](int count, const char* message) {
        bool early = false;
        for (int i = 0; i < count; ++i) early |= send(true);
        require(!early, message);
    };
    require(send(true), "fresh context blocked a native image");
    assert(!send(false));
    warm(29, "resumed before 30 consecutive images");
    require(send(true), "did not resume on image 30");
    assert(!send(false));
    warm(9, "first gap ignored");
    assert(!send(false));
    warm(29, "second gap ignored");
    require(send(true), "did not resume after second gap");

    assert(!send(false));
    StartBuild(nullptr, 1920, 1080, 0, in);
    s_ctx = &ctx;
    require(send(true), "old HUD wait leaked into rebuilt context");
    assert(!send(false));
    Shutdown();
    s_ctx = &ctx;
    require(send(true), "old HUD wait survived shutdown");

    // Refusing a native input must not switch off the previous accepted image.
    for (int i = 0; i < 30; ++i) send(true);
    send(false, OFG_BAD_ARGS);
    require(send(true), "refused gap suppressed the next native image");
    assert(!send(false));
    warm(29, "gap ignored before refusal");
    send(true, OFG_UNSUPPORTED);
    warm(29, "refused input counted toward a consecutive run");
    require(send(true), "did not resume after a full successful run");
    if (errors) return 1;
    std::puts("OpenFG D3D12 HUD: rebuild, shutdown, gaps and rejected inputs passed");
}
"""

with tempfile.TemporaryDirectory() as tmp:
    probe = Path(tmp) / "hud_open221"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", "-I", folder, "-x", "c++",
                    "-", "-o", probe], input=cpp, text=True, check=True)
    subprocess.run([probe], check=True)
