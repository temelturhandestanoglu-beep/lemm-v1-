"""Reverse only the reviewed 2.1.17 pass on top of 07107a5, including in shallow CI.

Each entry pins old and new Git blob IDs. Spans are zero-based half-open ranges
in the new blob with the exact old lines to restore. No reference files, FG
manifest entries, or historical hashes are replaced by this check.
"""
import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


# DX9: readback region + begin/post/ACK observations. XeFG: context generation
# and scoped stream tags only. FrameEvents: bounded passive token attribution.
REVIEW = {
    "tools/dx9-x86/bridge.h": (
        "111c081323f781905cd273e216fa883ed941402e", "04b7501e3ae46e3ab24adae4745155386cfb7814", (
            (1032, 1033, b''),
            (1066, 1067, b''),
            (1074, 1082, b''),
        )),
    "tools/dx9-x86/host.cpp": (
        "03227d091e2b9948103492f202da013ce0fc7eba", "d73c323daa908a7a4523778f34cd3af93a2a8380", (
            (293, 294, b''),
            (296, 297, b''),
            (313, 315, b''),
        )),
    "tools/dx9-x86/proxy.cpp": (
        "702414f0130cadd214ccca8f2ebb4ec1379d7779", "82956dbc8e4dc6a70b7d86cb3e8d05871c485d40", (
            (136, 137, b'        bool overlap = false;\n'),
            (168, 174, b''),
            (179, 180, b''),
            (210, 212, b''),
            (241, 243, b''),
            (290, 295, b''),
            (298, 299, b''),
            (304, 305, b'            return Read9(game, surface.Get());\n'),
            (307, 309, b'        bool Read9(IDirect3DDevice9* game, IDirect3DSurface9* image, bool* rejected = nullptr)\n'),
            (318, 319, b'            return FinishRead(begin, transfer.Stamp(), false);\n'),
            (321, 322, b'        bool FinishRead(int64_t begin, int64_t readDone, bool overlapped)\n'),
            (329, 343, b'            CopyPackedRows(view, from.pBits, row, height, from.Pitch);\n'),
            (345, 346, b''),
            (390, 393, b'    if (!source && !dest && bridge.built && bridge.pending && bridge.pipelined && bridge.device == game &&\n'),
        )),
    "tools/dx9-x86/Transfer216.h": (
        "70d5a10d32d747c0513dace75ad9f7be0dfb9e27", "3e4ae1e2d75cb6eab0f12579e5939b97128d074d", (
            (4, 5, b''),
            (28, 55, b''),
            (63, 67, b''),
            (81, 116, b''),
            (131, 136, b''),
            (146, 148, b'        if (!GetPrivateProfileIntW(L"Dx9X86", L"TransferTiming", 1, ini) || !QueryPerformanceFrequency(&f) ||\n            f.QuadPart <= 0)\n'),
            (149, 150, b''),
            (164, 191, b''),
            (195, 200, b''),
            (260, 261, b''),
            (269, 274, b'    void Submit(Tick begin, Tick end) { Record(begin, begin, begin, end); }\n'),
        )),
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": (
        "89adae5a2ddfe5636699d15ed9772b548e75e19e", "c48a22aa8e9cb8c99ad0ed0b7a7c51a72e448761", (
            (473, 474, b''),
        )),
    "OptiScaler/hooks/Streamline_Hooks.cpp": (
        "7af7fcc2fb4b9b9760f9def82447cf765e517f29", "4e0cb16ff5a125e8d7949e34e00acac2d3d554de", (
            (3, 4, b''),
            (1599, 1601, b''),
            (1689, 1692, b''),
            (1698, 1705, b''),
            (2345, 2348, b''),
            (2349, 2350, b''),
        )),
    "OptiScaler/dlssnr/FrameEvents213.h": (
        "0c29a22607d4f90d41d34209d3fda947cdba2ccd", "fd3942948db8597b5f869de73e3deef12c0f1511", (
            (22, 49, b''),
            (55, 58, b''),
            (64, 65, b''),
            (76, 80, b''),
            (100, 102, b''),
            (158, 175, b''),
            (182, 185, b''),
            (187, 189, b'        if (old->owner == owner && old->id == id && stamp >= old->stamp && stamp - old->stamp < 250000)\n'),
            (193, 195, b'        if (old->owner != owner || old->id >= id)\n'),
            (197, 202, b''),
            (203, 213, b''),
            (223, 224, b'        if (e.owner != owner)\n'),
            (249, 271, b''),
            (276, 278, b'        if (e && !e->fg && stamp >= e->stamp && stamp - e->stamp < 250000)\n'),
            (279, 280, b'            tracks[path].slots[tag % Delay].source = current;\n'),
            (344, 346, b'                 "gpu_slot_us={} xefg_submit_offset_us={} dropped_total={} nr_calls=all",\n'),
            (348, 349, b'                 e.gpu, e.fg, drops.load(std::memory_order_relaxed));\n'),
        )),
}


