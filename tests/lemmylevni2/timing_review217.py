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

def reverse(path, data):
    for layer in (REVIEW22, FINAL_217, EARLY_217):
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
