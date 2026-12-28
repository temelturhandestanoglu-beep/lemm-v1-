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


# Host-only opt-in. Reconstruct its exact input first, including the original 2.1.17 backend blob.
REVIEW_EXTRAPOLATION = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('533b87655f62f3fa9277d789d6d0e0ae448f200a', '3f364462802d1e30ef010fe763745264dcf62c02', (
        (205, 206, b'        ImGui::TextWrapped("Disable Frame Reuse or use a forward mode. Split requires one real pass or Fast 2 Pass.");\n'),
        (392, 393, b'        ImGui::TextWrapped("Fast 2 Pass suspends Frame Reuse. Its settings are retained.");\n'),
        (403, 409, b'        ImGui::TextDisabled("Last NR path: real passes");\n'),
        (446, 446, b'        { "MochizukiRenoPassesMode", "Real passes\\0Fast 2 Pass\\0" },\n'),
        (473, 491, b''),
        (495, 497, b''),
        (500, 502, b''),
        (508, 508, b'            if (key == "MochizukiRenoPassesMode")\n                return true;\n'),
        (535, 540, b'        HelpMarker(help);                                                                                              \\\n'),
        (862, 863, b'    int mode = int(std::min(config->MochizukiRenoPassesMode.value_or_default(), 1u));\n    if (ImGui::Combo("Passes mode", &mode, "Real passes\\0Fast 2 Pass\\0"))\n        config->MochizukiRenoPassesMode = uint32_t(mode);\n    HelpMarker("Real passes run the model in sequence. Fast 2 Pass alternates two stages, refreshing both on reset.");\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('31e47fa8ca297fff50f9eb4d07f3e0829510cd66', '61f9f188ad7c46841f24d75a2498027c6c7f5b68', (
        (148, 149, b''),
        (150, 151, b''),
        (162, 169, b''),
    )),
    'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc': ('ac4312d07b39ec628a9962b732b9108c0ec209d4', 'a0492cb1467ab64a028dbf1b63246d13c1575c17', (
        (166, 172, b'      "Real passes run the model in sequence. Fast 2 Pass alternates two stages, refreshing both on reset.")\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('1b3279dad6dbb3406980a6478aedc0c13ac3f4c8', '755f2e8fd0be0cbccb03b6afa4cd0b7a167cdb0c', (
        (210, 211, b''),
        (408, 409, b'"Disable Frame Reuse or use a forward mode. Split requires one real pass or Fast 2 Pass.",\n'),
        (620, 621, b'"Fast 2 Pass",\n"Fast 2 Pass suspends Frame Reuse. Its settings are retained.",\n'),
        (1230, 1231, b'"Real passes run the model in sequence. Fast 2 Pass alternates two stages, refreshing both on reset.",\n'),
        (1353, 1354, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('1386fa3b8cdcf9e033f0f5e9775364fd17af6504', 'cedbe2db7e3e54fd7b9048c41ca39b099e166bfc', (
        (209, 210, b''),
        (407, 408, b'{ "Disable Frame Reuse or use a forward mode. Split requires one real pass or Fast 2 Pass.", "Kare yeniden kullan\xc4\xb1m\xc4\xb1n\xc4\xb1 kapat\xc4\xb1n veya ileri y\xc3\xb6nl\xc3\xbc bir mod se\xc3\xa7in. B\xc3\xb6l\xc3\xbcnm\xc3\xbc\xc5\x9f mod tek ger\xc3\xa7ek ge\xc3\xa7i\xc5\x9f ya da H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f gerektirir." },\n'),
        (619, 619, b'{ "Fast 2 Pass", "H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f" },\n{ "Fast 2 Pass suspends Frame Reuse. Its settings are retained.", "H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f s\xc4\xb1ras\xc4\xb1nda kare yeniden kullan\xc4\xb1m\xc4\xb1 durur. Ayarlar\xc4\xb1 korunur." },\n'),
        (1228, 1229, b'{ "Real passes run the model in sequence. Fast 2 Pass alternates two stages, refreshing both on reset.", "Ger\xc3\xa7ek ge\xc3\xa7i\xc5\x9flerde model her sonucu s\xc4\xb1rayla i\xc5\x9fler. H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f iki a\xc5\x9famay\xc4\xb1 d\xc3\xb6n\xc3\xbc\xc5\x9f\xc3\xbcml\xc3\xbc \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1r\xc4\xb1r ve ge\xc3\xa7mi\xc5\x9f s\xc4\xb1f\xc4\xb1rland\xc4\xb1\xc4\x9f\xc4\xb1nda ikisini de yeniler." },\n'),
        (1351, 1352, b''),
    )),
    'OptiScaler/menu/i18n/tr_runtime.inl': ('d5cda20984dcce71204266b835c40c61d603bed8', '14a03887ff896f9c2fec41646855f2e06b10c913', (
        (38, 39, b''),
        (168, 169, b''),
    )),
}
for file, (before, after, edits) in REVIEW_EXTRAPOLATION.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected Fast parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

# 2.1.17 Sade test: the picker's fourth choice, its key, its control and its texts, on top of the published source.
REVIEW_SADE = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('3f364462802d1e30ef010fe763745264dcf62c02', 'ef6e5122ab79e6ee444f050de40e38bf13f2958d', (
        (425, 428, b''),
        (476, 477, b'// The picker has three choices. The 2.1.17 runtime still receives only Real or Fast.\n'),
        (481, 485, b'    int mode = fast ? (extrapolate ? 2 : 1) : 0;\n    if (ImGui::Combo("Passes mode", &mode, "Real passes\\0Shared Fast 2 Pass\\0Fast extrapolation\\0"))\n'),
        (488, 490, b''),
        (494, 495, b'               "single pass.");\n'),
        (507, 510, b'        if (key == "MochizukiRenoPassesMode" || key == "MochizukiRenoFastUseExtrapolation")\n            return false; // Both settings belong to the single pass-mode picker.\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('61f9f188ad7c46841f24d75a2498027c6c7f5b68', '6639fa92a242a1f6b04bfd01244c17a3861bd749', (
        (168, 169, b''),
        (172, 173, b''),
        (174, 176, b''),
        (326, 327, b'                 "fast={} strength={:.2f} (#{})",\n'),
        (329, 330, b'                 c.pass[1].used, c.reno_passes_mode, c.reno_fast_strength, n);\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc': ('a0492cb1467ab64a028dbf1b63246d13c1575c17', '4a47216303b45a1d4089b7ee8d1d9770c35be823', (
        (166, 171, b'      "Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass.")\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('755f2e8fd0be0cbccb03b6afa4cd0b7a167cdb0c', 'de0f5060016f2e58717c7053104b9bee4513c550', (
        (851, 852, b''),
        (1149, 1150, b''),
        (1232, 1233, b'"Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass.",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('cedbe2db7e3e54fd7b9048c41ca39b099e166bfc', '9bc89ca2a8b502c8da291625a230b4ec36860ced', (
        (209, 210, b'{ "Both fast modes pause Frame Reuse and keep its settings.", "Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f ve Ekstrapolasyon s\xc4\xb1ras\xc4\xb1nda kare yeniden kullan\xc4\xb1m\xc4\xb1 durur. Ayarlar\xc4\xb1 korunur." },\n'),
        (849, 850, b''),
        (1147, 1148, b''),
        (1230, 1231, b'{ "Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass.", "Ger\xc3\xa7ek ge\xc3\xa7i\xc5\x9fler modeli art arda \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1r\xc4\xb1r. Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f iki a\xc5\x9famay\xc4\xb1 d\xc3\xb6n\xc3\xbc\xc5\x9f\xc3\xbcml\xc3\xbc yeniler. Ekstrapolasyon tek ge\xc3\xa7i\xc5\x9fin etkisini art\xc4\xb1r\xc4\xb1r." },\n'),
    )),
    'OptiScaler/menu/i18n/tr_runtime.inl': ('14a03887ff896f9c2fec41646855f2e06b10c913', 'd2e01bf710133ae82cabfde8debe44a0941a9453', (
        (155, 156, b''),
    )),
}
for file, (before, after, edits) in REVIEW_SADE.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected Sade parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# The last Release of the wrapped swapchain unlocks the object's own mutex before the object is deleted (it was unlocked in
# freed memory). Owner's order of 23 Dec 2026, item 10. tests/dxgi_release_lifetime.py is red on the older blob.
REVIEW_RELEASE = {
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('0f8ef7318720b1a30964b65965fa0e2426d96caf', 'fc8ef3e9b0a8f23670a3442a9b7ba7c9a02a1aa2', (
        (1025, 1029, b'    if (ret == 0)\n'),
        (1140, 1140, b'\n        delete this;\n'),
        (1142, 1143, b''),
    )),
}
for file, (before, after, edits) in REVIEW_RELEASE.items():
    if file in REVIEW:
        raise ValueError("Unexpected Release parent " + file)
    REVIEW[file] = (before, after, edits)

# The repair of frame generation's copy of the guide motion (GuideRepair.h): its one checkbox and the texts of it. Owner's
# order of 23 Dec 2026, items 3 and 4: off by default, no new section, nothing NR reads. tests/motion/repair217.py.
REVIEW_REPAIR = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('ef6e5122ab79e6ee444f050de40e38bf13f2958d', '261a8d9faa8a7719e6e55cf59c03559e928dd7f3', (
        (831, 836, b''),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('de0f5060016f2e58717c7053104b9bee4513c550', '6b349f61c97f1310081c68743fecec61249d54d9', (
        (695, 696, b''),
        (1262, 1263, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('9bc89ca2a8b502c8da291625a230b4ec36860ced', 'b8481fe05c842b1d90cb8e1c3bbebf3a019db30e', (
        (693, 694, b''),
        (1260, 1261, b''),
    )),
}
for file, (before, after, edits) in REVIEW_REPAIR.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected repair parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)

# 23 Dec 2026: what the tone and colour slider says it does (ToneMatch.h). Its help text only, in three places.
REVIEW_RENK = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('261a8d9faa8a7719e6e55cf59c03559e928dd7f3', '9af6ee39c6a51631b5e06e1d4aa4b640921d625d', (
        (260, 262, b'        HelpMarker("Corrects only a constant RGB shift that is safe across the whole frame."\n                   "\\nA channel is left unchanged if its pixels disagree. Set to zero to turn off."\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('6b349f61c97f1310081c68743fecec61249d54d9', '3f6a3179c0f66d4e25a6deeaa5b7109536e3104b', (
        (292, 293, b'"Corrects only a constant RGB shift that is safe across the whole frame.\\nA channel is left unchanged if its pixels disagree. Set to zero to turn off.\\nWorks without upscaling in 8-bit SDR or full-range 10-bit SDR (Rec.709, gamma 2.2).",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('b8481fe05c842b1d90cb8e1c3bbebf3a019db30e', '39f5ba0fa655a351eeb1c0c3856e4d13b9b78248', (
        (291, 292, b'{ "Corrects only a constant RGB shift that is safe across the whole frame.\\nA channel is left unchanged if its pixels disagree. Set to zero to turn off.\\nWorks without upscaling in 8-bit SDR or full-range 10-bit SDR (Rec.709, gamma 2.2).", "Yaln\xc4\xb1zca t\xc3\xbcm karede g\xc3\xbcvenle d\xc3\xbczeltilebilen sabit RGB kaymas\xc4\xb1n\xc4\xb1 giderir.\\nPikseller aras\xc4\xb1nda uyu\xc5\x9fmazl\xc4\xb1k varsa ilgili kanal de\xc4\x9fi\xc5\x9fmez. S\xc4\xb1f\xc4\xb1rda kapan\xc4\xb1r.\\nY\xc3\xbckseltmesiz 8 bit SDR veya tam aral\xc4\xb1kl\xc4\xb1 10 bit SDR (Rec.709, gama 2,2) ile \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r." },\n'),
    )),
}
for file, (before, after, edits) in REVIEW_RENK.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected tone and colour parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)

# 23 Dec 2026, the owner: OpenFG as today's OpenNR (0.8.1) has it, for old games. Its bridge files as they are upstream, and
# upstream's three fixes to the 32-bit bridge: hooks that a refused Reset or BeginStateBlock wrote over come back, the hooks'
# module stays loaded, and the mouse is hooked in the system's dinput8.dll.
REVIEW_OPENNR081 = {
    'OptiScaler/framegen/openfg/OpenFG_Bridge.cpp': ('9d8c80883bf5ad1a9e3de634b4025a09e126e708', '11b74f17e476a4befbc5755541a304d5e76f6e16', (
        (8, 9, b''),
        (89, 94, b''),
        (287, 288, b'void StartBuild(ID3D12Device* device, uint32_t width, uint32_t height, DXGI_FORMAT format)\n'),
        (350, 367, b''),
        (368, 369, b'        [device, width, height, format, dlssg, id, shaderDir, preset = s_preset, guard = s_guard, hdr10 = s_hdr10, sharp = s_sharp, uiRecompose = s_uiRecompose, estimate]()\n'),
        (370, 371, b'            OfgCreateInfo ci {};\n'),
        (391, 398, b'            const auto result = s_create(&ci, &ctx);\n'),
        (562, 563, b'        StartBuild(device, width, height, format);\n'),
        (574, 575, b'            StartBuild(device, width, height, format);\n'),
        (588, 604, b'    fi.hudless = { in.hudless, (uint32_t) in.hudlessState };\n'),
        (619, 620, b'    const auto result = s_inputs(s_ctx, list, slot, &fi);\n'),
        (724, 725, b'    return Finish(s_generate(s_ctx, list, slot, &d, &interpolated), d.count, true);\n'),
        (751, 753, b'    return Finish(s_indexed(s_ctx, list, slot, &bb, &out, index, std::min<uint32_t>(count, OFG_MAX_GENERATED),\n                            &interpolated),\n'),
        (779, 781, b'        return Finish(s_generate(s_ctx, list, slot, &d, &interpolated), d.count, true);\n'),
        (785, 788, b'    return Finish(s_each(s_ctx, list, slot, &d, &interpolated, after, const_cast<PacerFrame*>(&frame)), d.count, true);\n'),
    )),
    'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp': ('3cdba45c9481ffa4ea8f158736148edc082ece71', 'aaadfb0c6aee00ce42873aa7a65798be6bd4a1b5', (
        (216, 220, b'    HANDLE e = CreateEventW(nullptr, FALSE, FALSE, nullptr);\n'),
        (221, 229, b'    WaitForSingleObject(e, ms);\n    CloseHandle(e);\n'),
        (2955, 2966, b''),
        (2981, 2982, b'           config->OpenFGMaxGenerated.value_or_default() >= 3;\n'),
        (3065, 3068, b''),
        (3080, 3081, b''),
        (3086, 3089, b'                 fed           ? "the pacer presents them (FFX swapchain)"\n                 : frames >= 3 ? "OptiScaler presents them (Streamline is told 1)"\n                               : "Streamline presents");\n'),
        (3091, 3092, b'    return fed || frames < 3 ? frames : 1;\n'),
        (3097, 3100, b'    return s_installed.load() && frames >= (s_fed.load() || s_dynamic.load() ? 1u : 3u) ? std::min(frames, MaxGen) : 0;\n'),
    )),
    'OptiScaler/framegen/openfg/OpenFG_Pacer.h': ('dbee0064b791b4f64ad33481a53df1a0d27197b8', 'cd7b36b55d3623e75b57d20550f358ae4c5e3a40', (
        (23, 25, b''),
    )),
    'OptiScaler/framegen/openfg/OpenFG_StallWatch.cpp': ('1f7c49bc06811dce878a8d61264f9478f489764b', 'd10b59fed7575cc3e561bbef864917376a1e353f', (
        (24, 32, b''),
        (229, 229, b"    static std::mutex copyMutex; // the watch thread and the pacer's snapshots\n    std::scoped_lock lock(copyMutex);\n"),
        (403, 405, b'void Report(DWORD stuck, double ms, bool everyone)\n'),
        (429, 431, b'            if (te.th32OwnerProcessID == pid && te.th32ThreadID != self && te.th32ThreadID != stuck)\n'),
        (449, 468, b''),
        (478, 481, b'        Sleep(5);\n'),
        (512, 517, b''),
        (521, 522, b'    std::call_once(s_started, [] { std::thread(Watch).detach(); });\n'),
        (531, 531, b'    static std::mutex m;\n'),
        (533, 535, b'    std::scoped_lock lock(m);\n'),
        (536, 538, b'    if (count >= 6 && Clock::now() - last < std::chrono::seconds(60))\n'),
        (541, 545, b'    last = Clock::now();\n    LOG_WARN("OpenFG stall: {} (thread {}), call stacks of the threads in swapchain / Streamline / driver modules follow",\n             why, GetCurrentThreadId());\n    Report(0, 0.0, true);\n'),
    )),
    'OptiScaler/framegen/openfg/OpenFG_StallWatch.h': ('18d95adc97322b58848ba2afc82e71a353a5d1a6', '40f9c9e1c47f6576b089557a15145e87e7353b6b', (
        (11, 13, b'// The other threads now (something waited too long elsewhere: `why`). Few per session.\n'),
    )),
    'OptiScaler/framegen/openfg/openfg_api.h': ('f4794b6d2f8e19e3f6acd32a0ecbd83ab583e8f1', '075248ddcca64eb80fd2a76712ba31728180212a', (
        (41, 42, b'#define OFG_RUNTIME_VERSION "0.1.1"\n'),
        (121, 127, b''),
    )),
    'tools/dx9-x86/bridge.h': ('04b7501e3ae46e3ab24adae4745155386cfb7814', 'c50f7a013340f01fc3da042f6425eecd5522ca6b', (
        (482, 487, b'    const HMODULE dinput = GetModuleHandleW(L"dinput8.dll");\n'),
        (543, 548, b''),
        (556, 558, b'        const DWORD thread = GetWindowThreadProcessId(target, nullptr);\n'),
        (560, 564, b'        if (SetWindowsHookExW(WH_GETMESSAGE, MessageHook, self, thread))\n'),
    )),
    'tools/dx9-x86/proxy.cpp': ('82956dbc8e4dc6a70b7d86cb3e8d05871c485d40', '3312f22e9335736230d25f811763c236696de30f', (
        (35, 36, b''),
        (43, 44, b''),
        (489, 505, b''),
        (508, 509, b'    return reset9(device, params);\n'),
        (513, 519, b'    return reset9Ex(device, params, params && params->Windowed ? nullptr : mode);\n'),
        (529, 530, b''),
    )),
}
for file, (before, after, edits) in REVIEW_OPENNR081.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected OpenNR 0.8.1 parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

# 24 Dec 2026, the owner: the versions of Sade in one package: the picker's fifth and sixth choices, their
# key, what the control becomes and the texts.
REVIEW_SADE_VERSIONS = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('9af6ee39c6a51631b5e06e1d4aa4b640921d625d', '0d0610d252bf444e9aeacae1c0ef8e5c6dac8ccc', (
        (426, 433, b'        ImGui::TextDisabled("Last NR path: Plain Fast 2 Pass (test)");\n'),
        (482, 483, b'// The picker has three choices, and a fourth in the Sade test build. The runtime still receives only Real or Fast.\n'),
        (488, 490, b'    int mode = fast ? (extrapolate ? 2 : sade ? 3 : 1) : 0;\n'),
        (491, 493, b'                     "Real passes\\0Shared Fast 2 Pass\\0Fast extrapolation\\0Plain Fast 2 Pass (test)\\0"))\n'),
        (496, 500, b'        if (sade != (mode == 3))\n            config->MochizukiRenoFastSade = (mode == 3);\n'),
        (504, 506, b'               "single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test).");\n'),
        (519, 520, b'            key == "MochizukiRenoFastSade")\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('6639fa92a242a1f6b04bfd01244c17a3861bd749', '478108e81bcd22aba03d5e75234c09addd9b09b8', (
        (162, 164, b''),
    )),
    'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc': ('4a47216303b45a1d4089b7ee8d1d9770c35be823', '6e83fa859697d2eefd7aad2664d32251baf5d811', (
        (167, 168, b'      " Plain puts the two stages of Shared Fast 2 Pass together another way (test).")\n'),
        (169, 170, b'MZR_B(MochizukiRenoFastSade, false, 0, 1, 2, "Plain Fast 2 Pass (test)", reno_fast_sade,\n'),
        (175, 178, b''),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('3f6a3179c0f66d4e25a6deeaa5b7109536e3104b', 'b5ed264feec7d725dbe32be3e75b26b0181dd375', (
        (852, 855, b'"Last NR path: Plain Fast 2 Pass (test)",\n'),
        (1152, 1155, b'"Plain Fast 2 Pass (test)",\n'),
        (1237, 1238, b'"Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test).",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('39f5ba0fa655a351eeb1c0c3856e4d13b9b78248', '879617c4feca4f1353402e9c012520eade68c4c3', (
        (850, 853, b'{ "Last NR path: Plain Fast 2 Pass (test)", "Son NR i\xc5\x9fleminde Sade (test) kullan\xc4\xb1ld\xc4\xb1." },\n'),
        (1150, 1153, b'{ "Plain Fast 2 Pass (test)", "Sade (test)" },\n'),
        (1235, 1236, b'{ "Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test).", "Ger\xc3\xa7ek ge\xc3\xa7i\xc5\x9fler modeli art arda \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1r\xc4\xb1r. Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f iki a\xc5\x9famay\xc4\xb1 d\xc3\xb6n\xc3\xbc\xc5\x9f\xc3\xbcml\xc3\xbc yeniler. Ekstrapolasyon tek ge\xc3\xa7i\xc5\x9fin etkisini art\xc4\xb1r\xc4\xb1r. Sade, Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f ile ayn\xc4\xb1 iki a\xc5\x9famay\xc4\xb1 farkl\xc4\xb1 bi\xc3\xa7imde birle\xc5\x9ftirir. Yaln\xc4\xb1z bu test paketinde bulunur." },\n'),
    )),
    'OptiScaler/menu/i18n/tr_runtime.inl': ('d2e01bf710133ae82cabfde8debe44a0941a9453', '249a681706820e92ab411b1cc5047494ee555645', (
        (102, 104, b''),
        (172, 173, b''),
    )),
}
for file, (before, after, edits) in REVIEW_SADE_VERSIONS.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected Sade version parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)

# 24 Dec 2026, the owner: Sade's own rule for the white line between a character and the world. The existing option
# turns it on; only its help text changes here (the rule is in amd/GoruntuKoruma.h, tested by edge_line217.py).
REVIEW_EDGE_LINE = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('0d0610d252bf444e9aeacae1c0ef8e5c6dac8ccc', '6842e0e34e6419323df5ce03b89d1fcae2270a93', (
        (736, 738, b'    HelpMarker("Targets bright lines added by NR while trying to preserve the game\'s own lighting.");\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('b5ed264feec7d725dbe32be3e75b26b0181dd375', '2165fa33332c12dc27f2b02f1351adde1e276365', (
        (1444, 1445, b'"Targets bright lines added by NR while trying to preserve the game\'s own lighting.",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('879617c4feca4f1353402e9c012520eade68c4c3', '73cb111a7fbf886fd65a53c92f268079fb2cafa6', (
        (1442, 1443, b'{ "Targets bright lines added by NR while trying to preserve the game\'s own lighting.", "NR\'nin ekledi\xc4\x9fi parlak \xc3\xa7izgileri azalt\xc4\xb1r. Oyunun kendi \xc4\xb1\xc5\x9f\xc4\xb1klar\xc4\xb1n\xc4\xb1 korumaya \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r." },\n'),
    )),
}
for file, (before, after, edits) in REVIEW_EDGE_LINE.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected edge line parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)

# 2.1.18. Keep the timing review intact. Reverse only the three-item picker, the two retired keys,
# the fixed ABI selection, its log and the translations before checking the earlier layers.
REVIEW_218_SADE = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('6842e0e34e6419323df5ce03b89d1fcae2270a93', '69a4fb6323d443a5544a57ccb45b9c226422f970', (
        (412, 413, b'            ImGui::TextDisabled("Last NR path: Fast 2 Pass with motion and depth protection");\n'),
        (415, 416, b'            ImGui::TextDisabled("Last NR path: Fast 2 Pass with motion, priming depth");\n'),
        (417, 418, b'            ImGui::TextDisabled("Last NR path: Fast 2 Pass with motion");\n'),
        (420, 421, b'        ImGui::TextDisabled("Last NR path: Fast 2 Pass using the current frame only");\n'),
        (426, 426, b'        ImGui::TextDisabled("Last NR path: Plain V1 (test)");\n        break;\n'),
        (427, 427, b'        ImGui::TextDisabled("Last NR path: Plain V2, fast (test)");\n        break;\n'),
        (428, 429, b'        ImGui::TextDisabled("Last NR path: Plain V3, faster (test)");\n'),
        (478, 479, b"// The picker has three choices, and Sade's three versions in the test build. The runtime still receives only Real or Fast.\n"),
        (483, 485, b'    const bool sade = config->MochizukiRenoFastSade.value_or_default();\n    const uint32_t version = std::clamp(config->MochizukiRenoFastSadeVersion.value_or_default(), 1u, 3u);\n    int mode = fast ? (extrapolate ? 2 : sade ? 2 + int(version) : 1) : 0;\n    if (ImGui::Combo("Passes mode", &mode,\n                     "Real passes\\0Shared Fast 2 Pass\\0Fast extrapolation\\0"\n                     "Plain V1 (test)\\0Plain V2, fast (test)\\0Plain V3, faster (test)\\0"))\n'),
        (488, 488, b'        if (sade != (mode >= 3))\n            config->MochizukiRenoFastSade = (mode >= 3);\n        if (mode >= 3 && version != uint32_t(mode - 2))\n            config->MochizukiRenoFastSadeVersion = uint32_t(mode - 2);\n'),
        (491, 492, b'    HelpMarker("Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a "\n               "single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test). V2 and V3 "\n               "do V1\'s work in shorter ways.");\n'),
        (504, 506, b'        if (key == "MochizukiRenoPassesMode" || key == "MochizukiRenoFastUseExtrapolation" ||\n            key == "MochizukiRenoFastSade" || key == "MochizukiRenoFastSadeVersion")\n            return false; // These settings belong to the single pass-mode picker.\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('478108e81bcd22aba03d5e75234c09addd9b09b8', 'c341277934dd5cf12d658267174ff7d2e1ceca8e', (
        (162, 163, b'        if (c.reno_fast_sade)\n            c.reno_fast_sade = std::clamp(cfg.MochizukiRenoFastSadeVersion.value_or_default(), 1u, 3u);\n'),
        (327, 328, b'                 "fast={} strength={:.2f} method={} sade={} (#{})",\n'),
        (330, 332, b'                 c.pass[1].used, c.reno_passes_mode, c.reno_fast_strength, c.reno_fast_method, c.reno_fast_sade, n);\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc': ('6e83fa859697d2eefd7aad2664d32251baf5d811', 'f265976a61d0a6f2d2d1a522aa829c2526dcf23f', (
        (166, 167, b'      "Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass."\n      " Plain puts the two stages of Shared Fast 2 Pass together another way (test). V2 and V3 do V1\'s work in shorter ways.")\n// 2.1.17 Sade test: chosen in the pass-mode picker. The runtime uses it with the two-slot pair only.\nMZR_B(MochizukiRenoFastSade, false, 0, 1, 2, "Plain (test)", reno_fast_sade,\n      "The two stages of Shared Fast 2 Pass, put together another way. For comparison in this test build only.")\n'),
        (171, 171, b'// Which of Sade\'s versions MochizukiRenoFastSade is. A profile of an earlier test build has no version: the first fast one.\nMZR_U(MochizukiRenoFastSadeVersion, 2u, 1, 3, 2, "Plain version", host_only,\n      "V1 as first tried, V2 its picture within a few steps of 255 with less work for the GPU, V3 the same as V2 with less still.")\n'),
        (173, 174, b'      "2.00 keeps the original Fast 2 Pass look. Lower values soften the second stage. Higher values add a limited boost without a third model run.")\n'),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('2165fa33332c12dc27f2b02f1351adde1e276365', '75eb70124dd34154eea9b538fbf04104f0cd5f56', (
        (292, 292, b'"Takes back the average shift NR makes in light and colour, area by area. The detail NR adds stays.\\nAt zero it is off. The higher it is, the closer to the game\'s own light and colour.\\nWorks without upscaling in 8-bit SDR or full-range 10-bit SDR (Rec.709, gamma 2.2).",\n'),
        (846, 846, b'"Last NR path: Fast 2 Pass using the current frame only",\n"Last NR path: Fast 2 Pass with motion",\n"Last NR path: Fast 2 Pass with motion and depth protection",\n"Last NR path: Fast 2 Pass with motion, priming depth",\n'),
        (847, 849, b'"Last NR path: Plain V1 (test)",\n"Last NR path: Plain V2, fast (test)",\n"Last NR path: Plain V3, faster (test)",\n'),
        (850, 853, b''),
        (1149, 1149, b'"Plain V1 (test)",\n"Plain V2, fast (test)",\n"Plain V3, faster (test)",\n'),
        (1231, 1232, b'"Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test). V2 and V3 do V1\'s work in shorter ways.",\n'),
        (1318, 1319, b''),
        (1356, 1356, b'"Shared Fast 2 Pass",\n'),
        (1435, 1436, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('73cb111a7fbf886fd65a53c92f268079fb2cafa6', '3c1245c164f82f7acd09a8330b01ccc2f1b9072a', (
        (291, 291, b'{ "Takes back the average shift NR makes in light and colour, area by area. The detail NR adds stays.\\nAt zero it is off. The higher it is, the closer to the game\'s own light and colour.\\nWorks without upscaling in 8-bit SDR or full-range 10-bit SDR (Rec.709, gamma 2.2).", "NR\'nin \xc4\xb1\xc5\x9f\xc4\xb1kta ve renkte b\xc3\xb6lge b\xc3\xb6lge yapt\xc4\xb1\xc4\x9f\xc4\xb1 ortalama kaymay\xc4\xb1 geri al\xc4\xb1r. NR\'nin ekledi\xc4\x9fi ayr\xc4\xb1nt\xc4\xb1 kal\xc4\xb1r.\\nS\xc4\xb1f\xc4\xb1rda kapal\xc4\xb1d\xc4\xb1r. Y\xc3\xbckseldik\xc3\xa7e g\xc3\xb6r\xc3\xbcnt\xc3\xbc oyunun kendi \xc4\xb1\xc5\x9f\xc4\xb1\xc4\x9f\xc4\xb1na ve rengine yakla\xc5\x9f\xc4\xb1r.\\nY\xc3\xbckseltmesiz 8 bit SDR veya tam aral\xc4\xb1kl\xc4\xb1 10 bit SDR (Rec.709, gama 2,2) ile \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r." },\n'),
        (844, 844, b'{ "Last NR path: Fast 2 Pass using the current frame only", "Son NR i\xc5\x9fleminde H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f yaln\xc4\xb1zca g\xc3\xbcncel kareyi kulland\xc4\xb1." },\n{ "Last NR path: Fast 2 Pass with motion", "Son NR i\xc5\x9fleminde H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f hareket verisini kulland\xc4\xb1." },\n{ "Last NR path: Fast 2 Pass with motion and depth protection", "Son NR i\xc5\x9fleminde ek ge\xc3\xa7i\xc5\x9f g\xc3\xbcc\xc3\xbc hareket ve derinlikle korundu." },\n{ "Last NR path: Fast 2 Pass with motion, priming depth", "Son NR i\xc5\x9fleminde hareket kullan\xc4\xb1ld\xc4\xb1. Derinlik kar\xc5\x9f\xc4\xb1la\xc5\x9ft\xc4\xb1rmas\xc4\xb1 haz\xc4\xb1rlan\xc4\xb1yor." },\n'),
        (845, 847, b'{ "Last NR path: Plain V1 (test)", "Son NR i\xc5\x9fleminde Sade V1 (test) kullan\xc4\xb1ld\xc4\xb1." },\n{ "Last NR path: Plain V2, fast (test)", "Son NR i\xc5\x9fleminde Sade V2 (test) kullan\xc4\xb1ld\xc4\xb1." },\n{ "Last NR path: Plain V3, faster (test)", "Son NR i\xc5\x9fleminde Sade V3 (test) kullan\xc4\xb1ld\xc4\xb1." },\n'),
        (848, 851, b''),
        (1147, 1147, b'{ "Plain V1 (test)", "Sade V1 (test)" },\n{ "Plain V2, fast (test)", "Sade V2, h\xc4\xb1zl\xc4\xb1 (test)" },\n{ "Plain V3, faster (test)", "Sade V3, daha h\xc4\xb1zl\xc4\xb1 (test)" },\n'),
        (1229, 1230, b'{ "Real passes run in sequence. Shared Fast 2 Pass alternates two stages. Extrapolation strengthens a single pass. Plain puts the two stages of Shared Fast 2 Pass together another way (test). V2 and V3 do V1\'s work in shorter ways.", "Ger\xc3\xa7ek ge\xc3\xa7i\xc5\x9fler modeli art arda \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1r\xc4\xb1r. Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f iki a\xc5\x9famay\xc4\xb1 d\xc3\xb6n\xc3\xbc\xc5\x9f\xc3\xbcml\xc3\xbc yeniler. Ekstrapolasyon tek ge\xc3\xa7i\xc5\x9fin etkisini art\xc4\xb1r\xc4\xb1r. Sade, Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f ile ayn\xc4\xb1 iki a\xc5\x9famay\xc4\xb1 farkl\xc4\xb1 bi\xc3\xa7imde birle\xc5\x9ftirir. Yaln\xc4\xb1z bu test paketinde bulunur. V2 ve V3, V1\'in i\xc5\x9fini daha k\xc4\xb1sa yoldan yapar." },\n'),
        (1316, 1317, b''),
        (1354, 1354, b'{ "Shared Fast 2 Pass", "Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f" },\n'),
        (1433, 1434, b''),
    )),
    'OptiScaler/menu/i18n/tr_runtime.inl': ('249a681706820e92ab411b1cc5047494ee555645', '5c78eecfb6e625d80b5dea8f708e1c63544d2492', (
        (2, 3, b'{ "2.00 keeps the original Fast 2 Pass look. Lower values soften the second stage. Higher values add a limited boost without a third model run.", "2,00 de\xc4\x9feri H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f\'in \xc3\xb6zg\xc3\xbcn g\xc3\xb6r\xc3\xbcn\xc3\xbcm\xc3\xbcn\xc3\xbc korur. Daha d\xc3\xbc\xc5\x9f\xc3\xbck de\xc4\x9ferler ikinci ge\xc3\xa7i\xc5\x9fin etkisini azalt\xc4\xb1r. Daha y\xc3\xbcksek de\xc4\x9ferler modeli \xc3\xbc\xc3\xa7\xc3\xbcnc\xc3\xbc kez \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1rmadan etkiyi s\xc4\xb1n\xc4\xb1rl\xc4\xb1 \xc3\xb6l\xc3\xa7\xc3\xbcde art\xc4\xb1r\xc4\xb1r." },\n'),
        (102, 102, b'{ "Plain (test)", "Sade (test)" },\n{ "Plain version", "Sade s\xc3\xbcr\xc3\xbcm\xc3\xbc" },\n'),
        (155, 155, b'{ "The two stages of Shared Fast 2 Pass, put together another way. For comparison in this test build only.", "Ortak H\xc4\xb1zl\xc4\xb1 2 Ge\xc3\xa7i\xc5\x9f ile ayn\xc4\xb1 iki a\xc5\x9famay\xc4\xb1 farkl\xc4\xb1 bi\xc3\xa7imde birle\xc5\x9ftirir. Yaln\xc4\xb1z bu test paketinde, kar\xc5\x9f\xc4\xb1la\xc5\x9ft\xc4\xb1rma i\xc3\xa7in bulunur." },\n'),
        (169, 169, b'{ "V1 as first tried, V2 its picture within a few steps of 255 with less work for the GPU, V3 the same as V2 with less still.", "V1 ilk denenen s\xc3\xbcr\xc3\xbcmd\xc3\xbcr. V2 neredeyse ayn\xc4\xb1 g\xc3\xb6r\xc3\xbcnt\xc3\xbcy\xc3\xbc daha az i\xc5\x9flemle verir. V3, V2 ile ayn\xc4\xb1 g\xc3\xb6r\xc3\xbcnt\xc3\xbcy\xc3\xbc daha da az i\xc5\x9flemle verir." },\n'),
    )),
}
for file, (before, after, edits) in REVIEW_218_SADE.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected 2.1.18 Sade parent " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)

# 2.1.19, the owner's order of 24 Dec 2026: a latency reducer for old games, for OpenFG as for XeFG. The 32-bit side may
# hold the game after its Present for time it would only wait (Latency219.h, tests/latency219.cpp, dx9_overlap217.py). One
# option, off: then the bridge does what it did.
REVIEW_219 = {
    'tools/dx9-x86/bridge.h': ('c50f7a013340f01fc3da042f6425eecd5522ca6b', '9f2b3281c43031b230ce8011c2340191e25d384b', (
        (22, 23, b''),
        (24, 25, b''),
        (101, 133, b''),
        (625, 642, b''),
        (646, 650, b''),
        (680, 684, b''),
        (757, 788, b''),
        (824, 825, b''),
        (1039, 1041, b''),
        (1087, 1088, b''),
        (1090, 1091, b''),
        (1147, 1231, b'        return pipelined || Answer();\n'),
        (1258, 1261, b'        status.state = ack.state;\n'),
    )),
    'tools/dx9-x86/dx9_wire.h': ('77d6ae70d29854cce07abb8eb12303d79f9165f5', '2daec9221c79eed3f08e4448dbe143ede5792f38', (
        (8, 10, b''),
        (46, 62, b'// wrapped a swap chain.\nconstexpr uint32_t StateMenu = 1, StateFrameGen = 2, StateHooked = 4;\n'),
        (99, 101, b'    uint32_t state = 0, reserved = 0;\n'),
        (103, 115, b''),
    )),
    'tools/dx9-x86/host.cpp': ('d73c323daa908a7a4523778f34cd3af93a2a8380', '45e35eb4318ead5fd18039045587a51410812548', (
        (46, 54, b''),
        (91, 92, b''),
        (118, 119, b'    bool Reply(Kind kind, Result result, uint32_t error = 0, uint64_t frame = 0, uint32_t state = 0)\n'),
        (128, 129, b''),
        (303, 308, b''),
        (330, 342, b'        const uint32_t state = overlayState ? overlayState() : 0;\n'),
        (346, 347, b'                     state);\n'),
        (422, 431, b''),
    )),
    'tools/dx9-x86/README.md': ('7bf65c0338c32de1c16a87e1a688e19abe449f95', 'cad143830620443e0d7230ba4a1a2a9f8f216e6a', (
        (99, 111, b''),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('75eb70124dd34154eea9b538fbf04104f0cd5f56', '74020e4ea128a37424911d77fb1c9f34dfda76b9', (
        (899, 900, b''),
        (1464, 1465, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('3c1245c164f82f7acd09a8330b01ccc2f1b9072a', '1bda48d35fa9a2a4b265548d9031280d62e0a0da', (
        (897, 898, b''),
        (1462, 1463, b''),
    )),
}
for file, (before, after, edits) in REVIEW_219.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected 2.1.19 parent " + file)
    REVIEW[file] = (REVIEW.get(file, (before,))[0], after, edits)

# 2.1.19: the fixes taken from OpenNR 0.8.2 (the 32-bit bridge's window, settings and joystick; the adapter list; two Streamline files; Anti-Lag 2 beside FSR frame generation; OpenFG 0.1.4)
REVIEW_219_ONR = {
    'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp': ('28a69a68ff5eceac1b34b0bfe5642523a7f83a9c', 'c834f92dad578e6db4803ebccc475c7514f80079', (
        (11, 13, b''),
        (1263, 1264, b''),
        (1312, 1313, b''),
    )),
    'OptiScaler/framegen/nvngx/IFGNvngx.h': ('458fd7a6e5fd27f10efe1f75de82722bb92a7691', '2254aa60b03aee7b4372cc7124abb0415e7e0808', (
        (9, 13, b''),
    )),
    'OptiScaler/framegen/nvngx/Nvngx_FFX.cpp': ('b54d583e1ae1cac56d0ee42d3f75f2c0305a1e9e', '4dab3352a7a12ad6317ba469eeed2770ae2b4522', (
        (257, 259, b''),
    )),
    'OptiScaler/framegen/nvngx/Nvngx_FG.cpp': ('d7eaaad8ba1b960eda1c6a140134c03903075acd', '5640dbd9a7c9c50fd97e527e2c6d5847eea9cebc', (
        (15, 16, b''),
        (339, 391, b''),
    )),
    'OptiScaler/framegen/nvngx/Nvngx_OpenFG.cpp': ('bbb474502b3ad6db2dce540b3a08d72b87108996', 'f2e6d46da1426fa2840d15cc09c445aee61b5860', (
        (193, 195, b''),
        (250, 251, b''),
    )),
    'OptiScaler/framegen/openfg/OpenFG_Bridge.cpp': ('11b74f17e476a4befbc5755541a304d5e76f6e16', 'b61dbcab4edd4a23621f0e3dd51db705a90790ec', (
        (366, 367, b''),
        (619, 620, b''),
    )),
    'OptiScaler/framegen/openfg/OpenFG_Bridge.h': ('b5578f51b16c985f6d35133c73a3141f7cc11541', 'b799cac77122f5cd99b190c957306e169a921d49', (
        (45, 46, b''),
    )),
    'OptiScaler/framegen/openfg/openfg_api.h': ('075248ddcca64eb80fd2a76712ba31728180212a', '1b83d632f4a585c743a6ccac9a5b5e5bb9a914b9', (
        (41, 42, b'#define OFG_RUNTIME_VERSION "0.1.3"\n'),
        (127, 128, b''),
        (142, 146, b''),
    )),
    'OptiScaler/hooks/DxgiFactory_Hooks.cpp': ('c03f80c990559e142c5d25d2e43d5f85b2b5e38b', '49dfe7b52a97c9992762a31edf0b77a46d7c9d24', (
        (2145, 2149, b''),
        (2196, 2200, b''),
    )),
    'OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp': ('ae2c64528411016740e8158a79ac96a00a3642c7', 'a354c7de3a7ac0158ae99a3c76a0a03ccf6df75f', (
        (929, 933, b''),
        (977, 981, b''),
    )),
    'OptiScaler/hooks/Streamline_Hooks.cpp': ('4e0cb16ff5a125e8d7949e34e00acac2d3d554de', '23b967d9ef99cdafde93e7ea87fc9836c8138584', (
        (3196, 3209, b''),
        (3219, 3221, b'    if (o_slSetTag)\n        DetourDetach(&(PVOID&) o_slSetTag, hkslSetTag);\n\n    if (o_slSetTagForFrame)\n        DetourDetach(&(PVOID&) o_slSetTagForFrame, hkslSetTagForFrame);\n\n    if (o_slSetConstants)\n        DetourDetach(&(PVOID&) o_slSetConstants, hkslSetConstants);\n\n    if (o_slEvaluateFeature)\n        DetourDetach(&(PVOID&) o_slEvaluateFeature, hkslEvaluateFeature);\n\n    if (o_slSetTagForFrame)\n    {\n        DetourDetach(&(PVOID&) o_slSetTagForFrame, hkslSetTagForFrame);\n        o_slSetTagForFrame = nullptr;\n    }\n\n    if (o_slInit)\n        DetourDetach(&(PVOID&) o_slInit, hkslInit);\n\n    if (o_slInit_sl1)\n        DetourDetach(&(PVOID&) o_slInit_sl1, hkslInit_sl1);\n\n    if (o_slSetTag_sl1)\n        DetourDetach(&(PVOID&) o_slSetTag_sl1, hkslSetTag_sl1);\n\n    if (o_slSetConstants_interposer_sl1)\n        DetourDetach(&(PVOID&) o_slSetConstants_interposer_sl1, hkslSetConstants_sl1);\n\n    if (o_slEvaluateFeature_sl1)\n        DetourDetach(&(PVOID&) o_slEvaluateFeature_sl1, hkslEvaluateFeature_sl1);\n\n    // if (o_logCallback)\n    //     DetourDetach(&(PVOID&) o_logCallback, streamlineLogCallback);\n    // else if (o_logCallback_sl1)\n    //     DetourDetach(&(PVOID&) o_logCallback_sl1, streamlineLogCallback);\n'),
        (3224, 3224, b'    {\n'),
        (3225, 3225, b'    }\n'),
        (3226, 3227, b'    {\n        o_slInit = nullptr;\n        o_slInit_sl1 = nullptr;\n        o_slSetTag = nullptr;\n        o_slSetTagForFrame = nullptr;\n        o_slEvaluateFeature = nullptr;\n        o_slSetConstants = nullptr;\n        o_slSetTag_sl1 = nullptr;\n        o_slSetConstants_interposer_sl1 = nullptr;\n        o_slEvaluateFeature_sl1 = nullptr;\n        o_logCallback = nullptr;\n        o_logCallback_sl1 = nullptr;\n        hookedInterposerModule = nullptr;\n        hookedInterposerInit = nullptr;\n        hookedInterposerPath.clear();\n    }\n'),
        (3232, 3233, b''),
        (3359, 3360, b'                DetourAttach(&(PVOID&) o_slInit, hkslInit);\n'),
        (3364, 3366, b'                if (o_slSetTag != nullptr)\n                    DetourAttach(&(PVOID&) o_slSetTag, hkslSetTag);\n\n                if (o_slSetTagForFrame != nullptr)\n                    DetourAttach(&(PVOID&) o_slSetTagForFrame, hkslSetTagForFrame);\n'),
        (3368, 3370, b'                if (o_slSetConstants != nullptr)\n                    DetourAttach(&(PVOID&) o_slSetConstants, hkslSetConstants);\n\n                if (o_slEvaluateFeature != nullptr)\n                    DetourAttach(&(PVOID&) o_slEvaluateFeature, hkslEvaluateFeature);\n'),
        (3373, 3381, b'                    if (o_slIsFeatureSupported != nullptr)\n                        DetourAttach(&(PVOID&) o_slIsFeatureSupported, hkslIsFeatureSupported);\n\n                    if (o_slIsFeatureLoaded != nullptr)\n                        DetourAttach(&(PVOID&) o_slIsFeatureLoaded, hkslIsFeatureLoaded);\n\n                    if (o_slGetFeatureRequirements != nullptr)\n                        DetourAttach(&(PVOID&) o_slGetFeatureRequirements, hkslGetFeatureRequirements);\n\n                    if (o_slGetFeatureVersion != nullptr)\n                        DetourAttach(&(PVOID&) o_slGetFeatureVersion, hkslGetFeatureVersion);\n\n                    if (o_slGetFeatureFunction != nullptr)\n                        DetourAttach(&(PVOID&) o_slGetFeatureFunction, hkslGetFeatureFunction);\n\n                    if (o_slSetFeatureLoaded != nullptr)\n                        DetourAttach(&(PVOID&) o_slSetFeatureLoaded, hkslSetFeatureLoaded);\n\n                    if (o_slAllocateResources != nullptr)\n                        DetourAttach(&(PVOID&) o_slAllocateResources, hkslAllocateResources);\n\n                    if (o_slFreeResources != nullptr)\n                        DetourAttach(&(PVOID&) o_slFreeResources, hkslFreeResources);\n'),
        (3393, 3394, b''),
        (3434, 3435, b'                if (o_slInit_sl1)\n                    DetourAttach(&(PVOID&) o_slInit_sl1, hkslInit_sl1);\n'),
        (3438, 3441, b'                    if (o_slSetTag_sl1)\n                        DetourAttach(&(PVOID&) o_slSetTag_sl1, hkslSetTag_sl1);\n\n                    if (o_slSetConstants_interposer_sl1)\n                        DetourAttach(&(PVOID&) o_slSetConstants_interposer_sl1, hkslSetConstants_sl1);\n\n                    if (o_slEvaluateFeature_sl1)\n                        DetourAttach(&(PVOID&) o_slEvaluateFeature_sl1, hkslEvaluateFeature_sl1);\n'),
        (3447, 3448, b''),
    )),
    'OptiScaler/low_latency/input/input_antilag2.cpp': ('be3d6c66e61dd64351a6a966367f5665fdac8d8d', 'ea32f054362dc5fa462832b1495112eb2827baa0', (
        (7, 10, b''),
        (153, 157, b'// Inform AntiLag 2 when present of interpolated frames starts\nvoid InputAntiLag2::injectAl2Context(IDXGISwapChain* pSwapChain, bool fg_state)\n'),
        (158, 159, b'    if (State::Instance().activeFgOutput != FGOutput::FSRFG)\n'),
        (161, 162, b'    if (fg_state)\n'),
        (163, 168, b'        // Starting with FSR 3.1.1 we can provide an AntiLag 2 context to FSR FG\n        // and it will call SetFrameGenFrameType for us\n        auto static ffxApiVersion = FfxApiProxy::VersionDx12();\n        constexpr feature_version requiredVersion = { 3, 1, 1 };\n        if (ffxApiVersion >= requiredVersion)\n        {\n            if (!antiLag2DataForFG.context)\n                antiLag2DataForFG.context = new AMD::AntiLag2DX12::Context();\n'),
        (169, 172, b'            if (antiLag2DataForFG.context && !antiLag2DataForFG.context->m_pAntiLagAPI)\n            {\n                AmdExtAntiLagApi* context = new AmdExtAntiLagApi();\n                context->inputContext.localContext = true;\n'),
        (173, 175, b'                antiLag2DataForFG.context->m_pAntiLagAPI = context;\n                antiLag2DataForFG.enabled = true; // Should be fine?\n            }\n'),
        (176, 185, b"            pSwapChain->SetPrivateData(IID_IFfxAntiLag2Data, sizeof(antiLag2DataForFG), &antiLag2DataForFG);\n        }\n        // No fallbacks for older versions\n    }\n    else\n    {\n        // Remove it or other FG mods won't work with AL2\n        pSwapChain->SetPrivateData(IID_IFfxAntiLag2Data, 0, nullptr);\n    }\n}"),
    )),
    'OptiScaler/low_latency/input/input_antilag2.h': ('174e22f49b6fb489801b5e38a0f7ad99b17e5c7c', '9b38b0fc208253b217ccae4b09730fcd4ec1a704', (
        (24, 25, b''),
        (42, 43, b''),
        (48, 51, b'    static void injectAl2Context(IDXGISwapChain* pSwapChain, bool fg_state);\n'),
    )),
    'OptiScaler/low_latency/input/input_common.cpp': ('3182ec77fc4c7a50edb7b7179d14bf0aa7446345', 'c3f67bbffd2f1f64f61aca8ff8956f54a017ed3b', (
        (1130, 1131, b'    // (InputAntiLag2::injectAl2Context).\n'),
    )),
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('fc8ef3e9b0a8f23670a3442a9b7ba7c9a02a1aa2', '9c7cffacd692f585e15a8e469d8a0a22ee53d5d0', (
        (65, 69, b'static void UpdateOutputColorSpace(DXGI_COLOR_SPACE_TYPE colorSpace)\n'),
        (181, 182, b''),
        (574, 575, b'            InputAntiLag2::injectAl2Context(pSwapChain, fgIsActive);\n'),
        (1045, 1052, b''),
        (1160, 1163, b''),
        (1478, 1482, b''),
        (1724, 1725, b'        UpdateOutputColorSpace(ColorSpace);\n'),
        (1953, 1957, b''),
    )),
    'tools/dx9-x86/README.md': ('cad143830620443e0d7230ba4a1a2a9f8f216e6a', '9f6d145f8a41344a7845521f5c888a1cd14b99e5', (
        (36, 37, b'  (`glReadPixels`). A swap from another context than the one the copy was made in makes a new copy, and\n'),
        (42, 44, b'opts out). While the menu is open, DirectInput 8 devices read as untouched as well (state zeroed, buffered data\nkeeps only releases), for games that read the mouse there. `tools\\test-dx10-x86.cmd` and\n'),
    )),
    'tools/dx9-x86/bridge.h': ('9f2b3281c43031b230ce8011c2340191e25d384b', 'bd86f0328b8dc8fa8ab1207b4961c031322de287', (
        (22, 23, b''),
        (211, 214, b''),
        (215, 217, b''),
        (221, 222, b''),
        (236, 238, b''),
        (243, 257, b'        SetWindowLongPtrW(window, GWL_STYLE, restyled.style);\n        SetWindowLongPtrW(window, GWL_EXSTYLE, restyled.exStyle);\n'),
        (259, 268, b'                     SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE);\n'),
        (507, 509, b'// The ANSI and wide devices have tables of their own; every device of a kind shares one.\n'),
        (513, 532, b''),
        (535, 558, b'    if (menuOpen && SUCCEEDED(result) && data)\n        std::memset(data, 0, size);\n'),
        (567, 575, b'    DIDEVCAPS caps { sizeof(caps) };\n    const bool mouse =\n        SUCCEEDED(device->GetCapabilities(&caps)) && GET_DIDEVICE_TYPE(caps.dwDevType) == DI8DEVTYPE_MOUSE;\n'),
        (581, 582, b'        const bool button = !mouse || (item->dwOfs >= DIMOFS_BUTTON0 && item->dwOfs <= DIMOFS_BUTTON7);\n        if (button && !(item->dwData & 0x80))\n'),
    )),
    'tools/dx9-x86/proxy.cpp': ('3312f22e9335736230d25f811763c236696de30f', '7fa32794f321a4a62481dc22d0819f8e5b804b14', (
        (477, 492, b''),
        (522, 523, b''),
        (528, 529, b''),
        (571, 572, b''),
        (582, 583, b''),
    )),
    'tools/dx9-x86/proxy_dxgi.cpp': ('9419d9b80057ee7c91d28cdcab0dfff6ebf7fa52', 'f96da49ba0805ca2db05fc29430082e4e5001d7a', (
        (374, 377, b'    // A new swap chain at the address of one the game released: the copy belongs to the old device.\n    if (bridge.stage.owner && bridge.stage.owner.Get() != device.Get())\n'),
        (448, 450, b''),
    )),
    'tools/dx9-x86/proxy_gl.cpp': ('78d518b4dd45a0587e5ec44a3760302dd16071dd', 'd909347584061065e8f6adb7428ee7164ad3d01b', (
        (508, 511, b"    // A stage made in another context: its GL objects are that context's.\n    if (bridge.stage.context && bridge.stage.context != context)\n"),
    )),
}
for file, (before, after, edits) in REVIEW_219_ONR.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# 2.1.19: three lines of the NR menu, fixes taken from OpenNR 0.8.2
REVIEW_219_NR_MENU = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('69a4fb6323d443a5544a57ccb45b9c226422f970', 'dcc1b1db60d2f77efea824da146b4267fd43fd27', (
        (670, 671, b"        current = 2; // what actually runs when the chosen one can't\n"),
        (1208, 1210, b'                PersonProtectionControls(config, UINT(std::clamp(renoPasses, 1u, 30u)));\n'),
        (1253, 1254, b''),
    )),
}
for file, (before, after, edits) in REVIEW_219_NR_MENU.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# 2.1.19: one sentence in the tip of the old games' late start
REVIEW_219_TIP = {
    'OptiScaler/menu/i18n/keys.inl': ('74020e4ea128a37424911d77fb1c9f34dfda76b9', 'ccd255cb7a2a01f8773565099ace282a4ed2b95c', (
        (1464, 1465, b'"The game begins each frame later, by time it would only spend waiting for NR.\\nIt reads the mouse and keys that much later. The frame rate stays as it is.\\nIt measures that time itself and does nothing in games that have none to spare.",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('1bda48d35fa9a2a4b265548d9031280d62e0a0da', 'bd79212c55f8c732489bc091a6835387371ab7b9', (
        (1462, 1463, b'{ "The game begins each frame later, by time it would only spend waiting for NR.\\nIt reads the mouse and keys that much later. The frame rate stays as it is.\\nIt measures that time itself and does nothing in games that have none to spare.", "Oyun her kareye, zaten NR\'yi bekleyerek ge\xc3\xa7irece\xc4\x9fi s\xc3\xbcre kadar ge\xc3\xa7 ba\xc5\x9flar.\\nFare ve tu\xc5\x9flar\xc4\xb1 o kadar ge\xc3\xa7 okur. FPS ayn\xc4\xb1 kal\xc4\xb1r.\\nBu s\xc3\xbcreyi kendisi \xc3\xb6l\xc3\xa7er, bo\xc5\x9f s\xc3\xbcresi olmayan oyunda hi\xc3\xa7bir \xc5\x9fey yapmaz." },\n'),
    )),
}
for file, (before, after, edits) in REVIEW_219_TIP.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# RDNA4 network selection and diagnostics only. Restore the exact pre-0.1.2 menu and host.
REVIEW_219_RDNA4 = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('dcc1b1db60d2f77efea824da146b4267fd43fd27', '49ca824feb76a614112528cb388ddbb76d5c4859', (
        (626, 627, b"// mochizuki's network, chosen the way its own NR Control does: one list of the networks by the names in NVIDIA's DLL,\n// with the optimized one's level under it. They map onto MochizukiOriginalModel, MochizukiExperimental and\n// MochizukiInt4, so older INIs keep their choice. A network this card or install can't run is greyed out with why.\n"),
        (637, 640, b'    const bool experimentalFiles =\n        smallModel &&\n        std::filesystem::exists(data / L"aco" / L"small-optimized" / L"shaders" / L"fixed-attention.txt", ec);\n    const bool optimizedFiles = std::filesystem::exists(data / L"aco" / L"optimized" / L"dlssnr-optimized.delta", ec);\n'),
        (657, 658, b'                                        ? "Needs dlssnr-amd\\\\aco\\\\small-optimized and the 310.9.16 model."\n'),
        (663, 664, b'                                              ? "Needs dlssnr-amd\\\\aco\\\\optimized (update the game in the installer)."\n'),
        (667, 668, b"        current = smallModel && !original && !(int4 && aco) ? 0 : 2; // what runs when the chosen one can't\n"),
        (684, 686, b'    HelpMarker("The network NR runs, by its name in NVIDIA\'s DLL, as mochizuki\'s NR Control lists them."\n               "\\nCC_SMALL_FP8: the model of 310.9.16, the default and fastest."\n               "\\nCC_SMALL_FP8_OPTIMIZED: that model made faster by mochizuki; its picture differs somewhat."\n               "\\nCC_SILVER_AARDWOLD: the model of 310.8."\n               "\\nCC_SILVER_AARDWOLD_OPTIMIZED: the 310.8 model made faster by mochizuki, its picture very close."\n               "\\nThe two faster ones need ACO on an RX 9000; their weights are made from the installed model the"\n               "\\nfirst time. Switching builds the other network in a few seconds while the current one keeps"\n               "\\nrunning; no restart.");\n    if (current == 1)\n    {\n        // Quality, Performance, Ultra Performance: MochizukiSmallOptimizedLayers 0, 2, 3 (1, Balanced, runs Quality)\n        const uint32_t v = config->MochizukiSmallOptimizedLayers.value_or_default();\n        int layers = v >= 3 ? 2 : v == 2 ? 1 : 0;\n        if (ImGui::Combo("Optimized layers##small", &layers, "Quality\\0Performance\\0Ultra Performance\\0"))\n            config->MochizukiSmallOptimizedLayers = layers == 2 ? 3u : layers == 1 ? 2u : 0u;\n        HelpMarker("How far CC_SMALL_FP8_OPTIMIZED goes. Quality (default): as before. Performance: fixed"\n                   "\\nattention on the first block and, at 4K-class frames, fewer keys in some attention heads."\n                   "\\nUltra Performance (the fastest): also int4 layers in the middle of the network. The picture"\n                   "\\nmoves a little further from CC_SMALL_FP8\'s at each level. A change rebuilds the network.");\n    }\n    if (current == 3)\n    {\n        int layers = int(std::min(config->MochizukiOptimizedLayers.value_or_default(), 3u));\n        if (ImGui::Combo("Optimized layers", &layers, "Quality\\0Balanced\\0Performance\\0Ultra Performance\\0"))\n            config->MochizukiOptimizedLayers = uint32_t(layers);\n        HelpMarker("How far CC_SILVER_AARDWOLD_OPTIMIZED goes; every level stays close to CC_SILVER_AARDWOLD\'s"\n                   "\\npicture. Quality: no int4 layers. Balanced: int4 on some encoder, attention and feed-forward"\n                   "\\nlayers. Performance: also fixed attention on the first full-resolution layers. Ultra"\n                   "\\nPerformance (default, the fastest): also more int4 layers. A change rebuilds the network.");\n    }\n'),
        (1371, 1372, b'                        ImGui::Text("Running CC_SMALL_FP8_OPTIMIZED, Optimized layers: %s",\n                                    MenuLocale::Text(info.experimental >= 4   ? "Ultra Performance"\n                                                     : info.experimental == 3 ? "Performance"\n                                                                              : "Quality"));\n'),
        (1374, 1375, b'                        ImGui::Text("Running the optimized network, Optimized layers: %s",\n                                    MenuLocale::Text(info.optimized == 1   ? "Quality"\n                                                     : info.optimized == 2 ? "Balanced"\n                                                     : info.optimized == 3 ? "Performance"\n                                                                           : "Ultra Performance"));\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('c341277934dd5cf12d658267174ff7d2e1ceca8e', 'a1b2c4221222705f337785e8794b077bd2e8b129', (
        (96, 98, b"    // MochizukiInt4: int4 mixed then, CC_SILVER_AARDWOLD_OPTIMIZED since upstream 0.0.8.3 (at\n    // MochizukiOptimizedLayers), as ACO's machine code only: without ACO the runtime would build the default network\n    // anyway.\n    const bool int4 = cfg.MochizukiInt4.value_or_default() && cfg.MochizukiAco.value_or_default();\n    // It is made from the 310.8 model only.\n"),
        (99, 100, b"    // The new model's faster variant, likewise ACO only; the runtime checks the card and the files.\n    const bool experimental =\n        !original && cfg.MochizukiExperimental.value_or_default() && cfg.MochizukiAco.value_or_default();\n"),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('ccd255cb7a2a01f8773565099ace282a4ed2b95c', '54f91026c6c50ccbc0deed2220740a462d47853f', (
        (219, 220, b''),
        (762, 762, b'"How far CC_SILVER_AARDWOLD_OPTIMIZED goes; every level stays close to CC_SILVER_AARDWOLD\'s\\npicture. Quality: no int4 layers. Balanced: int4 on some encoder, attention and feed-forward\\nlayers. Performance: also fixed attention on the first full-resolution layers. Ultra\\nPerformance (default, the fastest): also more int4 layers. A change rebuilds the network.",\n"How far CC_SMALL_FP8_OPTIMIZED goes. Quality (default): as before. Performance: fixed\\nattention on the first block and, at 4K-class frames, fewer keys in some attention heads.\\nUltra Performance (the fastest): also int4 layers in the middle of the network. The picture\\nmoves a little further from CC_SMALL_FP8\'s at each level. A change rebuilds the network.",\n'),
        (935, 937, b''),
        (977, 977, b'"Needs dlssnr-amd\\\\aco\\\\optimized (update the game in the installer).",\n"Needs dlssnr-amd\\\\aco\\\\small-optimized and the 310.9.16 model.",\n'),
        (1074, 1074, b'"Optimized layers",\n'),
        (1304, 1306, b'"Running CC_SMALL_FP8_OPTIMIZED, Optimized layers: %s",\n'),
        (1308, 1308, b'"Running the optimized network, Optimized layers: %s",\n'),
        (1472, 1472, b'"The network NR runs, by its name in NVIDIA\'s DLL, as mochizuki\'s NR Control lists them.\\nCC_SMALL_FP8: the model of 310.9.16, the default and fastest.\\nCC_SMALL_FP8_OPTIMIZED: that model made faster by mochizuki; its picture differs somewhat.\\nCC_SILVER_AARDWOLD: the model of 310.8.\\nCC_SILVER_AARDWOLD_OPTIMIZED: the 310.8 model made faster by mochizuki, its picture very close.\\nThe two faster ones need ACO on an RX 9000; their weights are made from the installed model the\\nfirst time. Switching builds the other network in a few seconds while the current one keeps\\nrunning; no restart.",\n'),
        (1736, 1736, b'"small-optimized",\n'),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('bd79212c55f8c732489bc091a6835387371ab7b9', 'cfdbfc02104ab7ca121b9ce148681077172e96b6', (
        (218, 219, b''),
        (760, 760, b'{ "How far CC_SILVER_AARDWOLD_OPTIMIZED goes; every level stays close to CC_SILVER_AARDWOLD\'s\\npicture. Quality: no int4 layers. Balanced: int4 on some encoder, attention and feed-forward\\nlayers. Performance: also fixed attention on the first full-resolution layers. Ultra\\nPerformance (default, the fastest): also more int4 layers. A change rebuilds the network.", "CC_SILVER_AARDWOLD_OPTIMIZED modelinin i\xc5\x9flem d\xc3\xbczeyini se\xc3\xa7er. Her d\xc3\xbczeyde g\xc3\xb6r\xc3\xbcnt\xc3\xbc\\nCC_SILVER_AARDWOLD modeline yak\xc4\xb1n kal\xc4\xb1r. Kalite ayar\xc4\xb1nda INT4 katman\xc4\xb1 yoktur.\\nDengeli ayar\xc4\xb1nda baz\xc4\xb1 kodlay\xc4\xb1c\xc4\xb1, dikkat ve ileri besleme katmanlar\xc4\xb1 INT4 kullan\xc4\xb1r.\\nPerformans ayar\xc4\xb1 ilk tam \xc3\xa7\xc3\xb6z\xc3\xbcn\xc3\xbcrl\xc3\xbckl\xc3\xbc katmanlarda sabit dikkat kullan\xc4\xb1r.\\nVarsay\xc4\xb1lan Ultra performans daha fazla INT4 katman\xc4\xb1yla \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r. Se\xc3\xa7imi de\xc4\x9fi\xc5\x9ftirmek a\xc4\x9f\xc4\xb1 yeniden derler." },\n{ "How far CC_SMALL_FP8_OPTIMIZED goes. Quality (default): as before. Performance: fixed\\nattention on the first block and, at 4K-class frames, fewer keys in some attention heads.\\nUltra Performance (the fastest): also int4 layers in the middle of the network. The picture\\nmoves a little further from CC_SMALL_FP8\'s at each level. A change rebuilds the network.", "CC_SMALL_FP8_OPTIMIZED\'in ne kadar ileri gidece\xc4\x9fi. Kalite (varsay\xc4\xb1lan): eskisi gibi. Performans: ilk blokta\\nsabit dikkat ve 4K s\xc4\xb1n\xc4\xb1f\xc4\xb1 karelerde baz\xc4\xb1 dikkat ba\xc5\x9fl\xc4\xb1klar\xc4\xb1nda daha az anahtar.\\nUltra Performans (en h\xc4\xb1zl\xc4\xb1s\xc4\xb1): a\xc4\x9f\xc4\xb1n ortas\xc4\xb1nda int4 katmanlar da. Her seviyede g\xc3\xb6r\xc3\xbcnt\xc3\xbc\\nCC_SMALL_FP8\'inkinden biraz daha uzakla\xc5\x9f\xc4\xb1r. De\xc4\x9fi\xc5\x9fiklik a\xc4\x9f\xc4\xb1 yeniden olu\xc5\x9fturur." },\n'),
        (933, 935, b''),
        (975, 975, b'{ "Needs dlssnr-amd\\\\aco\\\\optimized (update the game in the installer).", "dlssnr-amd\\\\aco\\\\optimized gerekir (oyunu y\xc3\xbckleyicide g\xc3\xbcncelleyin)." },\n{ "Needs dlssnr-amd\\\\aco\\\\small-optimized and the 310.9.16 model.", "dlssnr-amd\\\\aco\\\\small-optimized ve 310.9.16 modeli gerekir." },\n'),
        (1072, 1072, b'{ "Optimized layers", "Optimize katmanlar" },\n'),
        (1302, 1304, b'{ "Running CC_SMALL_FP8_OPTIMIZED, Optimized layers: %s", "CC_SMALL_FP8_OPTIMIZED \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1yor, optimize katmanlar: %s" },\n'),
        (1306, 1306, b'{ "Running the optimized network, Optimized layers: %s", "Optimize a\xc4\x9f \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1yor, Optimize katmanlar: %s" },\n'),
        (1470, 1470, b'{ "The network NR runs, by its name in NVIDIA\'s DLL, as mochizuki\'s NR Control lists them.\\nCC_SMALL_FP8: the model of 310.9.16, the default and fastest.\\nCC_SMALL_FP8_OPTIMIZED: that model made faster by mochizuki; its picture differs somewhat.\\nCC_SILVER_AARDWOLD: the model of 310.8.\\nCC_SILVER_AARDWOLD_OPTIMIZED: the 310.8 model made faster by mochizuki, its picture very close.\\nThe two faster ones need ACO on an RX 9000; their weights are made from the installed model the\\nfirst time. Switching builds the other network in a few seconds while the current one keeps\\nrunning; no restart.", "NR\'nin \xc3\xa7al\xc4\xb1\xc5\x9ft\xc4\xb1rd\xc4\xb1\xc4\x9f\xc4\xb1 a\xc4\x9f; NVIDIA\'n\xc4\xb1n DLL\'indeki ad\xc4\xb1yla, mochizuki\'nin NR Control\'\xc3\xbcn\xc3\xbcn listeledi\xc4\x9fi gibi.\\nCC_SMALL_FP8: 310.9.16\'n\xc4\xb1n modeli, varsay\xc4\xb1lan ve en h\xc4\xb1zl\xc4\xb1s\xc4\xb1.\\nCC_SMALL_FP8_OPTIMIZED: o modelin mochizuki taraf\xc4\xb1ndan h\xc4\xb1zland\xc4\xb1r\xc4\xb1lm\xc4\xb1\xc5\x9f\xc4\xb1; g\xc3\xb6r\xc3\xbcnt\xc3\xbcs\xc3\xbc biraz farkl\xc4\xb1d\xc4\xb1r.\\nCC_SILVER_AARDWOLD: 310.8\'in modeli.\\nCC_SILVER_AARDWOLD_OPTIMIZED: 310.8 modelinin mochizuki taraf\xc4\xb1ndan h\xc4\xb1zland\xc4\xb1r\xc4\xb1lm\xc4\xb1\xc5\x9f\xc4\xb1; g\xc3\xb6r\xc3\xbcnt\xc3\xbcs\xc3\xbc \xc3\xa7ok yak\xc4\xb1nd\xc4\xb1r.\\n\xc4\xb0ki h\xc4\xb1zl\xc4\xb1 olan RX 9000\'de ACO gerektirir; a\xc4\x9f\xc4\xb1rl\xc4\xb1klar\xc4\xb1 ilk seferde kurulu modelden\\n\xc3\xbcretilir. Ge\xc3\xa7i\xc5\x9f yap\xc4\xb1ld\xc4\xb1\xc4\x9f\xc4\xb1nda di\xc4\x9fer a\xc4\x9f birka\xc3\xa7 saniyede derlenir, bu s\xc4\xb1rada mevcut olan\\n\xc3\xa7al\xc4\xb1\xc5\x9fmaya devam eder; yeniden ba\xc5\x9flatma yok." },\n'),
        (1734, 1734, b'{ "small-optimized", "small-optimized" },\n'),
    )),
}
for file, (before, after, edits) in REVIEW_219_RDNA4.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# UI probes and optional grid-format entry point. Restore 2.1.19 before the original timing checks.
REVIEW_220 = {
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('a1b2c4221222705f337785e8794b077bd2e8b129', '88463e3f70632eb18939269bfb527910b5b67c8b', (
        (30, 31, b''),
        (283, 285, b'bool MochizukiBackend::HoldPresentGrid(UINT oldWidth, UINT oldHeight, UINT width, UINT height, UINT64 extraBytes)\n'),
        (291, 294, b''),
        (415, 417, b''),
    )),
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('49ca824feb76a614112528cb388ddbb76d5c4859', '366a40e4397a789fbb7a7b2ddc5366da54eb191c', (
        (26, 27, b''),
        (635, 651, b'    std::error_code ec;\n    const auto data = Util::DllPath().parent_path() / L"dlssnr-amd";\n    const bool smallModel = std::filesystem::exists(data / L"dlssnr-small.bin", ec);\n    const bool experimentalFiles = smallModel &&\n        std::filesystem::exists(data / L"aco" / L"r4-small" / L"shaders" / L"block-routes.txt", ec);\n    const bool optimizedFiles = std::filesystem::exists(data / L"aco" / L"r4-silver" / L"shaders" / L"block-routes.txt", ec);\n'),
        (758, 762, b'    if (MochizukiNrInfo info {}; config->DlssNrEnabled.value_or_default() &&\n                                 DlssNr::Backend::MochizukiBackend::MochizukiInfo(info) && info.building)\n'),
        (796, 806, b''),
    )),
}
for file, (before, after, edits) in REVIEW_220.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# NR Control 0.1.2 hotfix. Keep the original FG and menu timing proofs byte-for-byte.
REVIEW_220_CONTROL = {
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('9c7cffacd692f585e15a8e469d8a0a22ee53d5d0', '362022866e1f6844ba5639a5d759de57b9919c96', (
        (180, 181, b''),
        (365, 367, b'                            const DXGI_PRESENT_PARAMETERS* pPresentParameters, IUnknown* pDevice, HWND hWnd, bool isUWP)\n'),
        (571, 573, b'        MenuOverlayDx::Present(pSwapChain, SyncInterval, Flags, pPresentParameters, pDevice, hWnd, isUWP);\n'),
        (1212, 1213, b'        result = LocalPresent(_real, SyncInterval, Flags, nullptr, _device, _handle, _uwp);\n'),
        (1420, 1423, b''),
        (1589, 1590, b'        result = LocalPresent(_real1, SyncInterval, Flags, pPresentParameters, _device, _handle, _uwp);\n'),
        (1759, 1759, b'    if (*ppPresentQueue != nullptr)\n    {\n        auto state = &State::Instance();\n        state->currentCommandQueue = (ID3D12CommandQueue*) *ppPresentQueue;\n        _device = state->currentCommandQueue;\n    }\n\n'),
        (1894, 1909, b''),
    )),
    'OptiScaler/wrapped/wrapped_swapchain.h': ('7d5660dba34c0bd1dc682cdd67b2fdcc96b4147a', '22be7313b1ec9bff4443c4d19f9fd1e50f8bcef2', (
        (100, 101, b''),
    )),
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('366a40e4397a789fbb7a7b2ddc5366da54eb191c', '261e0b101123a32b43aee2e379ee10b49fda8111', (
        (271, 272, b'             (ten && !State::Instance().outputColorSpace.valid)))\n'),
    )),
}
for file, (before, after, edits) in REVIEW_220_CONTROL.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of a reviewed change " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# Test 2: COM identity at ResizeBuffers1 and local RGB10 defaults. No scheduling changes.
REVIEW_220_TEST2 = {
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('362022866e1f6844ba5639a5d759de57b9919c96', '495254b1762c764b5713e066fb813a0b2216a5ea', (
        (885, 886, b'    CheckForHdrOutput();\n'),
        (892, 899, b''),
        (905, 906, b''),
        (1533, 1535, b'    CheckForHdrOutput();\n'),
        (1749, 1751, b''),
        (1916, 1918, b'        for (UINT i = 1; i < count; ++i)\n            _singlePresentQueue &= ppPresentQueue[i] == _device;\n'),
        (2020, 2022, b'    CheckForHdrOutput();\n'),
        (2030, 2032, b''),
    )),
    'OptiScaler/wrapped/wrapped_swapchain.h': ('22be7313b1ec9bff4443c4d19f9fd1e50f8bcef2', '69b1795aca91db9c88ed9b9981c3292aad0cb42e', (
        (108, 109, b'    void CheckForHdrOutput()\n'),
        (123, 124, b''),
        (127, 128, b''),
    )),
}
for file, (before, after, edits) in REVIEW_220_TEST2.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of Test 2 " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# Test 3: report preliminary sleep and actual hold in the same window without retuning them.
REVIEW_220_TEST3 = {
    'tools/dx9-x86/bridge.h': ('bd86f0328b8dc8fa8ab1207b4961c031322de287', '241cc1af25f859e6235d9ec7dc4bfda0ac87b806', (
        (627, 628, b'void MenuChanged(bool open)\n'),
        (636, 636, b'    std::lock_guard guard(clipLock);\n    if (open)\n'),
        (637, 645, b'        const RECT screen = VirtualScreen();\n        clipNone = !realGetClipCursor(&gameClip) || EqualRect(&gameClip, &screen);\n'),
        (646, 648, b'    menuOpen = open;\n    realClipCursor(open || clipNone ? nullptr : &gameClip);\n'),
        (851, 855, b''),
        (858, 865, b'        uint32_t frames = 0, holds = 0, late = 0;\n        int64_t held = 0, waited = 0, ready = 0;\n'),
        (866, 912, b''),
        (957, 958, b''),
        (959, 960, b'        MenuChanged(false);\n'),
        (1064, 1066, b''),
        (1297, 1298, b''),
        (1306, 1313, b''),
        (1317, 1318, b'            tally.holds += flight.by >= 0 ? 1 : 0;\n            tally.held += held;\n            tally.waited += answered - arrived;\n            tally.ready += ready;\n            tally.late += flight.by >= 0 && ready < latency219::Start::Empty ? 1 : 0;\n            if (++tally.frames == 3600)\n            {\n                Log("late start: %u of %u frames held, %.2f ms a frame, then waited %.2f ms for the host, ready %.2f ms before "\n                    "the card was free, %u too late",\n                    tally.holds, tally.frames, tally.held / 3.6e6, tally.waited / 3.6e6, tally.ready / 3.6e6, tally.late);\n                tally = {};\n            }\n'),
        (1321, 1323, b''),
        (1324, 1326, b'        flight = { begun, answered - arrived, handed - answered, period, by, !paused };\n'),
    )),
}
for file, (before, after, edits) in REVIEW_220_TEST3.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of Test 3 " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# Fast Pass choices on Test 3. Reconstruct the complete pre-change files for timing checks.
REVIEW_220_FAST = {
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('261e0b101123a32b43aee2e379ee10b49fda8111', '8890c97d2ebcf9d6f419441766713e2ccd65f520', (
        (393, 394, b'        ImGui::TextWrapped("Both fast modes pause Frame Reuse and keep its settings.");\n'),
        (401, 404, b''),
        (411, 413, b''),
        (417, 420, b'        if (info.struct_size >= offsetof(MochizukiNrInfo, depth_path) + sizeof info.depth_path && info.depth_path == 2)\n'),
        (486, 487, b'// Both menus use the saved Real/Fast flag and the explicit Extrapolation switch. Only a selection may write either.\n'),
        (491, 495, b'    int mode = fast ? (extrapolate ? 2 : 1) : 0;\n    if (ImGui::Combo("Passes mode", &mode, "Real passes\\0Sade\\0Fast extrapolation\\0"))\n'),
        (496, 499, b''),
        (504, 508, b'    HelpMarker("Real passes run in sequence. Sade alternates two stages. Extrapolation strengthens a single pass.");\n'),
        (517, 519, b''),
        (522, 525, b'        if (key == "MochizukiRenoPassesMode" || key == "MochizukiRenoFastUseExtrapolation")\n            return false; // Both settings belong to the single pass-mode picker.\n'),
        (532, 544, b'                return key == "MochizukiRenoFastStrength" && config->MochizukiRenoPassesMode.value_or_default() != 0;\n'),
        (565, 566, b'        else if (std::string_view(#name) == "MochizukiRenoFastStrength")                                               \\\n'),
        (578, 579, b'        int v = int(std::min(config->name.value_or_default(), uint32_t(hi)));                                          \\\n'),
        (904, 911, b'        MochizukiRenoGroup(config, 2, "MochizukiRenoFastStrength");\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('88463e3f70632eb18939269bfb527910b5b67c8b', '151f9a7adba30881d1d61d9428a5ec8cbe0977c9', (
        (150, 152, b'    // Keep old profiles and the controls ABI reversible. All five saved Fast selections\n    // become the same effective two-slot pair without changing any saved Legacy controls.\n'),
        (154, 165, b''),
        (175, 176, b'            c.reno_frame_reuse = 0u; // Both Fast choices keep the current frame cadence.\n'),
        (335, 336, b''),
        (343, 344, b'                 !c.reno_passes_mode ? "Real passes" : c.reno_fast_sade ? "Sade" : "Extrapolation", n);\n'),
    )),
    'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc': ('f265976a61d0a6f2d2d1a522aa829c2526dcf23f', '24d101cb73f321d532efba89150ec6c1fe64dec7', (
        (171, 175, b''),
    )),
    'OptiScaler/menu/i18n/keys.inl': ('54f91026c6c50ccbc0deed2220740a462d47853f', '77ef8c06b562280a9232c0c5a0066fa28df87edb', (
        (210, 210, b'"Both fast modes pause Frame Reuse and keep its settings.",\n'),
        (476, 477, b''),
        (622, 623, b''),
        (625, 627, b''),
        (779, 780, b''),
        (819, 820, b''),
        (851, 852, b''),
        (854, 855, b''),
    )),
    'OptiScaler/menu/i18n/tr.inl': ('cfdbfc02104ab7ca121b9ce148681077172e96b6', '903c59847f10876f1a2d9a4920ad98f083658135', (
        (209, 210, b'{ "Both fast modes pause Frame Reuse and keep its settings.", "H\xc4\xb1zl\xc4\xb1 y\xc3\xb6ntemler s\xc4\xb1ras\xc4\xb1nda kare yeniden kullan\xc4\xb1m\xc4\xb1 durur. Ayarlar\xc4\xb1 korunur." },\n'),
        (622, 624, b''),
        (776, 777, b''),
        (816, 817, b''),
        (848, 849, b''),
        (851, 852, b''),
    )),
}
for file, (before, after, edits) in REVIEW_220_FAST.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of Fast Pass change " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# 2.1.21 opt-in controls, FG observation, HUD transition, allocation rollback and durable installer.
# Pin both complete blobs before reconstructing all earlier layers.
REVIEW_221 = {
    'OptiScaler/Config.cpp': ('b1f87999ec04bb813089cdae15dd83e6f8ae2361', '97371453b6356550756d4d10fc2149f62d6b40fa', [
        (653, 658, b''),
        (2014, 2019, b''),
    ]),
    'OptiScaler/Config.h': ('710de0c09f7fe110eef2cbf5f40fa964b25ef756', '7b3acea451b9b2da8f224e23ca445fb5441944e3', [
        (388, 393, b''),
    ]),
    'OptiScaler/State.h': ('96dc511d3cc1411f185c2d6875ec21532b7d0d9c', '92187df952dbc6948ba996ac8697e3ed4c0269e6', [
        (2, 3, b''),
        (559, 560, b'    IFeature* currentFeature = nullptr;\n'),
    ]),
    'OptiScaler/dlssnr/DlssNr_Menu.cpp': ('8890c97d2ebcf9d6f419441766713e2ccd65f520', 'daa3a5801404f0027d7cb3b960dfd1f31ecbf242', [
        (732, 757, b''),
        (778, 779, b''),
        (886, 887, b'    if (bridge)\n'),
        (1591, 1598, b'            else if (auto feature = State::Instance().currentFeature;\n                     feature != nullptr && feature->Api() == API::DX11 && !feature->IsWithDx12())\n'),
        (1601, 1602, b'                                   feature->Name().c_str());\n'),
    ]),
    'OptiScaler/dlssnr/amd/AmdBridge.cpp': ('237f5e31a3048ae6c1cec12a53bfa532ac337371', '7c29d63331595c7979ca0f5dcae610b99fe7fbb0', [
        (684, 685, b'        auto* upscaler = State::Instance().currentFeature;\n'),
        (847, 849, b'    params->Get(NVSDK_NGX_Parameter_MV_Scale_X, &f.motionScaleX);\n    params->Get(NVSDK_NGX_Parameter_MV_Scale_Y, &f.motionScaleY);\n'),
        (861, 872, b''),
        (892, 893, b'    auto* feature = screen.currentFeature;\n'),
        (1312, 1314, b''),
        (1387, 1388, b'    if (replacement && mochizuki && cfg.LemmyGuardHalo.value_or_default() && !edgeGuardFailed)\n'),
    ]),
    'OptiScaler/dlssnr/amd/GoruntuKoruma.h': ('3cb679c4f15fa780b1b3520d1ca77c47aa913525', '4e5d2cac4de5d75e9df5d1c42c78038affe340c8', [
        (1048, 1050, b''),
        (1061, 1063, b'            (!encoding && (format == DXGI_FORMAT_R16G16B16A16_FLOAT || format == DXGI_FORMAT_R11G11B10_FLOAT));\n'),
    ]),
    'OptiScaler/dlssnr/backend/MochizukiBackend.cpp': ('151f9a7adba30881d1d61d9428a5ec8cbe0977c9', 'fad859f7894207d26784f9ab5b020f5dec98469a', [
        (9, 10, b''),
        (55, 57, b''),
        (294, 295, b''),
        (318, 319, b''),
        (320, 323, b''),
        (324, 325, b''),
        (340, 341, b''),
        (1054, 1056, b''),
        (1125, 1136, b'    const bool reset = frame.reset || reuseGrid != lastReuseGrid;\n'),
        (1190, 1193, b''),
    ]),
    'OptiScaler/framegen/ffx/FSRFG_Dx12.cpp': ('c834f92dad578e6db4803ebccc475c7514f80079', '29dd3606b47d77094b4e96995ad8252f6cae93ac', [
        (606, 608, b'            if (state.currentFeature && state.activeFgInput == FGInput::Upscaler)\n                dfgPrepare.renderSize = { state.currentFeature->RenderWidth(), state.currentFeature->RenderHeight() };\n'),
        (952, 958, b'    if ((state.currentFeature == nullptr && state.activeFgInput == FGInput::Upscaler && !finalImageGuides) ||\n        state.fgChanged ||\n        fIndex < 0 || !IsActive() || (state.currentFeature && state.currentFeature->FrameCount() == 0))\n'),
    ]),
    'OptiScaler/framegen/openfg/OpenFG_Bridge.cpp': ('b61dbcab4edd4a23621f0e3dd51db705a90790ec', 'd450e2c77d10097add91dedc7883f4d1391a66e6', [
        (90, 92, b'// HUDFix finds it only on some frames in some games: left out until it was there HudlessSteady frames in a row.\n'),
        (93, 99, b'uint32_t s_hudlessWait = 0;\nbool s_hudlessUsed = false;\n'),
        (302, 303, b''),
        (596, 599, b'    if (in.hudless == nullptr)\n    {\n        if (s_hudlessUsed || s_hudlessWait > 0)\n            s_hudlessWait = HudlessSteady;\n    }\n    else if (s_hudlessWait > 0)\n    {\n        --s_hudlessWait;\n    }\n\n    s_hudlessUsed = in.hudless != nullptr && s_hudlessWait == 0;\n\n    if (s_hudlessUsed)\n'),
        (621, 626, b''),
        (629, 633, b''),
        (881, 882, b''),
    ]),
    'OptiScaler/framegen/openfg/OpenFG_Pacer.cpp': ('aaadfb0c6aee00ce42873aa7a65798be6bd4a1b5', '4708bfac64b493ffdedf79c758abd6504030ba4f', [
        (1, 2, b''),
        (46, 47, b''),
        (61, 62, b''),
        (216, 222, b'    if (fence->GetCompletedValue() >= value)\n'),
        (223, 226, b''),
        (229, 235, b'    static thread_local HANDLE e = CreateEventW(nullptr, FALSE, FALSE, nullptr);\n'),
        (236, 236, b'    fence->SetEventOnCompletion(value, e);\n'),
        (244, 246, b'    return fence->GetCompletedValue() >= value;\n'),
        (259, 260, b'    void Init(ID3D12Device* device, ID3D12CommandQueue* q)\n'),
        (261, 263, b''),
        (266, 268, b'        device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence));\n\n'),
        (269, 273, b'            device->CreateCommandAllocator(type, IID_PPV_ARGS(&a));\n\n        device->CreateCommandList(0, type, allocators[0], nullptr, IID_PPV_ARGS(&list));\n        list->Close();\n'),
        (280, 283, b'        if (fence->GetCompletedValue() < allocatorValue[current])\n            WaitFence(fence, allocatorValue[current], 1000);\n\n        allocators[current]->Reset();\n        list->Reset(allocators[current], nullptr);\n'),
        (288, 290, b'        list->Close();\n'),
        (292, 294, b'        queue->Signal(fence, ++value);\n'),
        (295, 296, b'        return value;\n'),
        (301, 303, b'        queue->Signal(fence, ++value);\n        return value;\n'),
        (305, 306, b'    void WaitIdle()\n'),
        (307, 308, b'        if (fence && value > 0)\n            WaitFence(fence, value, 2000);\n'),
        (359, 366, b''),
        (381, 384, b'        presentQueue->GetDevice(IID_PPV_ARGS(&_device));\n\n        _game.Init(_device, gameQueue);\n        _present.Init(_device, presentQueue);\n'),
        (424, 428, b''),
        (453, 455, b'        CreateBuffers();\n'),
        (470, 486, b'    ~Pacer()\n'),
        (497, 535, b'        _present.WaitIdle();\n        _game.WaitIdle();\n'),
        (585, 587, b''),
        (590, 591, b'        if (!_jobCv.wait_for(lock, std::chrono::milliseconds(30), [&] { return !_setBusy[s] || _stop; }) || _stop)\n'),
        (613, 614, b''),
        (620, 620, b'\n        // textures replaced a few seconds ago: nothing can still use them\n        while (!_graveyard.empty() && Clock::now() - _graveyard.front().since > std::chrono::seconds(3))\n        {\n            _graveyard.front().resource->Release();\n            _graveyard.pop_front();\n        }\n'),
        (628, 633, b''),
        (634, 635, b''),
        (638, 641, b'        frame.token = ++_token;\n'),
        (648, 671, b''),
        (682, 683, b'            if (_setBusy[i])\n'),
        (688, 690, b'        for (auto& set : _gens)\n            for (auto& g : set)\n'),
        (691, 692, b'                    _graveyard.push_back({ g, Clock::now() }), g = nullptr;\n'),
        (708, 721, b'        for (uint32_t i = 0; i < Sets; ++i)\n            for (uint32_t k = 0; k < n; ++k)\n                if (FAILED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d,\n                                                           D3D12_RESOURCE_STATE_COMMON, nullptr,\n                                                           IID_PPV_ARGS(&_gens[i][k]))))\n                {\n                    if (!_gensFailed)\n                        LOG_ERROR("OpenFG pacer: can\'t create the generated frame textures (out of VRAM?), trying again every 2 s");\n                    _genFormat = DXGI_FORMAT_UNKNOWN;\n                    _gensFailed = true;\n                    _gensFailedAt = Clock::now();\n                    return false;\n                }\n'),
        (747, 759, b'        for (uint32_t i = 0; i < Sets; ++i)\n            for (uint32_t k = _gensN; k < count; ++k)\n                if (_gens[i][k] == nullptr &&\n                    FAILED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, D3D12_RESOURCE_STATE_COMMON,\n                                                           nullptr, IID_PPV_ARGS(&_gens[i][k]))))\n                {\n                    if (!_gensFailed)\n                        LOG_ERROR("OpenFG pacer: can\'t create the generated frame textures for {} frames (out of VRAM?), trying again every 2 s", count);\n                    _gensFailed = true;\n                    _gensFailedAt = Clock::now();\n                    return false;\n                }\n'),
        (852, 853, b''),
        (860, 866, b'            _setBusy[_readySet] = false; // a frame handed over whose present never came\n'),
        (996, 997, b'            delete this;\n'),
        (1027, 1029, b'        Drain();\n'),
        (1201, 1203, b''),
        (1247, 1258, b''),
        (1304, 1305, b''),
        (1308, 1310, b''),
        (1360, 1363, b'            if (!WaitFence(_present.fence, _looseFence[loose], 30))\n'),
        (1364, 1367, b''),
        (1406, 1410, b'            LOG_WARN("OpenFG pacer: own presents still running after 250 ms, presenting Streamline\'s frame anyway");\n'),
        (1414, 1419, b''),
        (1421, 1423, b''),
        (1452, 1454, b''),
        (1472, 1475, b'                if (!WaitGame(job.realReady, "game queue behind Streamline\'s own present copy"))\n'),
        (1476, 1476, b'\n                CopyAndPresent(_loose[job.loose], D3D12_RESOURCE_STATE_COMMON, job.sync, job.flags, nullptr, 0, false);\n'),
        (1506, 1507, b'                                      : WaitGame(job.gensReady, "game queue behind the generated frames");\n'),
        (1631, 1633, b''),
        (1649, 1657, b'                CopyAndPresent(_gens[job.set][k], D3D12_RESOURCE_STATE_COMMON, job.sync, job.flags, nullptr, 0, false,\n                               std::max(target, Clock::now()));\n                ++_stats.generated;\n'),
        (1682, 1683, b'                if (!WaitGame(realReady, "game queue behind the real frame copy"))\n                    ++_stats.gameLate;\n'),
        (1684, 1686, b'                if (perGen && !MarkDone(job.set, job.token) &&\n                    !WaitMark(job.set, job.token, "real frame copy not done on the GPU", false))\n                    ++_stats.gameLate;\n'),
        (1688, 1703, b'                waitFor(realTarget - lead);\n                CopyAndPresent(_staging[job.set], D3D12_RESOURCE_STATE_COMMON, job.sync, job.flags, nullptr, 0, false,\n                               std::max(realTarget, Clock::now()));\n                ++_stats.shownReal;\n'),
        (1704, 1709, b'                // after the real frame\'s P line: hand-over -> generated ready, -> real present, picked up late, ready then\n                if (FILE* f = Trace())\n                    fprintf(f, "R %.3f %.3f %.3f %d %u\\n", readyMs,\n                            Ms(Clock::now() - job.start),\n                            Ms(markStart - job.start), (int) readyAtPickup, gens);\n'),
        (1711, 1721, b"                // the spacing of this real frame's presents (the frame time graph): longest, shortest, the first\n                if (gens > 0 && _jobGapFirst >= 0.0 && _jobGapMax < 100.0)\n                {\n                    _stats.gapLongSum += _jobGapMax;\n                    _stats.gapShortSum += _jobGapMin;\n                    _stats.gapFirstSum += _jobGapFirst;\n                    _stats.gapFirstLongest += _jobGapFirst >= _jobGapMax ? 1u : 0u;\n                    _stats.readyFirst += readyAtPickup ? 1u : 0u;\n                    ++_stats.gapJobs;\n                }\n"),
        (1722, 1730, b'                // how long the real frame waited between Streamline handing it over and its present\n                if (realArrived.time_since_epoch().count() != 0)\n                {\n                    const double d = Ms(Clock::now() - realArrived);\n                    _stats.delaySum += d;\n                    _stats.delayMax = std::max(_stats.delayMax, d);\n                    ++_stats.delayCount;\n                }\n'),
        (1731, 1739, b"                // the game's present (Evaluate) to the real frame's present: what the player feels\n                if (job.evaluated.time_since_epoch().count() != 0)\n                {\n                    const double d = Ms(Clock::now() - job.evaluated);\n                    _stats.e2rSum += d;\n                    _stats.e2rMax = std::max(_stats.e2rMax, d);\n                    ++_stats.e2rCount;\n                }\n"),
        (1740, 1748, b"                // the game's simulation start (its input) to the real frame's present\n                if (job.sim.time_since_epoch().count() != 0)\n                {\n                    const double d = Ms(Clock::now() - job.sim);\n                    _stats.s2rSum += d;\n                    _stats.s2rMax = std::max(_stats.s2rMax, d);\n                    ++_stats.s2rCount;\n"),
        (1756, 1759, b''),
        (1760, 1764, b''),
        (2351, 2355, b'        Copy(_game.Begin(), _loose[loose], D3D12_RESOURCE_STATE_COMMON, buffer, D3D12_RESOURCE_STATE_PRESENT);\n'),
        (2390, 2394, b'        Copy(_game.Begin(), _staging[set], D3D12_RESOURCE_STATE_COMMON, buffer, D3D12_RESOURCE_STATE_PRESENT);\n'),
        (2467, 2469, b'                WaitFence(_present.fence, _present.value - MaxCopiesAhead, 100);\n'),
        (2472, 2474, b'            if (afterGame)\n                _present.queue->Wait(_game.fence, afterGame);\n'),
        (2477, 2479, b'            if (index < _real.size() && _real[index] != nullptr && src != nullptr)\n'),
        (2482, 2484, b''),
        (2504, 2506, b''),
        (2516, 2518, b'                if (protect)\n                    _game.queue->Wait(_present.fence, copied);\n'),
        (2558, 2559, b'            s_lastOwnPresent = t.time_since_epoch().count();\n'),
        (2599, 2600, b'    void Drain()\n'),
        (2607, 2608, b'        _jobCv.wait_for(lock, std::chrono::milliseconds(500), [&] { return _jobs.empty() && !_busyPresenting; });\n'),
        (2613, 2641, b'        Drain();\n        _present.WaitIdle();\n        _game.WaitIdle();\n'),
        (2658, 2659, b''),
        (2663, 2665, b'        CreateBuffers();\n'),
        (2681, 2682, b''),
        (2723, 2724, b'    void CreateBuffers()\n'),
        (2726, 2728, b'        _inner->GetDesc1(&d1);\n'),
        (2752, 2757, b''),
        (2759, 2760, b'\n        if (_buffers.empty())\n            _buffers.push_back(nullptr);\n'),
        (2885, 2886, b'        switch (s_al2State.load())\n'),
        (2888, 2898, b'            out += "; driver Anti-Lag 2 sleep: not called by the game";\n'),
        (3030, 3031, b''),
        (3041, 3042, b''),
        (3065, 3066, b'    uint64_t _looseFence[Loose] {};\n'),
        (3073, 3074, b''),
        (3075, 3077, b''),
        (3144, 3145, b'    bool _busyPresenting = false;\n'),
        (3180, 3181, b''),
        (3280, 3281, b''),
        (3284, 3289, b''),
        (3296, 3297, b''),
        (3493, 3503, b''),
        (3510, 3517, b''),
    ]),
    'OptiScaler/framegen/openfg/OpenFG_Pacer.h': ('cd7b36b55d3623e75b57d20550f358ae4c5e3a40', '8ac50b5f03f51724d1d55a929a709f55f08e8f02', [
        (124, 125, b'// 2 turned off by its watch for the session (`why`)\n'),
        (126, 128, b''),
        (135, 137, b''),
    ]),
    'OptiScaler/framegen/xefg/XeFG_Dx12.cpp': ('eb53ae8fb9f969d8567f38003f911e61086957c6', '35d00df737c7e1ecdae77a82e796b74c47b58fff', [
        (1, 2, b''),
        (476, 478, b''),
        (989, 990, b'    auto currentFeature = State::Instance().currentFeature;\n'),
        (996, 997, b''),
        (1125, 1127, b'    if (XeFGProxy::SetUiCompositionState() != nullptr &&\n        Config::Instance()->FGXeFGUIComposition.value_or_default() != _uiComposition && IsUsingHudless(fIndex))\n'),
        (1128, 1130, b'        // To prevent XeLL issues\n        LOG_DEBUG("UI Composition state changed {}, skipping rendering for 10 frames", _uiComposition);\n        state.WAR_xefgRequestFGToggle = true;\n\n        _uiComposition = Config::Instance()->FGXeFGUIComposition.value_or_default();\n\n        auto uiState =\n            _uiComposition ? XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED : XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED;\n\n'),
        (1131, 1148, b'        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};\n#endif // !DONT_USE_XMX\n\n        auto uiResult = XeFGProxy::SetUiCompositionState()(_swapChainContext, uiState);\n\n        if (uiResult != XEFG_SWAPCHAIN_RESULT_SUCCESS)\n            LOG_ERROR("SetUiCompositionState error: {} ({})", magic_enum::enum_name(uiResult), (UINT) uiResult);\n'),
        (2089, 2091, b'        if (_swapChainContext && XeFGProxy::SetUiCompositionState() &&\n'),
        (2092, 2093, b'                XEFG_SWAPCHAIN_RESULT_SUCCESS)\n'),
        (2100, 2101, b'    if (!(hudVersion & 1) && _hud213 && _uiFence && _hud213->Retired(_uiFence->GetCompletedValue()))\n'),
    ]),
    'OptiScaler/framegen/xefg/XeFG_Dx12.h': ('e8211890fd9433fb35a501d6d0651a7d1d86eef9', '478446bfadb02e7c84246dab858d755b75254068', [
        (35, 36, b''),
    ]),
    'OptiScaler/hooks/D3D12_Hooks.cpp': ('4ef810583e6636badd5da7144e3b9238839eb6eb', 'dfd2e5c8108d4d6be1993ab5af91e01d50e154bd', [
        (1, 2, b''),
        (2723, 2757, b''),
        (2761, 2765, b'    auto result = o_SetResidencyPriority(This, NumObjects, ppObjects, pPriorities);\n'),
        (2766, 2767, b'    // HACK: AMD Windows 25.20 drivers fail in xess/xefg with E_INVALIDARG\n    // This hack allows them to work without the priority being actually set\n    if (FAILED(result))\n'),
        (2768, 2771, b'        auto callerModule = Util::GetCallerModule(_ReturnAddress());\n        auto xefgModule = XeFGProxy::Module();\n        auto xessModule = XeSSProxy::Module();\n\n        if (callerModule == xefgModule || callerModule == xessModule)\n'),
        (2772, 2780, b'            LOG_WARN("SetResidencyPriority failed, faking success for xess/xefg");\n            result = S_OK;\n'),
        (2783, 2800, b''),
        (3096, 3122, b'    ID3D12Device1* device12_1 = nullptr;\n    if (realDevice)\n        realDevice->QueryInterface(IID_PPV_ARGS(&device12_1));\n    else\n        InDevice->QueryInterface(IID_PPV_ARGS(&device12_1));\n'),
        (3123, 3125, b'    if (device12_1 /*&& isAMD*/)\n    {\n        PVOID* pVTable = *(PVOID**) device12_1;\n        o_SetResidencyPriority = (PFN_SetResidencyPriority) pVTable[46];\n        device12_1->Release();\n'),
        (3157, 3160, b'        if (o_SetResidencyPriority != nullptr)\n            DetourAttach(&(PVOID&) o_SetResidencyPriority, hkSetResidencyPriority);\n'),
        (3211, 3212, b''),
        (3289, 3292, b''),
        (3306, 3307, b''),
        (3382, 3385, b''),
        (3396, 3397, b''),
    ]),
    'OptiScaler/hooks/FG_Hooks.cpp': ('cf2fe965e42af0f23e62845f940afdf4f0633cc2', '1744119aafeb5b897f37deea4c8238c187a04399', [
        (1, 2, b''),
        (1268, 1269, b'        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)\n'),
        (1304, 1305, b''),
        (1449, 1450, b''),
        (1459, 1462, b''),
        (1463, 1470, b''),
    ]),
    'OptiScaler/hooks/Vulkan_Hooks.cpp': ('4c8ee86f3cf455e763b816de0cf67752738f9327', 'b71c9354b7dee4634012e7544049c150dee83092', [
        (1180, 1181, b'    if (auto vkFeature = dynamic_cast<IFeature_Vk*>(State::Instance().currentFeature); vkFeature != nullptr)\n'),
        (1185, 1186, b''),
        (1207, 1208, b'        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)\n'),
    ]),
    'OptiScaler/inputs/FG/FSR3_Dx12_FG.cpp': ('e04d729989488fed423e61ffc7f2336239b31ac5', 'ca42ad00c89b882ad9e7d34a911e09e2e93d125e', [
        (566, 573, b'    auto uf = State::Instance().currentFeature;\n\n    if (uf != nullptr && !uf->LowResMV())\n        _fgConst.flags |= FG_Flags::DisplayResolutionMVs;\n\n    if (uf != nullptr && !uf->JitteredMV())\n        _fgConst.flags |= FG_Flags::JitteredMVs;\n'),
    ]),
    'OptiScaler/low_latency/input/input_common.cpp': ('c3f67bbffd2f1f64f61aca8ff8956f54a017ed3b', '7d5dbdd01991cc17310d0e7e0417b5f2c670b785', [
        (68, 96, b''),
        (144, 146, b'            if (isInitialized)\n'),
        (157, 160, b'            current_tech->set_forced_mode(xefg_paced());\n            current_tech->set_low_latency_override(Config::Instance()->FN_ForceReflex.value_or_default());\n'),
        (1400, 1400, b'        // LatencyFlex and XeLL without XeFG fall apart with more than 1 generated DLSSG frame, AntiLag 2 only with\n        // Dynamic MFG (its frame types come from the presents, dlssg_present). Only when it starts, Force State can be\n        // changed back afterwards. The FPS Limiter doesn\'t care.\n        // Force State back at 2X or off\n\n        static bool lastMultiFrame = false;\n        bool multiFrame = state.dlssgLastSetMode == sl::DLSSGMode::eDynamic ||\n                          (state.dlssgDetectedInterpolationCount > 1 && activeOutput != LowLatencyMode::AntiLag2);\n\n        if (!std::exchange(lastMultiFrame, multiFrame) && multiFrame && activeOutput != LowLatencyMode::Reflex &&\n            activeOutput != LowLatencyMode::FpsLimiter && !xefgPaced &&\n            Config::Instance()->FN_ForceReflex.value_or_default() != ForceReflex::ForceEnable)\n        {\n\n            LOG_INFO("Multi frame generation, disabling {}", magic_enum::enum_name(activeOutput));\n            Config::Instance()->FN_ForceReflex.set_volatile_value(ForceReflex::ForceDisable);\n        }\n\n'),
        (1403, 1404, b'        auto lowLatencyOverride = Config::Instance()->FN_ForceReflex.value_or_default();\n'),
    ]),
    'OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp': ('7ad895d7dee69a81b705bc911ae00b2334ed4555', 'b9c142f9f5f29f89376aa95ecc64926adc5758c4', [
        (33, 41, b'    bool enabled = is_enabled();\n    const bool at4X = OpenFG::PacerOwnFrames() >= 3 || OpenFG::PacerOwnRecently() || OpenFG::PacerDynamic() ||\n                      (State::Instance().openFgActive && ReflexHooks::dlssgFrameCountToGenerate() >= 3);\n'),
        (53, 53, b"    // for the pacer's frame brake line (one line with the brake, every 5 s)\n    if (is_enabled() && at4X)\n        OpenFG::PacerAntiLagAt4X(al2At4XGaveUp ? 2 : wanted4X ? 1 : 0);\n\n"),
        (57, 58, b'    if (is_enabled() && at4X)\n'),
        (65, 72, b''),
        (77, 78, b'    if (enabled && at4X && ms > std::max(40.0, 2.5 * interval))\n'),
        (92, 93, b'    else if (enabled && at4X && interval > 0.0 && ms > 1.5 * interval)\n'),
        (125, 126, b'        sleeping += enabled ? 1u : 0u;\n'),
    ]),
    'OptiScaler/menu/i18n/keys.inl': ('77ef8c06b562280a9232c0c5a0066fa28df87edb', 'b64c3b72e441cefb2eb9073cc027d3086a5056c2', [
        (180, 181, b''),
        (193, 194, b''),
        (716, 717, b''),
        (974, 975, b''),
        (1055, 1056, b''),
        (1065, 1072, b''),
        (1097, 1099, b''),
        (1214, 1216, b''),
        (1264, 1265, b''),
        (1620, 1621, b''),
    ]),
    'OptiScaler/menu/i18n/tr.inl': ('903c59847f10876f1a2d9a4920ad98f083658135', 'f5361c344d7da0904e9f8ea280acf2ee346eab35', [
        (173, 174, b''),
        (191, 192, b''),
        (709, 710, b''),
        (970, 971, b''),
        (1052, 1053, b''),
        (1062, 1069, b''),
        (1094, 1096, b''),
        (1211, 1213, b''),
        (1261, 1262, b''),
        (1617, 1618, b''),
    ]),
    'OptiScaler/menu/menu_common.cpp': ('30eabc2abab1fc0e40f10783712f76047bc2c434', '0a95553d395d75c47c69d4342ab82250e1e412a4', [
        (2, 3, b''),
        (356, 357, b'static std::string NameWithVersion(IFeature* feature)\n'),
        (364, 365, b'static bool PluginUpscaler(IFeature* feature, std::string* name = nullptr, float* gpuTimeMs = nullptr)\n'),
        (668, 674, b'    if (!State::Instance().currentFeature)\n        return;\n\n    if (State::Instance().currentFeature->GetUpscalerType() == Upscaler::DLSSD)\n        State::Instance().newBackend = Upscaler::DLSSD;\n    else\n        State::Instance().newBackend = currentBackend;\n'),
        (820, 821, b'    if (auto feature = State::Instance().currentFeature)\n'),
        (955, 956, b''),
        (958, 960, b'        auto feature = State::Instance().currentFeature;\n\n        if (upscaler == currentUpscaler && !IsFsr(upscaler) && feature != nullptr)\n            return NameWithVersion(feature);\n'),
        (1249, 1250, b'static uint32_t GetPresetIndex(IFeature* feature, bool dlssd = false)\n'),
        (1518, 1519, b'        if (state.currentFeature && state.currentFeature->IsHdr())\n'),
        (2015, 2016, b'static void ObserveUpscaler(double now, bool fromOverlay)\n'),
        (2022, 2025, b'    auto* feature = state.currentFeature;\n    // The non-overlay Present path can run on another thread. Never dereference its borrowed pointer.\n    const bool active = native && feature && (!fromOverlay || (feature->IsInited() && !feature->IsFrozen()));\n'),
        (2052, 2053, b'                 cfg->DlssNrPresent.value_or_default(), feature != nullptr);\n'),
        (2107, 2108, b'    IFeature* currentFeature = nullptr;\n'),
        (2143, 2144, b'        ObserveUpscaler(now, true);\n'),
        (2346, 2347, b'                if (State::Instance().currentFeature != nullptr)\n'),
        (2348, 2349, b'                    auto upscalerType = State::Instance().currentFeature->GetUpscalerType();\n'),
        (9403, 9431, b''),
        (11629, 11630, b'static bool IsUpscalerActive(IFeature* feature) { return feature != nullptr && !feature->IsFrozen(); }\n'),
        (13249, 13251, b'    ctx.currentFeature = ctx.state.currentFeature;\n'),
    ]),
    'OptiScaler/menu/menu_overlay_base.cpp': ('15e1f583f4adfc0b6213a8dbe809dfe6de4262b7', '3e0976228eb1af7a652f38631787969f373134a4', [
        (85, 90, b''),
    ]),
    'OptiScaler/wrapped/wrapped_swapchain.cpp': ('495254b1762c764b5713e066fb813a0b2216a5ea', '8e163a2018efbf5b6048957e24fa57a3c338a447', [
        (472, 473, b'        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)\n'),
        (512, 513, b''),
        (563, 564, b'        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)\n'),
        (603, 604, b'    if (auto* feature = State::Instance().currentFeature)\n'),
    ]),
    'lemmylevni/Kur.ps1': ('7e9a98b9d3e7bd1fd91e685e07d4fdbfd3c61c72', '49ec405a881ed9a7c4ab692aa821d6c04930e497', [
        (2, 3, b'  Lemmylevni 2.1.20 \xe2\x80\x94 tek kurulum ve bak\xc4\xb1m men\xc3\xbcs\xc3\xbc.\n'),
        (29, 30, b'$geriAl = [Collections.Stack]::new()\n'),
        (32, 33, b''),
        (40, 41, b'function GeriAl {\n    # Replay only successful writes from this invocation, in reverse order.\n    while ($geriAl.Count) {\n        $kayit = $geriAl.Pop()\n        try {\n            Yazilabilir $kayit.Hedef -SadeceYol\n            if ($kayit.Yedek) { Yazilabilir $kayit.Yedek -SadeceYol }\n            if ((Sha256 $kayit.Hedef) -ne $kayit.Ozet) {\n                Yaz "Kurulum s\xc4\xb1ras\xc4\xb1nda de\xc4\x9fi\xc5\x9fen dosya korundu: $($kayit.Hedef)" \'Yellow\'\n            } elseif ($null -ne $kayit.Ini) {\n                DosyaYaz $kayit.Hedef { param($yol) [IO.File]::WriteAllBytes($yol, $kayit.Ini) }\n            } elseif ($kayit.Yedek) {\n                DosyaYaz $kayit.Hedef { param($yol) [IO.File]::Copy($kayit.Yedek, $yol) }\n            } else { [IO.File]::Delete($kayit.Hedef) }\n        } catch { Yaz "Geri al\xc4\xb1namad\xc4\xb1: $($kayit.Hedef) $($_.Exception.Message)" \'Yellow\' }\n    }\n}\n'),
        (67, 70, b"# Write beside the destination. A failed copy never truncates a working DLL or a manifest.\nfunction DosyaYaz([string]$hedef, [scriptblock]$yazici, [string]$beklenen = '') {\n    $tmp = Join-Path (Split-Path -Parent $hedef) ([IO.Path]::GetRandomFileName())\n"),
        (72, 73, b'        if ($beklenen -and (Sha256 $tmp) -ne $beklenen) { throw "Dosya do\xc4\x9frulanamad\xc4\xb1: $hedef" }\n        if ([IO.File]::Exists($hedef)) { [IO.File]::Replace($tmp, $hedef, [System.Management.Automation.Language.NullString]::Value) }\n        else { [IO.File]::Move($tmp, $hedef) }\n'),
        (173, 174, b"Yaz 'Lemmylevni 2.1.20' 'Cyan'\n"),
        (204, 205, b''),
        (214, 215, b''),
        (229, 230, b''),
        (290, 291, b''),
        (294, 295, b'    $y = $null\n'),
        (296, 298, b'        if ((Sha256 $hedef) -eq $ozet) {\n'),
        (299, 300, b''),
        (305, 312, b'        Copy-Item -LiteralPath $hedef -Destination $y -Force\n        # Modun \xc3\xb6nceki s\xc3\xbcr\xc3\xbcm\xc3\xbcn\xc3\xbc sakla ama kald\xc4\xb1rmada oyuna geri koyma.\n        if ($onceki.ContainsKey($goreli)) { $guncellemeler.Add("$yedekAdi|$goreli") }\n'),
        (315, 316, b'    try { DosyaYaz $hedef { param($yol) [IO.File]::Copy($kaynak, $yol) } $ozet }\n'),
        (317, 317, b'    $geriAl.Push(@{ Hedef=$hedef; Yedek=$y; Ozet=$ozet; Ini=$null })\n'),
        (324, 326, b''),
        (408, 409, b''),
        (440, 441, b''),
        (446, 447, b''),
        (456, 457, b''),
        (463, 467, b"        elseif ($s -match '^ozet=([a-f0-9]{64}) \\*(.+)$') { $ozetler[$Matches[2]] = $Matches[1] }\n"),
        (474, 475, b'             ($onceki.ContainsKey($kopru) -and (-not $ozetler.ContainsKey($kopru) -or $ozetler[$kopru] -eq $mevcutOzet))\n'),
        (483, 488, b'foreach ($hedef in @($kayit, $mevcutProxy, "$oyun\\$h\\OptiScalerDx9Host.exe", "$oyun\\$h\\OptiScaler.dll",\n                      "$oyun\\$h\\MochizukiNrRuntime.dll", "$oyun\\$h\\OptiScaler.ini")) { Yazilabilir $hedef }\n'),
        (491, 494, b'Get-ChildItem -LiteralPath (Join-Path $paket \'OptiScaler\') -Filter \'*.dll\' -File | Where-Object { AktifDosya $_.Name } | ForEach-Object { Kopyala $_.FullName "$h\\$($_.Name)" }\n'),
        (520, 520, b'    $geriAl.Peek().Ozet = Sha256 $ini\n'),
        (521, 521, b'    $geriAl.Peek().Ozet = Sha256 $ini\n'),
        (523, 523, b'    $oncekiIni = [IO.File]::ReadAllBytes($ini)\n'),
        (526, 532, b"$secim = MotorSec $(if (-not $yeniIni) { IniOku $ini 'DlssNr' 'NrBackend' })\nIniYaz $ini 'DlssNr' ([ordered]@{ NrBackend = $secim })\n"),
        (533, 545, b'if ($yeniIni) { $geriAl.Peek().Ozet = Sha256 $ini }\nelse { $geriAl.Push(@{ Hedef=$ini; Ozet=(Sha256 $ini); Ini=$oncekiIni; Yedek=$null }) }\n\n'),
        (551, 552, b'$icerik = @("# Lemmylevni 2.1.20 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { \'yeni\' } else { \'korundu\' })") +\n'),
        (553, 554, b''),
        (558, 559, b'$geriAl.Clear()\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_221.items():
    if file in REVIEW:
        if before != REVIEW[file][1]:
            raise ValueError("Unexpected 2.1.20 parent " + file)
        before = REVIEW[file][0]
    REVIEW[file] = (before, after, edits)


def undo_additions222(records):
    # This exact new header only carries the opt-in scene setting's status and range check.
    entry = (b"100644 blob c67de3097fc8d20845183b53a7b2f337c0972fc4\t"
             b"OptiScaler/framegen/xefg/XeFG_SceneThreshold.h\0")
    if records.count(entry) != 1:
        raise ValueError("Missing or modified 2.1.22 XeFG scene header")
    return records.replace(entry, b"")


# 2.1.22 against 9532cdcd. Only listed edits may be undone before the historical locks.
REVIEW_222 = {
    "OptiScaler/Config.cpp": (
        "97371453b6356550756d4d10fc2149f62d6b40fa", "c1db6b877506a4271da3c8634cb108072333f448", [
        (11, 12, b''),
        (13, 15, b''),
        (47, 85, b''),
        (384, 386, b''),
        (671, 674, b''),
        (1627, 1629, b''),
        (2045, 2050, b''),
    ]),
    "OptiScaler/Config.h": (
        "7b3acea451b9b2da8f224e23ca445fb5441944e3", "f86629809540aeae1687689605585cf13640e27b", [
        (359, 362, b''),
        (1524, 1525, b''),
    ]),
    "OptiScaler/Logger.cpp": (
        "70fa8a62a79870036d7ffd362f57ec0c9edf9af1", "2637ec6184502f6d769b41e654b15c8432fe9311", [
        (138, 141, b'                auto file_sink = std::make_shared<spdlog::sinks::basic_file_sink_mt>(logPath, true);\n'),
    ]),
    "OptiScaler/Util.cpp": (
        "fce85fc42aa91e04dbca5e0aac12a7c6347520e2", "238496fcca91ba3278d3e75c8ca095deb41151f8", [
        (1, 2, b''),
        (835, 846, b'    auto reason = pDevice->GetDeviceRemovedReason();\n'),
        (880, 891, b'    auto reason = pDevice->GetDeviceRemovedReason();\n'),
        (1162, 1162, b'    size_t remainingKB;\n'),
        (1165, 1186, b''),
        (1188, 1189, b'    auto* call = static_cast<StackSwitch*>(param);\n\n    try\n    {\n        spdlog::info("Util::RunWithStackHeadroom Only {} KB of stack left, continuing on a bigger one",\n                     call->remainingKB);\n        call->fn(call->context);\n    }\n    catch (...)\n    {\n        call->exception = std::current_exception();\n    }\n'),
        (1191, 1206, b'    SwitchToFiber(call->returnFiber);\n'),
        (1209, 1210, b'void Util::RunWithStackHeadroom(void (*fn)(void*), void* context)\n'),
        (1211, 1211, b'    constexpr size_t headroom = 512 * 1024;\n'),
        (1241, 1246, b''),
        (1250, 1251, b'    StackSwitch call { fn, context, returnFiber, remaining / 1024, nullptr };\n    void* fiber = returnFiber != nullptr\n                      ? CreateFiberEx(fiberCommit, fiberStack, FIBER_FLAG_FLOAT_SWITCH, StackSwitchProc, &call)\n                      : nullptr;\n'),
        (1252, 1256, b'    if (fiber == nullptr)\n'),
        (1269, 1272, b'    SwitchToFiber(fiber);\n    DeleteFiber(fiber);\n'),
    ]),
    "OptiScaler/Util.h": (
        "a99db3ac4b98166d12ed2d6822e62e18c1c7cee7", "b19d6f73fa625c810da5befb82f0b0c6b08f8e34", [
        (60, 61, b''),
        (62, 63, b''),
        (79, 85, b"// Calls fn on a stack that has at least 512 KB left. Some games make their render calls on threads with ~180 KB of\n// stack (e.g. Naughty Dog's job threads) and NGX/upscalers with everything hooked into them can need more than that.\n// A short stack gets swapped for a temporary fiber on the same thread, so thread_local/TLS, owned mutexes and the\n// thread id stay intact. Fiber-local storage (e.g. CRT errno / FlsAlloc slots) starts empty on the temporary fiber\n// and is freed by DeleteFiber, and SEH handlers / stack traces on the original stack do not cross the fiber boundary.\nvoid RunWithStackHeadroom(void (*fn)(void*), void* context);\n"),
        (86, 90, b'template <typename F> std::invoke_result_t<F&> RunWithStackHeadroom(F&& fn)\n'),
        (97, 98, b'        RunWithStackHeadroom([](void* context) { (*static_cast<decltype(wrapper)*>(context))(); }, &wrapper);\n'),
        (103, 104, b'        RunWithStackHeadroom([](void* context) { (*static_cast<decltype(wrapper)*>(context))(); }, &wrapper);\n'),
    ]),
    "OptiScaler/dllmain.cpp": (
        "23ff570c7fe6ebaa8558e13b0b1fe71825e6bbfb", "44148ef48747739feea5f4ccbd2afac6f27e9dc3", [
        (1, 2, b''),
        (3, 5, b''),
        (150, 151, b'        LOG_INFO("Agility SDK Path: {}", *path);\n'),
        (240, 256, b''),
        (1337, 1341, b'        RunAgilityUpgrade(GetDllNameWModule(&dx12NamesW));\n'),
        (1627, 1652, b''),
        (1875, 1877, b''),
        (1897, 1898, b''),
        (2310, 2311, b''),
        (2340, 2349, b'        spdlog::info("");\n        spdlog::info("DLL_PROCESS_DETACH");\n        spdlog::info("Unloading OptiScaler");\n        CloseLogger();\n'),
    ]),
    "OptiScaler/dlssnr/DlssNr_Menu.cpp": (
        "daa3a5801404f0027d7cb3b960dfd1f31ecbf242", "0cbf93d0df90e778792f9a03729febd76b0e2bd7", [
        (26, 27, b''),
        (33, 34, b''),
        (779, 780, b'    Unset(c->MochizukiContinuity);\n'),
        (972, 973, b''),
        (1057, 1059, b''),
        (1350, 1368, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "7c29d63331595c7979ca0f5dcae610b99fe7fbb0", "93e4959f4af054e6e3a7252f2b6c33e4e52a2101", [
        (3, 5, b''),
        (13, 14, b''),
        (110, 115, b''),
        (223, 225, b''),
        (226, 227, b''),
        (228, 233, b'void STDMETHODCALLTYPE Execute(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c) { ExecuteBatch(q, n, c); }\n'),
        (479, 480, b''),
        (567, 571, b''),
        (1234, 1235, b''),
        (1283, 1284, b''),
        (1336, 1347, b''),
        (1384, 1407, b''),
        (1497, 1499, b''),
        (1542, 1543, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdPreSr.h": (
        "505f11683338fc9969ae6bc8972a271853f30949", "8b8d52efe00cc2b4f31c3fd016f2f04ad425fe6c", [
        (45, 47, b''),
    ]),
    "OptiScaler/dlssnr/amd/Foveation.h": (
        "62d6dfc43ff08b6254006df638e3cf568950ff77", "7a9f056a22dd64926e6cc9af6c2271fa0c185fa1", [
        (1, 4, b''),
        (289, 301, b''),
        (309, 310, b'            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};\n            pd.pRootSignature = root.Get();\n            pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };\n            Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&out)));\n'),
        (314, 315, b''),
    ]),
    "OptiScaler/dlssnr/amd/GraphicsSnapshot.h": (
        "523a5acae579b528f39a08ffba8a3ea4e3891e46", "a92ce300003f3b8b496a03d36c3e1b43b4c37d5d", [
        (342, 344, b'        snap = GraphicsSnapshot {};\n'),
        (423, 425, b'        snap = GraphicsSnapshot {};\n'),
    ]),
    "OptiScaler/dlssnr/amd/GuideRepair.h": (
        "e912e0bf0d12965204c4d5ef566d883a65ee3479", "e4d0cf01e093ec8243ca0e0aaafdd5c7a7b476a4", [
        (23, 26, b''),
        (426, 437, b''),
        (438, 439, b''),
        (441, 446, b''),
        (451, 451, b'            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};\n            pd.pRootSignature = root_.Get();\n'),
        (452, 453, b''),
    ]),
    "OptiScaler/dlssnr/amd/PresentExperimental.h": (
        "d26a88d2348ca81e01ce53d040d3df513605fdca", "f7a80da814a669605906ea51b0bb6850aa771298", [
        (19, 20, b''),
        (31, 33, b''),
        (286, 287, b''),
        (288, 289, b''),
        (537, 538, b''),
        (556, 557, b''),
        (1096, 1100, b''),
        (1153, 1155, b''),
        (1175, 1177, b''),
        (1208, 1210, b''),
        (1314, 1315, b''),
        (1341, 1356, b''),
        (1363, 1367, b'            in.terminalImage = terminal && in.frameReuseEligible && strength <= 0.f;\n'),
        (1443, 1448, b''),
        (1462, 1464, b''),
        (1465, 1467, b''),
        (1709, 1711, b''),
        (1714, 1715, b'            if ((trace220 || (gridWatch.pending && gridWatch.selected)) && !ran)\n'),
        (1717, 1737, b'                                      bindLate ? &BindReference : nullptr, this);\n'),
        (1744, 1748, b''),
        (1985, 1986, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.cpp": (
        "fad859f7894207d26784f9ab5b020f5dec98469a", "dc8d94b483ecc5599e96ad1c17b91e457b84d145", [
        (676, 678, b'                                      ExecFn exec, bool* networkRan, BindOrigin bind, void* opaque)\n'),
        (726, 728, b''),
        (1005, 1021, b'        return declineFrame("mochizuki: previous frame not submitted (original Color; NO NR)");\n'),
        (1103, 1105, b'    if (frame.frameReuseEligible && api->getFeatures && (api->getFeatures() & MOCHIZUKI_NR_FEATURE_FRAME_REUSE))\n'),
        (1223, 1229, b''),
        (1366, 1370, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.h": (
        "56c8f22e62b2e6bfecb6abc6ee145313f685b570", "2bda554e3e45934f0d916c20b44c5f98ca4591d4", [
        (158, 159, b'                        void* opaque = nullptr);\n'),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h": (
        "6f124e3e9ca94b73cbf8bfbc8870fedb3d9a50e7", "dcc1e5f6ba112af6d4d49cbda7421ee999f772fc", [
        (136, 138, b''),
        (184, 189, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h": (
        "b5a4a751f2dd78b1e60a5061cccd34dfb272fe79", "94bfdc6b7f412e18b300ba07b427ea1c654bd268", [
        (30, 36, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp": (
        "c798adc1f1bea1db1467675eafd2ae8b86c199ac", "234f0039daee8dba805d8fe6f5723827dbde7abd", [
        (407, 409, b''),
        (1937, 1938, b'// The INT4 converter has already written the candidate pack. Verify its entire contents\n'),
        (2156, 2156, b'    return true;\n}\n\n// An optimized network\'s int4 weights from its FP8 pack, made by the core\'s own decoder with `tables`\' quantisation\n// tables (upstream\'s install.ps1 runs dlssnr-int4-weights.exe the same way) and kept in aco-cache once their SHA-256 is\n// the one in `hash`. False, with the reason logged.\nstatic bool MakeInt4Weights(const char* what, const std::filesystem::path& pack, const std::filesystem::path& tables,\n                            const std::filesystem::path& hash, const std::filesystem::path& out, bool smallFp8 = false,\n                            bool sink = false)\n{\n    namespace fs = std::filesystem;\n    std::error_code ec;\n    if (fs::is_regular_file(out, ec))\n        return true;\n    const fs::path tmp = out.wstring() + L".tmp";\n    const auto t0 = std::chrono::steady_clock::now();\n    std::string why;\n    if (nr::make_int4_weights(pack, tables, tmp, &why, smallFp8, sink))\n    {\n        const std::vector<uint8_t> wanted = ReadWhole(hash);\n        const std::string hex = WeightFileHash(tmp);\n        if (hex.empty())\n            why = "could not read them back";\n        else if (wanted.size() < 64 || hex.compare(0, 64, reinterpret_cast<const char*>(wanted.data()), 64))\n            why = "SHA-256 " + hex + ", not the one in " + hash.parent_path().filename().string();\n    }\n    else if (why.empty())\n        why = "the INT4 conversion failed";\n    if (why.empty())\n    {\n        fs::rename(tmp, out, ec);\n        if (ec)\n            why = "could not write them in aco-cache";\n    }\n    if (!why.empty())\n    {\n        fs::remove(tmp, ec);\n        nr::logf("[mochizuki] %s\'s int4 weights: %s", what, why.c_str());\n        return false;\n    }\n    nr::logf("[mochizuki] %s\'s int4 weights made in %.1f s", what,\n             std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());\n    return true;\n}\n\n// CC_SMALL_FP8_OPTIMIZED\'s weights (CC_SMALL_FP8_EXPERIMENTAL\'s successor, upstream 0.1.0): dlssnr-small.bin with\n// aco\\small-optimized\'s difference (its "performance/" entries added for Performance and Ultra Performance). At Ultra\n// Performance (`layers` 3) also its ViT int4 weights, from those with aco\\small-optimized-ultra\'s tables, and the ones\n// of the 1440p-class frames (vit-sink); `layers` drops to Performance when the int4 ones cannot be made. False when the\n// FP8 weights cannot be made (the core then builds CC_SMALL_FP8).\nstatic bool MakeSmallOptimizedWeights(int& layers)\n{\n    namespace fs = std::filesystem;\n    const fs::path data = fs::path(DataDirectory()) / L"dlssnr-amd", xroot = data / L"aco" / L"small-optimized";\n    const fs::path pack = data / L"aco-cache" / L"dlssnr-small-optimized.nrb";\n    if (!MakeWeights("CC_SMALL_FP8_OPTIMIZED", data / L"dlssnr-small.bin", xroot, L"CC_SMALL_FP8_OPTIMIZED.delta",\n                     L"CC_SMALL_FP8_OPTIMIZED.bin.sha256", pack))\n        return false;\n    if (layers < 3)\n        return true;\n    const fs::path uroot = data / L"aco" / L"small-optimized-ultra";\n    if (!MakeInt4Weights("CC_SMALL_FP8_OPTIMIZED", pack, uroot, uroot / L"CC_SMALL_FP8_OPTIMIZED_INT4.bin.sha256",\n                         data / L"aco-cache" / L"dlssnr-small-optimized-int4.nrb", true))\n    {\n        nr::logf("[mochizuki] CC_SMALL_FP8_OPTIMIZED runs at Performance instead of Ultra Performance");\n        layers = 2;\n        return true;\n    }\n    // without these the core runs Performance at the 1440p-class extents and says so\n    MakeInt4Weights("CC_SMALL_FP8_OPTIMIZED (1440p class)", pack, uroot,\n                    uroot / L"CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin.sha256",\n                    data / L"aco-cache" / L"dlssnr-small-optimized-int4-sink.nrb", true, true);\n    return true;\n}\n\n// CC_SILVER_AARDWOLD_OPTIMIZED\'s weights: dlssnr.bin with aco\\optimized\'s difference (its "performance/" entries added\n// for Performance and Ultra Performance). With `int4`, also its int4 layers\' weights, made from those by the core\'s own\n// decoder with int4-ultra\'s tables, which cover every level\'s (upstream\'s install.ps1 runs dlssnr-int4-weights.exe the\n// same way), checked against the hash in aco\\optimized. Seconds of CPU the first time: the builder thread only. False\n// when the FP8 weights cannot be made (the core then builds CC_SILVER_AARDWOLD); `int4` turns false when the int4 ones\n// cannot (the core then runs Quality).\nstatic bool MakeOptimizedWeights(bool& int4)\n{\n    namespace fs = std::filesystem;\n    const fs::path data = fs::path(DataDirectory()) / L"dlssnr-amd", oroot = data / L"aco" / L"optimized";\n    const fs::path pack = data / L"aco-cache" / L"dlssnr-optimized.nrb";\n    if (!MakeWeights("CC_SILVER_AARDWOLD_OPTIMIZED", data / L"dlssnr.bin", oroot, L"dlssnr-optimized.delta",\n                     L"dlssnr-optimized.sha256", pack))\n        return int4 = false;\n    const fs::path out = data / L"aco-cache" / L"dlssnr-optimized-int4.nrb";\n    std::error_code ec;\n    if (!int4 || fs::is_regular_file(out, ec))\n        return true;\n    const fs::path tmp = out.wstring() + L".tmp";\n    const auto t0 = std::chrono::steady_clock::now();\n    std::string why;\n    if (nr::make_int4_weights(pack, data / L"int4-ultra", tmp, &why))\n    {\n        const std::vector<uint8_t> wanted = ReadWhole(oroot / L"dlssnr-optimized-int4.sha256");\n        const std::string hash = WeightFileHash(tmp);\n        if (hash.empty())\n            why = "could not read them back";\n        else if (wanted.size() < 64 || hash.compare(0, 64, reinterpret_cast<const char*>(wanted.data()), 64))\n            why = "SHA-256 " + hash + ", not the one in aco\\\\optimized";\n    }\n    else if (why.empty())\n        why = "the INT4 conversion failed";\n    if (why.empty())\n    {\n        fs::rename(tmp, out, ec);\n        if (ec)\n            why = "could not write them in aco-cache";\n    }\n    if (!why.empty())\n    {\n        fs::remove(tmp, ec);\n        nr::logf("[mochizuki] CC_SILVER_AARDWOLD_OPTIMIZED\'s int4 weights: %s; its Optimized layers run at Quality",\n                 why.c_str());\n        int4 = false;\n        return true;\n    }\n    nr::logf("[mochizuki] CC_SILVER_AARDWOLD_OPTIMIZED\'s int4 weights made in %.1f s",\n             std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());\n'),
        (5002, 5005, b'    // dlssnr-amd\\build.pending while a network build runs. Still there when the next one starts, or renamed\n    // never finished: the game crashed or was closed during it. The next build logs every pipeline it compiles. A\n    // build that ends, built or failed, takes both away.\n'),
        (5007, 5009, b'        std::wstring pending = DataDirectory() + L"\\\\dlssnr-amd\\\\build.pending";\n        std::wstring failed = DataDirectory() + L"\\\\dlssnr-amd\\\\build.failed";\n        bool lastDied = GetFileAttributesW(pending.c_str()) != INVALID_FILE_ATTRIBUTES ||\n                        GetFileAttributesW(failed.c_str()) != INVALID_FILE_ATTRIBUTES;\n'),
        (5010, 5011, b'        BuildMarker()\n'),
        (5012, 5021, b'            if (FILE* f = _wfopen(pending.c_str(), L"wb"))\n                std::fclose(f);\n'),
        (5022, 5024, b'        ~BuildMarker()\n'),
        (5025, 5029, b'            DeleteFileW(pending.c_str());\n            DeleteFileW(failed.c_str());\n'),
        (5030, 5077, b''),
        (6667, 6672, b''),
        (7106, 7115, b''),
        (7710, 7712, b'    return MOCHIZUKI_NR_FEATURE_ANY_QUEUE | MOCHIZUKI_NR_FEATURE_RESERVE | MOCHIZUKI_NR_FEATURE_FRAME_REUSE;\n'),
    ]),
    "OptiScaler/framegen/ffx/FSRFG_Vk.cpp": (
        "2be2148c981c04af76ae0284b269e9b7c7402c9a", "2de8685fbd7c12859a1a77d59e5136ab1b283324", [
        (237, 241, b'        _retiredSwapchain = _swapchain;\n        ReleaseSwapchainContext();\n'),
        (380, 381, b''),
        (419, 420, b'void FSRFG_Vk::ReleaseSwapchainContext()\n'),
        (423, 426, b''),
        (427, 427, b"    // its views are of FFX's images\n    OpenFG::VkNativeRelease(false);\n"),
        (432, 437, b''),
        (440, 447, b"    // OpenFG's recordings ran on the game's queue, which FFX waited for above\n    OpenFG::VkMultiRelease(false);\n    OpenFG::ShutdownVk();\n"),
        (455, 456, b''),
        (460, 461, b'    ReleaseSwapchainContext();\n    return true;\n'),
        (465, 467, b'    ReleaseSwapchainContext();\n    OpenFG::VkMultiRelease(true);\n    OpenFG::VkNativeRelease(true);\n'),
        (1088, 1090, b'    const bool hdr10 = _swapchainFormat == VK_FORMAT_A2B10G10R10_UNORM_PACK32 &&\n'),
    ]),
    "OptiScaler/framegen/ffx/FSRFG_Vk.h": (
        "6ecacdb2b88139b78f8785bd20043583306d5815", "f2fa02ed5e313b48631bbbbfe58f4c7b7f28724b", [
        (67, 68, b'    void ReleaseSwapchainContext();\n'),
    ]),
    "OptiScaler/framegen/nvngx/Nvngx_FG.cpp": (
        "5640dbd9a7c9c50fd97e527e2c6d5847eea9cebc", "9f64673284f606e1b804eb64ee5e52f0f74a36b4", [
        (291, 292, b'    auto proxyHandle = new Nvngx_FG_Handle(lastIdCreated++ + NVNGX_PROVIDER_ID_OFFSET);\n\n    std::scoped_lock lock(proxyHandle->handleMutex);\n'),
        (295, 300, b'    *OutHandle = (NVSDK_NGX_Handle*) proxyHandle;\n'),
        (319, 325, b'    // LOG_TRACE("Handle received from the game: {:X}", (uint64_t) InHandle);\n\n    std::scoped_lock lock(((Nvngx_FG_Handle*) InHandle)->handleMutex);\n\n    auto result = provider->D3D12_ReleaseFeature(((Nvngx_FG_Handle*) InHandle)->nativeHandle);\n\n'),
        (326, 330, b'        delete InHandle;\n'),
        (414, 419, b'    std::shared_lock lock(((Nvngx_FG_Handle*) InFeatureHandle)->handleMutex);\n'),
        (471, 472, b'    return provider->D3D12_EvaluateFeature(InCmdList, ((Nvngx_FG_Handle*) InFeatureHandle)->nativeHandle, InParameters,\n'),
        (582, 583, b'    auto proxyHandle = new Nvngx_FG_Handle(lastIdCreated++ + NVNGX_PROVIDER_ID_OFFSET);\n'),
        (585, 590, b'    *OutHandle = (NVSDK_NGX_Handle*) proxyHandle;\n'),
        (611, 612, b'    auto proxyHandle = new Nvngx_FG_Handle(lastIdCreated++ + NVNGX_PROVIDER_ID_OFFSET);\n'),
        (615, 620, b'    *OutHandle = (NVSDK_NGX_Handle*) proxyHandle;\n'),
        (639, 645, b'    // LOG_TRACE("Handle received from the game: {:X}", (uint64_t) InHandle);\n\n    Nvngx_FG_Handle* ourHandle = (Nvngx_FG_Handle*) InHandle;\n    std::scoped_lock lock(ourHandle->handleMutex);\n\n    auto result = provider->VULKAN_ReleaseFeature(ourHandle->nativeHandle);\n\n'),
        (646, 650, b'        delete InHandle;\n'),
        (682, 684, b'    Nvngx_FG_Handle* ourHandle = (Nvngx_FG_Handle*) InFeatureHandle;\n'),
        (685, 687, b''),
    ]),
    "OptiScaler/framegen/nvngx/Nvngx_FG.h": (
        "0982f60ef22e219af633c4a95aad7c7849f04961", "43506e0093ea605072224421a3866965e9c183d2", [
        (15, 16, b'    struct Nvngx_FG_Handle\n'),
        (17, 37, b'        unsigned int id;\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.cpp": (
        "d450e2c77d10097add91dedc7883f4d1391a66e6", "a4e07a7f293e668de74e90a933248605c3bdb86a", [
        (5, 8, b''),
        (52, 62, b''),
        (194, 203, b''),
        (249, 259, b''),
        (435, 436, b''),
        (451, 452, b'                    s_reason = s_error(nullptr);\n'),
        (618, 620, b'        s_setOptions(s_ctx, sharp ? 0.25f : 0.f, uiRecompose);\n'),
        (927, 929, b''),
        (945, 947, b''),
        (955, 956, b'                  uint32_t width, uint32_t height, VkFormat format, bool hdr10)\n'),
        (957, 958, b'    if (s_vk.ctx != nullptr)\n'),
        (959, 961, b'        s_destroy(s_vk.ctx); // released two seconds later, or with ShutdownVk\n'),
        (963, 964, b''),
        (1010, 1023, b'    std::thread(\n        [physicalDevice, device, getDeviceProcAddr, width, height, format, dlssg, id, shaderDir, preset = s_vk.preset,\n'),
        (1025, 1027, b'            OfgCreateInfo ci {};\n'),
        (1046, 1048, b''),
        (1053, 1054, b''),
        (1059, 1060, b'            if (id != s_vkBuildId.load() || result != OFG_OK)\n'),
        (1061, 1062, b'                if (result != OFG_OK && id == s_vkBuildId.load())\n'),
        (1064, 1065, b'                    s_vk.reason = s_error(nullptr);\n'),
        (1069, 1070, b'                    (s_destroyNow ? s_destroyNow : s_destroy)(ctx); // never recorded\n'),
        (1077, 1088, b'        })\n        .detach();\n'),
        (1100, 1101, b''),
        (1165, 1166, b'    if (!Load() || s_prepareVk == nullptr || s_finishVk == nullptr || s_createVk == nullptr)\n'),
        (1229, 1231, b'    if (!Load() || s_createVk == nullptr || device == VK_NULL_HANDLE || cmd == VK_NULL_HANDLE)\n'),
        (1242, 1244, b''),
        (1252, 1253, b'        StartBuildVk(physicalDevice, device, getDeviceProcAddr, width, height, format, hdr10);\n'),
        (1261, 1263, b'        s_setOptions(s_vk.ctx, sharp ? 0.25f : 0.f, uiRecompose);\n'),
        (1274, 1276, b'        images[i] = { (uint64_t) x.image, (uint32_t) x.format, x.width, x.height };\n'),
        (1283, 1286, b'    fi.hudless = tex(2, in.hudless);\n'),
        (1303, 1308, b''),
        (1329, 1331, b'    OfgVkImage bb { (uint64_t) backbuffer.image, (uint32_t) backbuffer.format, backbuffer.width, backbuffer.height };\n'),
        (1338, 1345, b'        out[i] = { (uint64_t) outputs[i].image, (uint32_t) outputs[i].format, outputs[i].width, outputs[i].height };\n'),
        (1380, 1392, b''),
        (1395, 1397, b'    ++s_vkBuildId;\n'),
        (1398, 1407, b'    if (s_vk.ctx != nullptr)\n        (s_destroyNow ? s_destroyNow : s_destroy)(s_vk.ctx);\n\n    s_vk.ctx = nullptr;\n    s_vk.phase = Phase::Idle;\n    s_vk.width = 0;\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.h": (
        "b799cac77122f5cd99b190c957306e169a921d49", "1af8e2bebd0522307236b8fb38f8b0818430f8bc", [
        (128, 131, b''),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkGuides.cpp": (
        "6e2dc7cd55d59c93384ad33a58e0be731a95f1e2", "3da0419b327c2f38669f6913856569ff93ece2f4", [
        (9, 10, b''),
        (307, 309, b''),
        (311, 314, b'    *s = {};\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkMulti.cpp": (
        "9f47a58077725c46c77aea5d976cfd3cf707d992", "cbced2548e8ff9ece8c22692683de75662ae2a55", [
        (60, 61, b''),
        (251, 252, b'void FinishCurrent()\n'),
        (254, 255, b'        return;\n'),
        (260, 267, b"        vkWaitForFences(s_device, entry.own != VK_NULL_HANDLE ? 2 : 1, fences, VK_TRUE, 200'000'000ull);\n"),
        (272, 273, b''),
        (279, 282, b'    entryIndex = s_ringNext++ % kRing;\n    auto& entry = s_ring[entryIndex];\n'),
        (284, 287, b"    vkWaitForFences(s_device, fenceCount, fences, VK_TRUE, 1'000'000'000ull);\n"),
        (291, 293, b'        getImages(s_device, swapchain, &count, nullptr);\n'),
        (294, 297, b'        getImages(s_device, swapchain, &count, s_swapchainImages.data());\n'),
        (303, 308, b'    if ((result != VK_SUCCESS && result != VK_SUBOPTIMAL_KHR) || index >= s_swapchainImages.size())\n        return result == VK_SUCCESS ? VK_ERROR_OUT_OF_DATE_KHR : result;\n'),
        (312, 315, b'    vkResetFences(s_device, fenceCount, fences);\n    vkResetCommandBuffer(entry.copy, 0);\n'),
        (317, 319, b'    vkBeginCommandBuffer(entry.copy, &begin);\n'),
        (331, 333, b'    vkEndCommandBuffer(entry.copy);\n'),
        (349, 352, b'        vkResetCommandBuffer(entry.own, 0);\n        vkBeginCommandBuffer(entry.own, &begin);\n'),
        (354, 356, b'        vkEndCommandBuffer(entry.own);\n'),
        (487, 488, b'    if (s_queue == VK_NULL_HANDLE)\n'),
        (520, 521, b'void VkMultiRelease(bool device)\n'),
        (526, 527, b'        return;\n'),
        (528, 533, b'    if (s_queue != VK_NULL_HANDLE)\n        vkQueueWaitIdle(s_queue);\n'),
        (555, 556, b'        return;\n'),
        (573, 576, b''),
        (583, 584, b''),
        (586, 587, b''),
        (728, 730, b'        FinishCurrent();\n'),
        (740, 742, b'    FinishCurrent();\n'),
        (788, 790, b'        s_currentEntries[s_currentPresented++] = entry;\n'),
        (794, 799, b''),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkMulti.h": (
        "fe37969d85f80e0553a39e7ce21eddac31ab697c", "4bd475db50241771a5f0274f43cb65dfdcde59fa", [
        (34, 35, b'void VkMultiRelease(bool device);\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkNative.cpp": (
        "3ca3038172f3ed5dad5701980bc35bf27073d800", "a8ded3072ad5204cbd7ca764467966a901e339f7", [
        (69, 70, b'void ReleaseSwapchain()\n'),
        (71, 73, b'    Settle();\n'),
        (87, 88, b''),
        (93, 95, b'    ReleaseSwapchain();\n'),
        (187, 188, b'    valid = s_guides.Record(s_cmd, s_views[index], VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL);\n'),
        (212, 213, b''),
        (238, 239, b'    if (!VkNative() || device == VK_NULL_HANDLE || gameQueue == VK_NULL_HANDLE || s_device != VK_NULL_HANDLE)\n'),
        (240, 250, b''),
        (280, 281, b'void VkNativeRelease(bool device)\n'),
        (285, 288, b'        return;\n\n    ReleaseSwapchain();\n\n'),
        (289, 290, b'        return;\n'),
        (300, 301, b''),
        (326, 332, b'        ReleaseSwapchain(), s_swapchain = present.pSwapchains[0];\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkNative.h": (
        "7aab33c6242af211bca4fc81270395e8a3b15acc", "63813f7b485a91a2e1bea976c646ea703644d7d4", [
        (15, 16, b'void VkNativeRelease(bool device);\n'),
    ]),
    "OptiScaler/framegen/openfg/openfg_api.h": (
        "1b83d632f4a585c743a6ccac9a5b5e5bb9a914b9", "fa5e56ffcada5ab497053849b60f294409f02d16", [
        (7, 9, b' *      while the game still owns them, e.g. where an FG prepare pass runs).\n'),
        (35, 37, b''),
        (44, 45, b'#define OFG_RUNTIME_VERSION "0.1.4"\n'),
        (73, 86, b''),
        (93, 94, b''),
        (145, 146, b''),
        (147, 149, b''),
        (166, 171, b''),
        (225, 229, b''),
    ]),
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": (
        "35d00df737c7e1ecdae77a82e796b74c47b58fff", "be8ccb4b82aab89a0639ae1ace9219fa8dd3b017", [
        (3, 4, b''),
        (479, 481, b''),
        (579, 580, b''),
        (645, 688, b''),
        (852, 853, b''),
        (994, 995, b''),
        (1035, 1037, b'    if (_countNeedsReinit)\n'),
        (1117, 1118, b'    Deactivate();\n'),
        (1464, 1465, b'    XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES,\n                                    Config::Instance()->FGXeFGDebugView.value_or_default(), nullptr);\n    static bool lastOnlyFG = false;\n    if (lastOnlyFG != state.fgOnlyGenerated)\n'),
        (1466, 1489, b'        lastOnlyFG = state.fgOnlyGenerated;\n        XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION,\n                                        lastOnlyFG, nullptr);\n'),
        (1826, 1827, b'        Deactivate();\n'),
    ]),
    "OptiScaler/framegen/xefg/XeFG_Dx12.h": (
        "478446bfadb02e7c84246dab858d755b75254068", "05fe5bd7eee1f85955e2b1f8c7ebedef8144538d", [
        (36, 43, b''),
    ]),
    "OptiScaler/framegen/xefg/XeFG_DynamicCount.h": (
        "00fca4352b3f86f4b8f3613320fab56cae4c87ca", "a9efafb855deea61f795904ee70a1933e8417d28", [
        (1, 5, b''),
        (188, 200, b''),
        (275, 276, b'                    DownHeld(count);\n'),
        (302, 303, b'                DownHeld(count);\n'),
        (358, 360, b''),
        (400, 411, b'        if (Held(_tryHold, tryDown && !knownBad, nowMs) >= down.backoffMs)\n'),
        (412, 413, b''),
        (430, 432, b''),
        (563, 565, b''),
        (618, 619, b'    void DownHeld(int count)\n'),
        (620, 623, b'        if (Step& held = StepFrom(count + 1); held.failFps <= 0.0 || _checkBefore <= held.failFps * kLighter)\n'),
        (655, 657, b''),
        (668, 671, b'        step.backoffMs = std::min(step.backoffMs * (farShort ? 4.0 : 2.0), kMaxBackoffMs);\n'),
    ]),
    "OptiScaler/hooks/D3D11_Hooks.cpp": (
        "a6f16adad1d09ca0c76174185255c99f160dd386", "b159d5a1809d0d8ba70250cb129d64d1cdc35fbe", [
        (1, 2, b''),
        (97, 98, b''),
    ]),
    "OptiScaler/hooks/D3D12_Hooks.cpp": (
        "dfd2e5c8108d4d6be1993ab5af91e01d50e154bd", "dfc98508088565d9007ed054e13f0023b4eb42df", [
        (1, 2, b''),
        (2156, 2157, b''),
        (3071, 3072, b''),
    ]),
    "OptiScaler/hooks/D3D12_Hooks.h": (
        "9975931f9a7c0d9531f1815bf7d16ac8f5a3f8a6", "a7abee0d29b0e51a517b52a174a5d786b1189e64", [
        (3, 5, b''),
    ]),
    "OptiScaler/hooks/FG_Hooks.cpp": (
        "1744119aafeb5b897f37deea4c8238c187a04399", "a58e92b759b77fdf3371ce52e18fd639e5fe0a0e", [
        (1, 2, b''),
        (1175, 1178, b'    auto result = FGPresent(This, SyncInterval, Flags, nullptr);\n'),
        (1211, 1214, b'    auto result = FGPresent(This, SyncInterval, Flags, pPresentParameters);\n'),
        (1473, 1476, b''),
        (1486, 1488, b'        if (result == DXGI_ERROR_DEVICE_REMOVED && state.currentD3D12Device != nullptr)\n            Util::GetDeviceRemovedReason(state.currentD3D12Device);\n'),
    ]),
    "OptiScaler/hooks/Vulkan_Hooks.cpp": (
        "b71c9354b7dee4634012e7544049c150dee83092", "948f718d23098870c81f77b3543bdc07b7c50c58", [
        (17, 18, b''),
        (35, 36, b''),
        (69, 70, b''),
        (619, 623, b'static bool IsForeignCreate() { return State::Instance().vulkanSkipHooks && State::Instance().creatingD3DDevice; }\n'),
        (785, 797, b''),
        (801, 806, b''),
        (848, 859, b''),
        (1039, 1048, b"        // OpenRR in a Vulkan game: the runtime's kernels run on this device, so what they need goes in now (the\n        // runtime names it: extensions, features, one queue of its own). A device that refuses it is made again\n        // without, and Ray Reconstruction then stays with the other providers.\n"),
        (1050, 1051, b'        if (Config::Instance()->OpenNrRrEnabled.value_or_default() && !State::Instance().vulkanSkipHooks &&\n            !State::Instance().creatingD3DDevice && !IsDxgiBackedCaller(_ReturnAddress()) &&\n            IdentifyGpu::getPrimaryGpu().vendorId == VendorId::AMD &&\n'),
        (1052, 1056, b''),
        (1057, 1088, b'            result = o_vkCreateDevice(physicalDevice, &openRrInfo, pAllocator, pDevice);\n'),
        (1095, 1096, b'                result = o_vkCreateDevice(physicalDevice, createInfo, pAllocator, pDevice);\n'),
        (1097, 1097, b'        }\n        else\n        {\n            result = o_vkCreateDevice(physicalDevice, createInfo, pAllocator, pDevice);\n'),
        (1102, 1104, b''),
        (1343, 1349, b''),
        (1350, 1357, b''),
        (1757, 1760, b''),
        (1800, 1803, b''),
        (1808, 1811, b''),
        (1940, 1941, b''),
        (1977, 1980, b''),
        (2012, 2013, b''),
        (2065, 2068, b''),
        (2106, 2107, b''),
    ]),
    "OptiScaler/inputs/FG/FSR3_Dx12_FG.cpp": (
        "ca42ad00c89b882ad9e7d34a911e09e2e93d125e", "34c1b7b78796b6451a92b857cdf102ceab55286b", [
        (1, 2, b''),
        (596, 597, b'    *context = {};\n'),
    ]),
    "OptiScaler/inputs/NVNGX_DLSS_Dx11.cpp": (
        "29cd43de6e95b135b6e5d55f46328e2f8c00ed26", "29fb18939a8882e2a63aac0cfa34cc52bef8f108", [
        (1, 2, b''),
        (561, 562, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D11_CreateFeature(ID3D11DeviceContext* InDevCtx,\n'),
        (566, 572, b''),
        (673, 686, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D11_ReleaseFeature(NVSDK_NGX_Handle* InHandle)\n'),
        (745, 755, b''),
        (790, 791, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D11_EvaluateFeature(ID3D11DeviceContext* InDevCtx,\n'),
        (919, 928, b''),
    ]),
    "OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp": (
        "7528feec73a971a60a433e8ffa24e059435568eb", "9652567c77a899df2d93629dbed0db7811330cf9", [
        (1, 2, b''),
        (746, 747, b'    if (!OpenSr::Usable(D3D12Device->GetAdapterLuid()))\n'),
        (954, 955, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_CreateFeature(ID3D12GraphicsCommandList* InCmdList,\n'),
        (973, 974, b''),
        (989, 990, b'        if (*OutHandle)\n'),
        (1009, 1010, b'            if (*OutHandle)\n'),
        (1061, 1073, b''),
        (1115, 1116, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_ReleaseFeature(NVSDK_NGX_Handle* InHandle)\n'),
        (1152, 1152, b'            HandleToFeature.erase(handleId);\n'),
        (1236, 1252, b''),
        (1492, 1493, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_D3D12_EvaluateFeature(ID3D12GraphicsCommandList* InCmdList,\n'),
        (1536, 1541, b'    auto feature = HandleToFeature[handleId];\n    static size_t evalWithoutFG = 0;\n    bool fgCreated = std::any_of(HandleToFeature.begin(), HandleToFeature.end(),\n                                 [](const auto& pair) { return pair.second == NVSDK_NGX_Feature_FrameGeneration; });\n'),
        (1568, 1569, b'    else if (fgCreated)\n'),
        (1572, 1573, b'        if (evalWithoutFG == 6)\n'),
        (1710, 1719, b''),
    ]),
    "OptiScaler/inputs/NVNGX_DLSS_Vk.cpp": (
        "c7c639b44646ca78fff55f1a644d8568189b7dd0", "0e9c60b686280c2369a95f5b792ed3b7ec1f2ea4", [
        (1, 2, b''),
        (15, 16, b''),
        (795, 796, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_VULKAN_CreateFeature1(VkDevice InDevice, VkCommandBuffer InCmdList,\n'),
        (921, 932, b''),
        (963, 982, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_VULKAN_CreateFeature(VkCommandBuffer InCmdBuffer,\n'),
        (997, 998, b'        return result;\n'),
        (1008, 1009, b'            return result;\n'),
        (1012, 1013, b''),
        (1016, 1026, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_VULKAN_ReleaseFeature(NVSDK_NGX_Handle* InHandle)\n'),
        (1064, 1066, b''),
        (1076, 1081, b''),
        (1103, 1114, b'NVSDK_NGX_API NVSDK_NGX_Result NVSDK_NGX_VULKAN_EvaluateFeature(VkCommandBuffer InCmdList,\n'),
        (1257, 1261, b''),
        (1281, 1290, b''),
    ]),
    "OptiScaler/menu/i18n/keys.inl": (
        "b64c3b72e441cefb2eb9073cc027d3086a5056c2", "a5035b4ca868c43436f5c98b584b893237d73f04", [
        (183, 184, b''),
        (211, 212, b''),
        (244, 245, b''),
        (248, 249, b''),
        (315, 316, b''),
        (928, 929, b''),
        (988, 989, b''),
        (1025, 1026, b''),
        (1066, 1067, b''),
        (1090, 1091, b''),
        (1275, 1277, b''),
        (1372, 1373, b''),
        (1384, 1385, b''),
        (1525, 1526, b''),
        (1628, 1629, b''),
        (1637, 1638, b''),
        (1710, 1711, b''),
    ]),
    "OptiScaler/menu/i18n/tr.inl": (
        "f5361c344d7da0904e9f8ea280acf2ee346eab35", "f3bce9b83612deffa3252b3886a3500e1f33cc34", [
        (182, 183, b''),
        (210, 211, b''),
        (213, 214, b''),
        (245, 246, b''),
        (315, 316, b''),
        (925, 926, b''),
        (985, 986, b''),
        (1022, 1023, b''),
        (1063, 1064, b''),
        (1087, 1088, b''),
        (1272, 1274, b''),
        (1369, 1370, b''),
        (1381, 1382, b''),
        (1522, 1523, b''),
        (1601, 1602, b''),
        (1634, 1635, b''),
        (1707, 1708, b''),
    ]),
    "OptiScaler/menu/menu_common.cpp": (
        "0a95553d395d75c47c69d4342ab82250e1e412a4", "cafab5c417ba13049b3cc05aef568781c410be8d", [
        (22, 23, b''),
        (39, 40, b''),
        (81, 83, b''),
        (1072, 1076, b''),
        (1191, 1194, b''),
        (2489, 2490, b'        NrBadgeShown() ||\n'),
        (2689, 2700, b'    if (mode == 0 || !config->DlssNrCompareTags.value_or_default())\n'),
        (2707, 2725, b'    const bool swap = config->DlssNrCompareSwap.value_or_default();\n    const float split = mode == 1 ? 0.5f : std::clamp(config->DlssNrCompareSplit.value_or_default(), 0.0f, 1.0f);\n    const float splitX = split * screen.x;\n'),
        (2730, 2732, b'    const char* leftText = MenuLocale::Text(swap ? "DLSS NR : ON" : "DLSS NR : OFF");\n    const char* rightText = MenuLocale::Text(swap ? "DLSS NR : OFF" : "DLSS NR : ON");\n'),
        (3641, 3643, b'    if (state.api == DX12 && !usesRr && primaryGpu.vendorId != VendorId::Nvidia && currentBackend != Upscaler::OpenSr)\n'),
        (3644, 3647, b'        if (std::string openSrReason; !OpenSrOffered(&openSrReason))\n'),
        (3650, 3657, b''),
        (3916, 3920, b''),
        (8085, 8131, b''),
        (12321, 12324, b'    const float right = ImGui::GetContentRegionAvail().x;\n'),
        (12419, 12467, b''),
        (13402, 13403, b''),
    ]),
    "OptiScaler/menu/menu_common.h": (
        "c081bdf168e77ab79683975fdf7cd0879306b7b8", "26b7b0e8648fcfe5e11257609db7b7ab38326926", [
        (279, 281, b''),
    ]),
    "OptiScaler/menu/menu_overlay_dx.cpp": (
        "4439945ca0fe7ecb4a90b5925bccc06d798e600a", "33396ed0005a9665d3291446d24517c950de74ff", [
        (1, 2, b''),
        (989, 991, b''),
    ]),
    "OptiScaler/menu/menu_overlay_dx9.cpp": (
        "dbf6212a13734b1b0f5194a3439128da6cb44fe8", "e8be70a8b502c848a78612ab887c585f25c82429", [
        (1, 2, b''),
        (41, 42, b''),
    ]),
    "OptiScaler/menu/menu_overlay_gl.cpp": (
        "8448a2647477444f24bf1ca4c4d68467d10e2704", "f9f180c451957c25968550efd34c0824001e560d", [
        (1, 2, b''),
        (66, 68, b''),
    ]),
    "OptiScaler/menu/menu_overlay_vk.cpp": (
        "91aea00a9b7d458112fe174b756f98cdbdd0d9c8", "1d040a74f88af54d399e0f7e69a42fa13c11ff47", [
        (1, 2, b''),
        (661, 662, b''),
    ]),
    "OptiScaler/misc/FrameAudit221.h": (
        "fabe38bb85b166b2e61acff0a613862e4c331ae9", "964dd0242ec07d263ab466bd944174a01454fc23", [
        (1, 2, b''),
        (109, 110, b''),
    ]),
    "OptiScaler/resource.h": (
        "e0aa73090adc21e65da4abe148c6350f76d632ff", "f876c4379a12e09393fae7ee853c4b88f3454140", [
        (32, 33, b'#define VER_LEMMYLEVNI_VERSION "2.1.21"\n'),
        (34, 35, b'#define VER_FORK_TAG "-opennr+lemmylevni-2.1.21"\n'),
    ]),
    "OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp": (
        "b767d7395ffee20b3e335397d43d1d13b16845b1", "2b1645ad004e49b457128314494d1b2205a979ce", [
        (5, 7, b''),
        (1785, 1787, b'    std::unique_ptr<AmdPreSr::GraphicsSnap::ScopedCaptureSuppression> suppression;\n    AmdPreSr::GraphicsSnap::GraphicsSnapshot frozen {};\n    AmdPreSr::GraphicsSnap::RestorePlan restorePlan {};\n'),
        (1799, 1808, b'        AmdPreSr::GraphicsSnap::GraphicsSnapshot candidate {};\n'),
        (1839, 1840, b'            froze = AmdPreSr::GraphicsSnap::BuildRestorePlan(frozen, restorePlan);\n'),
        (1849, 1850, b'        suppression = std::make_unique<AmdPreSr::GraphicsSnap::ScopedCaptureSuppression>(listId, froze);\n'),
        (1855, 1856, b'        const bool restoredGraphics = replay && froze && restorePlan.count;\n'),
        (1857, 1858, b'            AmdPreSr::GraphicsSnap::ApplyRestorePlan(cmd, frozen, restorePlan);\n'),
    ]),
    "OptiScaler/upscalers/FeatureProvider_Vk.cpp": (
        "5b4102ca95f896d53cf24b192ff40a3819587b32", "8ed796f3dc6070f8322f7e2986a0903b6fd3c6a2", [
        (21, 22, b''),
        (86, 90, b''),
        (119, 120, b''),
        (135, 136, b'    if (upscaler != Upscaler::OpenNrRr)\n'),
        (207, 214, b''),
        (337, 342, b''),
    ]),
    "OptiScaler/upscalers/IFeature.h": (
        "fcb3c46f6a0278fa1f82f75a2e27eafa075c7028", "bed4adb78e58704868eb721401713165bd5dd721", [
        (85, 86, b''),
    ]),
    "OptiScaler/upscalers/IFeature_Dx12.cpp": (
        "74d9a1cae66b30d649d8c5844f6ab5439a4da9a8", "85b77c243eec2ea9ce613540ff2f92fa7cdab6e5", [
        (454, 455, b''),
    ]),
    "OptiScaler/upscalers/IFeature_Vk.cpp": (
        "4e3ee96e4e6c1dc8e9cc2279a32fecd49624b3b2", "9749e7a702f8173a43a212c0f7739eafc72d6938", [
        (650, 651, b''),
    ]),
    "OptiScaler/upscalers/IFeature_VkwDx12.cpp": (
        "02b3ba022c92253caa6c23247e650679904fd1a8", "b3c3c9d885ec82be84349844cd928dea87ecf485", [
        (279, 285, b''),
        (674, 675, b'        imageCreateInfo.format = !isDepthFormat ? InParam->Resource.ImageViewInfo.Format : VK_FORMAT_R32_SFLOAT;\n'),
        (703, 720, b''),
        (852, 853, b'                dstViewInfo.format = InParam->Resource.ImageViewInfo.Format;\n'),
        (864, 866, b'                if (!Config::Instance()->VulkanUseCopyForInputs.value_or_default())\n'),
        (1568, 1569, b'    if (!Config::Instance()->VulkanUseCopyForOutput.value_or_default())\n'),
        (1603, 1604, b'            srcViewInfo.format = vkOut.Format;\n'),
    ]),
    "OptiScaler/upscalers/opensr/OpenSrFeature_Dx12.cpp": (
        "0611afee6e7eb3900c1030489e6b6125f612bde7", "2695cddcde504428c32248187e8410f5071cb348", [
        (13, 14, b''),
        (20, 21, b''),
        (28, 29, b''),
        (55, 64, b''),
        (98, 103, b''),
        (184, 185, b'bool Usable(LUID adapter)\n'),
        (191, 192, b'    if (s_checked && IsEqualLUID(adapter, s_luid))\n'),
        (194, 196, b''),
        (266, 269, b'        s_reason = firstReason;\n'),
        (274, 275, b'        s_reason = "no nvngx_dlss.dll found, the weights are built from it (one of 310.5 or newer, as most recent games "\n                   "ship; or put one in the opensr folder)";\n'),
        (348, 419, b''),
        (456, 461, b'            if (item->queue.Get() && item->device.Get() &&\n                !item->marker.Arm(item->device.Get(), item->queue.Get()) &&\n'),
        (466, 467, b''),
        (518, 519, b'    if (!OpenSr::Usable(Device->GetAdapterLuid()))\n'),
        (570, 571, b'    // the runtime reads its L / M history filter from the process environment at Create\n    SetEnvironmentVariableA("OSR_RRL_FILTER", Config::Instance()->OpenSrHistoryFilter.value_or_default() ? "1" : "0");\n    SetEnvironmentVariableA("OSR_RRL_FAST", Config::Instance()->OpenSrFast.value_or_default() ? "1" : "0");\n    SetEnvironmentVariableA("OSR_RRL_TEX", Config::Instance()->OpenSrHistoryTexture.value_or_default() ? "1" : "0");\n'),
        (579, 581, b'        rc = s_api.Create(&info, &_context);\n'),
        (583, 584, b'    LOG_INFO("OpenSR: Create preset {} at {}x{} took {} ms, rc={}", preset, info.max_render_width,\n'),
        (590, 592, b"        // A preset the runtime does not build is the INI's choice, not a broken runtime\n        if (!(rc == OSR_INVALID_ARGUMENT && preset != OSR_PRESET_K))\n"),
        (608, 609, b'             preset == OSR_PRESET_M ? "M" : preset == OSR_PRESET_L ? "L" : "K", _maxRenderWidth, _maxRenderHeight,\n'),
        (838, 838, b"    // Output may be OptiScaler's own buffer ahead of RCAS or output scaling, so it is written from its origin (as FSR).\n"),
        (839, 844, b''),
    ]),
    "OptiScaler/upscalers/opensr/OpenSrFeature_Dx12.h": (
        "f72c9126b9b82fc17dedeadab9a7865cabfe199c", "b27d672582794e830030619df06c64793a2e8c43", [
        (10, 17, b'bool Usable(LUID adapter);\n'),
        (40, 41, b'    feature_version Version() override { return { 0, 1, 5 }; } // OSR_RUNTIME_VERSION\n'),
    ]),
    "OptiScaler/upscalers/opensr/opensr_api.h": (
        "cb4127f9efc7f4aca744330cdfea6964a3d67cf0", "aa14077903bf1fdb7fc78c62663afaddab934477", [
        (17, 18, b'#define OSR_RUNTIME_VERSION "0.1.5"\n'),
        (63, 66, b''),
        (76, 78, b''),
        (79, 83, b'// GENERAL go to TRANSFER_SRC / TRANSFER_DST and back). Inputs and output are copied (usage TRANSFER_SRC / TRANSFER_DST).\n'),
        (91, 92, b'    uint64_t view;             // VkImageView, may be 0 (then the runtime makes one)\n'),
        (94, 95, b'    uint32_t usage;            // VkImageUsageFlags known to the host (0: unknown)\n'),
    ]),
    "OptiScaler/wrapped/wrapped_swapchain.cpp": (
        "8e163a2018efbf5b6048957e24fa57a3c338a447", "11850025cc6291c7051d51ce4248d4a72558e690", [
        (739, 740, b'        if (presentResult == DXGI_ERROR_DEVICE_REMOVED)\n'),
        (744, 745, b'                    Util::GetDeviceRemovedReason(State::Instance().currentD3D11Device);\n'),
        (748, 749, b'                Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);\n'),
        (1221, 1224, b'        result = LocalPresent(_real, SyncInterval, Flags, nullptr, _device, _handle, _uwp, _singlePresentQueue);\n'),
        (1438, 1440, b'    if (result == DXGI_ERROR_DEVICE_REMOVED && State::Instance().currentD3D12Device != nullptr)\n        Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);\n'),
        (1601, 1604, b'        result = LocalPresent(_real1, SyncInterval, Flags, pPresentParameters, _device, _handle, _uwp, _singlePresentQueue);\n'),
        (1929, 1931, b'    if (result == DXGI_ERROR_DEVICE_REMOVED && State::Instance().currentD3D12Device != nullptr)\n        Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);\n'),
    ]),
    "lemmylevni/Kur.ps1": (
        "49ec405a881ed9a7c4ab692aa821d6c04930e497", "655fc4b6a6c8fb143a6b7e7b055a95e19de07272", [
        (2, 3, b'  Lemmylevni 2.1.21 \xe2\x80\x94 tek kurulum ve bak\xc4\xb1m men\xc3\xbcs\xc3\xbc.\n'),
        (173, 174, b"Yaz 'Lemmylevni 2.1.21' 'Cyan'\n"),
        (441, 442, b"$nrCopies = @(& (Join-Path $PSScriptRoot 'NrCopies.ps1') -PackageRoot $paket)\n"),
        (453, 455, b''),
        (456, 460, b'    foreach ($s in [IO.File]::ReadAllLines($kayit)) {\n'),
        (464, 467, b''),
        (472, 475, b''),
        (508, 508, b'foreach ($copy in $nrCopies) { Kopyala $copy.Source (Join-Path $h $copy.Target) }\n'),
        (555, 556, b''),
        (562, 563, b'$icerik = @("# Lemmylevni 2.1.21 kurulumu, son: $tarih", "ini=$(if ($iniBizim) { \'yeni\' } else { \'korundu\' })") +\n'),
        (568, 569, b'DosyaYaz $kayit { param($yol) [IO.File]::WriteAllLines($yol, $icerik, [Text.UTF8Encoding]::new($false)) }\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_222.items():
    if file in REVIEW:
        if before != REVIEW[file][1]:
            raise ValueError("Unexpected 2.1.21 parent " + file)
        before = REVIEW[file][0]
    REVIEW[file] = (before, after, edits)


def reverse(path, data):
    for layer in (REVIEW_222, REVIEW_221, REVIEW_220_FAST, REVIEW_220_TEST3, REVIEW_220_TEST2, REVIEW_220_CONTROL, REVIEW_220, REVIEW_219_RDNA4, REVIEW_219_TIP, REVIEW_219_NR_MENU, REVIEW_219_ONR, REVIEW_219, REVIEW_218_SADE, REVIEW_EDGE_LINE, REVIEW_SADE_VERSIONS, REVIEW_OPENNR081, REVIEW_RENK, REVIEW_REPAIR, REVIEW_RELEASE, REVIEW_SADE, REVIEW_EXTRAPOLATION, FINAL_217, EARLY_217):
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