def oid(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# The late XeFG / latency pass is on top of eb486681. Keep the earlier
# checks intact, including XeFG's previously reviewed insertion at 473.
FINAL_217 = {
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": (
        "c48a22aa8e9cb8c99ad0ed0b7a7c51a72e448761", "eb53ae8fb9f969d8567f38003f911e61086957c6", (
            (14, 15, b''),
            (1445, 1448, b''),
            (1449, 1450, b'        std::swap(_cameraNear[fIndex], _cameraFar[fIndex]);\n'),
            (1451, 1456, b'    if (_infiniteDepth && _cameraFar[fIndex] > _cameraNear[fIndex])\n        _cameraFar[fIndex] = std::numeric_limits<float>::infinity();\n    else if (_infiniteDepth && _cameraNear[fIndex] > _cameraFar[fIndex])\n        _cameraNear[fIndex] = std::numeric_limits<float>::infinity();\n\n    // Cyberpunk seems to be sending LH so do the same\n    // it also sends some extra data in usually empty spots but no idea what that is\n    if (_cameraNear[fIndex] > 0.f && _cameraFar[fIndex] > 0.f &&\n'),
            (1459, 1473, b'        if (XMScalarNearEqual(_cameraNear[fIndex], _cameraFar[fIndex], 0.00001f))\n            _cameraFar[fIndex]++;\n'),
            (1474, 1476, b'        auto projectionMatrix = XMMatrixPerspectiveFovLH(_cameraVFov[fIndex], _cameraAspectRatio[fIndex],\n                                                         _cameraNear[fIndex], _cameraFar[fIndex]);\n'),
        )),
    "OptiScaler/inputs/FG/Streamline_Inputs.cpp": (
        "f67f632836e20543e118398e25a205b1073bc18a", "1035b592068f1bbf451454d49b80d0d805587bb3", (
            (3, 4, b''),
            (132, 136, b'        if (infiniteDepth)\n'),
            (260, 262, b'            infiniteDepth = true;\n            data.cameraFar = data.cameraNear + 1.0f;\n'),
            (486, 504, b''),
            (558, 563, b''),
        )),
    "OptiScaler/low_latency/input/input_common.cpp": (
        "c177b01dfdd03e0f95819143ec716f7798e70c0c", "3182ec77fc4c7a50edb7b7179d14bf0aa7446345", (
            (1103, 1104, b''),
            (1150, 1151, b''),
            (1167, 1171, b''),
            (1175, 1177, b'            tech->set_async_marker(presentQueue, { frame_id, presented ? MarkerType::OUT_OF_BAND_PRESENT_END\n                                                                       : MarkerType::OUT_OF_BAND_PRESENT_START });\n'),
            (1324, 1325, b''),
            (1326, 1328, b''),
        )),
    "OptiScaler/low_latency/low_latency_tech/ll_xell.cpp": (
        "e52f7ee5fc57d47ccdf6aa1cd7cd261bd85363ab", "66aac583c0ca5bab4cf452a2f3c952aafebda960", (
            (9, 10, b'    sent_sleep_frame_ids[frame_id % 64] = true;\n'),
            (15, 17, b'        o_xellSleep(xell_context, frame_id);\n'),
            (18, 20, b''),
            (24, 26, b'    if (!markers_only && !sent_sleep_frame_ids[frame_id % 64])\n'),
            (64, 66, b''),
        )),
    "OptiScaler/low_latency/low_latency_tech/ll_xell.h": (
        "292c10de0df6059a97c126f29ef2f0323bdaf14a", "5682eb5de23ef992e533d24684b3cb25e1ccdb89", (
            (4, 5, b''),
            (11, 13, b'    bool sent_sleep_frame_ids[64] {};\n'),
        )),
}
EARLY_217 = REVIEW
REVIEW = dict(EARLY_217)
for file, (before, after, edits) in FINAL_217.items():
    if file in EARLY_217 and before != EARLY_217[file][1]:
        raise ValueError("Unexpected intermediate blob " + file)
    REVIEW[file] = (EARLY_217.get(file, (before,))[0], after, edits)


# Approved 2.2 additions are undone before all older comparisons.
REVIEW22 = {
    'OptiScaler/framegen/IFGFeature.h': ('584f5ab7f025ffbb655e0cbe2eccfee898141a75', '5748cf80ce87e2476dc1fda18096a9fbab5e3e1d', (
        (3, 4, b''),
        (80, 81, b''),
    )),
    'OptiScaler/framegen/IFGFeature.cpp': ('b7c6b2022b7a44dd026ba2218e65ec215fb0fe47', '524a89e85616c72c0e83b21f38e6c68a59d9d383', (
        (346, 354, b''),
    )),
    'OptiScaler/hooks/DxgiFactory_Hooks.cpp': ('c03f80c990559e142c5d25d2e43d5f85b2b5e38b', '13bdf9620f6011471709068096994561f1149d71', (
        (9, 10, b''),
        (635, 636, b''),
        (1039, 1040, b''),
    )),
    'OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp': ('ae2c64528411016740e8158a79ac96a00a3642c7', '0d30ff8992fb1d397fb6f5da6c65479fff5002b1', (
        (8, 9, b''),
        (280, 281, b''),
        (669, 670, b''),
    )),
    'OptiScaler.ini': ('e51683af71d3c453d55eb9c86c8e8775f971c3e2', '6b20662a7074d3de6711a779b4f0fa39bbd6e7d3', (
        (422, 431, b''),
    )),
    'OptiScaler/Config.h': ('24ba5cae85ccd51dc0f7cbed5c4919d0ca607f58', 'a62194f43520f3f4b0761b6ec92c645494359401', (
        (1508, 1510, b''),
    )),
    'OptiScaler/Config.cpp': ('94810564df1007b60b45d90b25f95ac94840731c', '055ab7a3817ad068a51ba05312623a39a4bbe89e', (
        (344, 346, b''),
        (1575, 1578, b''),
    )),
    'OptiScaler/State.h': ('4f9df2b05c987596c12a65b7e423a5e551aeebe3', '42cf165049af766aa0c17d6a4b1ba759d38d574f', (
        (10, 11, b''),
        (64, 66, b'    OpenFG // runs as FSRFG (FFX swapchain and pacing), the OpenFG runtime generates the frames\n'),
        (79, 80, b''),
        (220, 223, b''),
        (358, 361, b'    bool skipParentWrapping = false;\n'),
    )),
    'OptiScaler/dllmain.cpp': ('3dd1582fba2d0a9e08b0af391391431c8e7975df', 'edf2f4923cad081b7fd81a68da5d9651b11020e8', (
        (1913, 1924, b''),
    )),
    'OptiScaler/menu/menu_common.cpp': ('c4d140ec9c98e82295e5966b0ae44172f8cf5be6', '0a41c0217b9de063e0cdc09f4be81027e50506e5', (
        (5, 6, b''),
        (6638, 6639, b''),
        (6683, 6692, b''),
        (6913, 6955, b'        state.fgSettingsChanged = state.activeFgOutput != configFgOutput || state.openFgActive != configOpenFg ||\n                                  state.activeFgInput != configFgInput || configNvngxChanged;\n'),
        (7530, 7531, b'            if (versions > 0)\n'),
        (7558, 7559, b'                RenderFGModeSlider(ctx, "Frame Gen##fsrfg", 1, nullptr);\n'),
        (7637, 7638, b''),
        (7639, 7640, b''),
    )),
    'lemmylevni/Kur.ps1': ('f06f39d9c3f752e5c7f1910bfbde5515483b2a57', 'a16a9b40f209e5521e16e6ea8a7c33fd22cd3c0a', (
        (2, 3, b'  Lemmylevni 2.1.17 \xe2\x80\x94 tek kurulum ve bak\xc4\xb1m men\xc3\xbcs\xc3\xbc.\n'),
        (21, 24, b'    [string]$Proxy\n'),
        (116, 139, b''),
        (193, 194, b"Yaz 'Lemmylevni 2.1.17' 'Cyan'\n"),
        (291, 306, b''),
        (341, 342, b''),
        (399, 401, b''),
        (427, 445, b"    IniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim })\n"),
        (474, 476, b''),
        (588, 589, b'$icerik = @("# Lemmylevni 2.1.17 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { \'yeni\' } else { \'korundu\' })") +\n'),
    )),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp': ('28a69a68ff5eceac1b34b0bfe5642523a7f83a9c', '7e9bf2971fe27a3c0af5630e56df24ac29ca864b', (
        (17, 22, b''),
        (301, 302, b'        auto result = FfxApiProxy::D3D12_Configure(&_swapChainContext, &cfgDesc.header);\n'),
        (324, 325, b'const char* FSRFG_Dx12::Name() { return OpenFG::Active() ? "OpenFG" : "FSR-FG"; }\n'),
        (420, 421, b'    FfxApiProxy::D3D12_Configure(&_swapChainContext, &uiDesc.header);\n'),
        (515, 517, b'    fgConfig.onlyPresentGenerated = state.fgOnlyGenerated;\n'),
        (520, 521, b'    ffxReturnCode_t retCode = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);\n'),
        (527, 528, b'    ffxReturnCode_t loggingRetCode = FfxApiProxy::D3D12_Configure(&_fgContext, &fgLogging.header);\n'),
        (632, 633, b'        retCode = FfxApiProxy::D3D12_Dispatch(&_fgContext, &dfgPrepare.header);\n'),
        (964, 971, b'    static UINT64 _lastFrameId = 0;\n'),
        (1173, 1176, b'    auto dispatchResult = FfxApiProxy::D3D12_Dispatch(&_fgContext, &params->header);\n'),
        (1201, 1203, b''),
        (1213, 1214, b'        auto result = FfxApiProxy::D3D12_DestroyContext(&_fgContext, nullptr);\n'),
        (1218, 1226, b''),
        (1240, 1242, b''),
        (1280, 1281, b''),
        (1282, 1283, b'        result = FfxApiProxy::D3D12_CreateContext(&_swapChainContext, &createSwapChainDesc.header, nullptr);\n'),
        (1329, 1330, b''),
        (1331, 1332, b'        result = FfxApiProxy::D3D12_CreateContext(&_swapChainContext, &createSwapChainDesc.header, nullptr);\n'),
        (1373, 1375, b'    if (!State::Instance().isShuttingDown)\n'),
        (1376, 1376, b'        State::Instance().currentFGSwapchain = nullptr;\n\n'),
        (1378, 1380, b'            auto result = FfxApiProxy::D3D12_DestroyContext(&_swapChainContext, nullptr);\n'),
        (1383, 1388, b'        _swapChainContext = nullptr;\n'),
        (1396, 1397, b'    return true;\n'),
        (1408, 1409, b'    if (_fgContext != nullptr && (_lastHudlessFormat != _usingHudlessFormat))\n'),
        (1410, 1419, b'        auto result = FfxApiProxy::D3D12_DestroyContext(&_fgContext, nullptr);\n'),
        (1431, 1432, b'        auto result = FfxApiProxy::D3D12_Configure(&_fgContext, &m_FrameGenerationConfig.header);\n'),
        (1434, 1436, b''),
        (1448, 1455, b'    // get number of versions for allocation\n    FfxApiProxy::D3D12_Query(nullptr, &versionQuery.header);\n'),
        (1460, 1484, b'    // fill version ids and names arrays.\n    FfxApiProxy::D3D12_Query(nullptr, &versionQuery.header);\n'),
        (1563, 1565, b'        // Currently 0 is non-ML FG and 1 is ML FG\n        if (Config::Instance()->FfxFGIndex.value_or_default() < 0 ||\n            Config::Instance()->FfxFGIndex.value_or_default() >= State::Instance().ffxFGVersionIds.size())\n            Config::Instance()->FfxFGIndex.set_volatile_value(0);\n'),
        (1568, 1569, b'        override.versionId = State::Instance().ffxFGVersionIds[Config::Instance()->FfxFGIndex.value_or_default()];\n'),
        (1570, 1572, b'        if (_linkedHudlesDesc)\n            hudlessDesc.header.pNext = &override.header;\n        else\n            backendDesc.header.pNext = &override.header;\n'),
        (1573, 1578, b'        _version.parse_version(State::Instance().ffxFGVersionNames[Config::Instance()->FfxFGIndex.value_or_default()]);\n'),
        (1581, 1582, b'        ffxReturnCode_t retCode = FfxApiProxy::D3D12_CreateContext(&_fgContext, &createFg.header, nullptr);\n'),
        (1585, 1587, b''),
        (1595, 1596, b'    if (_fgContext != nullptr && _swapChain != nullptr && !_isActive)\n'),
        (1604, 1605, b'        auto result = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);\n'),
        (1609, 1611, b''),
        (1650, 1651, b'            result = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);\n'),
        (1663, 1665, b''),
    )),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.h': ('35687c483948fb4d08aa05acab17fa8ec1918c4a', '25e3190a78eac77df47f16142f7ad897578ecd58', (
        (2, 3, b''),
        (12, 14, b''),
        (17, 23, b''),
    )),
    'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp': ('3cdba45c9481ffa4ea8f158736148edc082ece71', '7fc69175c136b031a25930e6734577491ffa0fe5', (
        (527, 529, b'        if ((remake && !MakeGens(device, format)) || (count > _gensN && !GrowGens(device, count)))\n            return false;\n\n        // textures replaced a few seconds ago: nothing can still use them\n'),
        (534, 537, b''),
        (557, 570, b''),
        (615, 616, b''),
        (655, 656, b''),
    )),
    'OptiScaler/framegen/xefg/XeFG_Dx12.cpp': ('eb53ae8fb9f969d8567f38003f911e61086957c6', '1f3c1e07a30cdf6a5637f66a9840601d2ce95aa2', (
        (3, 4, b''),
        (474, 475, b''),
        (767, 768, b''),
        (907, 908, b''),
        (1142, 1143, b''),
        (1411, 1414, b''),
        (1798, 1799, b''),
        (2015, 2149, b''),
        (2153, 2157, b''),
        (2259, 2262, b'            _gameCommandQueue->Signal(_uiFence, _uiAllocatorFenceValues[fIndex]);\n'),
    )),
    'OptiScaler/framegen/xefg/XeFG_Dx12.h': ('e8211890fd9433fb35a501d6d0651a7d1d86eef9', '9a49dd4496bd5f661c62779b83719baf85278a1f', (
        (24, 28, b''),
        (60, 65, b''),
    )),
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('0f8ef7318720b1a30964b65965fa0e2426d96caf', 'd6e99812e2abc888fe9995ddf1ee729efb1ddbc2', (
        (27, 28, b''),
        (827, 828, b''),
    )),
}
for file, (before, after, edits) in REVIEW22.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected 2.1.17 parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

# Approved 2.2.1 additions are undone before all older comparisons.
REVIEW221 = {
    'OptiScaler/State.h': ('42cf165049af766aa0c17d6a4b1ba759d38d574f', '81dd6fca42882c5040fc26272dfd4481914f81a4', (
        (223, 230, b''),
    )),
    'OptiScaler/dllmain.cpp': ('edf2f4923cad081b7fd81a68da5d9651b11020e8', '384a29b08425dc1086e8f0adf0c810c3f00d3ccd', (
        (1884, 1899, b"        // image's optical-flow guides as their input.\n"),
        (1902, 1903, b''),
        (1934, 1936, b''),
    )),
    'OptiScaler/menu/menu_common.cpp': ('0a41c0217b9de063e0cdc09f4be81027e50506e5', '80f882e2e2f8284da0f36412ee380cca31b436aa', (
        (6541, 6626, b''),
        (6673, 6674, b'    // NR without upscaling feeds OptiFG to XeFG or the DLSSG output only; any other output switches to XeFG below.\n'),
        (6679, 6681, b'        state.activeFgOutput == FGOutput::FSRFG && !FfxApiProxy::IsFGReady() && !ffxInitTried)\n'),
        (6724, 6725, b'        { FGOutput::AmdMfg, "AMD MFG (2x-6x)", "RX 9000 / DX12 / Windows 11. Requires in-game upscaling. Home for multiplier. Experimental." },\n'),
        (6766, 6767, b'    // D3D9 presents generated frames through its XeFG presenter only\n'),
        (6771, 6790, b'    const bool nativeDx12 = state.swapchainApi == API::DX12 && !primaryGpu.d3d12IsVkd3dProton &&\n                            state.swapchainInteropApi == SwapchainInteropApi::None;\n    const bool amdInput = config->FGInput.value_or_default() == FGInput::Upscaler && !finalImageOptiFg;\n    amdMfg.set_disabled(!LemmyAmd22::Eligible(LemmyAmd22::NativeWindows11(state.isRunningOnLinux), nativeDx12, amdInput,\n                                              primaryGpu.vendorId, primaryGpu.deviceId),\n                        "AMD MFG requires Windows 11, RX 9000 and native DX12");\n    amdMfg.set_disabled(!amdInput, "Select Upscaler as input and turn off final-image NR");\n'),
        (6806, 6808, b'        const std::string xefgOnly = "With NR without upscaling, OptiFG runs on XeFG or DLSSG only";\n'),
        (6822, 6824, b''),
        (7015, 7018, b''),
        (7019, 7034, b'            configFgOutput = FGOutput::FSRFG;\n        if (state.amdMfgRequested22 || state.activeFgOutput == FGOutput::XeFG)\n'),
        (7037, 7042, b'            const bool needsUpscaler = state.activeFgInput == FGInput::Upscaler && !finalImageOptiFg;\n'),
        (7043, 7046, b'                state.amdMfgRequested22, config->IsFGEnabled(), needsUpscaler && !state.currentFeature,\n                state.FGSwapchainExists(), state.amdMfgBound22.load(),\n                current && current->IsActive() && (!state.amdMfgRequested22 || state.amdMfgReady22.load()),\n'),
        (7053, 7057, b'                ImGui::TextDisabled("%s", MenuLocale::Text("Waiting for the in-game upscaler."));\n'),
        (7062, 7066, b'                ImGui::TextDisabled("%s", MenuLocale::Text("AMD MFG unavailable. Standard FSR FG selected."));\n'),
        (7074, 7074, b'                if (state.amdMfgRequested22)\n                    ImGui::TextUnformatted(MenuLocale::Text("AMD MFG | Home for 2x-6x or dynamic DFG"));\n'),
        (7076, 7082, b''),
        (7083, 7086, b'        state.fgSettingsChanged = wantAmd != state.amdMfgRequested22 || state.activeFgOutput != configFgOutput ||\n                                  state.openFgActive != configOpenFg || state.activeFgInput != configFgInput ||\n                                  configNvngxChanged;\n'),
        (7651, 7653, b'    if (ScopedCard::Shows("fg_fsrfg") && state.activeFgOutput == FGOutput::FSRFG &&\n        state.activeFgInput != FGInput::NoFG && state.FGSwapchainExists())\n'),
        (7689, 7690, b'                RenderFGModeSlider(ctx, "Frame Gen##fsrfg", state.amdMfgBound22.load() ? 0 : 1, nullptr);\n'),
        (8540, 8541, b'        state.activeFgInput == FGInput::Upscaler)\n'),
        (8545, 8546, b'            ((state.activeFgOutput == FGOutput::FSRFG && FfxApiProxy::IsFGReady()) ||\n'),
    )),
    'lemmylevni/Kur.ps1': ('a16a9b40f209e5521e16e6ea8a7c33fd22cd3c0a', '482f6203f5e8184bed162452930beaa0f2d6bc4a', (
        (2, 3, b'  Lemmylevni 2.2 \xe2\x80\x94 tek kurulum ve bak\xc4\xb1m men\xc3\xbcs\xc3\xbc.\n'),
        (20, 21, b"    [ValidateSet('dxgi.dll','winmm.dll','d3d12.dll','winhttp.dll','wininet.dll','dbghelp.dll')]\n"),
        (22, 23, b"    [ValidateSet('', 'AmdMfg', 'XeFG')]\n"),
        (116, 118, b'# The x64 worker copies the entire dependency directory even when FG is disabled.\n# Check both private DLLs before any writes. Keep the stock FSR files separate.\n'),
        (137, 146, b''),
        (163, 168, b'    $bas = -1\n'),
        (169, 187, b"        if ($satirlar[$i] -match ('^\\s*\\[' + [regex]::Escape($bolum) + '\\]\\s*(?:[;#].*)?$')) { $bas = $i; break }\n"),
        (188, 189, b'    if ($bas -lt 0) {\n'),
        (191, 195, b'        foreach ($k in $ayarlar.Keys) { $satirlar.Add("$k=$($ayarlar[$k])") }\n    } else {\n        $son = $bas + 1\n        while ($son -lt $satirlar.Count -and $satirlar[$son] -notmatch \'^\\s*\\[\') { ++$son }\n        foreach ($k in $ayarlar.Keys) {\n            $bulundu = $false\n            for ($i = $bas + 1; $i -lt $son; ++$i) {\n                if ($satirlar[$i] -match (\'^\\s*\' + [regex]::Escape($k) + \'\\s*=\')) {\n                    $satirlar[$i] = "$k=$($ayarlar[$k])"; $bulundu = $true; break\n                }\n            }\n            if (-not $bulundu) { $satirlar.Insert($son, "$k=$($ayarlar[$k])"); ++$son }\n        }\n'),
        (201, 202, b''),
        (203, 207, b"        if ($s -match '^\\s*\\[([^\\]]+)\\]\\s*(?:[;#].*)?$') { $icinde = ($Matches[1] -eq $bolum); continue }\n        if ($icinde -and $s -match ('^\\s*' + [regex]::Escape($anahtar) + '\\s*=\\s*(.*)$')) { return $Matches[1].Trim() }\n"),
        (208, 230, b'    return $null\n'),
        (238, 239, b"Yaz 'Lemmylevni 2.2' 'Cyan'\n"),
        (336, 348, b"if ($makine -eq 0x8664) {\n    AmdPaketDogrula\n    if (-not $KareUretimi -and -not $Sessiz) {\n        $secenekler = @('Mevcut ayar\xc4\xb1 veya paket varsay\xc4\xb1lan\xc4\xb1n\xc4\xb1 koru', 'XeFG')\n        $yapi = Get-ItemPropertyValue -LiteralPath 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion' -Name CurrentBuildNumber -ErrorAction SilentlyContinue\n        if ([int]$yapi -ge 22000) {\n            $secenekler += 'AMD MFG (deneysel, RX 9000, Windows 11, do\xc4\x9frudan DX12 ve oyun i\xc3\xa7i y\xc3\xbckseltici gerekir)'\n"),
        (349, 351, b"        $n = Sec 'Kare \xc3\xbcretimi' $secenekler\n        $KareUretimi = @('', 'XeFG', 'AmdMfg')[$n - 1]\n"),
        (352, 354, b"} elseif ($KareUretimi) {\n    Hata 'Kare \xc3\xbcretimi se\xc3\xa7imi yaln\xc4\xb1zca 64 bit oyunlar i\xc3\xa7indir. 32 bit k\xc3\xb6pr\xc3\xbc kendi XeFG ayar\xc4\xb1n\xc4\xb1 kullan\xc4\xb1r.'\n"),
        (391, 391, b"        if ($ic -match '^AmdMfg[\\\\/]') { return }  # No private native DX12 provider in the x86 host.\n"),
        (453, 454, b"        $adlar = @('dxgi.dll', 'winmm.dll', 'd3d12.dll', 'winhttp.dll', 'wininet.dll', 'dbghelp.dll')\n"),
        (465, 466, b"        $n = Sec '64 bit ba\xc4\x9flant\xc4\xb1 dosyas\xc4\xb1 (Enter ile \xc3\xb6nerileni kullan\xc4\xb1n)' $adlar $varsayilan\n"),
        (485, 486, b"        if ($KareUretimi) {\n            $cikis = if ($KareUretimi -eq 'AmdMfg') { 'AmdMfg' } else { 'XeFG' }\n            IniYaz $ayarDosyasi 'FrameGen' ([ordered]@{ Enabled = 'true'; FGInput = 'upscaler'; FGOutput = $cikis })\n            if ($cikis -eq 'AmdMfg') {\n                IniYaz $ayarDosyasi 'DlssNr' ([ordered]@{ PresentWithoutUpscaler = 'false'; RunBeforeSR = 'true' })\n            }\n        }\n"),
        (518, 519, b"    if ($KareUretimi -eq 'AmdMfg') { Yaz 'AMD MFG se\xc3\xa7ildi. Oyunda y\xc3\xbckselticiyi a\xc3\xa7\xc4\xb1n. \xc3\x87arpan men\xc3\xbcs\xc3\xbc i\xc3\xa7in Home tu\xc5\x9funa bas\xc4\xb1n.' 'Green' }\n"),
        (579, 584, b'foreach ($hedef in @($kayit, $mevcutProxy, "$oyun\\$h\\OptiScalerDx9Host.exe", "$oyun\\$h\\OptiScaler.dll",\n                      "$oyun\\$h\\MochizukiNrRuntime.dll", "$oyun\\$h\\OptiScaler.ini")) { Yazilabilir $hedef }\n'),
        (613, 620, b"    IniYaz $ini 'DlssNr' ([ordered]@{ Enabled = 'true'; PresentWithoutUpscaler = 'true' })\n    $geriAl.Peek().Ozet = Sha256 $ini\n    IniYaz $ini 'FrameGen' ([ordered]@{ Enabled = 'true'; FGInput = 'upscaler'; FGOutput = 'xefg' })\n    $geriAl.Peek().Ozet = Sha256 $ini\n    Yaz 'Yeni OptiScaler.ini: NR \xc3\xb6l\xc3\xa7eklemesiz yolda a\xc3\xa7\xc4\xb1k, kare \xc3\xbcretimi XeFG.' 'Green'\n} else {\n"),
        (621, 635, b"    Yaz 'Mevcut OptiScaler64\\OptiScaler.ini korundu.' 'Green'\n"),
        (636, 636, b"$secim = MotorSec $(if (-not $yeniIni) { IniOku $ini 'DlssNr' 'NrBackend' })\nIniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim })\n\nif ($yeniIni) { $geriAl.Peek().Ozet = Sha256 $ini }\nelse { $geriAl.Push(@{ Hedef=$ini; Ozet=(Sha256 $ini); Ini=$oncekiIni }) }\n"),
        (643, 644, b'$icerik = @("# Lemmylevni 2.2 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { \'yeni\' } else { \'korundu\' })") +\n'),
        (654, 656, b"Yaz 'Oyunda men\xc3\xbc: Insert. G\xc3\xbcnl\xc3\xbckler: OptiScaler64\\OptiScaler.log, dx9-host.log.'\n"),
    )),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp': ('7e9bf2971fe27a3c0af5630e56df24ac29ca864b', 'db7824153ceef023d33fe54c0bcb15f448de9f2a', (
        (336, 356, b''),
        (359, 369, b''),
        (376, 380, b''),
        (388, 394, b'    auto& state = State::Instance();\n'),
        (399, 400, b'    _reprojectionActive = config->FGReprojectionEnabled.value_or_default() && HasReprojection();\n'),
        (491, 492, b'    fgConfig.allowAsyncWorkloads = config->FGAsync.value_or_default();\n'),
        (493, 500, b'    // if (state.activeFgInput != FGInput::Upscaler)\n'),
        (606, 611, b''),
        (682, 695, b''),
        (746, 748, b'        if (retCode == FFX_API_RETURN_OK)\n'),
        (749, 749, b'            _fgCommandList[fIndex]->Close();\n'),
        (751, 756, b''),
        (757, 760, b''),
        (960, 963, b'    const int fIndex = params->frameID % BUFFER_COUNT;\n'),
        (968, 999, b''),
        (1277, 1282, b''),
        (1285, 1286, b'    LOG_DEBUG("D3D12_Dispatch result: {}, fIndex: {}", (UINT) dispatchResult, fIndex);\n'),
        (1312, 1315, b'    _frameCount = 1;\n'),
        (1332, 1334, b''),
        (1368, 1372, b''),
        (1398, 1400, b''),
        (1422, 1425, b''),
        (1452, 1454, b''),
        (1527, 1534, b''),
        (1545, 1547, b''),
        (1634, 1635, b'        State::Instance().currentSwapchain->GetDesc(&desc) == S_OK)\n'),
        (1754, 1760, b''),
        (1833, 1834, b'    if (!FfxApiProxy::IsFGReady())\n'),
        (1836, 1839, b'    // If needed hooks are missing or XeFG proxy is not inited or FG swapchain is not created\n    if (!FfxApiProxy::IsFGReady() || State::Instance().currentFGSwapchain == nullptr)\n'),
        (1845, 1856, b''),
        (1876, 1883, b''),
        (1893, 1894, b'        else if (State::Instance().fgChanged)\n'),
        (1901, 1902, b'            if (State::Instance().scChanged)\n'),
        (1972, 1973, b''),
        (2058, 2060, b'    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&\n'),
        (2320, 2323, b'    auto fIndex = GetIndexWillBeDispatched();\n'),
        (2399, 2403, b'    return Dispatch();\n'),
    )),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.h': ('25e3190a78eac77df47f16142f7ad897578ecd58', '20def412f7fce95bf7a92bc197ea4c4bbe63cdbf', (
        (18, 70, b''),
        (132, 134, b''),
    )),
    'OptiScaler/hooks/FG_Hooks.cpp': ('308b8dc595647723a7783f3531f10994b6c8a093', 'b8c3874cb406a91cbb4382702d3ef7c23d2c9e63', (
        (27, 32, b''),
        (99, 100, b'    if (State::Instance().activeFgOutput == FGOutput::FSRFG)\n'),
        (166, 181, b''),
        (214, 217, b''),
        (318, 321, b''),
        (1419, 1422, b''),
    )),
    'OptiScaler/with_dx12/dx9_with_dx12.cpp': ('c150afb4f6272890e26cbc61f8b2c6ced73b3730', 'f98dfd88041b20cd0afd1b2974be1ca155bd2cff', (
        (12, 15, b''),
        (42, 44, b'           state.activeFgOutput == FGOutput::XeFG;\n'),
        (69, 82, b"// The XeFG guides come from the network's optical flow, so frame generation runs while NR does. This follows the\n// D3D11 route's feed (dx11_with_dx12_sc.cpp) and also turns generation off while NR is off.\n"),
        (83, 84, b'                         const AmdPresentExperimental::Guides& guides, double renderMs)\n'),
        (85, 87, b'    auto fg = State::Instance().currentFG;\n'),
        (88, 99, b'    if (fg == nullptr)\n'),
        (198, 202, b''),
        (371, 380, b''),
        (388, 400, b''),
        (684, 685, b'    void ReleasePresenter(bool again)\n'),
        (689, 690, b'            return;\n'),
        (691, 709, b'        LOG_INFO("D3D9 bridge: releasing the XeFG presenter{}",\n'),
        (717, 718, b'        auto fg = State::Instance().currentFG;\n'),
        (719, 720, b'        if (fg != nullptr)\n'),
        (724, 726, b''),
        (730, 739, b'            fg->ReleaseSwapchain(window);\n'),
        (740, 745, b'        State::Instance().swapchainInteropApi = SwapchainInteropApi::None;\n'),
        (776, 778, b"        // OptiScaler's factory hooks build the XeFG swapchain for a D3D12 queue, as for a D3D12 game. Without an FG\n        // input they build a plain one, which a window that had a presenter still needs to show frames.\n"),
        (780, 784, b'        const bool xefg =\n            created != nullptr && static_cast<IDXGISwapChain*>(created.Get()) == State::Instance().currentFGSwapchain;\n'),
        (785, 787, b'        if (FAILED(result) || created == nullptr || (!xefg && window != flipWindow) || FAILED(created.As(&swap)))\n'),
        (788, 791, b'            LOG_ERROR("D3D9 bridge: no XeFG swapchain ({:X}); NR continues on the D3D9 device", (UINT) result);\n'),
        (800, 804, b'        plainSwap = !xefg;\n'),
        (807, 811, b'        LOG_INFO("D3D9 bridge: {} presenter {:X} on window {:X}, {}x{}, tearing {}", xefg ? "XeFG" : "DXGI",\n'),
        (819, 820, b''),
        (847, 850, b'            Wait();\n            // XeFG adds flags of its own to the swapchain; keep them.\n'),
        (851, 854, b'            swap->GetDesc1(&current);\n'),
        (859, 861, b'            LOG_INFO("D3D9 bridge: XeFG presenter {}x{} -> {}x{}: {:X}", swapWidth, swapHeight, width, height,\n                     (UINT) resized);\n'),
        (864, 865, b''),
        (887, 900, b'        const bool ready =\n            NrWanted() && AmdPresentExperimental::Render(swap.Get(), queue12, Util::DllPath().parent_path(),\n                                                         NrSettings(), &guides, true, false, terminal);\n        const double renderMs =\n            presentReturned > 0 ? std::clamp(Util::MillisecondsNow() - presentReturned, 1.0, 100.0) : 0.0;\n        FeedFrameGeneration(device12, width, height, ready, guides, renderMs);\n'),
        (917, 918, b'    void Follow(IDirect3DDevice9* device, HWND target)\n'),
        (921, 923, b'        if (target != window && swap != nullptr)\n            ReleasePresenter(true);\n'),
        (930, 931, b''),
        (961, 967, b'        const bool queried = swap != nullptr && fg != nullptr && fg->SwapchainContext() != nullptr &&\n                             XeFGProxy::GetLastPresentStatus() != nullptr &&\n                             XeFGProxy::GetLastPresentStatus()((xefg_swapchain_handle_t) fg->SwapchainContext(),\n                                                               &status) == XEFG_SWAPCHAIN_RESULT_SUCCESS;\n        LOG_INFO("D3D9 bridge frame {}: {}, NR {} at scale {:.2f}, FG {}, XeFG last present {} frames; average ms "\n'),
        (971, 972, b''),
        (973, 978, b'                 NrWanted(), scale, generating, queried ? status.framesPresented : 0, spentCapture / timed,\n                 spentNeural / timed, spentBack / timed, spentMenu / timed, spentPresent / timed,\n'),
        (1023, 1025, b'            Follow(device, target);\n'),
        (1041, 1043, b'        if (swap != nullptr && !presentable)\n            ReleasePresenter(true);\n'),
        (1046, 1047, b'            LOG_WARN("D3D9 bridge: XeFG needs a windowed or borderless D3D9 device without D3DSWAPEFFECT_FLIPEX");\n'),
        (1088, 1090, b'        // The XeFG swapchain leaves the window before D3D9 takes it for exclusive fullscreen.\n'),
    )),
    'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp': ('9fa5bd67b6e5085841cee6b85ed7a6b69ed5f500', '87eec96fb04908cca926ef57e9c4d25e9e25085f', (
        (18, 19, b''),
        (154, 156, b''),
        (509, 511, b''),
        (565, 570, b'    if (fgHookedPresenter && (State::Instance().activeFgOutput == FGOutput::XeFG || dlssg || openFg) &&\n        !State::Instance().currentFeature && AmdPresentExperimental::IsTarget() &&\n        DlssNr::Backend::PresentRuntimeSupported())\n'),
        (679, 681, b''),
    )),
    'OptiScaler/menu/menu_overlay_dx.cpp': ('b1f448fe406cc63fa80f2239d5a28551dc239e40', '9497c3e693abd42b5b0c44817c71b2210db8bb03', (
        (4, 5, b''),
        (783, 785, b''),
        (1066, 1074, b''),
    )),
    'OptiScaler/dlssnr/AmdMfg22.inl': ('9d040f3b379a80c82cde33c4c6385544c8d40595', '7287afab280daa54fbcdb62721693e8b7635c814', (
        (20, 21, b'void FSRFG_Dx12::BindAmdMfg22(IDXGIFactory* factory, ID3D12CommandQueue* queue)\n'),
        (22, 30, b'    auto& state = State::Instance();\n    if (!state.amdMfgRequested22 || _swapChainContext || _fgContext)\n        return;\n    _amd22 = nullptr;\n    state.amdMfgReady22.store(false);\n    _amdBatch22.store(nullptr);\n    state.amdMfgBound22.store(false);\n'),
        (31, 33, b'        state.activeFgInput != FGInput::Upscaler || state.swapchainInteropApi != SwapchainInteropApi::None)\n    {\n        LOG_WARN("AMD MFG requires native DX12 and upscaler input, keeping stock FSR FG");\n        return;\n    }\n'),
        (44, 47, b'        !LemmyAmd22::Eligible(LemmyAmd22::NativeWindows11(state.isRunningOnLinux),\n                              state.swapchainInteropApi == SwapchainInteropApi::None,\n                              state.activeFgInput == FGInput::Upscaler, desc.VendorId, desc.DeviceId))\n'),
        (48, 49, b'        LOG_WARN("AMD MFG unavailable for this OS/adapter, keeping stock FSR FG");\n        return;\n'),
        (68, 70, b'            proc(dll, "LemmyAmdMultiplier22") && ready() == 22)\n'),
        (90, 91, b'                _amd22 = &dedicated;\n                _version = feature_version { 4, 0, 2 };\n                _amdBatch22.store(reinterpret_cast<unsigned (*)()>(\n                    KernelBaseProxy::GetProcAddress_()(dedicated.dll, "LemmyAmdMultiplier22")));\n                state.amdMfgBound22.store(true);\n                LOG_INFO("AMD MFG 2.2: private FSR 4.0.2 provider, native RDNA 4, Home for 2x-6x / DFG");\n                return;\n'),
        (94, 95, b'    LOG_WARN("AMD MFG unavailable: missing private module or ML provider, keeping stock FSR FG");\n'),
        (96, 139, b''),
    )),
    'OptiScaler/dlssnr/AmdMfgPolicy22.h': ('3367628bd6cc367fe37212e9b848f945bd6638e9', 'e335ed3ad32e10e5c375925b7a9746b9b926a91b', (
        (25, 29, b'inline bool Eligible(bool nativeWindows11, bool nativeDx12, bool upscalerInput, unsigned vendor, unsigned device)\n'),
        (30, 32, b'    return !creatingDx11Bridge && nativeWindows11 && nativeDx12 && upscalerInput && vendor == 0x1002 &&\n           device >= 0x7550 && device <= 0x759f;\n'),
    )),
}
for file, (before, after, edits) in REVIEW221.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected 2.2 parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

# Reviewed 2.2.2 additions are undone before all older comparisons.
REVIEW222 = {
    'OptiScaler/Config.cpp': ('055ab7a3817ad068a51ba05312623a39a4bbe89e', 'b1804767cf3bc10bbcbf360aff65b5da101320de', (
        (1414, 1420, b'        ini.SetValue("FrameGen", "Enabled", GetBoolValue(Instance()->FGEnabled.value_for_config()).c_str());\n'),
        (1469, 1471, b''),
    )),
    'OptiScaler/State.h': ('81dd6fca42882c5040fc26272dfd4481914f81a4', 'e6ee71e76725c597ca8724119161443326cd8594', (
        (221, 223, b''),
    )),
    'OptiScaler/dlssnr/AmdMfg22.inl': ('7287afab280daa54fbcdb62721693e8b7635c814', 'ba5404d575c6c1b358c06eb0e2282163a19192f6', (
        (1, 2, b''),
        (23, 51, b''),
        (165, 166, b''),
        (167, 168, b'    LOG_INFO("AMD MFG 2.2.1: FSR 4.0.2, input {}, OptiScaler controls", state.amdFinal221 ? "final image" : "upscaler");\n'),
    )),
    'OptiScaler/dlssnr/amd/PresentExperimental.h': ('dd4d6795a06c5b7fa4dd8af55d13c6df2ce6e37f', 'aeb7cf47d82b66fdba2844ef2085ede75cbf0793', (
        (16, 17, b''),
        (183, 184, b''),
        (416, 419, b''),
        (868, 870, b"    // F5 made ready on first use. false: FidelityFX makes this frame's guides (F5 not asked for, or it failed).\n    bool F5Ready()\n"),
        (875, 891, b'            f5 = std::make_unique<F5Flow>();\n            if (f5->Init(device.Get()))\n'),
        (906, 916, b'        usedF5 = F5Ready();\n'),
        (926, 930, b"        // 2.1.14: motion arrives in COMMON, uncleared. F5 gets a cleared buffer as before; FidelityFX Optical Flow's\n        // densify writes every pixel of it once the flow is valid (tests/present214_warp.cpp), and any other frame\n        // clears it afterwards, so frame generation receives the same guide.\n        bool motionCleared = false;\n"),
        (932, 932, b'            ClearGuide(0, D3D12_RESOURCE_STATE_COMMON);\n            motionCleared = true;\n'),
        (939, 946, b''),
        (956, 956, b'        else\n            Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_COMMON,\n                       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);\n'),
        (957, 958, b'        if (!flowValid && !motionCleared)\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('c1be317fb65b97810706b081f949c8b067b5af4a', 'b495b79ae1f508e0f71b7bfa28bf9fd998aebd7f', (
        (549, 550, b''),
        (933, 933, b'        lastReuseGrid = {};\n        haveJitter = false;\n'),
        (935, 936, b'        if (session && api->table.ResetHistory)\n            api->table.ResetHistory(session);\n'),
        (1166, 1168, b''),
        (1406, 1407, b''),
        (1781, 1782, b'    if (session && api && api->table.ResetHistory)\n'),
        (1784, 1785, b''),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.h': ('5a7b78208dfdb0cc8c3702433bc63112b407e666', '9cf2f83c00c27380754d64bb8d9b6948efe23064', (
        (60, 62, b''),
    )),
    'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp': ('4706ab4cb924dd979a4254a93998562daca51269', 'e3cf3e80bd3708982cf5dd6ccba23e1cc8079e04', (
        (2451, 2460, b''),
        (2918, 2920, b''),
        (2921, 2922, b'            if (failedProducer.queue)\n'),
        (2924, 2926, b'                queues.list.push_back(p.queue);\n'),
        (5626, 5627, b'            VkResult r = vkWaitForFences(vk.device, 1, &fallbackDone[k], VK_TRUE, kSlotWaitNs);\n'),
        (6009, 6010, b'            const VkResult waited = call == hooks.slotTimeoutAt\n                                        ? VK_TIMEOUT\n                                        : vkWaitForFences(vk.device, 1, &done[slot], VK_TRUE, kSlotWaitNs);\n'),
    )),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp': ('db7824153ceef023d33fe54c0bcb15f448de9f2a', '1f62e06b6a1f15c5a1f2a322476fd3dd92ec0d4a', (
        (1400, 1402, b''),
        (1456, 1458, b''),
        (1508, 1510, b''),
        (2326, 2328, b''),
    )),
    'OptiScaler/hooks/FG_Hooks.cpp': ('b8c3874cb406a91cbb4382702d3ef7c23d2c9e63', '9ab55ad36b328b0e387b783c11644600ae6e8cfc', (
        (102, 105, b'        if (!FfxApiProxy::IsFGReady())\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('a959b0fffc2a64bbd6382e160dfdc17517e78e5d', '08cd9e557bd35e33e23487ba3c3a5d8e37f07738', (
        (1348, 1349, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('b7fda3dd7fcd85be36cfe634f0e03e1720265278', 'ae5a9e0cc5b0a3229decb2ac21ebadac53ab031f', (
        (1347, 1348, b''),
    )),
    'OptiScaler/menu/menu_common.cpp': ('80f882e2e2f8284da0f36412ee380cca31b436aa', '0d6bc4b464d98b9b4b76de63bc23882567f6db7f', (
        (6679, 6680, b'        state.activeFgOutput == FGOutput::FSRFG && !state.amdFinal221 && !state.amdMfgBound22.load() &&\n'),
        (6784, 6791, b'    amdMfg.set_disabled(!amdInput, "Select Upscaler, or None with final-image NR.");\n'),
        (6860, 6862, b''),
        (6944, 6956, b'            PopulateCombo("FG Input", config->FGInput, inputOptions);\n'),
        (6969, 6970, b''),
        (6971, 6974, b''),
        (7048, 7051, b''),
        (7059, 7060, b'        if (activeAmd || state.activeFgOutput == FGOutput::XeFG)\n'),
        (7119, 7122, b''),
        (7641, 7648, b'        if (config->IsFGEnabled())\n'),
        (7674, 7676, b''),
    )),
    'OptiScaler/resource.h': ('5edb15a3ba78bd37807de2a5aedcd0059312ea03', 'a54849238d49ebda2cda8fff6009abbe9902265f', (
        (32, 33, b'#define VER_LEMMYLEVNI_VERSION "2.2.1"\n'),
        (34, 35, b'#define VER_FORK_TAG "-opennr+lemmylevni-2.2.1"\n'),
    )),
    'lemmylevni/Kur.ps1': ('482f6203f5e8184bed162452930beaa0f2d6bc4a', '10ac624f554252862d22fb3ffe1b3019caf87749', (
        (2, 3, b'  Lemmylevni 2.2.1 \xe2\x80\x94 tek kurulum ve bak\xc4\xb1m men\xc3\xbcs\xc3\xbc.\n'),
        (141, 142, b"            foreach ($api in @('LemmyAmdGet221', 'LemmyAmdSet221', 'LemmyAmdReady22', 'LemmyAmdMultiplier22',\n"),
        (238, 239, b"Yaz 'Lemmylevni 2.2.1' 'Cyan'\n"),
        (643, 644, b'$icerik = @("# Lemmylevni 2.2.1 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { \'yeni\' } else { \'korundu\' })") +\n'),
    )),
}
for file, (before, after, edits) in REVIEW222.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected 2.2.1 parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

def reverse(path, data):
    for layer in (REVIEW222, REVIEW221, REVIEW22, FINAL_217, EARLY_217):
        if path in layer:
            data = undo(path, data, layer[path])
    return data


def undo(path, data, change):
    before, reviewed, spans = change
    if oid(data) != reviewed:
        raise ValueError("Unreviewed 2.1.17 update " + path)
    lines = data.splitlines(True)
    boundary = len(lines)
    for first, end, original in reversed(spans):
        if not 0 <= first <= end <= boundary:
            raise ValueError("Invalid reverse span " + path)
        lines[first:end] = [original]
        boundary = first
    restored = b"".join(lines)
    if oid(restored) != before:
        raise ValueError("Reverse patch did not restore the pinned blob " + path)
    return restored


def worktree_oid(root, path, current):
    if path not in REVIEW:
        return current
    if current != REVIEW[path][1]:
        raise ValueError("Unreviewed worktree blob " + path)
    return oid(reverse(path, (root / path).read_bytes().replace(b"\r\n", b"\n")))


def git(*args, env=None, data=None):
    return subprocess.check_output(["git", *args], input=data, env=env)


def head(path):
    mode, kind, blob = git("ls-tree", "HEAD", "--", path).split(b"\t", 1)[0].split()
    if mode != b"100644" or kind != b"blob":
        raise ValueError("Unexpected source mode/type " + path)
    return reverse(path, git("cat-file", "blob", blob))


def restored_tree():
    # Keep HEAD and the real index untouched. Prior blobs can be absent on shallow runners.
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / 'index'))
        git("read-tree", "HEAD", env=env)
        for path in REVIEW:
            data = head(path)
            old = git("hash-object", "-w", "--stdin", env=env, data=data).strip().decode()
            if old != REVIEW[path][0]:
                raise ValueError("Restored object mismatch " + path)
            git("update-index", "--cacheinfo", "100644", old, path, env=env)
        return git("write-tree", env=env).strip().decode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--restore-tree", action="store_true")
    action.add_argument("--restore-oid", choices=REVIEW)
    args = parser.parse_args()
    print(restored_tree() if args.restore_tree else oid(head(args.restore_oid)))
