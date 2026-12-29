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
    camera = b"100644 blob 9cec7214ff308d898793d36548867c9c250490ec\tOptiScaler/framegen/CameraProjection.h\0"
    if records.count(camera) != 1:
        raise ValueError("Missing or modified 2.1.22 camera projection helper")
    records = records.replace(camera, b"")
    # Validate the complete new routing table before comparing pre-existing timing paths.
    route = (b"100644 blob d899434b121875cf600068127a9bc9ccda4d02bb\t"
             b"OptiScaler/framegen/openfg/OpenFG_Route.h\0")
    if records.count(route) != 1:
        raise ValueError("Missing or modified 2.1.22 OpenFG routing table")
    records = records.replace(route, b"")
    # This exact new header only carries the opt-in scene setting's status and range check.
    entry = (b"100644 blob c67de3097fc8d20845183b53a7b2f337c0972fc4\t"
             b"OptiScaler/framegen/xefg/XeFG_SceneThreshold.h\0")
    if records.count(entry) != 1:
        raise ValueError("Missing or modified 2.1.22 XeFG scene header")
    return records.replace(entry, b"")


# 2.1.22 against 9532cdcd. Only listed edits may be undone before the historical locks.
REVIEW_222 = {
    "OptiScaler.ini": (
        "ba836cd1641e37e6f81f459e90ed6eaf48fa2ce1", "e05fb9e0f329e85204c7f7781ee7781f795e609c", [
        (1826, 1826, b'; Use manual input polling instead of hooking WndProc\n; Might help games which does not capture inputs properly\n; As a downside it will not be able to block inputs when menu is open\n; true or false - Default (auto) is false\nManualInputPolling=auto\n\n'),
        (2185, 2187, b'; once from dlssnr.bin, at its first use, in dlssnr-amd\\aco-cache. MochizukiOptimizedLayers sets how far it goes:\n; Quality (no int4 layers), Balanced (int4 on some encoder, attention and feed-forward layers), Performance (also fixed\n; attention on the first full-resolution layers) or Ultra Performance (also more int4 layers, the fastest). A change\n; rebuilds the network while the frames keep the current one.\n; 0 quality, 1 balanced, 2 performance, 3 ultra (the words work too) - Default (auto) is 3\n'),
    ]),
    "OptiScaler/Config.cpp": (
        "97371453b6356550756d4d10fc2149f62d6b40fa", "acf55e972233148e6fa4c299e7bb3bff09ef3a44", [
        (11, 12, b''),
        (13, 15, b''),
        (47, 85, b''),
        (238, 239, b'            const bool canUseNvngxReplacement =\n                FGInput.value_or_default() == FGInput::NvngxFG || FGOutput.value_or_default() == FGOutput::DLSSG;\n\n'),
        (240, 241, b'                canUseNvngxReplacement && FGNvngxReplacementString.has_value())\n'),
        (382, 384, b''),
        (669, 672, b''),
        (731, 732, b'                readString("DlssNr", "MochizukiOptimizedLayers", true)\n                    .and_then(\n                        [](const std::string& v) -> std::optional<uint32_t>\n                        {\n                            if (v == "0" || v == "quality")\n                                return 0u;\n                            if (v == "1" || v == "balanced")\n                                return 1u;\n                            if (v == "2" || v == "performance")\n                                return 2u;\n                            if (v == "3" || v == "ultra" || v == "ultra performance" || v == "ultraperformance")\n                                return 3u;\n                            return std::nullopt;\n                        }));\n'),
        (763, 774, b''),
        (1494, 1495, b'                     GetBoolValue(Instance()->OpenFGUiRecompose.value_for_config()).c_str());\n'),
        (1505, 1506, b'                     GetBoolValue(Instance()->OpenFGFinalImage.value_for_config()).c_str());\n'),
        (1522, 1523, b'        if (auto FGNvngxReplacementHeld = Instance()->FGNvngxReplacement.value_for_config();\n'),
        (1623, 1625, b''),
        (2041, 2046, b''),
        (2154, 2170, b''),
    ]),
    "OptiScaler/Config.h": (
        "7b3acea451b9b2da8f224e23ca445fb5441944e3", "3ede5cd7cc53d98042e385a83321b24e0ab1f314", [
        (6, 7, b''),
        (128, 129, b''),
        (361, 364, b''),
        (426, 427, b"    // Its Optimized layers ([Network] OptimizedLayers): 0 Quality, 1 Balanced, 2 Performance, 3 Ultra Performance (the\n    // default, as upstream's). The words quality, balanced, performance and ultra are read too. A change rebuilds.\n"),
        (436, 437, b"    // Its level ([CC_SMALL_FP8_OPTIMIZED] Layers): 0 Quality (the default, as upstream's), 2 Performance (fixed\n    // attention on the pre block, pooled ViT keys at 4K-class frames), 3 Ultra Performance (Performance with the ViT's\n    // int4 layers); 1 Balanced runs Quality. The words are read too. A change rebuilds.\n"),
        (501, 537, b''),
        (1559, 1560, b''),
    ]),
    "OptiScaler/Logger.cpp": (
        "70fa8a62a79870036d7ffd362f57ec0c9edf9af1", "2637ec6184502f6d769b41e654b15c8432fe9311", [
        (138, 141, b'                auto file_sink = std::make_shared<spdlog::sinks::basic_file_sink_mt>(logPath, true);\n'),
    ]),
    "OptiScaler/OptiScaler.vcxproj": (
        "bdc047ca5f0ebca35593de705298a2611c832e37", "d6162ca01c4ce3f94fa8cebb79f33e7f8cf7fe18", [
        (208, 208, b'    <ClCompile Include="dlssnr\\amd\\CrashSnap.cpp"><PrecompiledHeader>NotUsing</PrecompiledHeader></ClCompile>\n'),
        (244, 247, b''),
        (334, 335, b''),
        (482, 483, b''),
        (708, 709, b''),
    ]),
    "OptiScaler/OptiScaler.vcxproj.filters": (
        "cdb0d14e4ce4bb13ebb0445136594bd6f2e4511f", "0cc5748e762b27eb2c9415a7f9e52e5890780e70", [
        (547, 550, b''),
        (1086, 1089, b''),
        (1876, 1879, b''),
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
        "23ff570c7fe6ebaa8558e13b0b1fe71825e6bbfb", "6eeea48d64f4047fc41bceee1e09f6830b8bc747", [
        (1, 2, b''),
        (3, 5, b''),
        (150, 151, b'        LOG_INFO("Agility SDK Path: {}", *path);\n'),
        (240, 256, b''),
        (1337, 1341, b'        RunAgilityUpgrade(GetDllNameWModule(&dx12NamesW));\n'),
        (1627, 1652, b''),
        (1875, 1877, b''),
        (1897, 1898, b''),
        (1940, 1946, b"        // image's optical-flow guides as their input.\n        const auto finalImageFgOutput = Config::Instance()->FGOutput.value_or_default();\n        const bool finalImageFgCapable =\n            finalImageFgOutput == FGOutput::XeFG || finalImageFgOutput == FGOutput::DLSSG ||\n            (finalImageFgOutput == FGOutput::OpenFG && Config::Instance()->OpenFGFinalImage.value_or_default());\n        if (Config::Instance()->DlssNrPresent.value_or_default() && finalImageFgCapable &&\n            Config::Instance()->FGInput.value_or_default() == FGInput::NoFG)\n"),
        (1947, 1951, b'            Config::Instance()->FGInput.set_volatile_value(FGInput::Upscaler);\n            LOG_INFO("Final-image NR: using optical-flow guides as {} input",\n                     magic_enum::enum_name(finalImageFgOutput));\n'),
        (1952, 1953, b"        // XeFG keeps the INI's motion vector and depth setup, the one a game's upscaler needs: the final image's\n        // optical flow is at output size, which is its render size (as under native AA), and its synthetic depth is a\n        // constant 0.5 either way round. Forcing high-res MVs here locked XeFG out once the game turned an upscaler on.\n        if (Config::Instance()->DlssNrPresent.value_or_default() &&\n            Config::Instance()->FGInput.value_or_default() == FGInput::Upscaler && !finalImageFgCapable)\n"),
        (1954, 1957, b'            // Final-image NR has no upscaler evaluation to supply OptiFG\'s motion/depth inputs.\n            Config::Instance()->FGInput.set_volatile_value(FGInput::NoFG);\n            Config::Instance()->FGOutput.set_volatile_value(FGOutput::NoFG);\n            Config::Instance()->FGEnabled.set_volatile_value(false);\n            LOG_WARN("Final-image NR: OptiFG Upscaler input requires a game upscaler; FG disabled for this session");\n'),
        (1958, 1964, b'        State::Instance().activeFgInput = Config::Instance()->FGInput.value_or_default();\n        State::Instance().activeFgOutput = Config::Instance()->FGOutput.value_or_default();\n\n        // OpenFG: on the game\'s DLSS-FG it serves Streamline\'s DLSS-FG calls as the NGX provider (the game\'s own\n        // switch and multiplier, Streamline\'s pacing, MFG), anywhere else it rides on the FSR FG swapchain (2X)\n        const bool openFgOutput = State::Instance().activeFgOutput == FGOutput::OpenFG;\n\n        if (openFgOutput && OpenFG::OnGameDlssg(State::Instance().activeFgInput))\n        {\n            State::Instance().activeFgInput = FGInput::NvngxFG;\n            State::Instance().activeFgOutput = FGOutput::NoFG;\n        }\n        else if (openFgOutput)\n        {\n            State::Instance().activeFgOutput = FGOutput::FSRFG;\n        }\n\n        State::Instance().activeFgNvngx = Config::Instance()->FGNvngxReplacement.value_or_default();\n\n        // Ensure valid FG configuration\n        if (State::Instance().activeFgOutput == FGOutput::NoFG && State::Instance().activeFgInput != FGInput::NoFG &&\n            State::Instance().activeFgInput != FGInput::NvngxFG &&\n            State::Instance().activeFgInput != FGInput::ForceXeLL)\n        {\n            spdlog::warn("FG Input {} without an FG Output, using none",\n                         magic_enum::enum_name(State::Instance().activeFgInput));\n            State::Instance().activeFgInput = FGInput::NoFG;\n        }\n\n        // The DLSSG output without an FG input has no instance of ours: the game\'s DLSS-FG runs as with no output\n        if (State::Instance().activeFgOutput == FGOutput::DLSSG && State::Instance().activeFgInput == FGInput::NoFG)\n        {\n            spdlog::info("FG Output DLSSG without an FG Input, the game\'s DLSSG runs as with no output");\n            State::Instance().activeFgOutput = FGOutput::NoFG;\n        }\n\n        if (State::Instance().activeFgInput != FGInput::NvngxFG && State::Instance().activeFgOutput != FGOutput::DLSSG)\n            State::Instance().activeFgNvngx = FGNvngxReplacement::None;\n\n        if (openFgOutput && State::Instance().activeFgInput == FGInput::NvngxFG)\n            State::Instance().activeFgNvngx = FGNvngxReplacement::OpenFG;\n\n        State::Instance().openFgActive = (openFgOutput && State::Instance().activeFgOutput == FGOutput::FSRFG) ||\n                                         State::Instance().activeFgNvngx == FGNvngxReplacement::OpenFG;\n\n        if (State::Instance().activeFgInput == FGInput::NvngxFG)\n            State::Instance().activeFgOutput = FGOutput::NoFG;\n\n        // XeFG input to XeFG output runs the game\'s own XeFG, without OptiScaler\'s FG pipeline\n        if (XeFGInputs::Passthrough())\n            State::Instance().activeFgOutput = FGOutput::NoFG;\n'),
        (2259, 2260, b''),
        (2289, 2298, b'        spdlog::info("");\n        spdlog::info("DLL_PROCESS_DETACH");\n        spdlog::info("Unloading OptiScaler");\n        CloseLogger();\n'),
    ]),
    "OptiScaler/dlssnr/DlssNr_Menu.cpp": (
        "daa3a5801404f0027d7cb3b960dfd1f31ecbf242", "0aec74e8ed13014dcb8c384e84264574acc5dc56", [
        (26, 27, b''),
        (33, 34, b''),
        (215, 216, b'    else if (config->NrPersonPartition.value_or_default())\n'),
        (248, 248, b'    const auto slider = [](const char* label, CustomOptional<float>& option)\n    {\n        float value = std::clamp(option.value_or_default(), 0.f, 1.f);\n        if (ImGui::SliderFloat(label, &value, 0.f, 1.f, "%.2f"))\n            option = value;\n    };\n'),
        (301, 301, b'    slider("HUD guard", config->LemmyHudGuard);\n    HelpMarker("While the camera moves, pixels on edges that never change are taken for the HUD (map, ammo,"\n               "\\ntext) and get the game\'s own pixels back, without NR. Builds up over a few frames of motion.");\n'),
        (321, 338, b''),
        (343, 344, b''),
        (349, 349, b'    if (!on)\n        return;\n    int model = std::clamp(config->NrPersonModel.value_or_default(), 0, 2);\n'),
        (358, 360, b''),
        (497, 498, b'static int PassMode217(Config* config)\n'),
        (504, 507, b'    if (ImGui::Combo("Passes mode", &mode, "Real passes\\0Sade\\0Fast extrapolation\\0Feedback\\0Hybrid\\0Edit strength\\0Interleaved\\0"))\n'),
        (508, 521, b''),
        (528, 529, b''),
        (551, 553, b''),
        (586, 594, b''),
        (596, 609, b''),
        (612, 623, b'        if (rebuilds(#name))                                                                                           \\\n'),
        (624, 634, b'        else if (std::string_view(#name).starts_with("MochizukiRenoFast"))                                               \\\n            FastStrengthSlider(label, config->name, lo, hi, def);                                                      \\\n        else if (float v = config->name.value_or_default(); ImGui::SliderFloat(label, &v, lo, hi, "%.2f"))             \\\n'),
        (665, 679, b''),
        (807, 807, b'    bool haloGuard = config->LemmyGuardHalo.value_or_default();\n    if (ImGui::Checkbox("Reduce bright edge halos", &haloGuard))\n        config->LemmyGuardHalo = haloGuard;\n    HelpMarker("Targets bright lines added by NR while trying to preserve the game\'s own lighting."\n               "\\nWhile Sade is chosen, its own rule takes back the white line between a character and the world.");\n\n'),
        (820, 828, b'    bool dualHalo = config->LemmyDualHalo.value_or_default();\n    if (ImGui::Checkbox("Reduce halos on both sides", &dualHalo))\n        config->LemmyDualHalo = dualHalo;\n'),
        (832, 836, b''),
        (839, 841, b'    HelpMarker("Only in Auto mode with valid motion vectors after upscaling. Manual stabilization takes priority.");\n'),
        (846, 847, b''),
        (862, 863, b'    Unset(c->MochizukiContinuity);\n'),
        (960, 966, b'    bool repair = config->LegacyFlowRepair.value_or_default();\n    if (ImGui::Checkbox("Repair motion at edges (test)", &repair))\n        config->LegacyFlowRepair = repair;\n    HelpMarker("Frame generation only: the ground beside a weapon, a subtitle or a post gets its own motion back."\n               "\\nNR, real frames and latency settings stay as they are. Costs some GPU time.");\n'),
        (968, 997, b"    // Lemmylevni 2.1.3: XeFG's opaque HUD layer (framegen/xefg/XeFG_Dx12.cpp, LEMMY_HUD213), the 32-bit bridge only.\n    // The experimental motion corrections of 2.1.2/2.1.3 were removed: on WARP none of them took away a measurable\n    // share of the trails.\n"),
        (998, 999, b'    if (bridge && !State::Instance().openFgActive)\n'),
        (1007, 1040, b'    if (engine != 1 || !ImGui::TreeNode("F5 (janblade)##details"))\n        return;\n    bool camera = config->LegacyFlowCamera.value_or_default();\n    if (ImGui::Checkbox("F5 camera model", &camera))\n        config->LegacyFlowCamera = camera;\n    bool edges = config->LegacyFlowEdges.value_or_default();\n    if (ImGui::Checkbox("F5 edge-aware matching", &edges))\n        config->LegacyFlowEdges = edges;\n    bool stillHud = config->LegacyFlowStillHud.value_or_default();\n    if (ImGui::Checkbox("F5 still HUD", &stillHud))\n        config->LegacyFlowStillHud = stillHud;\n    bool background = config->LegacyFlowBackground.value_or_default();\n    if (ImGui::Checkbox("F5 uncovered background", &background))\n        config->LegacyFlowBackground = background;\n    HelpMarker("Camera model: the whole picture\'s camera motion is tried for every block."\n               "\\nEdge-aware matching: depth and brightness keep blocks on their own surface."\n               "\\nStill HUD: pixels that stay the same keep zero motion."\n               "\\nUncovered background: newly visible background takes its surface\'s motion.");\n    ImGui::TreePop();\n'),
        (1045, 1046, b'    const int mode = PassMode217(config);\n'),
        (1096, 1097, b''),
        (1107, 1108, b'        bool automatic = config->MochizukiPreprocess.value_or_default() &&\n                         config->MochizukiPreprocessExposure.value_or_default() == 1u;\n        int exposure = automatic ? 1 : 0;\n        if (ImGui::Combo("Exposure", &exposure, "Game\\0Auto\\0"))\n'),
        (1109, 1111, b'            if (kind == Kind::Mochizuki)\n            {\n                config->MochizukiPreprocess = exposure == 1;\n                if (exposure == 1)\n                    config->MochizukiPreprocessExposure = 1u;\n            }\n'),
        (1112, 1112, b'        HelpMarker("The brightness the network sees the frame at. Game uses the exposure the game"\n                   "\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,"\n                   "\\ntoo dark or too bright, try the other one.");\n        if (kind == Kind::Mochizuki)\n            DeferredSlider("Model resolution", &config->MochizukiRenoResolutionScale, 0.33f, 1.0f, 1.0f);\n'),
        (1158, 1163, b''),
        (1174, 1176, b''),
        (1360, 1373, b'                if (!config->MochizukiRenoPassesMode.value_or_default() && renoPasses >= 2)\n                    MochizukiRenoTree(config, "Pass 2", 3);\n                if (!config->MochizukiRenoPassesMode.value_or_default() && renoPasses >= 3)\n                    MochizukiRenoTree(config, "Pass 3", 4);\n                if (!config->MochizukiRenoPassesMode.value_or_default() && renoPasses >= 4)\n                    MochizukiRenoTree(config, "Pass 4 and later", 5, "Passes 5 and later take these controls too.");\n'),
        (1377, 1378, b'                MochizukiRenoGroup(config, 6);\n'),
        (1399, 1400, b'                    bool prep = config->MochizukiPreprocess.value_or_default();\n                    if (ImGui::Checkbox("Enable##prep", &prep))\n                        config->MochizukiPreprocess = prep;\n                    HelpMarker(\n                        "Changes the picture the network is shown (exposure, display curve, contrast,"\n                        "\\nsaturation) and takes every change back out of its answer, so it changes how"\n                        "\\nthe network edits the frame, not the frame itself."\n                        "\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler"\n                        "\\n(a frame that turns green or grainy). The first time it is on the network is"\n                        "\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its"\n                        "\\nencoding curve. mochizuki0323\'s Preprocess.");\n'),
        (1401, 1401, b'                    int exposure = int(std::min(config->MochizukiPreprocessExposure.value_or_default(), 2u));\n                    if (ImGui::Combo("Exposure##prep", &exposure, "Off\\0Auto\\0Fixed (bias only)\\0"))\n                        config->MochizukiPreprocessExposure = uint32_t(exposure);\n'),
        (1449, 1454, b''),
        (1466, 1486, b''),
        (1488, 1489, b'                           "\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold"\n'),
        (1631, 1637, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "7c29d63331595c7979ca0f5dcae610b99fe7fbb0", "a3830a4d9376d4e2ac962ec34d817005411b6e0f", [
        (3, 6, b''),
        (14, 15, b''),
        (111, 116, b''),
        (224, 226, b''),
        (227, 228, b''),
        (229, 234, b'void STDMETHODCALLTYPE Execute(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* c) { ExecuteBatch(q, n, c); }\n'),
        (282, 289, b''),
        (377, 383, b''),
        (404, 404, b'    s.rtgi.enabled = cfg.AmdRtgiEnabled.value_or_default();\n    s.rtgi.quality = cfg.AmdRtgiQuality.value_or_default();\n    s.rtgi.denoiser = cfg.AmdRtgiDenoiser.value_or_default();\n    s.rtgi.inspect = cfg.AmdRtgiInspect.value_or_default();\n    s.rtgi.contact = cfg.AmdRtgiContact.value_or_default();\n    s.rtgi.saturation = cfg.AmdRtgiSaturation.value_or_default();\n    s.rtgi.radius = cfg.AmdRtgiRadius.value_or_default();\n    s.rtgi.mix = cfg.AmdRtgiMix.value_or_default();\n    s.rtgi.lighting = cfg.AmdRtgiLighting.value_or_default();\n    s.rtgi.occlusion = cfg.AmdRtgiOcclusion.value_or_default();\n    s.rtgi.ambient = cfg.AmdRtgiAmbient.value_or_default();\n    s.rtgi.thickness = cfg.AmdRtgiThickness.value_or_default();\n    s.rtgi.smoothness = cfg.AmdRtgiSmoothness.value_or_default();\n    s.rtgi.fade = cfg.AmdRtgiFade.value_or_default();\n    s.rtgi.fov = cfg.AmdRtgiFov.value_or_default();\n    s.rtgi.farPlane = cfg.AmdRtgiFarPlane.value_or_default();\n    s.look.enabled = cfg.AmdLookEnabled.value_or_default();\n    s.look.appearance = 2; // Single default profile; ignore legacy preset selections.\n    s.look.mix = cfg.AmdLookMix.value_or_default();\n    s.look.materialDetail = cfg.AmdLookMaterialDetail.value_or_default();\n    s.look.shapeDefinition = cfg.AmdLookShapeDefinition.value_or_default();\n    s.look.localLighting = cfg.AmdLookLocalLighting.value_or_default();\n    s.look.skinDetail = cfg.AmdLookSkinDetail.value_or_default();\n    s.look.skinSoftness = cfg.AmdLookSkinSoftness.value_or_default();\n    s.look.detectSkin = cfg.AmdLookDetectSkin.value_or_default();\n    s.look.specularControl = cfg.AmdLookSpecularControl.value_or_default();\n    s.look.highlightRollOff = cfg.AmdLookHighlightRollOff.value_or_default();\n    s.look.colourSeparation = cfg.AmdLookColourSeparation.value_or_default();\n    s.look.shadowDepth = cfg.AmdLookShadowDepth.value_or_default();\n    s.look.antiHalo = cfg.AmdLookAntiHalo.value_or_default();\n    s.look.flatAreaProtection = cfg.AmdLookFlatAreaProtection.value_or_default();\n    s.look.inspect = cfg.AmdLookInspect.value_or_default();\n    s.look.tone = cfg.AmdLookTone.value_or_default();\n    s.look.exposureEV = cfg.AmdLookExposureEV.value_or_default();\n    s.look.contrast = cfg.AmdLookContrast.value_or_default();\n    s.look.saturation = cfg.AmdLookSaturation.value_or_default();\n    s.look.highlightCompression = cfg.AmdLookHighlightCompression.value_or_default();\n'),
        (456, 457, b''),
        (544, 548, b''),
        (935, 937, b'        !policy.NrPersonPartition.value_or_default() && !policy.MochizukiPreprocess.value_or_default() &&\n'),
        (1212, 1213, b''),
        (1220, 1231, b'    const bool personReady = (personWanted || !DlssNr::Person::Worker().Off()) &&\n                             DlssNr::Person::Prepare(personWanted, Directory(), personModel, faceSize);\n    s.firstPass = personWanted && personPasses > 1;\n'),
        (1239, 1240, b'                          : personWanted ? "is off while person protection runs"\n'),
        (1255, 1258, b''),
        (1272, 1273, b''),
        (1325, 1336, b''),
        (1373, 1396, b''),
        (1397, 1406, b''),
        (1495, 1497, b''),
        (1535, 1536, b''),
        (1541, 1542, b''),
        (1652, 1658, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.h": (
        "feb45995466ad9bfbe09e6d35d68feb5188c2984", "7898356bff700cc83317b9f32de1fefba7314056", [
        (2, 3, b''),
        (34, 36, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdPreSr.h": (
        "505f11683338fc9969ae6bc8972a271853f30949", "9cc0f7523479f9b3e841f3c02517688f4c4dfcec", [
        (45, 48, b''),
        (77, 77, b'    LookSettings look;\n    RtgiSettings rtgi;\n'),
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
        "d26a88d2348ca81e01ce53d040d3df513605fdca", "fc11d8f88bb88f9f6e0f04454e95cf1a850565be", [
        (19, 20, b''),
        (31, 33, b''),
        (35, 36, b''),
        (76, 78, b''),
        (289, 290, b''),
        (291, 292, b''),
        (497, 498, b''),
        (541, 542, b''),
        (560, 561, b''),
        (1100, 1104, b''),
        (1157, 1159, b''),
        (1179, 1181, b''),
        (1212, 1214, b''),
        (1216, 1227, b''),
        (1329, 1330, b''),
        (1344, 1347, b''),
        (1359, 1374, b''),
        (1381, 1388, b'            in.terminalImage = terminal && in.frameReuseEligible && strength <= 0.f;\n'),
        (1393, 1395, b''),
        (1466, 1471, b''),
        (1485, 1487, b''),
        (1488, 1490, b''),
        (1732, 1734, b''),
        (1737, 1738, b'            if ((trace220 || (gridWatch.pending && gridWatch.selected)) && !ran)\n'),
        (1740, 1760, b'                                      bindLate ? &BindReference : nullptr, this);\n'),
        (1767, 1771, b''),
        (1774, 1781, b''),
        (2015, 2016, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.cpp": (
        "fad859f7894207d26784f9ab5b020f5dec98469a", "03d24ad84d39bdd19ad31877af9d61006eb014b5", [
        (2, 3, b''),
        (154, 164, b''),
        (257, 258, b''),
        (263, 268, b''),
        (277, 278, b''),
        (694, 696, b'                                      ExecFn exec, bool* networkRan, BindOrigin bind, void* opaque)\n'),
        (744, 746, b''),
        (1023, 1039, b'        return declineFrame("mochizuki: previous frame not submitted (original Color; NO NR)");\n'),
        (1121, 1123, b'    if (frame.frameReuseEligible && api->getFeatures && (api->getFeatures() & MOCHIZUKI_NR_FEATURE_FRAME_REUSE))\n'),
        (1240, 1253, b''),
        (1391, 1395, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.h": (
        "56c8f22e62b2e6bfecb6abc6ee145313f685b570", "2bda554e3e45934f0d916c20b44c5f98ca4591d4", [
        (158, 159, b'                        void* opaque = nullptr);\n'),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc": (
        "24d101cb73f321d532efba89150ec6c1fe64dec7", "77220096ac777173de9e3c464eaa84cabfb1d657", [
        (12, 13, b'      "Structure on skin, 0 to 1 (1 is the model\'s default). Needs the auto mask.")\n'),
        (38, 39, b'      "This pass\'s skin structure, 0 to 1 (1 is the model\'s default).")\n'),
        (54, 55, b'      "This pass\'s skin structure, 0 to 1 (1 is the model\'s default).")\n'),
        (70, 71, b'      "The skin structure of pass 4 and later, 0 to 1 (1 is the model\'s default).")\n'),
        (169, 178, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrApi.h": (
        "6f124e3e9ca94b73cbf8bfbc8870fedb3d9a50e7", "c1f11b8faba5f531dd343255ba051e79bd80c2c8", [
        (136, 140, b''),
        (186, 191, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h": (
        "b5a4a751f2dd78b1e60a5061cccd34dfb272fe79", "43f7115694705f27306a31ab1a8031bb5a3f3738", [
        (30, 38, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp": (
        "c798adc1f1bea1db1467675eafd2ae8b86c199ac", "f5db2e0164c6abb1c9b1bef70225f401de1655d2", [
        (407, 409, b''),
        (1937, 1938, b'// The INT4 converter has already written the candidate pack. Verify its entire contents\n'),
        (2156, 2156, b'    return true;\n}\n\n// An optimized network\'s int4 weights from its FP8 pack, made by the core\'s own decoder with `tables`\' quantisation\n// tables (upstream\'s install.ps1 runs dlssnr-int4-weights.exe the same way) and kept in aco-cache once their SHA-256 is\n// the one in `hash`. False, with the reason logged.\nstatic bool MakeInt4Weights(const char* what, const std::filesystem::path& pack, const std::filesystem::path& tables,\n                            const std::filesystem::path& hash, const std::filesystem::path& out, bool smallFp8 = false,\n                            bool sink = false)\n{\n    namespace fs = std::filesystem;\n    std::error_code ec;\n    if (fs::is_regular_file(out, ec))\n        return true;\n    const fs::path tmp = out.wstring() + L".tmp";\n    const auto t0 = std::chrono::steady_clock::now();\n    std::string why;\n    if (nr::make_int4_weights(pack, tables, tmp, &why, smallFp8, sink))\n    {\n        const std::vector<uint8_t> wanted = ReadWhole(hash);\n        const std::string hex = WeightFileHash(tmp);\n        if (hex.empty())\n            why = "could not read them back";\n        else if (wanted.size() < 64 || hex.compare(0, 64, reinterpret_cast<const char*>(wanted.data()), 64))\n            why = "SHA-256 " + hex + ", not the one in " + hash.parent_path().filename().string();\n    }\n    else if (why.empty())\n        why = "the INT4 conversion failed";\n    if (why.empty())\n    {\n        fs::rename(tmp, out, ec);\n        if (ec)\n            why = "could not write them in aco-cache";\n    }\n    if (!why.empty())\n    {\n        fs::remove(tmp, ec);\n        nr::logf("[mochizuki] %s\'s int4 weights: %s", what, why.c_str());\n        return false;\n    }\n    nr::logf("[mochizuki] %s\'s int4 weights made in %.1f s", what,\n             std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());\n    return true;\n}\n\n// CC_SMALL_FP8_OPTIMIZED\'s weights (CC_SMALL_FP8_EXPERIMENTAL\'s successor, upstream 0.1.0): dlssnr-small.bin with\n// aco\\small-optimized\'s difference (its "performance/" entries added for Performance and Ultra Performance). At Ultra\n// Performance (`layers` 3) also its ViT int4 weights, from those with aco\\small-optimized-ultra\'s tables, and the ones\n// of the 1440p-class frames (vit-sink); `layers` drops to Performance when the int4 ones cannot be made. False when the\n// FP8 weights cannot be made (the core then builds CC_SMALL_FP8).\nstatic bool MakeSmallOptimizedWeights(int& layers)\n{\n    namespace fs = std::filesystem;\n    const fs::path data = fs::path(DataDirectory()) / L"dlssnr-amd", xroot = data / L"aco" / L"small-optimized";\n    const fs::path pack = data / L"aco-cache" / L"dlssnr-small-optimized.nrb";\n    if (!MakeWeights("CC_SMALL_FP8_OPTIMIZED", data / L"dlssnr-small.bin", xroot, L"CC_SMALL_FP8_OPTIMIZED.delta",\n                     L"CC_SMALL_FP8_OPTIMIZED.bin.sha256", pack))\n        return false;\n    if (layers < 3)\n        return true;\n    const fs::path uroot = data / L"aco" / L"small-optimized-ultra";\n    if (!MakeInt4Weights("CC_SMALL_FP8_OPTIMIZED", pack, uroot, uroot / L"CC_SMALL_FP8_OPTIMIZED_INT4.bin.sha256",\n                         data / L"aco-cache" / L"dlssnr-small-optimized-int4.nrb", true))\n    {\n        nr::logf("[mochizuki] CC_SMALL_FP8_OPTIMIZED runs at Performance instead of Ultra Performance");\n        layers = 2;\n        return true;\n    }\n    // without these the core runs Performance at the 1440p-class extents and says so\n    MakeInt4Weights("CC_SMALL_FP8_OPTIMIZED (1440p class)", pack, uroot,\n                    uroot / L"CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin.sha256",\n                    data / L"aco-cache" / L"dlssnr-small-optimized-int4-sink.nrb", true, true);\n    return true;\n}\n\n// CC_SILVER_AARDWOLD_OPTIMIZED\'s weights: dlssnr.bin with aco\\optimized\'s difference (its "performance/" entries added\n// for Performance and Ultra Performance). With `int4`, also its int4 layers\' weights, made from those by the core\'s own\n// decoder with int4-ultra\'s tables, which cover every level\'s (upstream\'s install.ps1 runs dlssnr-int4-weights.exe the\n// same way), checked against the hash in aco\\optimized. Seconds of CPU the first time: the builder thread only. False\n// when the FP8 weights cannot be made (the core then builds CC_SILVER_AARDWOLD); `int4` turns false when the int4 ones\n// cannot (the core then runs Quality).\nstatic bool MakeOptimizedWeights(bool& int4)\n{\n    namespace fs = std::filesystem;\n    const fs::path data = fs::path(DataDirectory()) / L"dlssnr-amd", oroot = data / L"aco" / L"optimized";\n    const fs::path pack = data / L"aco-cache" / L"dlssnr-optimized.nrb";\n    if (!MakeWeights("CC_SILVER_AARDWOLD_OPTIMIZED", data / L"dlssnr.bin", oroot, L"dlssnr-optimized.delta",\n                     L"dlssnr-optimized.sha256", pack))\n        return int4 = false;\n    const fs::path out = data / L"aco-cache" / L"dlssnr-optimized-int4.nrb";\n    std::error_code ec;\n    if (!int4 || fs::is_regular_file(out, ec))\n        return true;\n    const fs::path tmp = out.wstring() + L".tmp";\n    const auto t0 = std::chrono::steady_clock::now();\n    std::string why;\n    if (nr::make_int4_weights(pack, data / L"int4-ultra", tmp, &why))\n    {\n        const std::vector<uint8_t> wanted = ReadWhole(oroot / L"dlssnr-optimized-int4.sha256");\n        const std::string hash = WeightFileHash(tmp);\n        if (hash.empty())\n            why = "could not read them back";\n        else if (wanted.size() < 64 || hash.compare(0, 64, reinterpret_cast<const char*>(wanted.data()), 64))\n            why = "SHA-256 " + hash + ", not the one in aco\\\\optimized";\n    }\n    else if (why.empty())\n        why = "the INT4 conversion failed";\n    if (why.empty())\n    {\n        fs::rename(tmp, out, ec);\n        if (ec)\n            why = "could not write them in aco-cache";\n    }\n    if (!why.empty())\n    {\n        fs::remove(tmp, ec);\n        nr::logf("[mochizuki] CC_SILVER_AARDWOLD_OPTIMIZED\'s int4 weights: %s; its Optimized layers run at Quality",\n                 why.c_str());\n        int4 = false;\n        return true;\n    }\n    nr::logf("[mochizuki] CC_SILVER_AARDWOLD_OPTIMIZED\'s int4 weights made in %.1f s",\n             std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());\n'),
        (4782, 4787, b'            geometry.motionFormat != DXGI_FORMAT_R16G16_FLOAT || geometry.motionWidth != oldW ||\n'),
        (5006, 5009, b'    // dlssnr-amd\\build.pending while a network build runs. Still there when the next one starts, or renamed\n    // never finished: the game crashed or was closed during it. The next build logs every pipeline it compiles. A\n    // build that ends, built or failed, takes both away.\n'),
        (5011, 5013, b'        std::wstring pending = DataDirectory() + L"\\\\dlssnr-amd\\\\build.pending";\n        std::wstring failed = DataDirectory() + L"\\\\dlssnr-amd\\\\build.failed";\n        bool lastDied = GetFileAttributesW(pending.c_str()) != INVALID_FILE_ATTRIBUTES ||\n                        GetFileAttributesW(failed.c_str()) != INVALID_FILE_ATTRIBUTES;\n'),
        (5014, 5015, b'        BuildMarker()\n'),
        (5016, 5025, b'            if (FILE* f = _wfopen(pending.c_str(), L"wb"))\n                std::fclose(f);\n'),
        (5026, 5028, b'        ~BuildMarker()\n'),
        (5029, 5033, b'            DeleteFileW(pending.c_str());\n            DeleteFileW(failed.c_str());\n'),
        (5034, 5081, b''),
        (6671, 6676, b''),
        (7110, 7124, b''),
        (7719, 7721, b'    return MOCHIZUKI_NR_FEATURE_ANY_QUEUE | MOCHIZUKI_NR_FEATURE_RESERVE | MOCHIZUKI_NR_FEATURE_FRAME_REUSE;\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonInference.h": (
        "36d6dbdb6b8f36d7f1733e2f83310e3e8edcafe6", "7f29684dbd0cfae9731702fb09ee45b782bb73ff", [
        (5, 6, b''),
        (32, 35, b''),
        (264, 271, b''),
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
        "b799cac77122f5cd99b190c957306e169a921d49", "f42a68880cc35cc84812bbf38f57dc3558feac39", [
        (60, 101, b''),
        (169, 172, b''),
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
    "OptiScaler/menu/i18n/cs.inl": (
        "3789fd236ca33a3ea7eea3a0f81a2a691c1621ca", "b6f6bddf944f852a670ed9a1ced72c2c87d5da65", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "M\xc4\x9bn\xc3\xad obraz, kter\xc3\xbd se s\xc3\xadti ukazuje (expozice, k\xc5\x99ivka displeje, kontrast,\\nsytost), a ka\xc5\xbedou zm\xc4\x9bnu z jej\xc3\xad odpov\xc4\x9bdi zase odebere, tak\xc5\xbee m\xc4\x9bn\xc3\xad to, jak\\ns\xc3\xad\xc5\xa5 sn\xc3\xadmek upravuje, ne sn\xc3\xadmek samotn\xc3\xbd.\\n\\nAuto expozice pom\xc3\xa1h\xc3\xa1 hr\xc3\xa1m, kter\xc3\xa9 svou expozici upscaleru nep\xc5\x99ed\xc3\xa1vaj\xc3\xad\\n(sn\xc3\xadmek zezelen\xc3\xa1 nebo zrn\xc3\xad). P\xc5\x99i prvn\xc3\xadm zapnut\xc3\xad se s\xc3\xad\xc5\xa5 jednou sestav\xc3\xad\\nznovu. Auto nebo pevn\xc3\xa1 expozice nahrad\xc3\xad d\xc4\x9blitel RenoDX f\xc3\xa1ze a k\xc5\x99ivka jej\xc3\xad\\nk\xc3\xb3dovac\xc3\xad k\xc5\x99ivku. Preprocess od mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Znovuslo\xc5\xbeen\xc3\xad HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Br\xc3\xa1n\xc3\xad duch\xc5\xafm v HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Umo\xc5\xben\xc3\xad p\xc5\x99epsat pom\xc4\x9br ka\xc5\xbed\xc3\xa9ho presetu zvl\xc3\xa1\xc5\xa1\xc5\xa5\\nPozor, ne ka\xc5\xbed\xc3\xa1 hra podporuje ka\xc5\xbed\xc3\xbd preset kvality\\n\\n1.5x na 1080p obrazovce znamen\xc3\xa1 intern\xc3\xad rozli\xc5\xa1en\xc3\xad 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "P\xc5\x99epsat v\xc5\xa1e" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "P\xc5\x99epsat podle presetu kvality" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "P\xc5\x99ep\xc3\xad\xc5\xa1e ka\xc5\xbed\xc3\xbd preset upscaleru nastavenou hodnotou\\n\\n1.5x na 1080p obrazovce znamen\xc3\xa1 intern\xc3\xad rozli\xc5\xa1en\xc3\xad 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Pr\xc5\xafchody 5 a dal\xc5\xa1\xc3\xad berou tato nastaven\xc3\xad taky." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Vyhlazuje mal\xc3\xa9 zm\xc4\x9bny neur\xc3\xa1ln\xc3\xadho efektu mezi sn\xc3\xadmky pod\xc3\xa9l pohybov\xc3\xbdch vektor\xc5\xaf\\nhry, po runtimu a p\xc5\x99ed upscalerem. Zm\xc4\x9bny v\xc4\x9bt\xc5\xa1\xc3\xad ne\xc5\xbe pr\xc3\xa1h\\nprojdou a vlastn\xc3\xad obraz hry z\xc5\xafstane nedot\xc4\x8den\xc3\xbd. 0 to vypne; vy\xc5\xa1\xc5\xa1\xc3\xad hodnoty m\xc5\xaf\xc5\xbeou\\nzm\xc4\x9bk\xc4\x8dit jemn\xc3\xbd detail v pohybu." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Jas, se kter\xc3\xbdm s\xc3\xad\xc5\xa5 vid\xc3\xad obraz. Game pou\xc5\xbeije expozici, kterou\\np\xc5\x99ed\xc3\xa1 hra; Auto ji zm\xc4\x9b\xc5\x99\xc3\xad z obrazu. Kdy\xc5\xbe obraz zezelen\xc3\xa1, zrn\xc3\xad,\\nje moc tmav\xc3\xbd nebo moc sv\xc4\x9btl\xc3\xbd, zkuste tu druhou." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll chyb\xc3\xad" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll chyb\xc3\xad" },\n'),
    ]),
    "OptiScaler/menu/i18n/de.inl": (
        "3024086d8e55642dadd9947d36ecf923f0426596", "3df8bfb7e15a11541dfa382c5adfdc1846d2a711", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xc3\x84ndert das Bild, das dem Netz gezeigt wird (Belichtung, Display-Kurve, Kontrast,\\nS\xc3\xa4ttigung), und nimmt jede \xc3\x84nderung aus seiner Antwort wieder heraus; es \xc3\xa4ndert also,\\nwie das Netz den Frame bearbeitet, nicht den Frame selbst.\\n\\nAuto-Belichtung hilft bei Spielen, die ihre Belichtung nicht an den Upscaler \xc3\xbcbergeben\\n(ein Frame, der gr\xc3\xbcn oder k\xc3\xb6rnig wird). Beim ersten Einschalten wird das Netz einmal\\nneu gebaut. Auto- oder feste Belichtung ersetzt den Divisor der RenoDX-Stufe, und eine Kurve\\nderen Encoding-Kurve. Preprocess von mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "HUD neu zusammensetzen" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Verhindert Geisterbilder im HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Damit \xc3\xbcberschreibst du das Verh\xc3\xa4ltnis jedes Presets einzeln\\nBeachte, dass nicht jedes Spiel jedes Qualit\xc3\xa4ts-Preset unterst\xc3\xbctzt\\n\\n1.5x auf einem 1080p-Bildschirm hei\xc3\x9ft 720p interne Aufl\xc3\xb6sung\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Alles \xc3\xbcberschreiben" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Override pro Qualit\xc3\xa4ts-Preset" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xc3\x9cberschreibt jedes Upscaler-Preset mit dem eingestellten Wert\\n\\n1.5x auf einem 1080p-Bildschirm hei\xc3\x9ft 720p interne Aufl\xc3\xb6sung\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Durchl\xc3\xa4ufe ab 5 nutzen diese Regler ebenfalls." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Gl\xc3\xa4ttet kleine \xc3\x84nderungen des neuronalen Effekts von Frame zu Frame entlang der\\nBewegungsvektoren des Spiels, nach der Runtime und vor dem Upscaler. \xc3\x84nderungen \xc3\xbcber\\nder Schwelle gehen durch, und das Bild des Spiels bleibt unber\xc3\xbchrt. 0 schaltet es aus;\\nh\xc3\xb6here Werte k\xc3\xb6nnen feine Details in Bewegung weichzeichnen." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Die Helligkeit, mit der das Netz das Bild sieht. Game nimmt die Belichtung,\\ndie das Spiel liefert; Auto misst sie am Bild. Wird das Bild gr\xc3\xbcn, k\xc3\xb6rnig,\\nzu dunkel oder zu hell, probiere die andere." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll fehlt" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll fehlt" },\n'),
    ]),
    "OptiScaler/menu/i18n/es.inl": (
        "359c0c8daf3978eb2f4bb4abe7503d16edc45602", "a60846e93b8f2c2d9748d4481a40fc52b6120d19", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Cambia la imagen que se le muestra a la red (exposici\xc3\xb3n, curva de pantalla, contraste,\\nsaturaci\xc3\xb3n) y deshace cada cambio en su respuesta, as\xc3\xad que cambia c\xc3\xb3mo\\nla red edita el fotograma, no el fotograma en s\xc3\xad.\\n\\nLa exposici\xc3\xb3n autom\xc3\xa1tica ayuda en juegos que no entregan su exposici\xc3\xb3n al escalador\\n(un fotograma que se vuelve verde o granulado). La primera vez que se activa, la red se\\nrecompila una vez. La exposici\xc3\xb3n autom\xc3\xa1tica o fija sustituye al divisor de la etapa RenoDX, y una\\ncurva a su curva de codificaci\xc3\xb3n. El Preprocesado de mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Recomponer HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Evita el efecto fantasma en el HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Te deja forzar el ratio de cada preset por separado\\nTen en cuenta que no todos los juegos admiten todos los presets de calidad\\n\\n1.5x en una pantalla 1080p significa una resoluci\xc3\xb3n interna de 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Forzar todo" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Forzar por preset de calidad" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Fuerza todos los presets del escalador al valor definido\\n\\n1.5x en una pantalla 1080p significa una res. interna de 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Las pasadas 5 y posteriores tambi\xc3\xa9n usan estos controles." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Suaviza los cambios peque\xc3\xb1os del efecto neuronal entre fotogramas siguiendo los vectores de\\nmovimiento del juego, despu\xc3\xa9s del runtime y antes del escalador. Los cambios mayores que el umbral\\npasan tal cual, y la imagen propia del juego no se toca. 0 lo desactiva; los valores altos pueden\\nsuavizar el detalle fino en movimiento." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "El brillo con el que la red ve la imagen. Game usa la exposici\xc3\xb3n que\\nentrega el juego; Auto la mide de la imagen. Si la imagen se ve verde, granulada,\\ndemasiado oscura o demasiado clara, prueba la otra." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "Falta amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "Falta libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/fr.inl": (
        "af1d82233a30b4675b3aeea436566d1faefe459c", "97a3e74fdf5e86dd405d34be00476656a04d6366", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Modifie l\'image montr\xc3\xa9e au r\xc3\xa9seau (exposition, courbe d\'affichage, contraste,\\nsaturation) et retire chaque changement de sa r\xc3\xa9ponse : \xc3\xa7a change la fa\xc3\xa7on dont\\nle r\xc3\xa9seau retouche l\'image, pas l\'image elle-m\xc3\xaame.\\n\\nL\'exposition auto aide les jeux qui ne donnent pas leur exposition \xc3\xa0 l\'upscaler\\n(une image qui vire au vert ou devient granuleuse). \xc3\x80 la premi\xc3\xa8re activation, le\\nr\xc3\xa9seau est recompil\xc3\xa9 une fois. L\'exposition auto ou fixe remplace le diviseur de l\'\xc3\xa9tape\\nRenoDX, et une courbe sa courbe d\'encodage. Le Preprocess de mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Recomposer le HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xc3\x89vite les images fant\xc3\xb4mes du HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Permet de forcer le ratio de chaque preset individuellement\\n\xc3\x80 noter : tous les jeux ne prennent pas en charge tous les presets de qualit\xc3\xa9\\n\\n1.5x sur un \xc3\xa9cran 1080p donne une r\xc3\xa9solution interne de 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Tout forcer" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Forcer par preset de qualit\xc3\xa9" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Remplace tous les presets d\'upscaler par la valeur r\xc3\xa9gl\xc3\xa9e\\n\\n1.5x sur un \xc3\xa9cran 1080p donne une r\xc3\xa9s. interne de 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Les passes 5 et suivantes prennent aussi ces contr\xc3\xb4les." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Lisse les petits changements de l\'effet neuronal d\'une image \xc3\xa0 l\'autre, le long des vecteurs de\\nmouvement du jeu, apr\xc3\xa8s le runtime et avant l\'upscaler. Les changements au-dessus du seuil\\npassent tels quels, et l\'image du jeu n\'est pas touch\xc3\xa9e. 0 le d\xc3\xa9sactive ; des valeurs plus hautes\\npeuvent adoucir les d\xc3\xa9tails fins en mouvement." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "La luminosit\xc3\xa9 \xc3\xa0 laquelle le r\xc3\xa9seau voit l\'image. Game utilise l\'exposition\\nfournie par le jeu ; Auto la mesure sur l\'image. Si l\'image devient verte, granuleuse,\\ntrop sombre ou trop claire, essayez l\'autre." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll est manquant" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll est manquant" },\n'),
    ]),
    "OptiScaler/menu/i18n/hr.inl": (
        "e7c216891f9dd2fa637a9821d95ed430ded44cb3", "433ab85f375dabfd583b1d4817646a248bd80516", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Mijenja sliku koja se pokazuje mre\xc5\xbei (ekspozicija, krivulja prikaza, kontrast,\\nzasi\xc4\x87enost) i svaku promjenu vadi natrag iz njezina odgovora, pa mijenja na\xc4\x8din\\nna koji mre\xc5\xbea ure\xc4\x91uje okvir, a ne sam okvir.\\n\\nAuto ekspozicija poma\xc5\xbee igrama koje ne predaju svoju ekspoziciju upscaleru\\n(okvir koji pozeleni ili postane zrnat). Kad se prvi put uklju\xc4\x8di, mre\xc5\xbea se\\njednom ponovno gradi. Auto ili fiksna ekspozicija zamjenjuje djelitelj RenoDX faze, a krivulja\\nnjezinu krivulju kodiranja. mochizuki0323ov Preprocess." },\n'),
        (704, 704, b'{ "HUD recompose", "Ponovno slaganje HUD-a" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Sprje\xc4\x8dava duhove na HUD-u" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Omogu\xc4\x87uje nadja\xc4\x8davanje omjera svakog preseta zasebno\\nImaj na umu da ne podr\xc5\xbeava svaka igra svaki preset kvalitete\\n\\n1.5x na 1080p zaslonu zna\xc4\x8di internu rezoluciju od 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Nadja\xc4\x8daj sve" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Nadja\xc4\x8daj po presetu kvalitete" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Nadja\xc4\x8dava svaki preset upscalera postavljenom vrijedno\xc5\xa1\xc4\x87u\\n\\n1.5x na 1080p zaslonu zna\xc4\x8di internu rez. od 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Prolazi 5 i kasniji tako\xc4\x91er koriste ove kontrole." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Zagla\xc4\x91uje male promjene neuronskog efekta od okvira do okvira du\xc5\xbe vektora kretanja\\nigre, nakon runtimea i prije upscalera. Promjene ve\xc4\x87e od praga\\nprolaze, a slika same igre ostaje netaknuta. 0 isklju\xc4\x8duje; vi\xc5\xa1e vrijednosti mogu\\nomek\xc5\xa1ati fine detalje u pokretu." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Svjetlina s kojom mre\xc5\xbea vidi sliku. Game koristi ekspoziciju koju\\nigra predaje; Auto je mjeri iz slike. Ako slika postane zelena, zrnata,\\npretamna ili presvijetla, probajte drugu." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "nedostaje amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "nedostaje libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/hu.inl": (
        "718eaf19c5af348884ab5308a48ae36ac7d87981", "70f30bb2d9e2d088685350e916aabeef8e304683", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "A h\xc3\xa1l\xc3\xb3zatnak mutatott k\xc3\xa9pet v\xc3\xa1ltoztatja (expoz\xc3\xadci\xc3\xb3, megjelen\xc3\xadt\xc3\xa9si g\xc3\xb6rbe, kontraszt,\\ntel\xc3\xadtetts\xc3\xa9g), \xc3\xa9s minden v\xc3\xa1ltoztat\xc3\xa1st visszavesz a v\xc3\xa1lasz\xc3\xa1b\xc3\xb3l, \xc3\xadgy azt m\xc3\xb3dos\xc3\xadtja,\\nhogyan szerkeszti a h\xc3\xa1l\xc3\xb3zat a k\xc3\xa9pkock\xc3\xa1t, nem mag\xc3\xa1t a k\xc3\xa9pkock\xc3\xa1t.\\n\\nAz Auto expoz\xc3\xadci\xc3\xb3 azokn\xc3\xa1l a j\xc3\xa1t\xc3\xa9kokn\xc3\xa1l seg\xc3\xadt, amelyek nem adj\xc3\xa1k \xc3\xa1t az expoz\xc3\xadci\xc3\xb3jukat\\na felsk\xc3\xa1l\xc3\xa1z\xc3\xb3nak (bez\xc3\xb6ld\xc3\xbcl\xc5\x91 vagy szemcs\xc3\xa9s k\xc3\xa9pkocka). Els\xc5\x91 bekapcsol\xc3\xa1sakor a h\xc3\xa1l\xc3\xb3zat\\negyszer \xc3\xbajra\xc3\xa9p\xc3\xbcl. Az auto vagy fix expoz\xc3\xadci\xc3\xb3 a RenoDX fokozat oszt\xc3\xb3j\xc3\xa1t v\xc3\xa1ltja ki, a g\xc3\xb6rbe\\npedig a k\xc3\xb3dol\xc3\xb3g\xc3\xb6rb\xc3\xa9j\xc3\xa9t. mochizuki0323 Preprocess funkci\xc3\xb3ja." },\n'),
        (704, 704, b'{ "HUD recompose", "HUD \xc3\xbajra\xc3\xb6ssze\xc3\xa1ll\xc3\xadt\xc3\xa1sa" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Megakad\xc3\xa1lyozza a HUD szellemk\xc3\xa9p\xc3\xa9t" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Minden preset ar\xc3\xa1ny\xc3\xa1t k\xc3\xbcl\xc3\xb6n fel\xc3\xbclb\xc3\xadr\xc3\xa1lhatod\\nNem minden j\xc3\xa1t\xc3\xa9k t\xc3\xa1mogat minden min\xc5\x91s\xc3\xa9gi presetet\\n\\nAz 1.5x egy 1080p-s kijelz\xc5\x91n 720p bels\xc5\x91 felbont\xc3\xa1st jelent\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Mind fel\xc3\xbclb\xc3\xadr\xc3\xa1l\xc3\xa1sa" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Fel\xc3\xbclb\xc3\xadr\xc3\xa1l\xc3\xa1s min\xc5\x91s\xc3\xa9gi presetenk\xc3\xa9nt" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Minden felsk\xc3\xa1l\xc3\xa1z\xc3\xb3 presetet a be\xc3\xa1ll\xc3\xadtott \xc3\xa9rt\xc3\xa9kkel b\xc3\xadr\xc3\xa1l fel\xc3\xbcl\\n\\nAz 1.5x egy 1080p-s kijelz\xc5\x91n 720p bels\xc5\x91 felbont\xc3\xa1st jelent\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Az 5. \xc3\xa9s tov\xc3\xa1bbi menetekre is ezek a vez\xc3\xa9rl\xc5\x91k \xc3\xa9rv\xc3\xa9nyesek." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "A neur\xc3\xa1lis hat\xc3\xa1s k\xc3\xa9pkock\xc3\xa1r\xc3\xb3l k\xc3\xa9pkock\xc3\xa1ra t\xc3\xb6rt\xc3\xa9n\xc5\x91 kis v\xc3\xa1ltoz\xc3\xa1sait sim\xc3\xadtja a j\xc3\xa1t\xc3\xa9k\\nmozg\xc3\xa1svektorai ment\xc3\xa9n, a runtime ut\xc3\xa1n \xc3\xa9s a felsk\xc3\xa1l\xc3\xa1z\xc3\xb3 el\xc5\x91tt. A k\xc3\xbcsz\xc3\xb6bn\xc3\xa9l nagyobb v\xc3\xa1ltoz\xc3\xa1sok\\n\xc3\xa1tmennek, \xc3\xa9s a j\xc3\xa1t\xc3\xa9k saj\xc3\xa1t k\xc3\xa9pe \xc3\xa9rintetlen marad. A 0 kikapcsolja; a magasabb \xc3\xa9rt\xc3\xa9kek\\nl\xc3\xa1gy\xc3\xadthatj\xc3\xa1k a finom r\xc3\xa9szleteket mozg\xc3\xa1sban." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "A f\xc3\xa9nyer\xc5\x91, amellyel a h\xc3\xa1l\xc3\xb3 a k\xc3\xa9pet l\xc3\xa1tja. A Game a j\xc3\xa1t\xc3\xa9k \xc3\xa1ltal \xc3\xa1tadott\\nexpoz\xc3\xadci\xc3\xb3t haszn\xc3\xa1lja; az Auto a k\xc3\xa9pb\xc5\x91l m\xc3\xa9ri. Ha a k\xc3\xa9p z\xc3\xb6ldes, szemcs\xc3\xa9s,\\nt\xc3\xbal s\xc3\xb6t\xc3\xa9t vagy t\xc3\xbal vil\xc3\xa1gos lesz, pr\xc3\xb3b\xc3\xa1ld a m\xc3\xa1sikat." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "hi\xc3\xa1nyzik az amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "hi\xc3\xa1nyzik a libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/id.inl": (
        "aad83865b450bea2c8ef9898c66864d723a11b44", "521d60d59324cbe9f4fd28870de97c5d94aeec25", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Mengubah gambar yang diperlihatkan ke jaringan (exposure, kurva display, kontras,\\nsaturasi) dan mencabut lagi setiap perubahan itu dari jawabannya, jadi yang berubah\\nadalah cara jaringan mengedit frame, bukan frame-nya sendiri.\\n\\nAuto exposure membantu game yang tidak mengirim exposure-nya ke upscaler\\n(frame yang jadi hijau atau grainy). Saat pertama kali dinyalakan, jaringan\\ndibangun ulang sekali. Exposure auto atau tetap menggantikan pembagi stage RenoDX, dan kurva\\nmenggantikan kurva encoding-nya. Preprocess buatan mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Susun ulang HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Mencegah ghosting pada HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Memungkinkan override rasio tiap preset satu per satu\\nPerlu diingat, tidak semua game mendukung semua preset kualitas\\n\\n1.5x di layar 1080p berarti resolusi internal 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Override semua" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Override per preset kualitas" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Meng-override setiap preset upscaler dengan nilai yang diatur\\n\\n1.5x di layar 1080p berarti resolusi internal 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Pass 5 dan seterusnya juga memakai kontrol ini." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Menghaluskan perubahan kecil antar-frame pada efek neural mengikuti motion\\nvector game, setelah runtime dan sebelum upscaler. Perubahan yang lebih besar dari ambang\\nlolos, dan gambar asli game tidak disentuh. 0 mematikannya; nilai lebih tinggi bisa\\nmelembutkan detail halus saat bergerak." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Kecerahan saat jaringan melihat gambar. Game memakai eksposur yang\\ndiberikan game; Auto mengukurnya dari gambar. Jika gambar jadi hijau, berbintik,\\nterlalu gelap atau terlalu terang, coba yang lain." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll tidak ada" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll tidak ada" },\n'),
    ]),
    "OptiScaler/menu/i18n/it.inl": (
        "05caf81ef04048338b20d64e9839ef935e187db5", "e65b069229b5d3b2a9919f0e117d78aa11e650d8", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Cambia l\'immagine mostrata alla rete (esposizione, curva del display, contrasto,\\nsaturazione) e toglie ogni modifica dalla sua risposta: cambia quindi il modo in\\ncui la rete modifica il fotogramma, non il fotogramma stesso.\\n\\nEsposizione auto aiuta i giochi che non passano la loro esposizione all\'upscaler\\n(un fotogramma che diventa verde o granuloso). La prima volta che \xc3\xa8 attiva la rete\\nviene ricompilata una volta. L\'esposizione auto o fissa sostituisce il divisore dello stadio\\nRenoDX, e una curva la sua curva di codifica. \xc3\x88 il Preprocess di mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Ricomponi HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Evita il ghosting dell\'HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Permette di fare l\'override del rapporto di ogni preset singolarmente\\nNota che non tutti i giochi supportano tutti i preset di qualit\xc3\xa0\\n\\n1.5x su uno schermo 1080p significa una risoluzione interna di 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Override su tutto" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Override per preset di qualit\xc3\xa0" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Fa l\'override di ogni preset dell\'upscaler con il valore impostato\\n\\n1.5x su uno schermo 1080p significa una ris. interna di 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Anche le passate dalla 5 in poi usano questi controlli." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Attenua le piccole variazioni dell\'effetto neurale da un fotogramma all\'altro lungo i motion\\nvector del gioco, dopo il runtime e prima dell\'upscaler. Le variazioni pi\xc3\xb9 grandi della soglia\\npassano, e l\'immagine del gioco non viene toccata. 0 lo disattiva; valori pi\xc3\xb9 alti possono\\nammorbidire i dettagli fini in movimento." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "La luminosit\xc3\xa0 con cui la rete vede l\'immagine. Game usa l\'esposizione\\nfornita dal gioco; Auto la misura dall\'immagine. Se l\'immagine diventa verde, granulosa,\\ntroppo scura o troppo chiara, prova l\'altra." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "Manca amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "Manca libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/ja.inl": (
        "07b62e1f47458235c1275bfbd4f5fe5298c73ac0", "82fd7577f772bddaafe1791b845b47809f511a4c", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xe3\x83\x8d\xe3\x83\x83\xe3\x83\x88\xe3\x83\xaf\xe3\x83\xbc\xe3\x82\xaf\xe3\x81\xab\xe8\xa6\x8b\xe3\x81\x9b\xe3\x82\x8b\xe6\x98\xa0\xe5\x83\x8f\xef\xbc\x88\xe9\x9c\xb2\xe5\x87\xba\xe3\x80\x81\xe8\xa1\xa8\xe7\xa4\xba\xe3\x82\xab\xe3\x83\xbc\xe3\x83\x96\xe3\x80\x81\xe3\x82\xb3\xe3\x83\xb3\xe3\x83\x88\xe3\x83\xa9\xe3\x82\xb9\xe3\x83\x88\xe3\x80\x81\xe5\xbd\xa9\xe5\xba\xa6\xef\xbc\x89\xe3\x82\x92\xe5\xa4\x89\xe3\x81\x88\xe3\x80\x81\\n\xe3\x81\x9d\xe3\x81\xae\xe5\xa4\x89\xe6\x9b\xb4\xe3\x82\x92\xe3\x83\x8d\xe3\x83\x83\xe3\x83\x88\xe3\x83\xaf\xe3\x83\xbc\xe3\x82\xaf\xe3\x81\xae\xe5\x87\xba\xe5\x8a\x9b\xe3\x81\x8b\xe3\x82\x89\xe3\x81\x99\xe3\x81\xb9\xe3\x81\xa6\xe5\x8f\x96\xe3\x82\x8a\xe9\x99\xa4\xe3\x81\x8d\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82\xe5\xa4\x89\xe3\x82\x8f\xe3\x82\x8b\xe3\x81\xae\xe3\x81\xaf\\n\xe3\x83\x8d\xe3\x83\x83\xe3\x83\x88\xe3\x83\xaf\xe3\x83\xbc\xe3\x82\xaf\xe3\x81\xab\xe3\x82\x88\xe3\x82\x8b\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\xae\xe7\xb7\xa8\xe9\x9b\x86\xe3\x81\xae\xe3\x81\x97\xe3\x81\x8b\xe3\x81\x9f\xe3\x81\xa7\xe3\x80\x81\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\x9d\xe3\x81\xae\xe3\x82\x82\xe3\x81\xae\xe3\x81\xa7\xe3\x81\xaf\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93\xe3\x80\x82\\n\\n\xe8\x87\xaa\xe5\x8b\x95\xe9\x9c\xb2\xe5\x87\xba\xe3\x81\xaf\xe3\x80\x81\xe9\x9c\xb2\xe5\x87\xba\xe3\x82\x92\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xbc\xe3\x81\xab\xe6\xb8\xa1\xe3\x81\x95\xe3\x81\xaa\xe3\x81\x84\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0 (\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\x8c\xe7\xb7\x91\xe3\x81\x8c\xe3\x81\x8b\xe3\x81\xa3\xe3\x81\x9f\xe3\x82\x8a\\n\xe3\x81\x96\xe3\x82\x89\xe3\x81\xa4\xe3\x81\x84\xe3\x81\x9f\xe3\x82\x8a\xe3\x81\x99\xe3\x82\x8b\xe5\xa0\xb4\xe5\x90\x88) \xe3\x81\xab\xe6\x9c\x89\xe5\x8a\xb9\xe3\x81\xa7\xe3\x81\x99\xe3\x80\x82\xe5\x88\x9d\xe3\x82\x81\xe3\x81\xa6\xe3\x82\xaa\xe3\x83\xb3\xe3\x81\xab\xe3\x81\x97\xe3\x81\x9f\xe3\x81\xa8\xe3\x81\x8d\xe3\x81\xaf\xe3\x80\x81\xe3\x83\x8d\xe3\x83\x83\xe3\x83\x88\xe3\x83\xaf\xe3\x83\xbc\xe3\x82\xaf\xe3\x81\x8c\\n\xe4\xb8\x80\xe5\xba\xa6\xe3\x81\xa0\xe3\x81\x91\xe5\x86\x8d\xe3\x83\x93\xe3\x83\xab\xe3\x83\x89\xe3\x81\x95\xe3\x82\x8c\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82\xe8\x87\xaa\xe5\x8b\x95\xe3\x81\xbe\xe3\x81\x9f\xe3\x81\xaf\xe5\x9b\xba\xe5\xae\x9a\xe3\x81\xae\xe9\x9c\xb2\xe5\x87\xba\xe3\x81\xaf RenoDX \xe6\xae\xb5\xe3\x81\xae\xe9\x99\xa4\xe6\x95\xb0\xe3\x82\x92\xe3\x80\x81\\n\xe3\x82\xab\xe3\x83\xbc\xe3\x83\x96\xe3\x81\xaf\xe3\x81\x9d\xe3\x81\xae\xe3\x82\xa8\xe3\x83\xb3\xe3\x82\xb3\xe3\x83\xbc\xe3\x83\x89\xe3\x82\xab\xe3\x83\xbc\xe3\x83\x96\xe3\x82\x92\xe7\xbd\xae\xe3\x81\x8d\xe6\x8f\x9b\xe3\x81\x88\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82mochizuki0323 \xe3\x81\xae Preprocess\xe3\x80\x82" },\n'),
        (704, 704, b'{ "HUD recompose", "HUD \xe5\x86\x8d\xe5\x90\x88\xe6\x88\x90" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "HUD \xe3\x81\xae\xe6\xae\x8b\xe5\x83\x8f\xe3\x82\x92\xe9\x98\xb2\xe3\x81\x8e\xe3\x81\xbe\xe3\x81\x99" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xe5\x90\x84\xe3\x83\x97\xe3\x83\xaa\xe3\x82\xbb\xe3\x83\x83\xe3\x83\x88\xe3\x81\xae\xe5\x80\x8d\xe7\x8e\x87\xe3\x82\x92\xe5\x80\x8b\xe5\x88\xa5\xe3\x81\xab\xe4\xb8\x8a\xe6\x9b\xb8\xe3\x81\x8d\xe3\x81\xa7\xe3\x81\x8d\xe3\x81\xbe\xe3\x81\x99\\n\xe3\x81\x99\xe3\x81\xb9\xe3\x81\xa6\xe3\x81\xae\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\x8c\xe5\x85\xa8\xe5\x93\x81\xe8\xb3\xaa\xe3\x83\x97\xe3\x83\xaa\xe3\x82\xbb\xe3\x83\x83\xe3\x83\x88\xe3\x81\xab\xe5\xaf\xbe\xe5\xbf\x9c\xe3\x81\x99\xe3\x82\x8b\xe3\x82\x8f\xe3\x81\x91\xe3\x81\xa7\xe3\x81\xaf\\n\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93\\n\\n1080p \xe3\x81\xae\xe7\x94\xbb\xe9\x9d\xa2\xe3\x81\xa7 1.5x \xe3\x81\xaa\xe3\x82\x89\xe3\x80\x81\xe5\x86\x85\xe9\x83\xa8\xe8\xa7\xa3\xe5\x83\x8f\xe5\xba\xa6\xe3\x81\xaf 720p \xe3\x81\xa7\xe3\x81\x99\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xe3\x81\x99\xe3\x81\xb9\xe3\x81\xa6\xe4\xb8\x8a\xe6\x9b\xb8\xe3\x81\x8d" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xe5\x93\x81\xe8\xb3\xaa\xe3\x83\x97\xe3\x83\xaa\xe3\x82\xbb\xe3\x83\x83\xe3\x83\x88\xe3\x81\x94\xe3\x81\xa8\xe3\x81\xab\xe4\xb8\x8a\xe6\x9b\xb8\xe3\x81\x8d" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xe3\x81\x99\xe3\x81\xb9\xe3\x81\xa6\xe3\x81\xae\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xbc\xe3\x83\x97\xe3\x83\xaa\xe3\x82\xbb\xe3\x83\x83\xe3\x83\x88\xe3\x82\x92\xe8\xa8\xad\xe5\xae\x9a\xe5\x80\xa4\xe3\x81\xa7\xe4\xb8\x8a\xe6\x9b\xb8\xe3\x81\x8d\\n\\n1080p \xe3\x81\xae\xe7\x94\xbb\xe9\x9d\xa2\xe3\x81\xa7 1.5x \xe3\x81\xaa\xe3\x82\x89\xe3\x80\x81\xe5\x86\x85\xe9\x83\xa8\xe8\xa7\xa3\xe5\x83\x8f\xe5\xba\xa6\xe3\x81\xaf 720p \xe3\x81\xa7\xe3\x81\x99\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xe3\x83\x91\xe3\x82\xb9 5 \xe4\xbb\xa5\xe9\x99\x8d\xe3\x81\xab\xe3\x82\x82\xe3\x81\x93\xe3\x82\x8c\xe3\x82\x89\xe3\x81\xae\xe3\x82\xb3\xe3\x83\xb3\xe3\x83\x88\xe3\x83\xad\xe3\x83\xbc\xe3\x83\xab\xe3\x81\x8c\xe9\x81\xa9\xe7\x94\xa8\xe3\x81\x95\xe3\x82\x8c\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82" },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xe3\x83\x8b\xe3\x83\xa5\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xab\xe5\x8a\xb9\xe6\x9e\x9c\xe3\x81\xae\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe9\x96\x93\xe3\x81\xae\xe5\xb0\x8f\xe3\x81\x95\xe3\x81\xaa\xe5\xa4\x89\xe5\x8c\x96\xe3\x82\x92\xe3\x80\x81\xe3\x83\xa9\xe3\x83\xb3\xe3\x82\xbf\xe3\x82\xa4\xe3\x83\xa0\xe3\x81\xae\xe5\xbe\x8c\xe3\x80\x81\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xbc\xe3\x81\xae\xe5\x89\x8d\xe3\x81\xa7\xe3\x80\x81\\n\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\xae\xe3\x83\xa2\xe3\x83\xbc\xe3\x82\xb7\xe3\x83\xa7\xe3\x83\xb3\xe3\x83\x99\xe3\x82\xaf\xe3\x82\xbf\xe3\x83\xbc\xe3\x81\xab\xe6\xb2\xbf\xe3\x81\xa3\xe3\x81\xa6\xe5\x9d\x87\xe3\x81\x97\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82\xe3\x81\x97\xe3\x81\x8d\xe3\x81\x84\xe5\x80\xa4\xe3\x82\x88\xe3\x82\x8a\xe5\xa4\xa7\xe3\x81\x8d\xe3\x81\x84\xe5\xa4\x89\xe5\x8c\x96\xe3\x81\xaf\xe3\x81\x9d\xe3\x81\xae\xe3\x81\xbe\xe3\x81\xbe\xe9\x80\x9a\xe3\x82\x8a\xe3\x80\x81\\n\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe6\x9c\xac\xe6\x9d\xa5\xe3\x81\xae\xe7\x94\xbb\xe5\x83\x8f\xe3\x81\xab\xe3\x81\xaf\xe8\xa7\xa6\xe3\x82\x8c\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93\xe3\x80\x820 \xe3\x81\xa7\xe3\x82\xaa\xe3\x83\x95\xe3\x80\x82\xe9\xab\x98\xe3\x81\x84\xe5\x80\xa4\xe3\x81\xa7\xe3\x81\xaf\xe3\x80\x81\xe5\x8b\x95\xe3\x81\x84\xe3\x81\xa6\xe3\x81\x84\xe3\x82\x8b\xe3\x81\xa8\xe3\x81\x8d\xe3\x81\xae\xe7\xb4\xb0\xe3\x81\x8b\xe3\x81\x84\\n\xe3\x83\x87\xe3\x82\xa3\xe3\x83\x86\xe3\x83\xbc\xe3\x83\xab\xe3\x81\x8c\xe7\x94\x98\xe3\x81\x8f\xe3\x81\xaa\xe3\x82\x8b\xe3\x81\x93\xe3\x81\xa8\xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82" },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xe3\x83\x8d\xe3\x83\x83\xe3\x83\x88\xe3\x83\xaf\xe3\x83\xbc\xe3\x82\xaf\xe3\x81\x8c\xe7\x94\xbb\xe9\x9d\xa2\xe3\x82\x92\xe8\xa6\x8b\xe3\x82\x8b\xe3\x81\xa8\xe3\x81\x8d\xe3\x81\xae\xe6\x98\x8e\xe3\x82\x8b\xe3\x81\x95\xe3\x80\x82Game \xe3\x81\xaf\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\x8c\xe6\xb8\xa1\xe3\x81\x99\xe9\x9c\xb2\xe5\x87\xba\xe3\x82\x92\xe4\xbd\xbf\xe3\x81\x84\xe3\x80\x81\\nAuto \xe3\x81\xaf\xe7\x94\xbb\xe9\x9d\xa2\xe3\x81\x8b\xe3\x82\x89\xe6\xb8\xac\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82\xe7\x94\xbb\xe9\x9d\xa2\xe3\x81\x8c\xe7\xb7\x91\xe3\x81\x8c\xe3\x81\x8b\xe3\x82\x8b\xe3\x80\x81\xe3\x81\x96\xe3\x82\x89\xe3\x81\xa4\xe3\x81\x8f\xe3\x80\x81\\n\xe6\x9a\x97\xe3\x81\x99\xe3\x81\x8e\xe3\x82\x8b\xe3\x80\x81\xe6\x98\x8e\xe3\x82\x8b\xe3\x81\x99\xe3\x81\x8e\xe3\x82\x8b\xe3\x81\xa8\xe3\x81\x8d\xe3\x81\xaf\xe3\x82\x82\xe3\x81\x86\xe4\xb8\x80\xe6\x96\xb9\xe3\x82\x92\xe8\xa9\xa6\xe3\x81\x97\xe3\x81\xa6\xe3\x81\x8f\xe3\x81\xa0\xe3\x81\x95\xe3\x81\x84\xe3\x80\x82" },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll \xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll \xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93" },\n'),
    ]),
    "OptiScaler/menu/i18n/keys.inl": (
        "b64c3b72e441cefb2eb9073cc027d3086a5056c2", "3ff4af3de0c8bfe0a23b952fcb850c762899e5cf", [
        (171, 172, b''),
        (182, 183, b''),
        (185, 186, b''),
        (213, 215, b''),
        (217, 221, b''),
        (227, 228, b''),
        (237, 238, b'"Camera model: the whole picture\'s camera motion is tried for every block.\\nEdge-aware matching: depth and brightness keep blocks on their own surface.\\nStill HUD: pixels that stay the same keep zero motion.\\nUncovered background: newly visible background takes its surface\'s motion.",\n'),
        (249, 250, b''),
        (253, 255, b''),
        (256, 256, b'"Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.",\n'),
        (257, 258, b''),
        (259, 260, b''),
        (325, 326, b''),
        (332, 333, b''),
        (494, 495, b''),
        (496, 497, b''),
        (564, 565, b''),
        (568, 569, b''),
        (657, 658, b''),
        (744, 746, b''),
        (764, 765, b''),
        (768, 768, b'"HUD recompose",\n'),
        (771, 772, b''),
        (865, 865, b'"Keeps the HUD from ghosting",\n'),
        (900, 900, b'"Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720",\n'),
        (927, 928, b''),
        (929, 930, b''),
        (947, 948, b''),
        (976, 979, b''),
        (991, 993, b''),
        (1006, 1008, b''),
        (1014, 1015, b''),
        (1027, 1028, b''),
        (1052, 1053, b''),
        (1090, 1090, b'"Only in Auto mode with valid motion vectors after upscaling. Manual stabilization takes priority.",\n'),
        (1092, 1094, b''),
        (1101, 1102, b''),
        (1103, 1105, b''),
        (1120, 1121, b''),
        (1152, 1152, b'"Override all",\n'),
        (1153, 1153, b'"Override per quality preset",\n"Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720",\n'),
        (1183, 1183, b'"Passes 5 and later take these controls too.",\n'),
        (1190, 1191, b''),
        (1200, 1201, b''),
        (1204, 1205, b''),
        (1219, 1220, b''),
        (1222, 1223, b''),
        (1224, 1226, b''),
        (1287, 1288, b''),
        (1296, 1297, b''),
        (1308, 1310, b'"Reduce bright edge halos",\n"Reduce halos on both sides",\n'),
        (1387, 1388, b''),
        (1399, 1400, b''),
        (1407, 1408, b''),
        (1419, 1420, b''),
        (1450, 1452, b''),
        (1465, 1466, b'"Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.",\n'),
        (1513, 1513, b'"Targets bright lines added by NR while trying to preserve the game\'s own lighting.\\nWhile Sade is chosen, its own rule takes back the white line between a character and the world.",\n'),
        (1532, 1532, b'"The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.",\n'),
        (1553, 1554, b''),
        (1561, 1562, b''),
        (1658, 1659, b''),
        (1665, 1666, b''),
        (1668, 1669, b''),
        (1675, 1676, b''),
        (1729, 1729, b'"While the camera moves, pixels on edges that never change are taken for the HUD (map, ammo,\\ntext) and get the game\'s own pixels back, without NR. Builds up over a few frames of motion.",\n'),
        (1747, 1748, b''),
        (1777, 1777, b'"amd_fidelityfx_dx12.dll is missing",\n'),
        (1789, 1789, b'"libxess_fg.dll is missing",\n'),
    ]),
    "OptiScaler/menu/i18n/ko.inl": (
        "41e9fda42c316541725c4cce795ceba464f3d7f3", "d259558b4879abeb3a6d8cd2d2873441da29f878", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xeb\x84\xa4\xed\x8a\xb8\xec\x9b\x8c\xed\x81\xac\xec\x97\x90 \xeb\xb3\xb4\xec\x97\xac \xec\xa3\xbc\xeb\x8a\x94 \xed\x99\x94\xeb\xa9\xb4(\xeb\x85\xb8\xec\xb6\x9c, \xeb\x94\x94\xec\x8a\xa4\xed\x94\x8c\xeb\xa0\x88\xec\x9d\xb4 \xec\xbb\xa4\xeb\xb8\x8c, \xeb\x8c\x80\xeb\xb9\x84, \xec\xb1\x84\xeb\x8f\x84)\xec\x9d\x84 \xeb\xb0\x94\xea\xbe\xb8\xea\xb3\xa0,\\n\xeb\x84\xa4\xed\x8a\xb8\xec\x9b\x8c\xed\x81\xac\xec\x9d\x98 \xea\xb2\xb0\xea\xb3\xbc\xec\x97\x90\xec\x84\x9c \xea\xb7\xb8 \xeb\xb3\x80\xed\x99\x94\xeb\xa5\xbc \xeb\xaa\xa8\xeb\x91\x90 \xeb\x8b\xa4\xec\x8b\x9c \xeb\x90\x98\xeb\x8f\x8c\xeb\xa6\xbd\xeb\x8b\x88\xeb\x8b\xa4. \xeb\x94\xb0\xeb\x9d\xbc\xec\x84\x9c \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84\\n\xec\x9e\x90\xec\xb2\xb4\xea\xb0\x80 \xec\x95\x84\xeb\x8b\x88\xeb\x9d\xbc \xeb\x84\xa4\xed\x8a\xb8\xec\x9b\x8c\xed\x81\xac\xea\xb0\x80 \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84\xec\x9d\x84 \xed\x8e\xb8\xec\xa7\x91\xed\x95\x98\xeb\x8a\x94 \xeb\xb0\xa9\xec\x8b\x9d\xec\x9d\xb4 \xeb\xb0\x94\xeb\x80\x9d\xeb\x8b\x88\xeb\x8b\xa4.\\n\\n\xec\x9e\x90\xeb\x8f\x99 \xeb\x85\xb8\xec\xb6\x9c\xec\x9d\x80 \xeb\x85\xb8\xec\xb6\x9c\xec\x9d\x84 \xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\x9f\xac\xec\x97\x90 \xeb\x84\x98\xea\xb8\xb0\xec\xa7\x80 \xec\x95\x8a\xeb\x8a\x94 \xea\xb2\x8c\xec\x9e\x84(\xed\x94\x84\xeb\xa0\x88\xec\x9e\x84\xec\x9d\xb4 \xeb\x85\xb9\xec\x83\x89\xec\x9c\xbc\xeb\xa1\x9c\\n\xeb\xb3\x80\xed\x95\x98\xea\xb1\xb0\xeb\x82\x98 \xea\xb7\xb8\xeb\xa0\x88\xec\x9d\xb8\xec\x9d\xb4 \xec\x83\x9d\xea\xb8\xb0\xeb\x8a\x94 \xea\xb2\xbd\xec\x9a\xb0)\xec\x97\x90 \xeb\x8f\x84\xec\x9b\x80\xec\x9d\xb4 \xeb\x90\xa9\xeb\x8b\x88\xeb\x8b\xa4. \xec\xb2\x98\xec\x9d\x8c \xec\xbc\xa4 \xeb\x95\x8c \xeb\x84\xa4\xed\x8a\xb8\xec\x9b\x8c\xed\x81\xac\xeb\xa5\xbc\\n\xed\x95\x9c \xeb\xb2\x88 \xeb\x8b\xa4\xec\x8b\x9c \xeb\xb9\x8c\xeb\x93\x9c\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4. \xec\x9e\x90\xeb\x8f\x99 \xeb\x98\x90\xeb\x8a\x94 \xea\xb3\xa0\xec\xa0\x95 \xeb\x85\xb8\xec\xb6\x9c\xec\x9d\x80 RenoDX \xeb\x8b\xa8\xea\xb3\x84\xec\x9d\x98 \xec\xa0\x9c\xec\x88\x98\xeb\xa5\xbc,\\n\xec\xbb\xa4\xeb\xb8\x8c\xeb\x8a\x94 \xea\xb7\xb8 \xec\x9d\xb8\xec\xbd\x94\xeb\x94\xa9 \xec\xbb\xa4\xeb\xb8\x8c\xeb\xa5\xbc \xeb\x8c\x80\xec\xb2\xb4\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4. mochizuki0323\xec\x9d\x98 Preprocess." },\n'),
        (704, 704, b'{ "HUD recompose", "HUD \xec\x9e\xac\xea\xb5\xac\xec\x84\xb1" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "HUD \xea\xb3\xa0\xec\x8a\xa4\xed\x8c\x85\xec\x9d\x84 \xeb\xb0\xa9\xec\xa7\x80\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xed\x94\x84\xeb\xa6\xac\xec\x85\x8b\xeb\xb3\x84 \xeb\xb9\x84\xec\x9c\xa8\xec\x9d\x84 \xea\xb0\x9c\xeb\xb3\x84\xec\xa0\x81\xec\x9c\xbc\xeb\xa1\x9c \xec\x98\xa4\xeb\xb2\x84\xeb\x9d\xbc\xec\x9d\xb4\xeb\x93\x9c\xed\x95\xa0 \xec\x88\x98 \xec\x9e\x88\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4\\n\xeb\xaa\xa8\xeb\x93\xa0 \xea\xb2\x8c\xec\x9e\x84\xec\x9d\xb4 \xeb\xaa\xa8\xeb\x93\xa0 \xed\x92\x88\xec\xa7\x88 \xed\x94\x84\xeb\xa6\xac\xec\x85\x8b\xec\x9d\x84 \xec\xa7\x80\xec\x9b\x90\xed\x95\x98\xec\xa7\x80\xeb\x8a\x94 \xec\x95\x8a\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4\\n\\n1080p \xed\x99\x94\xeb\xa9\xb4\xec\x97\x90\xec\x84\x9c 1.5x\xeb\x8a\x94 \xeb\x82\xb4\xeb\xb6\x80 \xed\x95\xb4\xec\x83\x81\xeb\x8f\x84 720p\xeb\xa5\xbc \xeb\x9c\xbb\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xec\xa0\x84\xec\xb2\xb4 \xec\x98\xa4\xeb\xb2\x84\xeb\x9d\xbc\xec\x9d\xb4\xeb\x93\x9c" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xed\x92\x88\xec\xa7\x88 \xed\x94\x84\xeb\xa6\xac\xec\x85\x8b\xeb\xb3\x84 \xec\x98\xa4\xeb\xb2\x84\xeb\x9d\xbc\xec\x9d\xb4\xeb\x93\x9c" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xeb\xaa\xa8\xeb\x93\xa0 \xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\x9f\xac \xed\x94\x84\xeb\xa6\xac\xec\x85\x8b\xec\x9d\x84 \xec\x84\xa4\xec\xa0\x95\xed\x95\x9c \xea\xb0\x92\xec\x9c\xbc\xeb\xa1\x9c \xec\x98\xa4\xeb\xb2\x84\xeb\x9d\xbc\xec\x9d\xb4\xeb\x93\x9c\\n\\n1080p \xed\x99\x94\xeb\xa9\xb4\xec\x97\x90\xec\x84\x9c 1.5x\xeb\x8a\x94 \xeb\x82\xb4\xeb\xb6\x80 \xed\x95\xb4\xec\x83\x81\xeb\x8f\x84 720p\xeb\xa5\xbc \xeb\x9c\xbb\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xed\x8c\xa8\xec\x8a\xa4 5 \xec\x9d\xb4\xed\x9b\x84\xec\x97\x90\xeb\x8f\x84 \xec\x9d\xb4 \xec\xbb\xa8\xed\x8a\xb8\xeb\xa1\xa4\xec\x9d\xb4 \xec\xa0\x81\xec\x9a\xa9\xeb\x90\xa9\xeb\x8b\x88\xeb\x8b\xa4." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xeb\x9f\xb0\xed\x83\x80\xec\x9e\x84 \xec\x9d\xb4\xed\x9b\x84 \xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\x9f\xac \xec\x9d\xb4\xec\xa0\x84\xec\x97\x90, \xeb\x89\xb4\xeb\x9f\xb4 \xed\x9a\xa8\xea\xb3\xbc\xec\x9d\x98 \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84 \xea\xb0\x84 \xec\x9e\x91\xec\x9d\x80 \xeb\xb3\x80\xed\x99\x94\xeb\xa5\xbc \xea\xb2\x8c\xec\x9e\x84\xec\x9d\x98 \xeb\xaa\xa8\xec\x85\x98\\n\xeb\xb2\xa1\xed\x84\xb0\xeb\xa5\xbc \xeb\x94\xb0\xeb\x9d\xbc \xec\x8a\xa4\xeb\xac\xb4\xeb\x94\xa9\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4. \xec\x9e\x84\xea\xb3\x84\xea\xb0\x92\xeb\xb3\xb4\xeb\x8b\xa4 \xed\x81\xb0 \xeb\xb3\x80\xed\x99\x94\xeb\x8a\x94 \xea\xb7\xb8\xeb\x8c\x80\xeb\xa1\x9c \xed\x86\xb5\xea\xb3\xbc\xed\x95\x98\xeb\xa9\xb0, \xea\xb2\x8c\xec\x9e\x84 \xec\x9b\x90\xeb\x9e\x98\\n\xec\x9d\xb4\xeb\xaf\xb8\xec\xa7\x80\xeb\x8a\x94 \xea\xb1\xb4\xeb\x93\x9c\xeb\xa6\xac\xec\xa7\x80 \xec\x95\x8a\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4. 0\xec\x9d\x80 \xeb\x81\x95\xeb\x8b\x88\xeb\x8b\xa4. \xea\xb0\x92\xec\x9d\xb4 \xeb\x86\x92\xec\x9c\xbc\xeb\xa9\xb4 \xec\x9b\x80\xec\xa7\x81\xec\x9d\xbc \xeb\x95\x8c \xeb\xaf\xb8\xec\x84\xb8 \xeb\x94\x94\xed\x85\x8c\xec\x9d\xbc\xec\x9d\xb4\\n\xeb\xb6\x80\xeb\x93\x9c\xeb\x9f\xac\xec\x9b\x8c\xec\xa7\x88 \xec\x88\x98 \xec\x9e\x88\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xeb\x84\xa4\xed\x8a\xb8\xec\x9b\x8c\xed\x81\xac\xea\xb0\x80 \xed\x99\x94\xeb\xa9\xb4\xec\x9d\x84 \xeb\xb3\xb4\xeb\x8a\x94 \xeb\xb0\x9d\xea\xb8\xb0. Game\xec\x9d\x80 \xea\xb2\x8c\xec\x9e\x84\xec\x9d\xb4 \xeb\x84\x98\xea\xb2\xa8\xec\xa3\xbc\xeb\x8a\x94 \xeb\x85\xb8\xec\xb6\x9c\xec\x9d\x84 \xec\x93\xb0\xea\xb3\xa0,\\nAuto\xeb\x8a\x94 \xed\x99\x94\xeb\xa9\xb4\xec\x97\x90\xec\x84\x9c \xec\xb8\xa1\xec\xa0\x95\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4. \xed\x99\x94\xeb\xa9\xb4\xec\x9d\xb4 \xec\xb4\x88\xeb\xa1\x9d\xeb\xb9\x9b\xec\x9d\xb4 \xeb\x90\x98\xea\xb1\xb0\xeb\x82\x98 \xea\xb1\xb0\xec\xb9\xa0\xec\x96\xb4\xec\xa7\x80\xea\xb1\xb0\xeb\x82\x98,\\n\xeb\x84\x88\xeb\xac\xb4 \xec\x96\xb4\xeb\x91\xa1\xea\xb1\xb0\xeb\x82\x98 \xeb\xb0\x9d\xec\x9c\xbc\xeb\xa9\xb4 \xeb\x8b\xa4\xeb\xa5\xb8 \xec\xaa\xbd\xec\x9d\x84 \xec\x8b\x9c\xeb\x8f\x84\xed\x95\x98\xec\x84\xb8\xec\x9a\x94." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll \xec\x97\x86\xec\x9d\x8c" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll \xec\x97\x86\xec\x9d\x8c" },\n'),
    ]),
    "OptiScaler/menu/i18n/lt.inl": (
        "dc75a8d1dbea64b0075dd2cb87bcbec949787a23", "3687e39aa06f2c71111c5e24aa23d9f698be489b", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Pakei\xc4\x8dia vaizd\xc4\x85, kuris rodomas tinklui (ekspozicija, ekrano kreiv\xc4\x97, kontrastas,\\nsodrumas), ir kiekvien\xc4\x85 pakeitim\xc4\x85 i\xc5\xa1ima atgal i\xc5\xa1 jo atsakymo, tod\xc4\x97l kei\xc4\x8diasi tai, kaip\\ntinklas redaguoja kadr\xc4\x85, o ne pats kadras.\\n\\nAuto ekspozicija padeda \xc5\xbeaidimams, kurie neperduoda savo ekspozicijos upscaleriui\\n(kadras pa\xc5\xbealiuoja arba tampa gr\xc5\xabd\xc4\x97tas). Pirm\xc4\x85 kart\xc4\x85 j\xc4\x85 \xc4\xafjungus tinklas vien\xc4\x85 kart\xc4\x85\\nperkuriamas. Auto arba fiksuota ekspozicija pakei\xc4\x8dia RenoDX etapo dalikl\xc4\xaf, o kreiv\xc4\x97 - jo\\nkodavimo kreiv\xc4\x99. mochizuki0323 Preprocess." },\n'),
        (704, 704, b'{ "HUD recompose", "HUD perkomponavimas" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Neleid\xc5\xbeia HUD dvigub\xc4\x97ti" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Leid\xc5\xbeia perra\xc5\xa1yti kiekvieno preseto santyk\xc4\xaf atskirai\\nAtminkite, kad ne kiekvienas \xc5\xbeaidimas palaiko visus kokyb\xc4\x97s presetus\\n\\n1.5x 1080p ekrane rei\xc5\xa1kia 720p vidin\xc4\x99 rai\xc5\xa1k\xc4\x85\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Perra\xc5\xa1yti visus" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Perra\xc5\xa1yti pagal kokyb\xc4\x97s preset\xc4\x85" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Perra\xc5\xa1o kiekvien\xc4\x85 upscalerio preset\xc4\x85 nustatyta reik\xc5\xa1me\\n\\n1.5x 1080p ekrane rei\xc5\xa1kia 720p vidin\xc4\x99 rai\xc5\xa1k\xc4\x85\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Pra\xc4\x97jimai 5 ir v\xc4\x97lesni taip pat naudoja \xc5\xa1iuos valdiklius." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Glodina ma\xc5\xbeus neural efekto poky\xc4\x8dius tarp kadr\xc5\xb3 pagal \xc5\xbeaidimo judesio\\nvektorius, po runtime ir prie\xc5\xa1 upscaler\xc4\xaf. Poky\xc4\x8diai, didesni u\xc5\xbe slenkst\xc4\xaf,\\npraleid\xc5\xbeiami, o paties \xc5\xbeaidimo vaizdas nelie\xc4\x8diamas. 0 i\xc5\xa1jungia; didesn\xc4\x97s reik\xc5\xa1m\xc4\x97s gali\\nsu\xc5\xa1velninti smulkias detales judant." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xc5\xa0viesumas, kuriuo tinklas mato vaizd\xc4\x85. Game naudoja \xc5\xbeaidimo perduodam\xc4\x85\\nekspozicij\xc4\x85; Auto j\xc4\x85 i\xc5\xa1matuoja i\xc5\xa1 vaizdo. Jei vaizdas pa\xc5\xbealiuoja, tampa gr\xc5\xabd\xc4\x97tas,\\nper tamsus ar per \xc5\xa1viesus, i\xc5\xa1bandykite kit\xc4\x85." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "tr\xc5\xabksta amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "tr\xc5\xabksta libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/nl.inl": (
        "6bbac66a57a23b59d141832763a8e18f737fd2ef", "26fd2c85e2afd0c594a3f098b52800ac0c8fd05b", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Verandert het beeld dat het netwerk te zien krijgt (belichting, weergavecurve, contrast,\\nverzadiging) en haalt elke wijziging weer uit het antwoord, dus het verandert hoe\\nhet netwerk het frame bewerkt, niet het frame zelf.\\n\\nAuto-belichting helpt bij games die hun belichting niet aan de upscaler doorgeven\\n(een frame dat groen of korrelig wordt). De eerste keer dat het aan staat wordt het\\nnetwerk \xc3\xa9\xc3\xa9n keer opnieuw gebouwd. Auto- of vaste belichting vervangt de deler van de\\nRenoDX-stage, en een curve de encoding-curve ervan. Preprocess van mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "HUD opnieuw samenstellen" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Voorkomt ghosting van de HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Hiermee overschrijf je de ratio van elke preset afzonderlijk\\nLet op: niet elke game ondersteunt elke kwaliteitspreset\\n\\n1.5x op een 1080p-scherm betekent een interne resolutie van 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Alles overschrijven" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Overschrijven per kwaliteitspreset" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Overschrijft elke upscaler-preset met de ingestelde waarde\\n\\n1.5x op een 1080p-scherm betekent een interne res. van 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Pass 5 en later krijgen deze regelaars ook." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Strijkt kleine veranderingen van het neurale effect van frame tot frame glad langs de motion\\nvectors van de game, na de runtime en v\xc3\xb3\xc3\xb3r de upscaler. Veranderingen groter dan de drempel\\ngaan ongemoeid door, en het eigen beeld van de game blijft onaangeroerd. 0 zet het uit; hogere\\nwaarden kunnen fijn detail in beweging verzachten." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "De helderheid waarmee het netwerk het beeld ziet. Game gebruikt de belichting\\ndie de game doorgeeft; Auto meet die uit het beeld. Wordt het beeld groen, korrelig,\\nte donker of te licht, probeer dan de andere." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll ontbreekt" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll ontbreekt" },\n'),
    ]),
    "OptiScaler/menu/i18n/pl.inl": (
        "d8fb8641eb19a8617adacecd13d958d6bdf7529c", "bc32c8c100526f1fe19a76fcc5d486becbf6e6bf", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Zmienia obraz pokazywany sieci (ekspozycja, krzywa wy\xc5\x9bwietlania, kontrast,\\nnasycenie) i cofa ka\xc5\xbcd\xc4\x85 z tych zmian w jej odpowiedzi, wi\xc4\x99c zmienia to,\\njak sie\xc4\x87 edytuje klatk\xc4\x99, a nie sam\xc4\x85 klatk\xc4\x99.\\n\\nAutoekspozycja pomaga w grach, kt\xc3\xb3re nie przekazuj\xc4\x85 ekspozycji upscalerowi\\n(klatka robi si\xc4\x99 zielona albo ziarnista). Przy pierwszym w\xc5\x82\xc4\x85czeniu sie\xc4\x87 jest\\nraz przebudowywana. Ekspozycja auto lub sta\xc5\x82a zast\xc4\x99puje dzielnik etapu RenoDX, a krzywa\\njego krzyw\xc4\x85 kodowania. Preprocess od mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Odtwarzanie HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Zapobiega smu\xc5\xbceniu HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Pozwala nadpisa\xc4\x87 wsp\xc3\xb3\xc5\x82czynnik ka\xc5\xbcdego presetu osobno\\nPami\xc4\x99taj, \xc5\xbce nie ka\xc5\xbcda gra obs\xc5\x82uguje ka\xc5\xbcdy preset jako\xc5\x9bci\\n\\n1.5x na ekranie 1080p oznacza wewn\xc4\x99trzn\xc4\x85 rozdzielczo\xc5\x9b\xc4\x87 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Nadpisz wszystkie" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Nadpisz osobno dla preset\xc3\xb3w jako\xc5\x9bci" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Nadpisuje ka\xc5\xbcdy preset upscalera ustawion\xc4\x85 warto\xc5\x9bci\xc4\x85\\n\\n1.5x na ekranie 1080p oznacza wewn\xc4\x99trzn\xc4\x85 rozdz. 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Przebiegi 5 i dalsze te\xc5\xbc u\xc5\xbcywaj\xc4\x85 tych ustawie\xc5\x84." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Wyg\xc5\x82adza ma\xc5\x82e zmiany efektu neuronowego mi\xc4\x99dzy klatkami wzd\xc5\x82u\xc5\xbc wektor\xc3\xb3w ruchu\\ngry, po runtime\'ie i przed upscalerem. Zmiany wi\xc4\x99ksze ni\xc5\xbc pr\xc3\xb3g przechodz\xc4\x85\\nbez zmian, a w\xc5\x82asny obraz gry pozostaje nietkni\xc4\x99ty. 0 wy\xc5\x82\xc4\x85cza; wy\xc5\xbcsze warto\xc5\x9bci mog\xc4\x85\\nzmi\xc4\x99kcza\xc4\x87 drobne detale w ruchu." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Jasno\xc5\x9b\xc4\x87, z jak\xc4\x85 sie\xc4\x87 widzi obraz. Game u\xc5\xbcywa ekspozycji, kt\xc3\xb3r\xc4\x85\\npodaje gra; Auto mierzy j\xc4\x85 z obrazu. Je\xc5\x9bli obraz robi si\xc4\x99 zielony, ziarnisty,\\nza ciemny lub za jasny, spr\xc3\xb3buj drugiej opcji." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "Brak amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "Brak libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/pt-BR.inl": (
        "b73178cefe58f2cf37672760146582c449afd70e", "7d44f27064a3598ab2d8fb990955f95762b7ed98", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Muda a imagem que a rede recebe (exposi\xc3\xa7\xc3\xa3o, curva de exibi\xc3\xa7\xc3\xa3o, contraste,\\nsatura\xc3\xa7\xc3\xa3o) e desfaz cada mudan\xc3\xa7a na resposta dela, ent\xc3\xa3o muda como\\na rede edita o quadro, n\xc3\xa3o o quadro em si.\\n\\nA exposi\xc3\xa7\xc3\xa3o autom\xc3\xa1tica ajuda jogos que n\xc3\xa3o entregam a exposi\xc3\xa7\xc3\xa3o ao upscaler\\n(quadro que fica verde ou granulado). Na primeira vez que \xc3\xa9 ligada, a rede \xc3\xa9\\nremontada uma vez. Exposi\xc3\xa7\xc3\xa3o autom\xc3\xa1tica ou fixa substitui o divisor do est\xc3\xa1gio RenoDX, e uma\\ncurva substitui a curva de codifica\xc3\xa7\xc3\xa3o dele. \xc3\x89 o Preprocess do mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Recompor HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Evita o fantasma no HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Permite for\xc3\xa7ar a propor\xc3\xa7\xc3\xa3o de cada predefini\xc3\xa7\xc3\xa3o\\nNem todo jogo suporta todas as predefini\xc3\xa7\xc3\xb5es de qualidade\\n\\n1.5x em tela 1080p significa resolu\xc3\xa7\xc3\xa3o interna de 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "For\xc3\xa7ar tudo" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "For\xc3\xa7ar por predefini\xc3\xa7\xc3\xa3o de qualidade" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "For\xc3\xa7a toda predefini\xc3\xa7\xc3\xa3o do upscaler ao valor definido\\n\\n1.5x em tela 1080p significa resolu\xc3\xa7\xc3\xa3o interna de 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Os passes 5 em diante tamb\xc3\xa9m usam estes controles." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Suaviza pequenas mudan\xc3\xa7as do efeito neural entre quadros, ao longo dos motion\\nvectors do jogo, depois do runtime e antes do upscaler. Mudan\xc3\xa7as maiores que o limiar\\npassam direto, e a imagem do pr\xc3\xb3prio jogo fica intacta. 0 desliga; valores altos podem\\nsuavizar detalhe fino em movimento." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "O brilho com que a rede v\xc3\xaa a imagem. Game usa a exposi\xc3\xa7\xc3\xa3o que o jogo\\nentrega; Auto mede a partir da imagem. Se a imagem ficar verde, granulada,\\nescura demais ou clara demais, tente a outra." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "Falta amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "Falta libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/ro.inl": (
        "6a82aea74e28261fe298ebc446abfe1fc086779f", "e3cb581c3f5f0fd8a682fabe72bd7f5c4ee31522", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Schimb\xc4\x83 imaginea ar\xc4\x83tat\xc4\x83 re\xc8\x9belei (expunere, curb\xc4\x83 de afi\xc8\x99are, contrast,\\nsatura\xc8\x9bie) \xc8\x99i scoate fiecare schimbare \xc3\xaenapoi din r\xc4\x83spunsul ei, a\xc8\x99a c\xc4\x83 schimb\xc4\x83\\nfelul \xc3\xaen care re\xc8\x9beaua editeaz\xc4\x83 cadrul, nu cadrul \xc3\xaen sine.\\n\\nExpunerea automat\xc4\x83 ajut\xc4\x83 jocurile care nu \xc3\xae\xc8\x99i dau expunerea upscalerului\\n(un cadru care devine verde sau granulat). Prima dat\xc4\x83 c\xc3\xa2nd e pornit\xc4\x83, re\xc8\x9beaua e\\nreconstruit\xc4\x83 o dat\xc4\x83. Expunerea automat\xc4\x83 sau fix\xc4\x83 \xc3\xaenlocuie\xc8\x99te divizorul etapei RenoDX, iar o curb\xc4\x83\\n\xc3\xaenlocuie\xc8\x99te curba ei de codare. Preprocess-ul lui mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "Recompunere HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xc3\x8empiedic\xc4\x83 efectul fantom\xc4\x83 \xc3\xaen HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xc3\x8e\xc8\x9bi permite s\xc4\x83 for\xc8\x9bezi individual raportul fiec\xc4\x83rui preset\\nRe\xc8\x9bine c\xc4\x83 nu orice joc suport\xc4\x83 toate preseturile de calitate\\n\\n1.5x pe un ecran 1080p \xc3\xaenseamn\xc4\x83 rezolu\xc8\x9bie intern\xc4\x83 de 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "For\xc8\x9beaz\xc4\x83 tot" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "For\xc8\x9beaz\xc4\x83 per preset de calitate" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "For\xc8\x9beaz\xc4\x83 fiecare preset de upscaler la valoarea setat\xc4\x83\\n\\n1.5x pe un ecran 1080p \xc3\xaenseamn\xc4\x83 rezolu\xc8\x9bie intern\xc4\x83 de 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "Trecerile 5 \xc8\x99i urm\xc4\x83toarele primesc \xc8\x99i ele aceste controale." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Neteze\xc8\x99te schimb\xc4\x83rile mici de la un cadru la altul ale efectului neural, de-a lungul vectorilor\\nde mi\xc8\x99care ai jocului, dup\xc4\x83 runtime \xc8\x99i \xc3\xaenainte de upscaler. Schimb\xc4\x83rile mai mari dec\xc3\xa2t pragul\\ntrec neatinse, iar imaginea jocului r\xc4\x83m\xc3\xa2ne neatins\xc4\x83. 0 o opre\xc8\x99te; valorile mai mari pot\\n\xc3\xaenmuia detaliile fine \xc3\xaen mi\xc8\x99care." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "Luminozitatea cu care re\xc8\x9beaua vede imaginea. Game folose\xc8\x99te expunerea\\ndat\xc4\x83 de joc; Auto o m\xc4\x83soar\xc4\x83 din imagine. Dac\xc4\x83 imaginea devine verde, granulat\xc4\x83,\\nprea \xc3\xaentunecat\xc4\x83 sau prea luminoas\xc4\x83, \xc3\xaencearc\xc4\x83 cealalt\xc4\x83 variant\xc4\x83." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll lipse\xc8\x99te" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "libxess_fg.dll lipse\xc8\x99te" },\n'),
    ]),
    "OptiScaler/menu/i18n/ru.inl": (
        "b3faa2f631df9cf23f39af4cccaba4790eb05ee4", "36bc7a60825298d1bd8d6b36e63fa5f66ffd0d77", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xd0\x9c\xd0\xb5\xd0\xbd\xd1\x8f\xd0\xb5\xd1\x82 \xd0\xba\xd0\xb0\xd1\x80\xd1\x82\xd0\xb8\xd0\xbd\xd0\xba\xd1\x83, \xd0\xba\xd0\xbe\xd1\x82\xd0\xbe\xd1\x80\xd1\x83\xd1\x8e \xd0\xbf\xd0\xbe\xd0\xba\xd0\xb0\xd0\xb7\xd1\x8b\xd0\xb2\xd0\xb0\xd1\x8e\xd1\x82 \xd1\x81\xd0\xb5\xd1\x82\xd0\xb8 (\xd1\x8d\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd0\xb8\xd1\x8f, \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb0\xd1\x8f \xd0\xb4\xd0\xb8\xd1\x81\xd0\xbf\xd0\xbb\xd0\xb5\xd1\x8f, \xd0\xba\xd0\xbe\xd0\xbd\xd1\x82\xd1\x80\xd0\xb0\xd1\x81\xd1\x82,\\n\xd0\xbd\xd0\xb0\xd1\x81\xd1\x8b\xd1\x89\xd0\xb5\xd0\xbd\xd0\xbd\xd0\xbe\xd1\x81\xd1\x82\xd1\x8c), \xd0\xb8 \xd1\x83\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xba\xd0\xb0\xd0\xb6\xd0\xb4\xd0\xbe\xd0\xb5 \xd0\xb8\xd0\xb7\xd0\xbc\xd0\xb5\xd0\xbd\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5 \xd0\xbe\xd0\xb1\xd1\x80\xd0\xb0\xd1\x82\xd0\xbd\xd0\xbe \xd0\xb8\xd0\xb7 \xd0\xb5\xd1\x91 \xd0\xbe\xd1\x82\xd0\xb2\xd0\xb5\xd1\x82\xd0\xb0, \xd1\x82\xd0\xbe \xd0\xb5\xd1\x81\xd1\x82\xd1\x8c \xd0\xbc\xd0\xb5\xd0\xbd\xd1\x8f\xd0\xb5\xd1\x82\xd1\x81\xd1\x8f\\n\xd1\x82\xd0\xbe, \xd0\xba\xd0\xb0\xd0\xba \xd1\x81\xd0\xb5\xd1\x82\xd1\x8c \xd0\xbf\xd1\x80\xd0\xb0\xd0\xb2\xd0\xb8\xd1\x82 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80, \xd0\xb0 \xd0\xbd\xd0\xb5 \xd1\x81\xd0\xb0\xd0\xbc \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80.\\n\\n\xd0\x90\xd0\xb2\xd1\x82\xd0\xbe\xd1\x8d\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd0\xb8\xd1\x8f \xd0\xbf\xd0\xbe\xd0\xbc\xd0\xbe\xd0\xb3\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xb8\xd0\xb3\xd1\x80\xd0\xb0\xd0\xbc, \xd0\xba\xd0\xbe\xd1\x82\xd0\xbe\xd1\x80\xd1\x8b\xd0\xb5 \xd0\xbd\xd0\xb5 \xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb0\xd1\x8e\xd1\x82 \xd1\x81\xd0\xb2\xd0\xbe\xd1\x8e \xd1\x8d\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd0\xb8\xd1\x8e \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd1\x83\\n(\xd0\xba\xd0\xb0\xd0\xb4\xd1\x80 \xd0\xb7\xd0\xb5\xd0\xbb\xd0\xb5\xd0\xbd\xd0\xb5\xd0\xb5\xd1\x82 \xd0\xb8\xd0\xbb\xd0\xb8 \xd0\xb8\xd0\xb4\xd1\x91\xd1\x82 \xd0\xb7\xd0\xb5\xd1\x80\xd0\xbd\xd0\xbe\xd0\xbc). \xd0\x9f\xd1\x80\xd0\xb8 \xd0\xbf\xd0\xb5\xd1\x80\xd0\xb2\xd0\xbe\xd0\xbc \xd0\xb2\xd0\xba\xd0\xbb\xd1\x8e\xd1\x87\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb8 \xd1\x81\xd0\xb5\xd1\x82\xd1\x8c \xd0\xbe\xd0\xb4\xd0\xb8\xd0\xbd \xd1\x80\xd0\xb0\xd0\xb7\\n\xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd1\x81\xd0\xbe\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd0\xb5\xd1\x82\xd1\x81\xd1\x8f. \xd0\x90\xd0\xb2\xd1\x82\xd0\xbe- \xd0\xb8\xd0\xbb\xd0\xb8 \xd1\x84\xd0\xb8\xd0\xba\xd1\x81\xd0\xb8\xd1\x80\xd0\xbe\xd0\xb2\xd0\xb0\xd0\xbd\xd0\xbd\xd0\xb0\xd1\x8f \xd1\x8d\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd0\xb8\xd1\x8f \xd0\xb7\xd0\xb0\xd0\xbc\xd0\xb5\xd0\xbd\xd1\x8f\xd0\xb5\xd1\x82 \xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb8\xd1\x82\xd0\xb5\xd0\xbb\xd1\x8c \xd1\x8d\xd1\x82\xd0\xb0\xd0\xbf\xd0\xb0 RenoDX, \xd0\xb0 \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb0\xd1\x8f --\\n\xd0\xb5\xd0\xb3\xd0\xbe \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd1\x83\xd1\x8e \xd0\xba\xd0\xbe\xd0\xb4\xd0\xb8\xd1\x80\xd0\xbe\xd0\xb2\xd0\xb0\xd0\xbd\xd0\xb8\xd1\x8f. Preprocess \xd0\xbe\xd1\x82 mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd1\x81\xd0\xb1\xd0\xbe\xd1\x80\xd0\xba\xd0\xb0 HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xd0\xa3\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xb4\xd0\xb2\xd0\xbe\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5 HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xd0\x9f\xd0\xbe\xd0\xb7\xd0\xb2\xd0\xbe\xd0\xbb\xd1\x8f\xd0\xb5\xd1\x82 \xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xbe\xd0\xbf\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb8\xd1\x82\xd1\x8c \xd1\x81\xd0\xbe\xd0\xbe\xd1\x82\xd0\xbd\xd0\xbe\xd1\x88\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5 \xd0\xba\xd0\xb0\xd0\xb6\xd0\xb4\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd0\xb0 \xd0\xbe\xd1\x82\xd0\xb4\xd0\xb5\xd0\xbb\xd1\x8c\xd0\xbd\xd0\xbe\\n\xd0\xa3\xd1\x87\xd1\x82\xd0\xb8\xd1\x82\xd0\xb5, \xd1\x87\xd1\x82\xd0\xbe \xd0\xbd\xd0\xb5 \xd0\xba\xd0\xb0\xd0\xb6\xd0\xb4\xd0\xb0\xd1\x8f \xd0\xb8\xd0\xb3\xd1\x80\xd0\xb0 \xd0\xbf\xd0\xbe\xd0\xb4\xd0\xb4\xd0\xb5\xd1\x80\xd0\xb6\xd0\xb8\xd0\xb2\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xb2\xd1\x81\xd0\xb5 \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd1\x8b \xd0\xba\xd0\xb0\xd1\x87\xd0\xb5\xd1\x81\xd1\x82\xd0\xb2\xd0\xb0\\n\\n1.5x \xd0\xbd\xd0\xb0 \xd1\x8d\xd0\xba\xd1\x80\xd0\xb0\xd0\xbd\xd0\xb5 1080p \xd0\xbe\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xb2\xd0\xbd\xd1\x83\xd1\x82\xd1\x80\xd0\xb5\xd0\xbd\xd0\xbd\xd0\xb5\xd0\xb5 \xd1\x80\xd0\xb0\xd0\xb7\xd1\x80\xd0\xb5\xd1\x88\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xbe\xd0\xbf\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb8\xd1\x82\xd1\x8c \xd0\xb2\xd1\x81\xd0\xb5" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xbe\xd0\xbf\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb8\xd1\x82\xd1\x8c \xd0\xbf\xd0\xbe \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbc \xd0\xba\xd0\xb0\xd1\x87\xd0\xb5\xd1\x81\xd1\x82\xd0\xb2\xd0\xb0" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xbe\xd0\xbf\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb5\xd0\xbb\xd1\x8f\xd0\xb5\xd1\x82 \xd0\xb2\xd1\x81\xd0\xb5 \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd1\x8b \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0 \xd0\xb7\xd0\xb0\xd0\xb4\xd0\xb0\xd0\xbd\xd0\xbd\xd1\x8b\xd0\xbc \xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5\xd0\xbc\\n\\n1.5x \xd0\xbd\xd0\xb0 \xd1\x8d\xd0\xba\xd1\x80\xd0\xb0\xd0\xbd\xd0\xb5 1080p \xd0\xbe\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xb2\xd0\xbd\xd1\x83\xd1\x82\xd1\x80\xd0\xb5\xd0\xbd\xd0\xbd\xd0\xb5\xd0\xb5 \xd1\x80\xd0\xb0\xd0\xb7\xd1\x80\xd0\xb5\xd1\x88\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb5 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xd0\x9f\xd1\x80\xd0\xbe\xd1\x85\xd0\xbe\xd0\xb4\xd1\x8b 5 \xd0\xb8 \xd0\xb4\xd0\xb0\xd0\xbb\xd0\xb5\xd0\xb5 \xd1\x82\xd0\xbe\xd0\xb6\xd0\xb5 \xd0\xb1\xd0\xb5\xd1\x80\xd1\x83\xd1\x82 \xd1\x8d\xd1\x82\xd0\xb8 \xd0\xbd\xd0\xb0\xd1\x81\xd1\x82\xd1\x80\xd0\xbe\xd0\xb9\xd0\xba\xd0\xb8." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xd0\xa1\xd0\xb3\xd0\xbb\xd0\xb0\xd0\xb6\xd0\xb8\xd0\xb2\xd0\xb0\xd0\xb5\xd1\x82 \xd0\xbd\xd0\xb5\xd0\xb1\xd0\xbe\xd0\xbb\xd1\x8c\xd1\x88\xd0\xb8\xd0\xb5 \xd0\xb8\xd0\xb7\xd0\xbc\xd0\xb5\xd0\xbd\xd0\xb5\xd0\xbd\xd0\xb8\xd1\x8f \xd0\xbd\xd0\xb5\xd0\xb9\xd1\x80\xd0\xbe\xd1\x8d\xd1\x84\xd1\x84\xd0\xb5\xd0\xba\xd1\x82\xd0\xb0 \xd0\xbe\xd1\x82 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd0\xb0 \xd0\xba \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83 \xd0\xb2\xd0\xb4\xd0\xbe\xd0\xbb\xd1\x8c \xd0\xb2\xd0\xb5\xd0\xba\xd1\x82\xd0\xbe\xd1\x80\xd0\xbe\xd0\xb2 \xd0\xb4\xd0\xb2\xd0\xb8\xd0\xb6\xd0\xb5\xd0\xbd\xd0\xb8\xd1\x8f\\n\xd0\xb8\xd0\xb3\xd1\x80\xd1\x8b, \xd0\xbf\xd0\xbe\xd1\x81\xd0\xbb\xd0\xb5 \xd1\x80\xd0\xb0\xd0\xbd\xd1\x82\xd0\xb0\xd0\xb9\xd0\xbc\xd0\xb0 \xd0\xb8 \xd0\xb4\xd0\xbe \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0. \xd0\x98\xd0\xb7\xd0\xbc\xd0\xb5\xd0\xbd\xd0\xb5\xd0\xbd\xd0\xb8\xd1\x8f \xd0\xb1\xd0\xbe\xd0\xbb\xd1\x8c\xd1\x88\xd0\xb5 \xd0\xbf\xd0\xbe\xd1\x80\xd0\xbe\xd0\xb3\xd0\xb0\\n\xd0\xbf\xd1\x80\xd0\xbe\xd1\x85\xd0\xbe\xd0\xb4\xd1\x8f\xd1\x82 \xd0\xba\xd0\xb0\xd0\xba \xd0\xb5\xd1\x81\xd1\x82\xd1\x8c, \xd0\xb0 \xd1\x81\xd0\xbe\xd0\xb1\xd1\x81\xd1\x82\xd0\xb2\xd0\xb5\xd0\xbd\xd0\xbd\xd0\xb0\xd1\x8f \xd0\xba\xd0\xb0\xd1\x80\xd1\x82\xd0\xb8\xd0\xbd\xd0\xba\xd0\xb0 \xd0\xb8\xd0\xb3\xd1\x80\xd1\x8b \xd0\xbd\xd0\xb5 \xd1\x82\xd1\x80\xd0\xbe\xd0\xb3\xd0\xb0\xd0\xb5\xd1\x82\xd1\x81\xd1\x8f. 0 \xd0\xb2\xd1\x8b\xd0\xba\xd0\xbb\xd1\x8e\xd1\x87\xd0\xb0\xd0\xb5\xd1\x82; \xd0\xb1\xd0\xbe\xd0\xbb\xd1\x8c\xd1\x88\xd0\xb8\xd0\xb5 \xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb5\xd0\xbd\xd0\xb8\xd1\x8f \xd0\xbc\xd0\xbe\xd0\xb3\xd1\x83\xd1\x82\\n\xd1\x81\xd0\xbc\xd1\x8f\xd0\xb3\xd1\x87\xd0\xb0\xd1\x82\xd1\x8c \xd0\xbc\xd0\xb5\xd0\xbb\xd0\xba\xd0\xb8\xd0\xb5 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd0\xb8 \xd0\xb2 \xd0\xb4\xd0\xb2\xd0\xb8\xd0\xb6\xd0\xb5\xd0\xbd\xd0\xb8\xd0\xb8." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xd0\xaf\xd1\x80\xd0\xba\xd0\xbe\xd1\x81\xd1\x82\xd1\x8c, \xd1\x81 \xd0\xba\xd0\xbe\xd1\x82\xd0\xbe\xd1\x80\xd0\xbe\xd0\xb9 \xd1\x81\xd0\xb5\xd1\x82\xd1\x8c \xd0\xb2\xd0\xb8\xd0\xb4\xd0\xb8\xd1\x82 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80. Game \xd0\xb1\xd0\xb5\xd1\x80\xd1\x91\xd1\x82 \xd1\x8d\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd0\xb8\xd1\x8e, \xd0\xba\xd0\xbe\xd1\x82\xd0\xbe\xd1\x80\xd1\x83\xd1\x8e\\n\xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb0\xd1\x91\xd1\x82 \xd0\xb8\xd0\xb3\xd1\x80\xd0\xb0; Auto \xd0\xb8\xd0\xb7\xd0\xbc\xd0\xb5\xd1\x80\xd1\x8f\xd0\xb5\xd1\x82 \xd0\xb5\xd1\x91 \xd0\xbf\xd0\xbe \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83. \xd0\x95\xd1\x81\xd0\xbb\xd0\xb8 \xd0\xba\xd0\xb0\xd1\x80\xd1\x82\xd0\xb8\xd0\xbd\xd0\xba\xd0\xb0 \xd0\xb7\xd0\xb5\xd0\xbb\xd0\xb5\xd0\xbd\xd0\xb5\xd0\xb5\xd1\x82, \xd1\x88\xd1\x83\xd0\xbc\xd0\xb8\xd1\x82,\\n\xd1\x81\xd0\xbb\xd0\xb8\xd1\x88\xd0\xba\xd0\xbe\xd0\xbc \xd1\x82\xd1\x91\xd0\xbc\xd0\xbd\xd0\xb0\xd1\x8f \xd0\xb8\xd0\xbb\xd0\xb8 \xd1\x81\xd0\xbb\xd0\xb8\xd1\x88\xd0\xba\xd0\xbe\xd0\xbc \xd1\x81\xd0\xb2\xd0\xb5\xd1\x82\xd0\xbb\xd0\xb0\xd1\x8f, \xd0\xbf\xd0\xbe\xd0\xbf\xd1\x80\xd0\xbe\xd0\xb1\xd1\x83\xd0\xb9\xd1\x82\xd0\xb5 \xd0\xb4\xd1\x80\xd1\x83\xd0\xb3\xd0\xbe\xd0\xb9 \xd0\xb2\xd0\xb0\xd1\x80\xd0\xb8\xd0\xb0\xd0\xbd\xd1\x82." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "\xd0\x9d\xd0\xb5\xd1\x82 amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "\xd0\x9d\xd0\xb5\xd1\x82 libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/th.inl": (
        "7bb252b18000d655a039c1aae16f6d07cb03798b", "25cc48234978641f02f70b93ca43356b91b9ee9d", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa2\xe0\xb8\x99\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\x9b\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x99\xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89\xe0\xb9\x80\xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\x82\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\xa2 (exposure, display curve, \xe0\xb8\x84\xe0\xb8\xad\xe0\xb8\x99\xe0\xb8\x97\xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\xaa\xe0\xb8\x95\xe0\xb9\x8c,\\n\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb8\xad\xe0\xb8\xb4\xe0\xb9\x88\xe0\xb8\xa1\xe0\xb8\xaa\xe0\xb8\xb5) \xe0\xb9\x81\xe0\xb8\xa5\xe0\xb9\x89\xe0\xb8\xa7\xe0\xb8\x96\xe0\xb8\xad\xe0\xb8\x99\xe0\xb8\x97\xe0\xb8\xb8\xe0\xb8\x81\xe0\xb8\x81\xe0\xb8\xb2\xe0\xb8\xa3\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa2\xe0\xb8\x99\xe0\xb9\x81\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\x87\xe0\xb8\xad\xe0\xb8\xad\xe0\xb8\x81\xe0\xb8\x88\xe0\xb8\xb2\xe0\xb8\x81\xe0\xb8\x9c\xe0\xb8\xa5\xe0\xb8\xa5\xe0\xb8\xb1\xe0\xb8\x9e\xe0\xb8\x98\xe0\xb9\x8c\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xa1\xe0\xb8\xb1\xe0\xb8\x99 \xe0\xb8\x88\xe0\xb8\xb6\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa2\xe0\xb8\x99\xe0\xb8\xa7\xe0\xb8\xb4\xe0\xb8\x98\xe0\xb8\xb5\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\\n\xe0\xb9\x80\xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\x82\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb9\x81\xe0\xb8\x81\xe0\xb9\x89\xe0\xb9\x84\xe0\xb8\x82\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1 \xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb9\x83\xe0\xb8\x8a\xe0\xb9\x88\xe0\xb8\x95\xe0\xb8\xb1\xe0\xb8\xa7\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\x87\\n\\nExposure \xe0\xb8\xad\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb9\x82\xe0\xb8\x99\xe0\xb8\xa1\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb8\xb4 \xe0\xb8\x8a\xe0\xb9\x88\xe0\xb8\xa7\xe0\xb8\xa2\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\xaa\xe0\xb9\x88\xe0\xb8\x87 exposure \xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89 upscaler\\n(\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\x81\xe0\xb8\xa5\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb9\x87\xe0\xb8\x99\xe0\xb8\xaa\xe0\xb8\xb5\xe0\xb9\x80\xe0\xb8\x82\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\xa7\xe0\xb8\xab\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\xa1\xe0\xb8\xb5 grain) \xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x87\xe0\xb9\x81\xe0\xb8\xa3\xe0\xb8\x81\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xb4\xe0\xb8\x94 \xe0\xb9\x80\xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\x82\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\x88\xe0\xb8\xb0\xe0\xb8\x96\xe0\xb8\xb9\xe0\xb8\x81\\n\xe0\xb8\x9a\xe0\xb8\xb4\xe0\xb8\xa5\xe0\xb8\x94\xe0\xb9\x8c\xe0\xb9\x83\xe0\xb8\xab\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\xab\xe0\xb8\x99\xe0\xb8\xb6\xe0\xb9\x88\xe0\xb8\x87\xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x87 exposure \xe0\xb9\x81\xe0\xb8\x9a\xe0\xb8\x9a\xe0\xb8\xad\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb9\x82\xe0\xb8\x99\xe0\xb8\xa1\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb8\xb4\xe0\xb8\xab\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb9\x81\xe0\xb8\x9a\xe0\xb8\x9a\xe0\xb8\x84\xe0\xb8\x87\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\x88\xe0\xb8\xb0\xe0\xb9\x81\xe0\xb8\x97\xe0\xb8\x99\xe0\xb8\x95\xe0\xb8\xb1\xe0\xb8\xa7\xe0\xb8\xab\xe0\xb8\xb2\xe0\xb8\xa3\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87 RenoDX stage \xe0\xb9\x81\xe0\xb8\xa5\xe0\xb8\xb0 curve \xe0\xb8\x88\xe0\xb8\xb0\xe0\xb9\x81\xe0\xb8\x97\xe0\xb8\x99\\nencoding curve \xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xa1\xe0\xb8\xb1\xe0\xb8\x99 \xe0\xb9\x80\xe0\xb8\x9b\xe0\xb9\x87\xe0\xb8\x99 Preprocess \xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87 mochizuki0323" },\n'),
        (704, 704, b'{ "HUD recompose", "\xe0\xb8\x88\xe0\xb8\xb1\xe0\xb8\x94 HUD \xe0\xb9\x83\xe0\xb8\xab\xe0\xb8\xa1\xe0\xb9\x88" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xe0\xb8\x9b\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\x81\xe0\xb8\xb1\xe0\xb8\x99\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e\xe0\xb8\x8b\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x99\xe0\xb8\x9a\xe0\xb8\x99 HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89 override \xe0\xb8\xad\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\xaa\xe0\xb9\x88\xe0\xb8\xa7\xe0\xb8\x99\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x81\xe0\xb8\x95\xe0\xb9\x88\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb8\x9e\xe0\xb8\xa3\xe0\xb8\xb5\xe0\xb9\x80\xe0\xb8\x8b\xe0\xb9\x87\xe0\xb8\x95\xe0\xb9\x81\xe0\xb8\xa2\xe0\xb8\x81\xe0\xb8\x81\xe0\xb8\xb1\xe0\xb8\x99\\n\xe0\xb9\x82\xe0\xb8\x9b\xe0\xb8\xa3\xe0\xb8\x94\xe0\xb8\x97\xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\x9a\xe0\xb8\xa7\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb9\x83\xe0\xb8\x8a\xe0\xb9\x88\xe0\xb8\x97\xe0\xb8\xb8\xe0\xb8\x81\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa3\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xa3\xe0\xb8\xb1\xe0\xb8\x9a\xe0\xb8\x97\xe0\xb8\xb8\xe0\xb8\x81\xe0\xb8\x9e\xe0\xb8\xa3\xe0\xb8\xb5\xe0\xb9\x80\xe0\xb8\x8b\xe0\xb9\x87\xe0\xb8\x95\xe0\xb8\x84\xe0\xb8\xb8\xe0\xb8\x93\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e\\n\\n1.5x \xe0\xb8\x9a\xe0\xb8\x99\xe0\xb8\x88\xe0\xb8\xad 1080p \xe0\xb8\xab\xe0\xb8\xa1\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\x96\xe0\xb8\xb6\xe0\xb8\x87\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x94\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb9\x83\xe0\xb8\x99 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Override \xe0\xb8\x97\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x87\xe0\xb8\xab\xe0\xb8\xa1\xe0\xb8\x94" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Override \xe0\xb8\x95\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb8\x9e\xe0\xb8\xa3\xe0\xb8\xb5\xe0\xb9\x80\xe0\xb8\x8b\xe0\xb9\x87\xe0\xb8\x95\xe0\xb8\x84\xe0\xb8\xb8\xe0\xb8\x93\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Override \xe0\xb8\x97\xe0\xb8\xb8\xe0\xb8\x81\xe0\xb8\x9e\xe0\xb8\xa3\xe0\xb8\xb5\xe0\xb9\x80\xe0\xb8\x8b\xe0\xb9\x87\xe0\xb8\x95\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87 upscaler \xe0\xb8\x94\xe0\xb9\x89\xe0\xb8\xa7\xe0\xb8\xa2\xe0\xb8\x84\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\x95\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x87\\n\\n1.5x \xe0\xb8\x9a\xe0\xb8\x99\xe0\xb8\x88\xe0\xb8\xad 1080p \xe0\xb8\xab\xe0\xb8\xa1\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\x96\xe0\xb8\xb6\xe0\xb8\x87\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x94\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb9\x83\xe0\xb8\x99 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xe0\xb8\xa3\xe0\xb8\xad\xe0\xb8\x9a 5 \xe0\xb9\x80\xe0\xb8\x9b\xe0\xb9\x87\xe0\xb8\x99\xe0\xb8\x95\xe0\xb9\x89\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\x9b\xe0\xb8\x81\xe0\xb9\x87\xe0\xb9\x83\xe0\xb8\x8a\xe0\xb9\x89\xe0\xb8\x95\xe0\xb8\xb1\xe0\xb8\xa7\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\x9a\xe0\xb8\x84\xe0\xb8\xb8\xe0\xb8\xa1\xe0\xb9\x80\xe0\xb8\xab\xe0\xb8\xa5\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x99\xe0\xb8\xb5\xe0\xb9\x89\xe0\xb8\x94\xe0\xb9\x89\xe0\xb8\xa7\xe0\xb8\xa2" },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xe0\xb8\x97\xe0\xb8\xb3\xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89\xe0\xb8\x81\xe0\xb8\xb2\xe0\xb8\xa3\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa2\xe0\xb8\x99\xe0\xb9\x81\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\xa5\xe0\xb9\x87\xe0\xb8\x81\xe0\xb9\x86 \xe0\xb8\xa3\xe0\xb8\xb0\xe0\xb8\xab\xe0\xb8\xa7\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\x9f\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\x81\xe0\xb8\x95\xe0\xb9\x8c neural \xe0\xb9\x80\xe0\xb8\xa3\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x9a\xe0\xb8\x82\xe0\xb8\xb6\xe0\xb9\x89\xe0\xb8\x99\xe0\xb8\x95\xe0\xb8\xb2\xe0\xb8\xa1 motion\\nvector \xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1 \xe0\xb8\xab\xe0\xb8\xa5\xe0\xb8\xb1\xe0\xb8\x87\xe0\xb8\xa3\xe0\xb8\xb1\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\x97\xe0\xb8\xa1\xe0\xb9\x8c\xe0\xb9\x81\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb8\x81\xe0\xb9\x88\xe0\xb8\xad\xe0\xb8\x99 upscaler \xe0\xb8\x81\xe0\xb8\xb2\xe0\xb8\xa3\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa2\xe0\xb8\x99\xe0\xb9\x81\xe0\xb8\x9b\xe0\xb8\xa5\xe0\xb8\x87\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb8\xa1\xe0\xb8\xb2\xe0\xb8\x81\xe0\xb8\x81\xe0\xb8\xa7\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\x93\xe0\xb8\x91\xe0\xb9\x8c\xe0\xb8\x88\xe0\xb8\xb0\\n\xe0\xb8\x9c\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\x9b \xe0\xb9\x81\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\x96\xe0\xb8\xb9\xe0\xb8\x81\xe0\xb9\x81\xe0\xb8\x95\xe0\xb8\xb0 0 \xe0\xb8\x84\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\x9b\xe0\xb8\xb4\xe0\xb8\x94 \xe0\xb8\x84\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\xaa\xe0\xb8\xb9\xe0\xb8\x87\xe0\xb8\xad\xe0\xb8\xb2\xe0\xb8\x88\\n\xe0\xb8\x97\xe0\xb8\xb3\xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89\xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x94\xe0\xb9\x80\xe0\xb8\xa5\xe0\xb9\x87\xe0\xb8\x81\xe0\xb8\x99\xe0\xb8\xb8\xe0\xb9\x88\xe0\xb8\xa1\xe0\xb8\xa5\xe0\xb8\x87\xe0\xb8\x82\xe0\xb8\x93\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\x84\xe0\xb8\xa5\xe0\xb8\xb7\xe0\xb9\x88\xe0\xb8\xad\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\xab\xe0\xb8\xa7" },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb8\xaa\xe0\xb8\xa7\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x87\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb9\x80\xe0\xb8\x84\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\x82\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\xa1\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\xab\xe0\xb9\x87\xe0\xb8\x99\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e Game \xe0\xb9\x83\xe0\xb8\x8a\xe0\xb9\x89\xe0\xb8\x84\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb9\x81\xe0\xb8\xaa\xe0\xb8\x87\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1\\n\xe0\xb8\xaa\xe0\xb9\x88\xe0\xb8\x87\xe0\xb8\xa1\xe0\xb8\xb2 Auto \xe0\xb8\xa7\xe0\xb8\xb1\xe0\xb8\x94\xe0\xb8\x88\xe0\xb8\xb2\xe0\xb8\x81\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e \xe0\xb8\x96\xe0\xb9\x89\xe0\xb8\xb2\xe0\xb8\xa0\xe0\xb8\xb2\xe0\xb8\x9e\xe0\xb8\xad\xe0\xb8\xad\xe0\xb8\x81\xe0\xb9\x80\xe0\xb8\x82\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\xa7 \xe0\xb9\x80\xe0\xb8\x9b\xe0\xb9\x87\xe0\xb8\x99\xe0\xb9\x80\xe0\xb8\xa1\xe0\xb9\x87\xe0\xb8\x94\\n\xe0\xb8\xa1\xe0\xb8\xb7\xe0\xb8\x94\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xb4\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\x9b\xe0\xb8\xab\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\xaa\xe0\xb8\xa7\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xb4\xe0\xb8\x99\xe0\xb9\x84\xe0\xb8\x9b \xe0\xb8\xa5\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\x81\xe0\xb9\x81\xe0\xb8\x9a\xe0\xb8\x9a" },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\x9e\xe0\xb8\x9a amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\x9e\xe0\xb8\x9a libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/tr.inl": (
        "f5361c344d7da0904e9f8ea280acf2ee346eab35", "a327282638b433eba1e63dbad10faf465200e125", [
        (170, 171, b''),
        (174, 174, b'{ "Auto detail after upscaling", "Y\xc3\xbckseltme sonras\xc4\xb1 otomatik ayr\xc4\xb1nt\xc4\xb1" },\n'),
        (180, 182, b''),
        (184, 185, b''),
        (194, 195, b''),
        (196, 196, b'{ "Balanced", "Dengeli" },\n'),
        (212, 214, b''),
        (216, 220, b'{ "Fast modes pause Frame Reuse and keep its settings.", "H\xc4\xb1zl\xc4\xb1 y\xc3\xb6ntemler s\xc4\xb1ras\xc4\xb1nda kare yeniden kullan\xc4\xb1m\xc4\xb1 durur. Ayarlar\xc4\xb1 korunur." },\n'),
        (226, 227, b''),
        (236, 237, b'{ "Camera model: the whole picture\'s camera motion is tried for every block.\\nEdge-aware matching: depth and brightness keep blocks on their own surface.\\nStill HUD: pixels that stay the same keep zero motion.\\nUncovered background: newly visible background takes its surface\'s motion.", "Kamera modeli: t\xc3\xbcm g\xc3\xb6r\xc3\xbcnt\xc3\xbcn\xc3\xbcn kamera hareketi her blok i\xc3\xa7in denenir.\\nKenara duyarl\xc4\xb1 e\xc5\x9fle\xc5\x9ftirme: derinlik ve parlakl\xc4\xb1k bloklar\xc4\xb1 kendi y\xc3\xbczeylerinde tutar.\\nSabit HUD: de\xc4\x9fi\xc5\x9fmeyen pikseller s\xc4\xb1f\xc4\xb1r hareketle kal\xc4\xb1r.\\nA\xc3\xa7\xc4\xb1\xc4\x9fa \xc3\xa7\xc4\xb1kan arka plan: yeni g\xc3\xb6r\xc3\xbcnen arka plan kendi y\xc3\xbczeyinin hareketini al\xc4\xb1r." },\n'),
        (248, 249, b''),
        (252, 254, b''),
        (255, 255, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Modele giden g\xc3\xb6r\xc3\xbcnt\xc3\xbcn\xc3\xbcn pozlamas\xc4\xb1n\xc4\xb1, ekran e\xc4\x9frisini, kontrast\xc4\xb1n\xc4\xb1 ve doygunlu\xc4\x9funu\\nayarlar. Modelin \xc3\xa7\xc4\xb1k\xc4\xb1\xc5\x9f\xc4\xb1nda bu d\xc3\xb6n\xc3\xbc\xc5\x9f\xc3\xbcmleri geri al\xc4\xb1r.\\n\\nOtomatik pozlama, y\xc3\xbckselticiye pozlama vermeyen oyunlarda ye\xc5\x9fil tonu veya\\ngreni azaltabilir. \xc4\xb0lk a\xc3\xa7\xc4\xb1l\xc4\xb1\xc5\x9fta model bir kez yeniden haz\xc4\xb1rlan\xc4\xb1r. Otomatik veya\\nsabit pozlama RenoDX b\xc3\xb6leninin, se\xc3\xa7ilen e\xc4\x9fri de kodlama e\xc4\x9frisinin yerini al\xc4\xb1r.\\nmochizuki0323 taraf\xc4\xb1ndan geli\xc5\x9ftirilen \xc3\xb6n i\xc5\x9fleme y\xc3\xb6ntemi." },\n'),
        (256, 257, b''),
        (258, 259, b''),
        (324, 325, b''),
        (331, 332, b''),
        (493, 496, b''),
        (563, 564, b''),
        (567, 568, b''),
        (641, 642, b''),
        (643, 644, b''),
        (656, 657, b''),
        (732, 732, b'{ "Full N", "Full N" },\n'),
        (736, 737, b''),
        (743, 745, b''),
        (763, 764, b''),
        (767, 767, b'{ "HUD recompose", "HUD yeniden olu\xc5\x9fturma" },\n'),
        (770, 771, b''),
        (864, 864, b'{ "Keeps the HUD from ghosting", "HUD\'da hayalet g\xc3\xb6r\xc3\xbcnt\xc3\xbcy\xc3\xbc \xc3\xb6nler" },\n'),
        (899, 899, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Her \xc3\xb6n ayar\xc4\xb1n oran\xc4\xb1n\xc4\xb1 ayr\xc4\xb1 ayr\xc4\xb1 ge\xc3\xa7ersiz k\xc4\xb1lman\xc4\xb1z\xc4\xb1 sa\xc4\x9flar\\nHer oyunun her kalite \xc3\xb6n ayar\xc4\xb1n\xc4\xb1 desteklemedi\xc4\x9fini unutmay\xc4\xb1n\\n\\n1080p ekranda 1.5x, 720p i\xc3\xa7 \xc3\xa7\xc3\xb6z\xc3\xbcn\xc3\xbcrl\xc3\xbck demektir\\n1080 / 1.5 = 720" },\n'),
        (926, 927, b''),
        (928, 929, b''),
        (946, 947, b''),
        (975, 978, b''),
        (990, 992, b''),
        (1002, 1003, b''),
        (1004, 1004, b'{ "NR image", "NR g\xc3\xb6r\xc3\xbcnt\xc3\xbcs\xc3\xbc" },\n'),
        (1005, 1007, b''),
        (1013, 1014, b''),
        (1026, 1027, b''),
        (1051, 1052, b''),
        (1089, 1089, b'{ "Only in Auto mode with valid motion vectors after upscaling. Manual stabilization takes priority.", "Y\xc3\xbckseltmeden sonra, ge\xc3\xa7erli hareket verisi varken Otomatik modda \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r. Elle se\xc3\xa7ilen kararl\xc4\xb1l\xc4\xb1k ayar\xc4\xb1 \xc3\xb6nceliklidir." },\n'),
        (1091, 1093, b''),
        (1100, 1101, b''),
        (1102, 1104, b''),
        (1119, 1120, b''),
        (1136, 1137, b''),
        (1138, 1138, b'{ "Original", "Orijinal" },\n'),
        (1151, 1151, b'{ "Override all", "T\xc3\xbcm\xc3\xbcn\xc3\xbc ge\xc3\xa7ersiz k\xc4\xb1l" },\n'),
        (1152, 1152, b'{ "Override per quality preset", "Kalite \xc3\xb6n ayar\xc4\xb1na g\xc3\xb6re de\xc4\x9fi\xc5\x9ftir" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Her y\xc3\xbckseltme \xc3\xb6n ayar\xc4\xb1nda se\xc3\xa7ilen oran\xc4\xb1 kullan\xc4\xb1r.\\n\\n\xc3\x96rne\xc4\x9fin 1080p ekranda 1,5x oran\xc4\xb1 720p i\xc3\xa7 \xc3\xa7\xc3\xb6z\xc3\xbcn\xc3\xbcrl\xc3\xbck demektir.\\n1080 / 1,5 = 720" },\n'),
        (1182, 1182, b'{ "Passes 5 and later take these controls too.", "5. ve sonraki ge\xc3\xa7i\xc5\x9fler de bu kontrolleri al\xc4\xb1r." },\n'),
        (1189, 1190, b''),
        (1199, 1200, b''),
        (1203, 1204, b''),
        (1218, 1219, b''),
        (1221, 1222, b''),
        (1223, 1225, b''),
        (1286, 1287, b''),
        (1295, 1296, b''),
        (1307, 1309, b'{ "Reduce bright edge halos", "Parlak kenar halelerini azalt" },\n{ "Reduce halos on both sides", "\xc3\x87ift tarafl\xc4\xb1 haleyi azalt" },\n'),
        (1386, 1387, b''),
        (1398, 1399, b''),
        (1406, 1407, b''),
        (1418, 1419, b''),
        (1449, 1451, b''),
        (1464, 1465, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "Y\xc3\xbckseltmeden \xc3\xb6nce NR etkisinin kareler aras\xc4\xb1ndaki k\xc3\xbc\xc3\xa7\xc3\xbck de\xc4\x9fi\xc5\x9fimlerini oyunun\\nhareket vekt\xc3\xb6rleri boyunca yumu\xc5\x9fat\xc4\xb1r. E\xc5\x9fi\xc4\x9fi a\xc5\x9fan de\xc4\x9fi\xc5\x9fimler ve \xc3\xb6zg\xc3\xbcn oyun g\xc3\xb6r\xc3\xbcnt\xc3\xbcs\xc3\xbc\\nkorunur. 0 kapat\xc4\xb1r. Y\xc3\xbcksek de\xc4\x9ferler hareketli ayr\xc4\xb1nt\xc4\xb1lar\xc4\xb1 yumu\xc5\x9fatabilir." },\n'),
        (1512, 1512, b'{ "Targets bright lines added by NR while trying to preserve the game\'s own lighting.\\nWhile Sade is chosen, its own rule takes back the white line between a character and the world.", "NR\'nin ekledi\xc4\x9fi parlak \xc3\xa7izgileri azalt\xc4\xb1r. Oyunun kendi \xc4\xb1\xc5\x9f\xc4\xb1klar\xc4\xb1n\xc4\xb1 korumaya \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r.\\nSade se\xc3\xa7iliyken Sade\'nin kendi kural\xc4\xb1, karakterle d\xc3\xbcnya aras\xc4\xb1ndaki beyaz \xc3\xa7izgiyi geri al\xc4\xb1r." },\n'),
        (1531, 1531, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "A\xc4\x9f\xc4\xb1n i\xc5\x9fledi\xc4\x9fi g\xc3\xb6r\xc3\xbcnt\xc3\xbcn\xc3\xbcn parlakl\xc4\xb1\xc4\x9f\xc4\xb1n\xc4\xb1 belirler. Oyun se\xc3\xa7ene\xc4\x9fi oyunun verdi\xc4\x9fi pozlamay\xc4\xb1\\nkullan\xc4\xb1r. Otomatik se\xc3\xa7ene\xc4\x9fi pozlamay\xc4\xb1 g\xc3\xb6r\xc3\xbcnt\xc3\xbcden \xc3\xb6l\xc3\xa7er. G\xc3\xb6r\xc3\xbcnt\xc3\xbc ye\xc5\x9file d\xc3\xb6nerse, grenlenirse,\\n\xc3\xa7ok karanl\xc4\xb1k ya da parlak g\xc3\xb6r\xc3\xbcn\xc3\xbcrse di\xc4\x9fer se\xc3\xa7ene\xc4\x9fi deneyin." },\n'),
        (1552, 1553, b''),
        (1560, 1561, b''),
        (1657, 1658, b''),
        (1664, 1665, b''),
        (1667, 1668, b''),
        (1674, 1675, b''),
        (1728, 1728, b'{ "While the camera moves, pixels on edges that never change are taken for the HUD (map, ammo,\\ntext) and get the game\'s own pixels back, without NR. Builds up over a few frames of motion.", "Kamera hareket ederken hi\xc3\xa7 de\xc4\x9fi\xc5\x9fmeyen kenar pikselleri HUD (harita, cephane, yaz\xc4\xb1) say\xc4\xb1l\xc4\xb1r ve\\nNR\'siz, oyunun kendi pikselleri geri konur. Birka\xc3\xa7 karelik hareketle devreye girer." },\n'),
        (1746, 1747, b''),
        (1776, 1776, b'{ "amd_fidelityfx_dx12.dll is missing", "amd_fidelityfx_dx12.dll eksik" },\n'),
        (1788, 1788, b'{ "libxess_fg.dll is missing", "libxess_fg.dll eksik" },\n'),
    ]),
    "OptiScaler/menu/i18n/tr_runtime.inl": (
        "5c78eecfb6e625d80b5dea8f708e1c63544d2492", "59fdfca41adfb17dfd48ebf86b1333ddb7e18d1c", [
        (30, 30, b'{ "Edit strength", "D\xc3\xbczenleme g\xc3\xbcc\xc3\xbc" },\n'),
        (31, 32, b''),
        (38, 38, b'{ "Fast extrapolation", "Ekstrapolasyon" },\n'),
        (46, 47, b''),
        (123, 124, b'{ "Structure on skin, 0 to 1 (1 is the model\'s default). Needs the auto mask.", "Cilt \xc3\xbczerindeki yap\xc4\xb1 etkisini 0 ile 1 aras\xc4\xb1nda ayarlar. Varsay\xc4\xb1lan 1\'dir. Otomatik maske gerekir." },\n'),
        (153, 154, b'{ "The skin structure of pass 4 and later, 0 to 1 (1 is the model\'s default).", "D\xc3\xb6rd\xc3\xbcnc\xc3\xbc ve sonraki ge\xc3\xa7i\xc5\x9flerin cilt ayr\xc4\xb1nt\xc4\xb1lar\xc4\xb1n\xc4\xb1 0 ile 1 aras\xc4\xb1nda ayarlar. Modelin varsay\xc4\xb1lan\xc4\xb1 1\'dir." },\n'),
        (160, 161, b'{ "This pass\'s skin structure, 0 to 1 (1 is the model\'s default).", "Bu ge\xc3\xa7i\xc5\x9fin cilt ayr\xc4\xb1nt\xc4\xb1lar\xc4\xb1n\xc4\xb1 0 ile 1 aras\xc4\xb1nda ayarlar. Modelin varsay\xc4\xb1lan\xc4\xb1 1\'dir." },\n'),
    ]),
    "OptiScaler/menu/i18n/uk.inl": (
        "6499d6a6caefa7c42f62d5e25c9bec8b35e9f69f", "f5712936787256a8aa5f3f73220a7faa522c5958", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xd0\x97\xd0\xbc\xd1\x96\xd0\xbd\xd1\x8e\xd1\x94 \xd0\xba\xd0\xb0\xd1\x80\xd1\x82\xd0\xb8\xd0\xbd\xd0\xba\xd1\x83, \xd1\x8f\xd0\xba\xd1\x83 \xd0\xbf\xd0\xbe\xd0\xba\xd0\xb0\xd0\xb7\xd1\x83\xd1\x8e\xd1\x82\xd1\x8c \xd0\xbc\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb6\xd1\x96 (\xd0\xb5\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd1\x96\xd1\x8f, \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb0 \xd0\xb4\xd0\xb8\xd1\x81\xd0\xbf\xd0\xbb\xd0\xb5\xd1\x8f, \xd0\xba\xd0\xbe\xd0\xbd\xd1\x82\xd1\x80\xd0\xb0\xd1\x81\xd1\x82,\\n\xd0\xbd\xd0\xb0\xd1\x81\xd0\xb8\xd1\x87\xd0\xb5\xd0\xbd\xd1\x96\xd1\x81\xd1\x82\xd1\x8c), \xd1\x96 \xd0\xbf\xd1\x80\xd0\xb8\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd1\x94 \xd0\xba\xd0\xbe\xd0\xb6\xd0\xbd\xd1\x83 \xd0\xb7\xd0\xbc\xd1\x96\xd0\xbd\xd1\x83 \xd0\xb7 \xd1\x97\xd1\x97 \xd0\xb2\xd1\x96\xd0\xb4\xd0\xbf\xd0\xbe\xd0\xb2\xd1\x96\xd0\xb4\xd1\x96, \xd1\x82\xd0\xbe\xd0\xb6 \xd0\xb7\xd0\xbc\xd1\x96\xd0\xbd\xd1\x8e\xd1\x94\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f \xd1\x82\xd0\xb5, \xd1\x8f\xd0\xba\\n\xd0\xbc\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb6\xd0\xb0 \xd1\x80\xd0\xb5\xd0\xb4\xd0\xb0\xd0\xb3\xd1\x83\xd1\x94 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80, \xd0\xb0 \xd0\xbd\xd0\xb5 \xd1\x81\xd0\xb0\xd0\xbc \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80.\\n\\n\xd0\x90\xd0\xb2\xd1\x82\xd0\xbe\xd0\xb5\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd1\x96\xd1\x8f \xd0\xb4\xd0\xbe\xd0\xbf\xd0\xbe\xd0\xbc\xd0\xb0\xd0\xb3\xd0\xb0\xd1\x94 \xd0\xb2 \xd1\x96\xd0\xb3\xd1\x80\xd0\xb0\xd1\x85, \xd1\x8f\xd0\xba\xd1\x96 \xd0\xbd\xd0\xb5 \xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb0\xd1\x8e\xd1\x82\xd1\x8c \xd1\x81\xd0\xb2\xd0\xbe\xd1\x8e \xd0\xb5\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd1\x96\xd1\x8e \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd1\x83\\n(\xd0\xba\xd0\xb0\xd0\xb4\xd1\x80 \xd0\xb7\xd0\xb5\xd0\xbb\xd0\xb5\xd0\xbd\xd1\x96\xd1\x94 \xd1\x87\xd0\xb8 \xd1\x81\xd1\x82\xd0\xb0\xd1\x94 \xd0\xb7\xd0\xb5\xd1\x80\xd0\xbd\xd0\xb8\xd1\x81\xd1\x82\xd0\xb8\xd0\xbc). \xd0\x9f\xd1\x96\xd0\xb4 \xd1\x87\xd0\xb0\xd1\x81 \xd0\xbf\xd0\xb5\xd1\x80\xd1\x88\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xb2\xd0\xb2\xd1\x96\xd0\xbc\xd0\xba\xd0\xbd\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f \xd0\xbc\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb6\xd0\xb0 \xd0\xbe\xd0\xb4\xd0\xb8\xd0\xbd \xd1\x80\xd0\xb0\xd0\xb7\\n\xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb7\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd1\x94\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f. \xd0\x90\xd0\xb2\xd1\x82\xd0\xbe \xd0\xb0\xd0\xb1\xd0\xbe \xd1\x84\xd1\x96\xd0\xba\xd1\x81\xd0\xbe\xd0\xb2\xd0\xb0\xd0\xbd\xd0\xb0 \xd0\xb5\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd1\x96\xd1\x8f \xd0\xb7\xd0\xb0\xd0\xbc\xd1\x96\xd0\xbd\xd1\x8e\xd1\x94 \xd0\xb4\xd1\x96\xd0\xbb\xd1\x8c\xd0\xbd\xd0\xb8\xd0\xba \xd0\xb5\xd1\x82\xd0\xb0\xd0\xbf\xd1\x83 RenoDX, \xd0\xb0 \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb0 -\\n\xd0\xb9\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xba\xd1\x80\xd0\xb8\xd0\xb2\xd1\x83 \xd0\xba\xd0\xbe\xd0\xb4\xd1\x83\xd0\xb2\xd0\xb0\xd0\xbd\xd0\xbd\xd1\x8f. Preprocess \xd0\xb2\xd1\x96\xd0\xb4 mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd1\x81\xd0\xba\xd0\xbb\xd0\xb0\xd0\xb4\xd0\xb0\xd0\xbd\xd0\xbd\xd1\x8f HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xd0\x9f\xd1\x80\xd0\xb8\xd0\xb1\xd0\xb8\xd1\x80\xd0\xb0\xd1\x94 \xd0\xb4\xd0\xb2\xd0\xbe\xd1\x97\xd0\xbd\xd0\xbd\xd1\x8f HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xd0\x94\xd0\xb0\xd1\x94 \xd0\xb7\xd0\xbc\xd0\xbe\xd0\xb3\xd1\x83 \xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb2\xd0\xb8\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb8\xd1\x82\xd0\xb8 \xd1\x81\xd0\xbf\xd1\x96\xd0\xb2\xd0\xb2\xd1\x96\xd0\xb4\xd0\xbd\xd0\xbe\xd1\x88\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f \xd0\xba\xd0\xbe\xd0\xb6\xd0\xbd\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd0\xb0 \xd0\xbe\xd0\xba\xd1\x80\xd0\xb5\xd0\xbc\xd0\xbe\\n\xd0\x97\xd0\xb2\xd0\xb5\xd1\x80\xd0\xbd\xd1\x96\xd1\x82\xd1\x8c \xd1\x83\xd0\xb2\xd0\xb0\xd0\xb3\xd1\x83: \xd0\xbd\xd0\xb5 \xd0\xba\xd0\xbe\xd0\xb6\xd0\xbd\xd0\xb0 \xd0\xb3\xd1\x80\xd0\xb0 \xd0\xbf\xd1\x96\xd0\xb4\xd1\x82\xd1\x80\xd0\xb8\xd0\xbc\xd1\x83\xd1\x94 \xd0\xba\xd0\xbe\xd0\xb6\xd0\xb5\xd0\xbd \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82 \xd1\x8f\xd0\xba\xd0\xbe\xd1\x81\xd1\x82\xd1\x96\\n\\n1.5x \xd0\xbd\xd0\xb0 \xd0\xb5\xd0\xba\xd1\x80\xd0\xb0\xd0\xbd\xd1\x96 1080p \xd0\xbe\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb0\xd1\x94 \xd0\xb2\xd0\xbd\xd1\x83\xd1\x82\xd1\x80\xd1\x96\xd1\x88\xd0\xbd\xd1\x8e \xd1\x80\xd0\xbe\xd0\xb7\xd0\xb4\xd1\x96\xd0\xbb\xd1\x8c\xd0\xbd\xd1\x96\xd1\x81\xd1\x82\xd1\x8c 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb2\xd0\xb8\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb8\xd1\x82\xd0\xb8 \xd0\xb2\xd1\x81\xd0\xb5" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb2\xd0\xb8\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb8\xd1\x82\xd0\xb8 \xd0\xb7\xd0\xb0 \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbc\xd0\xb8 \xd1\x8f\xd0\xba\xd0\xbe\xd1\x81\xd1\x82\xd1\x96" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb2\xd0\xb8\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb0\xd1\x94 \xd0\xba\xd0\xbe\xd0\xb6\xd0\xb5\xd0\xbd \xd0\xbf\xd1\x80\xd0\xb5\xd1\x81\xd0\xb5\xd1\x82 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0 \xd0\xb7\xd0\xb0\xd0\xb4\xd0\xb0\xd0\xbd\xd0\xb8\xd0\xbc \xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f\xd0\xbc\\n\\n1.5x \xd0\xbd\xd0\xb0 \xd0\xb5\xd0\xba\xd1\x80\xd0\xb0\xd0\xbd\xd1\x96 1080p \xd0\xbe\xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb0\xd1\x94 \xd0\xb2\xd0\xbd\xd1\x83\xd1\x82\xd1\x80\xd1\x96\xd1\x88\xd0\xbd\xd1\x8e \xd1\x80\xd0\xbe\xd0\xb7\xd0\xb4. 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xd0\x9f\xd1\x80\xd0\xbe\xd1\x85\xd0\xbe\xd0\xb4\xd0\xb8 5 \xd1\x96 \xd0\xb4\xd0\xb0\xd0\xbb\xd1\x96 \xd1\x82\xd0\xb5\xd0\xb6 \xd0\xb1\xd0\xb5\xd1\x80\xd1\x83\xd1\x82\xd1\x8c \xd1\x86\xd1\x96 \xd0\xbd\xd0\xb0\xd0\xbb\xd0\xb0\xd1\x88\xd1\x82\xd1\x83\xd0\xb2\xd0\xb0\xd0\xbd\xd0\xbd\xd1\x8f." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xd0\x97\xd0\xb3\xd0\xbb\xd0\xb0\xd0\xb4\xd0\xb6\xd1\x83\xd1\x94 \xd0\xbc\xd0\xb0\xd0\xbb\xd1\x96 \xd0\xb7\xd0\xbc\xd1\x96\xd0\xbd\xd0\xb8 \xd0\xbd\xd0\xb5\xd0\xb9\xd1\x80\xd0\xbe\xd0\xbd\xd0\xbd\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xb5\xd1\x84\xd0\xb5\xd0\xba\xd1\x82\xd1\x83 \xd0\xb2\xd1\x96\xd0\xb4 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83 \xd0\xb4\xd0\xbe \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83 \xd0\xb2\xd0\xb7\xd0\xb4\xd0\xbe\xd0\xb2\xd0\xb6 \xd0\xb2\xd0\xb5\xd0\xba\xd1\x82\xd0\xbe\xd1\x80\xd1\x96\xd0\xb2 \xd1\x80\xd1\x83\xd1\x85\xd1\x83\\n\xd0\xb3\xd1\x80\xd0\xb8, \xd0\xbf\xd1\x96\xd1\x81\xd0\xbb\xd1\x8f \xd1\x80\xd0\xb0\xd0\xbd\xd1\x82\xd0\xb0\xd0\xb9\xd0\xbc\xd0\xb0 \xd0\xb9 \xd0\xb4\xd0\xbe \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0. \xd0\x97\xd0\xbc\xd1\x96\xd0\xbd\xd0\xb8, \xd0\xb1\xd1\x96\xd0\xbb\xd1\x8c\xd1\x88\xd1\x96 \xd0\xb7\xd0\xb0 \xd0\xbf\xd0\xbe\xd1\x80\xd1\x96\xd0\xb3,\\n\xd0\xbf\xd1\x80\xd0\xbe\xd1\x85\xd0\xbe\xd0\xb4\xd1\x8f\xd1\x82\xd1\x8c \xd0\xb1\xd0\xb5\xd0\xb7 \xd0\xb7\xd0\xbc\xd1\x96\xd0\xbd, \xd0\xb0 \xd0\xb2\xd0\xbb\xd0\xb0\xd1\x81\xd0\xbd\xd0\xb5 \xd0\xb7\xd0\xbe\xd0\xb1\xd1\x80\xd0\xb0\xd0\xb6\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f \xd0\xb3\xd1\x80\xd0\xb8 \xd0\xbd\xd0\xb5 \xd0\xb7\xd0\xb0\xd1\x87\xd1\x96\xd0\xbf\xd0\xb0\xd1\x94\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f. 0 \xd0\xb2\xd0\xb8\xd0\xbc\xd0\xb8\xd0\xba\xd0\xb0\xd1\x94; \xd0\xb2\xd0\xb8\xd1\x89\xd1\x96 \xd0\xb7\xd0\xbd\xd0\xb0\xd1\x87\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f\\n\xd0\xbc\xd0\xbe\xd0\xb6\xd1\x83\xd1\x82\xd1\x8c \xd0\xbf\xd0\xbe\xd0\xbc\'\xd1\x8f\xd0\xba\xd1\x88\xd0\xb8\xd1\x82\xd0\xb8 \xd0\xb4\xd1\x80\xd1\x96\xd0\xb1\xd0\xbd\xd1\x96 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd1\x96 \xd0\xb2 \xd1\x80\xd1\x83\xd1\x81\xd1\x96." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xd0\xaf\xd1\x81\xd0\xba\xd1\x80\xd0\xb0\xd0\xb2\xd1\x96\xd1\x81\xd1\x82\xd1\x8c, \xd0\xb7 \xd1\x8f\xd0\xba\xd0\xbe\xd1\x8e \xd0\xbc\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb6\xd0\xb0 \xd0\xb1\xd0\xb0\xd1\x87\xd0\xb8\xd1\x82\xd1\x8c \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80. Game \xd0\xb1\xd0\xb5\xd1\x80\xd0\xb5 \xd0\xb5\xd0\xba\xd1\x81\xd0\xbf\xd0\xbe\xd0\xb7\xd0\xb8\xd1\x86\xd1\x96\xd1\x8e, \xd1\x8f\xd0\xba\xd1\x83\\n\xd0\xbf\xd0\xb5\xd1\x80\xd0\xb5\xd0\xb4\xd0\xb0\xd1\x94 \xd0\xb3\xd1\x80\xd0\xb0; Auto \xd0\xb2\xd0\xb8\xd0\xbc\xd1\x96\xd1\x80\xd1\x8e\xd1\x94 \xd1\x97\xd1\x97 \xd0\xb7\xd0\xb0 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd0\xbe\xd0\xbc. \xd0\xaf\xd0\xba\xd1\x89\xd0\xbe \xd0\xba\xd0\xb0\xd1\x80\xd1\x82\xd0\xb8\xd0\xbd\xd0\xba\xd0\xb0 \xd0\xb7\xd0\xb5\xd0\xbb\xd0\xb5\xd0\xbd\xd1\x96\xd1\x94, \xd1\x88\xd1\x83\xd0\xbc\xd0\xb8\xd1\x82\xd1\x8c,\\n\xd0\xb7\xd0\xb0\xd0\xbd\xd0\xb0\xd0\xb4\xd1\x82\xd0\xbe \xd1\x82\xd0\xb5\xd0\xbc\xd0\xbd\xd0\xb0 \xd1\x87\xd0\xb8 \xd0\xb7\xd0\xb0\xd0\xbd\xd0\xb0\xd0\xb4\xd1\x82\xd0\xbe \xd1\x81\xd0\xb2\xd1\x96\xd1\x82\xd0\xbb\xd0\xb0, \xd1\x81\xd0\xbf\xd1\x80\xd0\xbe\xd0\xb1\xd1\x83\xd0\xb9\xd1\x82\xd0\xb5 \xd1\x96\xd0\xbd\xd1\x88\xd0\xb8\xd0\xb9 \xd0\xb2\xd0\xb0\xd1\x80\xd1\x96\xd0\xb0\xd0\xbd\xd1\x82." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "\xd0\xb1\xd1\x80\xd0\xb0\xd0\xba\xd1\x83\xd1\x94 amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "\xd0\xb1\xd1\x80\xd0\xb0\xd0\xba\xd1\x83\xd1\x94 libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/vi.inl": (
        "828f563ca59c1cb4a529cffa7817d142d6f37e7d", "7e55251c372982b12a7dfb85df3cfa65115f4831", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "Thay \xc4\x91\xe1\xbb\x95i h\xc3\xacnh \xe1\xba\xa3nh \xc4\x91\xc6\xb0a cho m\xe1\xba\xa1ng xem (exposure, \xc4\x91\xc6\xb0\xe1\xbb\x9dng cong hi\xe1\xbb\x83n th\xe1\xbb\x8b, t\xc6\xb0\xc6\xa1ng ph\xe1\xba\xa3n,\\n\xc4\x91\xe1\xbb\x99 b\xc3\xa3o h\xc3\xb2a) r\xe1\xbb\x93i g\xe1\xbb\xa1 m\xe1\xbb\x8di thay \xc4\x91\xe1\xbb\x95i \xc4\x91\xc3\xb3 kh\xe1\xbb\x8fi k\xe1\xba\xbft qu\xe1\xba\xa3 c\xe1\xbb\xa7a m\xe1\xba\xa1ng, n\xc3\xaan n\xc3\xb3 thay \xc4\x91\xe1\xbb\x95i c\xc3\xa1ch\\nm\xe1\xba\xa1ng ch\xe1\xbb\x89nh khung h\xc3\xacnh, ch\xe1\xbb\xa9 kh\xc3\xb4ng ph\xe1\xba\xa3i b\xe1\xba\xa3n th\xc3\xa2n khung h\xc3\xacnh.\\n\\nExposure t\xe1\xbb\xb1 \xc4\x91\xe1\xbb\x99ng gi\xc3\xbap c\xc3\xa1c game kh\xc3\xb4ng \xc4\x91\xc6\xb0a exposure c\xe1\xbb\xa7a m\xc3\xacnh cho upscaler\\n(khung h\xc3\xacnh ng\xe1\xba\xa3 xanh l\xc3\xa1 ho\xe1\xba\xb7c nhi\xe1\xbb\x85u h\xe1\xba\xa1t). L\xe1\xba\xa7n \xc4\x91\xe1\xba\xa7u b\xe1\xba\xadt, m\xe1\xba\xa1ng \xc4\x91\xc6\xb0\xe1\xbb\xa3c\\nd\xe1\xbb\xb1ng l\xe1\xba\xa1i m\xe1\xbb\x99t l\xe1\xba\xa7n. Exposure t\xe1\xbb\xb1 \xc4\x91\xe1\xbb\x99ng ho\xe1\xba\xb7c c\xe1\xbb\x91 \xc4\x91\xe1\xbb\x8bnh thay cho s\xe1\xbb\x91 chia c\xe1\xbb\xa7a t\xe1\xba\xa7ng RenoDX, c\xc3\xb2n \xc4\x91\xc6\xb0\xe1\xbb\x9dng cong\\nthay cho \xc4\x91\xc6\xb0\xe1\xbb\x9dng cong m\xc3\xa3 h\xc3\xb3a c\xe1\xbb\xa7a n\xc3\xb3. Preprocess c\xe1\xbb\xa7a mochizuki0323." },\n'),
        (704, 704, b'{ "HUD recompose", "D\xe1\xbb\xb1ng l\xe1\xba\xa1i HUD" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "Tr\xc3\xa1nh b\xc3\xb3ng ma tr\xc3\xaan HUD" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "Cho ph\xc3\xa9p ghi \xc4\x91\xc3\xa8 t\xe1\xbb\x89 l\xe1\xbb\x87 c\xe1\xbb\xa7a t\xe1\xbb\xabng preset ri\xc3\xaang\\nL\xc6\xb0u \xc3\xbd kh\xc3\xb4ng ph\xe1\xba\xa3i game n\xc3\xa0o c\xc5\xa9ng h\xe1\xbb\x97 tr\xe1\xbb\xa3 m\xe1\xbb\x8di preset ch\xe1\xba\xa5t l\xc6\xb0\xe1\xbb\xa3ng\\n\\n1.5x tr\xc3\xaan m\xc3\xa0n h\xc3\xacnh 1080p ngh\xc4\xa9a l\xc3\xa0 \xc4\x91\xe1\xbb\x99 ph\xc3\xa2n gi\xe1\xba\xa3i n\xe1\xbb\x99i b\xe1\xbb\x99 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "Ghi \xc4\x91\xc3\xa8 t\xe1\xba\xa5t c\xe1\xba\xa3" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "Ghi \xc4\x91\xc3\xa8 theo preset ch\xe1\xba\xa5t l\xc6\xb0\xe1\xbb\xa3ng" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "Ghi \xc4\x91\xc3\xa8 m\xe1\xbb\x8di preset upscaler b\xe1\xba\xb1ng gi\xc3\xa1 tr\xe1\xbb\x8b \xc4\x91\xc3\xa3 \xc4\x91\xe1\xba\xb7t\\n\\n1.5x tr\xc3\xaan m\xc3\xa0n h\xc3\xacnh 1080p ngh\xc4\xa9a l\xc3\xa0 \xc4\x91\xe1\xbb\x99 ph\xc3\xa2n gi\xe1\xba\xa3i n\xe1\xbb\x99i b\xe1\xbb\x99 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "L\xc6\xb0\xe1\xbb\xa3t 5 tr\xe1\xbb\x9f \xc4\x91i c\xc5\xa9ng d\xc3\xb9ng c\xc3\xa1c m\xe1\xbb\xa5c n\xc3\xa0y." },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "L\xc3\xa0m m\xc6\xb0\xe1\xbb\xa3t c\xc3\xa1c thay \xc4\x91\xe1\xbb\x95i nh\xe1\xbb\x8f gi\xe1\xbb\xafa hai khung h\xc3\xacnh c\xe1\xbb\xa7a hi\xe1\xbb\x87u \xe1\xbb\xa9ng neural d\xe1\xbb\x8dc theo motion\\nvector c\xe1\xbb\xa7a game, sau runtime v\xc3\xa0 tr\xc6\xb0\xe1\xbb\x9bc upscaler. Thay \xc4\x91\xe1\xbb\x95i l\xe1\xbb\x9bn h\xc6\xa1n ng\xc6\xb0\xe1\xbb\xa1ng \xc4\x91\xc6\xb0\xe1\xbb\xa3c\\ncho qua, v\xc3\xa0 \xe1\xba\xa3nh g\xe1\xbb\x91c c\xe1\xbb\xa7a game kh\xc3\xb4ng b\xe1\xbb\x8b \xc4\x91\xe1\xbb\xa5ng t\xe1\xbb\x9bi. 0 l\xc3\xa0 t\xe1\xba\xaft; gi\xc3\xa1 tr\xe1\xbb\x8b cao c\xc3\xb3 th\xe1\xbb\x83\\nl\xc3\xa0m m\xe1\xbb\x81m chi ti\xe1\xba\xbft nh\xe1\xbb\x8f khi chuy\xe1\xbb\x83n \xc4\x91\xe1\xbb\x99ng." },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xc4\x90\xe1\xbb\x99 s\xc3\xa1ng m\xc3\xa0 m\xe1\xba\xa1ng nh\xc3\xacn th\xe1\xba\xa5y h\xc3\xacnh. Game d\xc3\xb9ng \xc4\x91\xe1\xbb\x99 ph\xc6\xa1i s\xc3\xa1ng game\\ncung c\xe1\xba\xa5p; Auto \xc4\x91o t\xe1\xbb\xab h\xc3\xacnh. N\xe1\xba\xbfu h\xc3\xacnh b\xe1\xbb\x8b xanh, nhi\xe1\xbb\x85u h\xe1\xba\xa1t,\\nqu\xc3\xa1 t\xe1\xbb\x91i ho\xe1\xba\xb7c qu\xc3\xa1 s\xc3\xa1ng, h\xc3\xa3y th\xe1\xbb\xad l\xe1\xbb\xb1a ch\xe1\xbb\x8dn c\xc3\xb2n l\xe1\xba\xa1i." },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "thi\xe1\xba\xbfu amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "thi\xe1\xba\xbfu libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-CN.inl": (
        "fd081bd3aa4fea2463ac80a3236a83dea3385c9c", "e9875a8939f47a75718695466d0f83d4e5058204", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xe6\x94\xb9\xe5\x8f\x98\xe7\xbb\x99\xe7\xbd\x91\xe7\xbb\x9c\xe7\x9c\x8b\xe7\x9a\x84\xe7\x94\xbb\xe9\x9d\xa2\xef\xbc\x88\xe6\x9b\x9d\xe5\x85\x89\xe3\x80\x81\xe6\x98\xbe\xe7\xa4\xba\xe6\x9b\xb2\xe7\xba\xbf\xe3\x80\x81\xe5\xaf\xb9\xe6\xaf\x94\xe5\xba\xa6\xe3\x80\x81\xe9\xa5\xb1\xe5\x92\x8c\xe5\xba\xa6\xef\xbc\x89\xef\xbc\x8c\\n\xe5\xb9\xb6\xe6\x8a\x8a\xe6\xaf\x8f\xe9\xa1\xb9\xe6\x94\xb9\xe5\x8a\xa8\xe4\xbb\x8e\xe5\xae\x83\xe7\x9a\x84\xe7\xbb\x93\xe6\x9e\x9c\xe4\xb8\xad\xe8\xbf\x98\xe5\x8e\x9f\xe5\x9b\x9e\xe5\x8e\xbb\xef\xbc\x8c\xe6\x89\x80\xe4\xbb\xa5\xe6\x94\xb9\xe5\x8f\x98\xe7\x9a\x84\xe6\x98\xaf\\n\xe7\xbd\x91\xe7\xbb\x9c\xe7\xbc\x96\xe8\xbe\x91\xe7\x94\xbb\xe9\x9d\xa2\xe7\x9a\x84\xe6\x96\xb9\xe5\xbc\x8f\xef\xbc\x8c\xe8\x80\x8c\xe4\xb8\x8d\xe6\x98\xaf\xe7\x94\xbb\xe9\x9d\xa2\xe6\x9c\xac\xe8\xba\xab\xe3\x80\x82\\n\\n\xe8\x87\xaa\xe5\x8a\xa8\xe6\x9b\x9d\xe5\x85\x89\xe5\xaf\xb9\xe4\xb8\x8d\xe6\x8a\x8a\xe6\x9b\x9d\xe5\x85\x89\xe4\xba\xa4\xe7\xbb\x99\xe8\xb6\x85\xe5\x88\x86\xe7\x9a\x84\xe6\xb8\xb8\xe6\x88\x8f\xe6\x9c\x89\xe5\xb8\xae\xe5\x8a\xa9\\n\xef\xbc\x88\xe7\x94\xbb\xe9\x9d\xa2\xe5\x8f\x91\xe7\xbb\xbf\xe6\x88\x96\xe5\x87\xba\xe7\x8e\xb0\xe9\xa2\x97\xe7\xb2\x92\xef\xbc\x89\xe3\x80\x82\xe9\xa6\x96\xe6\xac\xa1\xe5\xbc\x80\xe5\x90\xaf\xe6\x97\xb6\xe7\xbd\x91\xe7\xbb\x9c\xe4\xbc\x9a\xe9\x87\x8d\xe5\xbb\xba\xe4\xb8\x80\xe6\xac\xa1\xe3\x80\x82\\n\xe8\x87\xaa\xe5\x8a\xa8\xe6\x88\x96\xe5\x9b\xba\xe5\xae\x9a\xe6\x9b\x9d\xe5\x85\x89\xe4\xbc\x9a\xe5\x8f\x96\xe4\xbb\xa3 RenoDX \xe9\x98\xb6\xe6\xae\xb5\xe7\x9a\x84\xe9\x99\xa4\xe6\x95\xb0\xef\xbc\x8c\\n\xe6\x9b\xb2\xe7\xba\xbf\xe5\x88\x99\xe5\x8f\x96\xe4\xbb\xa3\xe5\xae\x83\xe7\x9a\x84\xe7\xbc\x96\xe7\xa0\x81\xe6\x9b\xb2\xe7\xba\xbf\xe3\x80\x82mochizuki0323 \xe7\x9a\x84 Preprocess\xe3\x80\x82" },\n'),
        (704, 704, b'{ "HUD recompose", "HUD \xe9\x87\x8d\xe7\xbb\x84" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xe9\x98\xb2\xe6\xad\xa2 HUD \xe5\x87\xba\xe7\x8e\xb0\xe9\x87\x8d\xe5\xbd\xb1" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xe5\x8f\xaf\xe4\xbb\xa5\xe5\x8d\x95\xe7\x8b\xac\xe8\xa6\x86\xe7\x9b\x96\xe6\xaf\x8f\xe4\xb8\xaa\xe9\xa2\x84\xe8\xae\xbe\xe7\x9a\x84\xe6\xaf\x94\xe4\xbe\x8b\\n\xe6\xb3\xa8\xe6\x84\x8f\xe5\xb9\xb6\xe9\x9d\x9e\xe6\xaf\x8f\xe4\xb8\xaa\xe6\xb8\xb8\xe6\x88\x8f\xe9\x83\xbd\xe6\x94\xaf\xe6\x8c\x81\xe6\x89\x80\xe6\x9c\x89\xe8\xb4\xa8\xe9\x87\x8f\xe9\xa2\x84\xe8\xae\xbe\\n\\n\xe5\x9c\xa8 1080p \xe5\xb1\x8f\xe5\xb9\x95\xe4\xb8\x8a 1.5x \xe8\xa1\xa8\xe7\xa4\xba\xe5\x86\x85\xe9\x83\xa8\xe5\x88\x86\xe8\xbe\xa8\xe7\x8e\x87\xe4\xb8\xba 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xe5\x85\xa8\xe9\x83\xa8\xe8\xa6\x86\xe7\x9b\x96" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xe6\x8c\x89\xe8\xb4\xa8\xe9\x87\x8f\xe9\xa2\x84\xe8\xae\xbe\xe5\x88\x86\xe5\x88\xab\xe8\xa6\x86\xe7\x9b\x96" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xe7\x94\xa8\xe8\xae\xbe\xe5\xae\x9a\xe5\x80\xbc\xe8\xa6\x86\xe7\x9b\x96\xe6\x89\x80\xe6\x9c\x89\xe8\xb6\x85\xe5\x88\x86\xe9\xa2\x84\xe8\xae\xbe\\n\\n\xe5\x9c\xa8 1080p \xe5\xb1\x8f\xe5\xb9\x95\xe4\xb8\x8a 1.5x \xe8\xa1\xa8\xe7\xa4\xba\xe5\x86\x85\xe9\x83\xa8\xe5\x88\x86\xe8\xbe\xa8\xe7\x8e\x87\xe4\xb8\xba 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xe7\xac\xac 5 \xe9\x81\x8d\xe5\x8f\x8a\xe4\xb9\x8b\xe5\x90\x8e\xe4\xb9\x9f\xe4\xbd\xbf\xe7\x94\xa8\xe8\xbf\x99\xe4\xba\x9b\xe6\x8e\xa7\xe4\xbb\xb6\xe3\x80\x82" },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xe5\x9c\xa8\xe8\xbf\x90\xe8\xa1\x8c\xe6\x97\xb6\xe4\xb9\x8b\xe5\x90\x8e\xe3\x80\x81\xe8\xb6\x85\xe5\x88\x86\xe4\xb9\x8b\xe5\x89\x8d\xef\xbc\x8c\xe6\xb2\xbf\xe6\xb8\xb8\xe6\x88\x8f\xe7\x9a\x84\xe8\xbf\x90\xe5\x8a\xa8\xe7\x9f\xa2\xe9\x87\x8f\xe5\xb9\xb3\xe6\xbb\x91\xe7\xa5\x9e\xe7\xbb\x8f\xe6\x95\x88\xe6\x9e\x9c\xe7\x9a\x84\xe5\xb8\xa7\xe9\x97\xb4\xe5\xb0\x8f\xe5\xb9\x85\xe5\x8f\x98\xe5\x8c\x96\xe3\x80\x82\\n\xe5\xa4\xa7\xe4\xba\x8e\xe9\x98\x88\xe5\x80\xbc\xe7\x9a\x84\xe5\x8f\x98\xe5\x8c\x96\xe4\xbc\x9a\xe7\x9b\xb4\xe6\x8e\xa5\xe9\x80\x9a\xe8\xbf\x87\xef\xbc\x8c\xe6\xb8\xb8\xe6\x88\x8f\xe8\x87\xaa\xe5\xb7\xb1\xe7\x9a\x84\xe5\x9b\xbe\xe5\x83\x8f\xe4\xb8\x8d\xe5\x8f\x97\xe5\xbd\xb1\xe5\x93\x8d\xe3\x80\x82\\n0 \xe4\xb8\xba\xe5\x85\xb3\xe9\x97\xad\xef\xbc\x9b\xe6\x95\xb0\xe5\x80\xbc\xe8\xb6\x8a\xe9\xab\x98\xef\xbc\x8c\xe8\xbf\x90\xe5\x8a\xa8\xe4\xb8\xad\xe7\x9a\x84\xe7\xb2\xbe\xe7\xbb\x86\xe7\xbb\x86\xe8\x8a\x82\xe5\x8f\xaf\xe8\x83\xbd\xe8\xb6\x8a\xe8\xbd\xaf\xe3\x80\x82" },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xe7\xbd\x91\xe7\xbb\x9c\xe7\x9c\x8b\xe5\x88\xb0\xe7\x94\xbb\xe9\x9d\xa2\xe6\x97\xb6\xe7\x9a\x84\xe4\xba\xae\xe5\xba\xa6\xe3\x80\x82Game \xe4\xbd\xbf\xe7\x94\xa8\xe6\xb8\xb8\xe6\x88\x8f\xe6\x8f\x90\xe4\xbe\x9b\xe7\x9a\x84\xe6\x9b\x9d\xe5\x85\x89\xef\xbc\x9b\\nAuto \xe4\xbb\x8e\xe7\x94\xbb\xe9\x9d\xa2\xe4\xb8\xad\xe6\xb5\x8b\xe9\x87\x8f\xe3\x80\x82\xe5\xa6\x82\xe6\x9e\x9c\xe7\x94\xbb\xe9\x9d\xa2\xe5\x8f\x91\xe7\xbb\xbf\xe3\x80\x81\xe6\x9c\x89\xe5\x99\xaa\xe7\x82\xb9\xe3\x80\x81\\n\xe8\xbf\x87\xe6\x9a\x97\xe6\x88\x96\xe8\xbf\x87\xe4\xba\xae\xef\xbc\x8c\xe8\xaf\xb7\xe6\x8d\xa2\xe5\x8f\xa6\xe4\xb8\x80\xe4\xb8\xaa\xe3\x80\x82" },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "\xe7\xbc\xba\xe5\xb0\x91 amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "\xe7\xbc\xba\xe5\xb0\x91 libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-TW.inl": (
        "38df7b47cbf8a6f660294df8285f712f03233ac0", "a5e7119fc706b2ba94ec635d93358ffd04d59c12", [
        (230, 230, b'{ "Changes the picture the network is shown (exposure, display curve, contrast,\\nsaturation) and takes every change back out of its answer, so it changes how\\nthe network edits the frame, not the frame itself.\\n\\nAuto exposure helps games that do not hand their exposure to the upscaler\\n(a frame that turns green or grainy). The first time it is on the network is\\nrebuilt once. Auto or fixed exposure replaces the RenoDX stage\'s divisor, and a curve its\\nencoding curve. mochizuki0323\'s Preprocess.", "\xe6\x94\xb9\xe8\xae\x8a\xe7\xb5\xa6\xe7\xb6\xb2\xe8\xb7\xaf\xe7\x9c\x8b\xe7\x9a\x84\xe7\x95\xab\xe9\x9d\xa2\xef\xbc\x88\xe6\x9b\x9d\xe5\x85\x89\xe3\x80\x81\xe9\xa1\xaf\xe7\xa4\xba\xe6\x9b\xb2\xe7\xb7\x9a\xe3\x80\x81\xe5\xb0\x8d\xe6\xaf\x94\xe5\xba\xa6\xe3\x80\x81\xe9\xa3\xbd\xe5\x92\x8c\xe5\xba\xa6\xef\xbc\x89\xef\xbc\x8c\\n\xe4\xb8\xa6\xe6\x8a\x8a\xe6\xaf\x8f\xe9\xa0\x85\xe6\x94\xb9\xe5\x8b\x95\xe5\xbe\x9e\xe5\xae\x83\xe7\x9a\x84\xe7\xb5\x90\xe6\x9e\x9c\xe4\xb8\xad\xe9\x82\x84\xe5\x8e\x9f\xe5\x9b\x9e\xe5\x8e\xbb\xef\xbc\x8c\xe6\x89\x80\xe4\xbb\xa5\xe6\x94\xb9\xe8\xae\x8a\xe7\x9a\x84\xe6\x98\xaf\\n\xe7\xb6\xb2\xe8\xb7\xaf\xe7\xb7\xa8\xe8\xbc\xaf\xe7\x95\xab\xe9\x9d\xa2\xe7\x9a\x84\xe6\x96\xb9\xe5\xbc\x8f\xef\xbc\x8c\xe8\x80\x8c\xe4\xb8\x8d\xe6\x98\xaf\xe7\x95\xab\xe9\x9d\xa2\xe6\x9c\xac\xe8\xba\xab\xe3\x80\x82\\n\\n\xe8\x87\xaa\xe5\x8b\x95\xe6\x9b\x9d\xe5\x85\x89\xe5\xb0\x8d\xe4\xb8\x8d\xe6\x8a\x8a\xe6\x9b\x9d\xe5\x85\x89\xe4\xba\xa4\xe7\xb5\xa6\xe5\x8d\x87\xe9\xa0\xbb\xe5\x99\xa8\xe7\x9a\x84\xe9\x81\x8a\xe6\x88\xb2\xe6\x9c\x89\xe5\xb9\xab\xe5\x8a\xa9\\n\xef\xbc\x88\xe7\x95\xab\xe9\x9d\xa2\xe8\xae\x8a\xe7\xb6\xa0\xe6\x88\x96\xe5\x87\xba\xe7\x8f\xbe\xe9\xa1\x86\xe7\xb2\x92\xef\xbc\x89\xe3\x80\x82\xe7\xac\xac\xe4\xb8\x80\xe6\xac\xa1\xe9\x96\x8b\xe5\x95\x9f\xe6\x99\x82\xe7\xb6\xb2\xe8\xb7\xaf\xe6\x9c\x83\xe9\x87\x8d\xe5\xbb\xba\xe4\xb8\x80\xe6\xac\xa1\xe3\x80\x82\\n\xe8\x87\xaa\xe5\x8b\x95\xe6\x88\x96\xe5\x9b\xba\xe5\xae\x9a\xe6\x9b\x9d\xe5\x85\x89\xe6\x9c\x83\xe5\x8f\x96\xe4\xbb\xa3 RenoDX \xe9\x9a\x8e\xe6\xae\xb5\xe7\x9a\x84\xe9\x99\xa4\xe6\x95\xb8\xef\xbc\x8c\\n\xe6\x9b\xb2\xe7\xb7\x9a\xe5\x89\x87\xe5\x8f\x96\xe4\xbb\xa3\xe5\xae\x83\xe7\x9a\x84\xe7\xb7\xa8\xe7\xa2\xbc\xe6\x9b\xb2\xe7\xb7\x9a\xe3\x80\x82mochizuki0323 \xe7\x9a\x84 Preprocess\xe3\x80\x82" },\n'),
        (704, 704, b'{ "HUD recompose", "HUD \xe9\x87\x8d\xe7\xb5\x84" },\n'),
        (797, 797, b'{ "Keeps the HUD from ghosting", "\xe9\x98\xb2\xe6\xad\xa2 HUD \xe5\x87\xba\xe7\x8f\xbe\xe6\xae\x98\xe5\xbd\xb1" },\n'),
        (820, 820, b'{ "Lets you override each preset\'s ratio individually\\nNote that not every game supports every quality preset\\n\\n1.5x on a 1080p screen means internal resolution of 720p\\n1080 / 1.5 = 720", "\xe5\x8f\xaf\xe4\xbb\xa5\xe5\x80\x8b\xe5\x88\xa5\xe8\xa6\x86\xe5\xaf\xab\xe6\xaf\x8f\xe5\x80\x8b Preset \xe7\x9a\x84\xe6\xaf\x94\xe4\xbe\x8b\\n\xe8\xab\x8b\xe6\xb3\xa8\xe6\x84\x8f\xe4\xb8\xa6\xe9\x9d\x9e\xe6\xaf\x8f\xe6\xac\xbe\xe9\x81\x8a\xe6\x88\xb2\xe9\x83\xbd\xe6\x94\xaf\xe6\x8f\xb4\xe6\x89\x80\xe6\x9c\x89\xe5\x93\x81\xe8\xb3\xaa Preset\\n\\n\xe5\x9c\xa8 1080p \xe8\x9e\xa2\xe5\xb9\x95\xe4\xb8\x8a 1.5x \xe8\xa1\xa8\xe7\xa4\xba\xe5\x85\xa7\xe9\x83\xa8\xe8\xa7\xa3\xe6\x9e\x90\xe5\xba\xa6\xe7\x82\xba 720p\\n1080 / 1.5 = 720" },\n'),
        (1031, 1031, b'{ "Override all", "\xe5\x85\xa8\xe9\x83\xa8\xe8\xa6\x86\xe5\xaf\xab" },\n'),
        (1032, 1032, b'{ "Override per quality preset", "\xe4\xbe\x9d\xe5\x93\x81\xe8\xb3\xaa Preset \xe5\x88\x86\xe5\x88\xa5\xe8\xa6\x86\xe5\xaf\xab" },\n{ "Overrides every upscaler preset with the set value\\n\\n1.5x on a 1080p screen means an internal res of 720p\\n1080 / 1.5 = 720", "\xe4\xbb\xa5\xe8\xa8\xad\xe5\xae\x9a\xe5\x80\xbc\xe8\xa6\x86\xe5\xaf\xab\xe6\x89\x80\xe6\x9c\x89\xe5\x8d\x87\xe9\xa0\xbb\xe5\x99\xa8 Preset\\n\\n\xe5\x9c\xa8 1080p \xe8\x9e\xa2\xe5\xb9\x95\xe4\xb8\x8a 1.5x \xe8\xa1\xa8\xe7\xa4\xba\xe5\x85\xa7\xe9\x83\xa8\xe8\xa7\xa3\xe6\x9e\x90\xe5\xba\xa6\xe7\x82\xba 720p\\n1080 / 1.5 = 720" },\n'),
        (1062, 1062, b'{ "Passes 5 and later take these controls too.", "\xe7\xac\xac 5 \xe9\x81\x8d\xe4\xbb\xa5\xe5\xbe\x8c\xe4\xb9\x9f\xe4\xbd\xbf\xe7\x94\xa8\xe9\x80\x99\xe4\xba\x9b\xe6\x8e\xa7\xe5\x88\xb6\xe9\xa0\x85\xe3\x80\x82" },\n'),
        (1310, 1310, b'{ "Smooths small frame-to-frame changes of the neural effect along the game\'s motion\\nvectors, after the runtime and before the upscaler. Changes larger than the threshold\\npass through, and the game\'s own image is untouched. 0 turns it off; higher values can\\nsoften fine detail in motion.", "\xe5\x9c\xa8 runtime \xe4\xb9\x8b\xe5\xbe\x8c\xe3\x80\x81\xe5\x8d\x87\xe9\xa0\xbb\xe5\x99\xa8\xe4\xb9\x8b\xe5\x89\x8d\xef\xbc\x8c\xe6\xb2\xbf\xe8\x91\x97\xe9\x81\x8a\xe6\x88\xb2\xe7\x9a\x84\xe5\x8b\x95\xe6\x85\x8b\xe5\x90\x91\xe9\x87\x8f\xe5\xb9\xb3\xe6\xbb\x91\xe7\xa5\x9e\xe7\xb6\x93\xe6\x95\x88\xe6\x9e\x9c\xe5\x9c\xa8\xe5\xbd\xb1\xe6\xa0\xbc\xe4\xb9\x8b\xe9\x96\x93\xe7\x9a\x84\\n\xe5\xb0\x8f\xe5\xb9\x85\xe8\xae\x8a\xe5\x8c\x96\xe3\x80\x82\xe5\xa4\xa7\xe6\x96\xbc\xe9\x96\xbe\xe5\x80\xbc\xe7\x9a\x84\xe8\xae\x8a\xe5\x8c\x96\xe6\x9c\x83\xe7\x9b\xb4\xe6\x8e\xa5\xe9\x80\x9a\xe9\x81\x8e\xef\xbc\x8c\xe9\x81\x8a\xe6\x88\xb2\xe8\x87\xaa\xe5\xb7\xb1\xe7\x9a\x84\xe5\xbd\xb1\xe5\x83\x8f\xe4\xb8\x8d\xe5\x8f\x97\xe5\xbd\xb1\xe9\x9f\xbf\xe3\x80\x82\\n0 \xe7\x82\xba\xe9\x97\x9c\xe9\x96\x89\xef\xbc\x9b\xe6\x95\xb8\xe5\x80\xbc\xe8\xb6\x8a\xe9\xab\x98\xef\xbc\x8c\xe9\x81\x8b\xe5\x8b\x95\xe4\xb8\xad\xe7\x9a\x84\xe7\xb4\xb0\xe5\xbe\xae\xe7\xb4\xb0\xe7\xaf\x80\xe5\x8f\xaf\xe8\x83\xbd\xe8\xb6\x8a\xe8\xbb\x9f\xe3\x80\x82" },\n'),
        (1372, 1372, b'{ "The brightness the network sees the frame at. Game uses the exposure the game\\nhands over; Auto measures it from the frame. If the picture turns green, grainy,\\ntoo dark or too bright, try the other one.", "\xe7\xb6\xb2\xe8\xb7\xaf\xe7\x9c\x8b\xe5\x88\xb0\xe7\x95\xab\xe9\x9d\xa2\xe6\x99\x82\xe7\x9a\x84\xe4\xba\xae\xe5\xba\xa6\xe3\x80\x82Game \xe4\xbd\xbf\xe7\x94\xa8\xe9\x81\x8a\xe6\x88\xb2\xe6\x8f\x90\xe4\xbe\x9b\xe7\x9a\x84\xe6\x9b\x9d\xe5\x85\x89\xef\xbc\x9b\\nAuto \xe5\xbe\x9e\xe7\x95\xab\xe9\x9d\xa2\xe4\xb8\xad\xe6\xb8\xac\xe9\x87\x8f\xe3\x80\x82\xe5\xa6\x82\xe6\x9e\x9c\xe7\x95\xab\xe9\x9d\xa2\xe5\x81\x8f\xe7\xb6\xa0\xe3\x80\x81\xe6\x9c\x89\xe9\x9b\x9c\xe8\xa8\x8a\xe3\x80\x81\\n\xe9\x81\x8e\xe6\x9a\x97\xe6\x88\x96\xe9\x81\x8e\xe4\xba\xae\xef\xbc\x8c\xe8\xab\x8b\xe6\x8f\x9b\xe5\x8f\xa6\xe4\xb8\x80\xe5\x80\x8b\xe3\x80\x82" },\n'),
        (1595, 1595, b'{ "amd_fidelityfx_dx12.dll is missing", "\xe7\xbc\xba\xe5\xb0\x91 amd_fidelityfx_dx12.dll" },\n'),
        (1607, 1607, b'{ "libxess_fg.dll is missing", "\xe7\xbc\xba\xe5\xb0\x91 libxess_fg.dll" },\n'),
    ]),
    "OptiScaler/menu/menu_common.cpp": (
        "0a95553d395d75c47c69d4342ab82250e1e412a4", "dc5ab14f79091bc4bfb66957bfe65b8b0769c115", [
        (18, 20, b''),
        (24, 25, b''),
        (41, 42, b''),
        (83, 86, b''),
        (116, 116, b'static bool ffxInitTried = false;\nstatic bool xefgInitTried = false;\n'),
        (1073, 1077, b''),
        (1192, 1195, b''),
        (2490, 2491, b'        NrBadgeShown() ||\n'),
        (2690, 2701, b'    if (mode == 0 || !config->DlssNrCompareTags.value_or_default())\n'),
        (2708, 2726, b'    const bool swap = config->DlssNrCompareSwap.value_or_default();\n    const float split = mode == 1 ? 0.5f : std::clamp(config->DlssNrCompareSplit.value_or_default(), 0.0f, 1.0f);\n    const float splitX = split * screen.x;\n'),
        (2731, 2733, b'    const char* leftText = MenuLocale::Text(swap ? "DLSS NR : ON" : "DLSS NR : OFF");\n    const char* rightText = MenuLocale::Text(swap ? "DLSS NR : OFF" : "DLSS NR : ON");\n'),
        (3642, 3644, b'    if (state.api == DX12 && !usesRr && primaryGpu.vendorId != VendorId::Nvidia && currentBackend != Upscaler::OpenSr)\n'),
        (3645, 3648, b'        if (std::string openSrReason; !OpenSrOffered(&openSrReason))\n'),
        (3651, 3658, b''),
        (3917, 3921, b''),
        (6650, 6659, b'    // NR without upscaling feeds OptiFG to XeFG or the DLSSG output only; any other output switches to XeFG below.\n    const bool finalImageOptiFg =\n        config->DlssNrPresent.value_or_default() && config->FGInput.value_or_default() == FGInput::Upscaler;\n\n    // FSR FG\'s Vulkan dll is loaded with the device\n    if (state.swapchainApi != API::Vulkan && !inputOptions[optiFgIndex].disabled &&\n        state.activeFgOutput == FGOutput::FSRFG && !FfxApiProxy::IsFGReady() && !ffxInitTried)\n    {\n        ffxInitTried = true;\n        FfxApiProxy::InitFfxDx12();\n        inputOptions[optiFgIndex].set_disabled(!FfxApiProxy::IsFGReady(), "amd_fidelityfx_dx12.dll is missing");\n    }\n    else if (!inputOptions[optiFgIndex].disabled && state.activeFgOutput == FGOutput::XeFG && !xefgInitTried &&\n             XeFGProxy::Module() == nullptr)\n    {\n        xefgInitTried = true;\n        XeFGProxy::InitXeFG();\n        inputOptions[optiFgIndex].set_disabled(XeFGProxy::Module() == nullptr, "libxess_fg.dll is missing");\n    }\n'),
        (6672, 6672, b'\n    if (!config->FGInput.has_value())\n        config->FGInput = config->FGInput.value_or_default(); // need to have a value before combo\n'),
        (6761, 6761, b'        const auto output = config->FGOutput.value_or_default();\n        const bool finalImageOutput = output == FGOutput::XeFG ||\n                                      (output == FGOutput::DLSSG && !outputOptions[dlssgOutputIndex].disabled) ||\n                                      (output == FGOutput::OpenFG && !outputOptions[openfgOutputIndex].disabled);\n        if (!finalImageOutput && !outputOptions[xefgOutputIndex].disabled)\n            config->FGOutput = FGOutput::XeFG;\n'),
        (6762, 6762, b'    // Unsupported FG input selected\n    const auto currentInputIndex = (uint32_t) state.activeFgInput;\n    if (config->FGInput != FGInput::NoFG && inputOptions.size() > currentInputIndex &&\n        inputOptions[currentInputIndex].disabled && state.activeFgInput == config->FGInput)\n    {\n        LOG_WARN("Resetting FGInput to NoFG: {}", inputOptions[currentInputIndex].label);\n        config->FGInput = FGInput::NoFG;\n\n        // Changing active can be dangerous but we are talking about an unsupported mode\n        // which shouldn\'t even actually have taken affect\n        state.activeFgInput = FGInput::NoFG;\n    }\n\n    // Unsupported FG output selected\n    const auto currentOutputIndex = (uint32_t) state.activeFgOutput;\n    if (config->FGOutput != FGOutput::NoFG && outputOptions.size() > currentOutputIndex &&\n        outputOptions[currentOutputIndex].disabled && state.activeFgOutput == config->FGOutput)\n    {\n        LOG_WARN("Resetting FGOutput to NoFG: {}", outputOptions[currentOutputIndex].label);\n        config->FGOutput = FGOutput::NoFG;\n        state.activeFgOutput = FGOutput::NoFG;\n    }\n\n    if (!config->FGOutput.has_value())\n        config->FGOutput = config->FGOutput.value_or_default(); // need to have a value before combo\n'),
        (6787, 6789, b'    bool replaceFgOutputWithNvngx = false;\n    bool showNvngxFgDowndown = false;\n\n    if (config->FGInput == FGInput::NvngxFG)\n    {\n        config->FGOutput = FGOutput::NoFG;\n        replaceFgOutputWithNvngx = true;\n    }\n    else if (config->FGOutput == FGOutput::DLSSG)\n    {\n        showNvngxFgDowndown = true;\n    }\n'),
        (6820, 6824, b'    // TODO: Automatically switch to any other option\n\n    if (!config->FGNvngxReplacement.has_value())\n        config->FGNvngxReplacement = config->FGNvngxReplacement.value_or_default(); // need to have a value before combo\n'),
        (6834, 6835, b'            PopulateCombo("FG Input", config->FGInput, inputOptions);\n'),
        (6843, 6844, b'                PopulateCombo("FG Nvngx", config->FGNvngxReplacement, nvngxOptions);\n'),
        (6848, 6849, b'                PopulateCombo("FG Output", config->FGOutput, outputOptions);\n'),
        (6856, 6857, b'                PopulateCombo("FG Nvngx Replacement", config->FGNvngxReplacement, nvngxOptions);\n'),
        (6863, 6864, b"        // Try to avoid having None selected when the gpu doesn't support DLSSG + some fallbacks\n        if (!maySupportDlssg && (replaceFgOutputWithNvngx || showNvngxFgDowndown) &&\n            config->FGNvngxReplacement.value_or_default() == FGNvngxReplacement::None)\n"),
        (6865, 6876, b'            if (state.nukemsFgFileAvailable)\n                config->FGNvngxReplacement.set_volatile_value(FGNvngxReplacement::Nukems);\n'),
        (6877, 6882, b'            else if (state.artursFgFileAvailable)\n                config->FGNvngxReplacement.set_volatile_value(FGNvngxReplacement::Arturs);\n\n            else if (FfxApiProxy::IsFGReady(false))\n                config->FGNvngxReplacement.set_volatile_value(FGNvngxReplacement::FFX);\n'),
        (6883, 6883, b"\n        const bool nvngxFgChanged = (replaceFgOutputWithNvngx || showNvngxFgDowndown) &&\n                                    state.activeFgNvngx != config->FGNvngxReplacement.value_or_default();\n        // XeFG input to XeFG output runs without OptiScaler's FG output\n        auto configFgOutput = config->FGOutput.value_or_default();\n\n        if (config->FGInput.value_or_default() == FGInput::XeFG && configFgOutput == FGOutput::XeFG)\n            configFgOutput = FGOutput::NoFG;\n\n        // So does the DLSSG output without an FG input (the game's own DLSSG)\n        if (config->FGInput.value_or_default() == FGInput::NoFG && configFgOutput == FGOutput::DLSSG &&\n            state.activeFgInput == FGInput::NoFG)\n            configFgOutput = FGOutput::NoFG;\n\n        // OpenFG runs as the game's DLSS-FG provider (NvngxFG input) or on the FSR FG output, as DllMain sets it\n        auto configFgInput = config->FGInput.value_or_default();\n        bool configNvngxChanged = nvngxFgChanged;\n        bool configOpenFg = (replaceFgOutputWithNvngx || showNvngxFgDowndown) &&\n                            config->FGNvngxReplacement.value_or_default() == FGNvngxReplacement::OpenFG;\n\n        if (configFgOutput == FGOutput::OpenFG)\n        {\n            configOpenFg = true;\n\n            if (OpenFG::OnGameDlssg(configFgInput))\n            {\n                configFgInput = FGInput::NvngxFG;\n                configFgOutput = FGOutput::NoFG;\n                configNvngxChanged = state.activeFgNvngx != FGNvngxReplacement::OpenFG;\n            }\n            else\n            {\n                configFgOutput = FGOutput::FSRFG;\n\n                // As DllMain sets it: without an upscaler the final image's own motion is the input\n                if (configFgInput == FGInput::NoFG && config->DlssNrPresent.value_or_default() &&\n                    config->OpenFGFinalImage.value_or_default())\n                    configFgInput = FGInput::Upscaler;\n            }\n        }\n\n        state.fgSettingsChanged = state.activeFgOutput != configFgOutput || state.openFgActive != configOpenFg ||\n                                  state.activeFgInput != configFgInput || configNvngxChanged;\n"),
        (6889, 6903, b''),
        (6928, 6928, b'                if (!config->OpenFGMultiplier.has_value())\n                    config->OpenFGMultiplier = config->OpenFGMultiplier.value_or_default();\n\n'),
        (6948, 6948, b'            if (!config->OpenFGPreset.has_value())\n                config->OpenFGPreset = config->OpenFGPreset.value_or_default();\n\n'),
        (6956, 6956, b'            ImGui::SameLine(0.0f, 6.0f);\n            // unset = auto: the box shows what the runtime does (on when the game gives a HUD-less and a UI texture)\n            bool hudRecompose =\n                config->OpenFGUiRecompose.has_value() ? config->OpenFGUiRecompose.value() : OpenFG::UiRecomposeActive();\n\n            if (ImGui::Checkbox("HUD recompose", &hudRecompose))\n                config->OpenFGUiRecompose = hudRecompose;\n\n            ShowTooltip("Keeps the HUD from ghosting");\n'),
        (7446, 7455, b''),
        (7767, 7768, b'        state.currentFGSwapchain != nullptr && XeFGProxy::InitXeFG() && fgOutput)\n'),
        (7781, 7781, b'\n        if (!correctMVs || state.realExclusiveFullscreen)\n        {\n            config->FGEnabled.set_volatile_value(false);\n            config->FGXeFGDebugView.reset();\n        }\n'),
        (8000, 8046, b''),
        (8258, 8262, b'        // need to have a value before combo\n        if (!config->ReprojectionFillMode.has_value())\n            config->ReprojectionFillMode = config->ReprojectionFillMode.value_or_default();\n\n        PopulateCombo("Edge fill mode", config->ReprojectionFillMode, fillModes);\n'),
        (9157, 9157, b'                if (useVFov && !config->FsrVerticalFov.has_value())\n                    config->FsrVerticalFov = vfov;\n                else if (!useVFov && !config->FsrHorizontalFov.has_value())\n                    config->FsrHorizontalFov = hfov;\n\n'),
        (9866, 9871, b'    if (ImGui::BeginTable("ratioOverride", 2, ImGuiTableFlags_SizingFixedFit))\n'),
        (9872, 9876, b'        ImGui::TableNextColumn();\n\n        if (bool upOverride = config->UpscaleRatioOverrideEnabled.value_or_default();\n            ImGui::Checkbox("Override all", &upOverride))\n        {\n            config->UpscaleRatioOverrideEnabled = upOverride;\n\n            if (upOverride)\n                config->QualityRatioOverrideEnabled = false;\n        }\n        ShowTooltip("Overrides every upscaler preset with the set value\\n\\n"\n                    "1.5x on a 1080p screen means an internal res of 720p\\n"\n                    "1080 / 1.5 = 720");\n\n        ImGui::TableNextColumn();\n\n        if (bool qOverride = config->QualityRatioOverrideEnabled.value_or_default();\n            ImGui::Checkbox("Override per quality preset", &qOverride))\n        {\n            config->QualityRatioOverrideEnabled = qOverride;\n\n            if (qOverride)\n                config->UpscaleRatioOverrideEnabled = false;\n        }\n\n        ShowTooltip("Lets you override each preset\'s ratio individually\\n"\n                    "Note that not every game supports every quality preset\\n\\n"\n                    "1.5x on a 1080p screen means internal resolution of 720p\\n"\n                    "1080 / 1.5 = 720");\n\n        ImGui::EndTable();\n'),
        (9877, 9879, b'\n    if (config->UpscaleRatioOverrideEnabled.value_or_default())\n'),
        (9880, 9883, b'        float urOverride = config->UpscaleRatioOverrideValue.value_or_default();\n        ImGui::SliderFloat("All Ratios", &urOverride, minSliderLimit, maxSliderLimit, "%.3f");\n        config->UpscaleRatioOverrideValue = urOverride;\n'),
        (9884, 9885, b'\n    if (config->QualityRatioOverrideEnabled.value_or_default())\n'),
        (9909, 9925, b''),
        (11715, 11720, b''),
        (11929, 11931, b''),
        (12227, 12230, b'    const float right = ImGui::GetContentRegionAvail().x;\n'),
        (12325, 12373, b''),
        (13308, 13309, b''),
    ]),
    "OptiScaler/menu/menu_common.h": (
        "c081bdf168e77ab79683975fdf7cd0879306b7b8", "6a0484026bc5ffe061223721bb578cc3ffe0b608", [
        (279, 281, b''),
        (292, 293, b''),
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
    "OptiScaler/misc/IdentifyGpu.cpp": (
        "ecd63870077bbed9c066fffa7350ff10fd70bad9", "873e350eebc2d3eda8add1f717c721b8ecb0a5d4", [
        (284, 285, b'                Config::Instance()->FGNvngxReplacement = FGNvngxReplacement::None;\n'),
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
    "tools/dx9-x86/bridge.h": (
        "241cc1af25f859e6235d9ec7dc4bfda0ac87b806", "7dde201395813b5846cd2bfe19e3bffce7c342a9", [
        (1016, 1019, b'            if (!Request(host.pipe.value, host.process.value, Kind::Drop, nullptr, 0, ack))\n                Fault("no answer to a drop");\n'),
        (1255, 1261, b''),
        (1269, 1274, b''),
        (1400, 1401, b'        if (ack.result != Result::Presented || ack.frame != id)\n'),
    ]),
    "tools/dx9-x86/host.cpp": (
        "45e35eb4318ead5fd18039045587a51410812548", "5d4788eadf669d5331d50e2671f3f1fb17bbed55", [
        (91, 92, b''),
        (173, 175, b''),
        (177, 186, b''),
        (207, 209, b'                static_cast<uint32_t>(desc.Format) != request.format)\n'),
        (217, 217, b'            section.reset(reinterpret_cast<HANDLE>(static_cast<uintptr_t>(request.handle)));\n'),
        (274, 278, b''),
        (290, 296, b''),
        (396, 396, b'                build.generation = body.build.generation;\n'),
        (444, 446, b''),
    ]),
    "tools/dx9-x86/proxy.cpp": (
        "7fa32794f321a4a62481dc22d0819f8e5b804b14", "6fc90d1e276b9117d31c3dd15ea2f0ecf7f496ec", [
        (167, 170, b''),
        (185, 187, b''),
        (336, 344, b''),
        (506, 507, b'void PrepareReset(IDirect3DDevice9* device, D3DPRESENT_PARAMETERS* params)\n'),
        (511, 528, b'    bool borderless = false;\n    bridge.SetInterval(device, Prepare(params, borderless));\n    HWND focus = nullptr;\n    const HWND window = params && params->hDeviceWindow ? params->hDeviceWindow : D3D9::Window(device, focus);\n    Restyle(window, focus, borderless);\n'),
        (548, 552, b'    PrepareReset(device, params);\n    return KeepHooks(device, [&] { return reset9(device, params); });\n'),
        (556, 561, b'    PrepareReset(device, params);\n    return KeepHooks(device, [&] { return reset9Ex(device, params, params && params->Windowed ? nullptr : mode); });\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_222.items():
    if file in REVIEW:
        if before != REVIEW[file][1]:
            raise ValueError("Unexpected 2.1.21 parent " + file)
        before = REVIEW[file][0]
    REVIEW[file] = (before, after, edits)


# Review of the eight fixes on top of 61846f32. Restore this exact tree first.
# Never replace the existing 2.1.22 -> 2.1.21 pins. See evidence/2.1.22/SEKIZ.md.
REVIEW_FIXES222 = {
    "OptiScaler/Config.cpp": (
        "acf55e972233148e6fa4c299e7bb3bff09ef3a44", "caf948b54f5489e140ce1392a1bfa2a0066168f3", [
        (1506, 1507, b'        ini.SetValue("FrameGen", "OpenFGVulkan", GetBoolValue(Instance()->OpenFGVulkan.value_for_config()).c_str());\n'),
        (1508, 1509, b'                     GetBoolValue(Instance()->OpenFGVulkanFinalImage.value_for_config()).c_str());\n'),
        (1510, 1511, b'                     GetBoolValue(Instance()->OpenFGVulkanNative.value_for_config()).c_str());\n'),
        (1514, 1515, b'            Instance()->FGInput.value_for_config().transform(EnumToCode<enum FGInput>).value_or("auto");\n'),
        (1518, 1519, b'            Instance()->FGOutput.value_for_config().transform(EnumToCode<enum FGOutput>).value_or("auto");\n'),
        (1945, 1946, b'                     GetBoolValue(Instance()->DlssNrPresent.value_for_config()).c_str());\n'),
    ]),
    "OptiScaler/dllmain.cpp": (
        "6eeea48d64f4047fc41bceee1e09f6830b8bc747", "0ccc14460c50969e894608c9a4a745ea7e7e1635", [
        (1936, 1936, b'        if (!Config::Instance()->OpenFGFinalImage.has_value() &&\n            GetModuleHandleW(L"OptiScalerDx9Host.exe") == GetModuleHandleW(nullptr))\n            Config::Instance()->OpenFGFinalImage.set_volatile_value(true);\n\n'),
        (1937, 1940, b'        const auto fgRoute = OpenFG::Resolve(fgConfig->FGInput.value_or_default(), fgConfig->FGOutput.value_or_default(),\n                                             fgConfig->FGNvngxReplacement.value_or_default(),\n                                             fgConfig->DlssNrPresent.value_or_default(),\n                                             fgConfig->OpenFGFinalImage.value_or_default());\n'),
        (1942, 1943, b'            fgConfig->FGInput.set_volatile_value(FGInput::NoFG);\n            fgConfig->FGOutput.set_volatile_value(FGOutput::NoFG);\n            fgConfig->FGEnabled.set_volatile_value(false);\n'),
    ]),
    "OptiScaler/dlssnr/DlssNr_Menu.cpp": (
        "0aec74e8ed13014dcb8c384e84264574acc5dc56", "58bef1e5fd6320ae62bd5d3bd91448f5bc4465f2", [
        (10, 11, b''),
        (18, 19, b''),
        (322, 323, b''),
        (326, 331, b'    const bool refresh = ImGui::Button("Check person files again");\n    const auto health = DlssNr::AmdBridge::PersonAvailability(model, refresh);\n    const bool blocked = health != Availability::Installed && health != Availability::Ready;\n    switch (health)\n    {\n    case Availability::MissingWorker: ImGui::TextWrapped("Missing person-model/person-worker.exe."); break;\n    case Availability::MissingRuntime: ImGui::TextWrapped("Missing person-model/onnxruntime.dll."); break;\n    case Availability::MissingModel: ImGui::TextWrapped("The selected person model is missing."); break;\n    case Availability::ReadError: ImGui::TextWrapped("Cannot read person files. Check access and retry."); break;\n    case Availability::Failed: ImGui::TextWrapped("Person worker stopped. Check files and retry."); break;\n    case Availability::Loading: ImGui::TextWrapped("Preparing person protection."); break;\n    case Availability::Ready: ImGui::TextWrapped("Person model ready."); break;\n    default: break;\n    }\n    ImGui::BeginDisabled(!on && blocked);\n'),
        (333, 334, b''),
        (335, 336, b'        DlssNr::AmdBridge::InvalidateHistory();\n'),
        (337, 337, b'    ImGui::EndDisabled();\n'),
        (342, 344, b'    if (ImGui::Combo("Person model", &model, "PP-HumanSeg\\0YOLO11n-seg\\0YuNet (faces only)\\0"))\n'),
        (345, 346, b''),
        (347, 348, b'        DlssNr::AmdBridge::InvalidateHistory();\n'),
        (353, 371, b''),
        (372, 374, b''),
        (375, 376, b''),
        (384, 385, b'            DlssNr::AmdBridge::InvalidateHistory();\n'),
        (407, 413, b'    if (passes < 2 && strength == 1.f && detail == 1.f && !overlay)\n        ImGui::TextWrapped("One pass: lower the strength or the detail for the protection to do anything.");\n    if (const auto status = DlssNr::AmdBridge::PersonStatus(); !status.empty())\n        ImGui::TextDisabled("%s", status.c_str());\n'),
        (1095, 1096, b'    bool present = config->DlssNrPresent.value_or_default();\n'),
        (1097, 1098, b'        config->DlssNrPresent = present;\n'),
        (1105, 1109, b''),
        (1168, 1169, b'        bool present = config->DlssNrPresent.value_or_default();\n'),
        (1170, 1171, b'            config->DlssNrPresent = present;\n'),
        (1178, 1182, b''),
    ]),
    "OptiScaler/dlssnr/Status222.h": (
        "57f194ca4a18f901215cf50ab307f89c84489f96", "e501f1fb3be49200b05c4a5419c3ac95068bcdb5", [
        (9, 26, b''),
        (33, 45, b''),
        (65, 66, b''),
        (71, 76, b''),
        (77, 91, b''),
        (101, 102, b''),
        (125, 130, b''),
        (131, 141, b'                         FirstFrame=32, Pending=64 };\n'),
        (145, 146, b'    unsigned reasons = 0;\n'),
        (149, 160, b'    if (!f.result) reasons |= NoResult;\n    if (f.eligible && !f.accepted) reasons |= Unconfirmed;\n    if (!f.recorded && !reasons) reasons |= Pending;\n    if (f.recorded && !f.history) reasons |= FirstFrame;\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "a3830a4d9376d4e2ac962ec34d817005411b6e0f", "081758e20b79cdd27b22cf972936e985fe38533b", [
        (377, 378, b'Person::Availability PersonAvailability(int model, bool refresh)\n'),
        (379, 392, b'    const auto installed = PersonInstalled(model, refresh);\n    return installed == Person::Availability::Installed ? Person::Worker().Health() : installed;\n'),
        (1206, 1209, b'    const UINT personPasses = !mochizuki                                              ? s.passes\n                              : cfg.MochizukiRenoPassesMode.value_or_default() != 0u ? 1u // Fast runs one\n                              : std::clamp(cfg.MochizukiRenoPasses.value_or_default(), 1u,\n                                           cfg.MochizukiRenoUnlockPasses.value_or_default() ? 30u : 4u);\n    const bool personWanted = cfg.NrPersonPartition.value_or_default() && !afterUpscale &&\n                              (personPasses > 1 || personSettings.ChangesSinglePass());\n'),
        (1219, 1224, b'            stabilizer->Invalidate();\n            boil->Invalidate();\n'),
        (1336, 1338, b''),
        (1342, 1349, b'    if (ghost503Enabled && cfg.MochizukiInt4.value_or_default() &&\n'),
        (1350, 1351, b'        renderWidth && renderHeight && haveFlags && !foveated && !continuity.keep && !f.reset && f.motion &&\n        f.depth && f.depth != f.colour && f.depth != f.motion && scaleXKnown && scaleYKnown &&\n        f.motionScaleX && f.motionScaleY && (afterUpscale ? f.postMotionConfirmed :\n            (flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) || displayMotionDeclared))\n'),
        (1375, 1376, b''),
        (1382, 1383, b'                                     DlssNr::Person::Worker().Latest(), personSettings);\n'),
        (1414, 1418, b'    DlssNr::Status222::monitor.Publish(statusTicket, [&] {\n'),
        (1420, 1421, b'                       f.depth != nullptr, f.motion && (afterUpscale ? f.postMotionConfirmed : (scaleXKnown && scaleYKnown && haveFlags &&\n                           ((flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) || displayMotionDeclared))), foveated, false, ghost503Enabled,\n'),
        (1423, 1442, b'        return View { entry, GetTickCount64() };\n    });\n'),
        (1531, 1531, b'    if (bench && replacement)\n        LemmyBench222::ModelReady(bench);\n'),
        (1582, 1583, b'    if (backend.load())\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.h": (
        "7898356bff700cc83317b9f32de1fefba7314056", "ee137d694a86ad501191bd82b0bd9f8791a6c9c7", [
        (34, 36, b'Person::Availability PersonAvailability(int model, bool refresh = false);\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdPreSr.h": (
        "9cc0f7523479f9b3e841f3c02517688f4c4dfcec", "e3f3024b841f31bc80fd225e6c2734a61c169d6c", [
        (47, 59, b''),
    ]),
    "OptiScaler/dlssnr/amd/BoilFilter.h": (
        "c9f5d250c198b46a4e9948f7c3b4b5d9284137f2", "9223462d81f43c36c49afba8bb1643bd3d378660", [
        (107, 115, b''),
        (129, 130, b''),
        (149, 173, b''),
        (209, 210, b''),
        (276, 279, b''),
        (307, 309, b''),
        (343, 344, b'                             size.Width != textures[Output]->GetDesc().Width || size.Height != textures[Output]->GetDesc().Height);\n'),
        (354, 357, b'            for (int t : { LastIn, NextIn, LastEdit, NextEdit })\n                fresh[t] = Make(w, h, DXGI_FORMAT_R16G16B16A16_FLOAT);\n            fresh[Change] = Make(w, h, DXGI_FORMAT_R16G16_FLOAT);\n            fresh[Output] = Make(static_cast<UINT>(size.Width), size.Height, DXGI_FORMAT_R16G16B16A16_FLOAT);\n'),
        (358, 360, b''),
        (399, 400, b'        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;\n        Barrier(c, f.colour, f.colourState, read);\n        Barrier(c, f.motion, f.motionState, read);\n'),
        (402, 403, b'            RecordBoil(c, f, result, mvW, mvH, jx, jy, strength, history);\n'),
        (410, 411, b'                                  boil ? DXGI_FORMAT_R16G16B16A16_FLOAT : ReadFormat(size.Format), fmt);\n'),
        (413, 414, b'        Barrier(c, f.motion, read, f.motionState);\n        Barrier(c, f.colour, read, f.colourState);\n'),
        (425, 427, b'                    float jx, float jy, float strength, bool continuous)\n'),
        (429, 431, b'        const auto size = result->GetDesc();\n        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);\n        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();\n        auto gpu = heap->GetGPUDescriptorHandleForHeapStart();\n'),
        (433, 435, b'        for (auto* r : { f.colour, result, f.motion, textures[LastIn].Get(), textures[LastEdit].Get(),\n                         textures[NextIn].Get(), textures[Change].Get() })\n'),
        (437, 438, b'            v.Format = ReadFormat(r->GetDesc().Format);\n'),
        (443, 449, b'        }\n'),
        (452, 453, b'            u.Format = textures[t]->GetDesc().Format;\n'),
    ]),
    "OptiScaler/dlssnr/amd/BoilPass.h": (
        "93ea7b842323b296810089697b821629f2b41a86", "1270a39451d14d6115d37518db23a8ff33b8521e", [
        (52, 54, b''),
    ]),
    "OptiScaler/dlssnr/amd/Foveation.h": (
        "7a9f056a22dd64926e6cc9af6c2271fa0c185fa1", "6cf81be67ef2af97bc2ac07f045baacf4909e030", [
        (362, 379, b''),
    ]),
    "OptiScaler/dlssnr/amd/Ghost503.h": (
        "96ae1787a604b987ccd421aba406fce833a552da", "206366bd6e73a40da84c27f082afe67313457cda", [
        (150, 151, b''),
        (238, 241, b'        continuous = continuous && f.depthInverted == reverse && dw == x && dh == y && depthFormat == format;\n'),
    ]),
    "OptiScaler/dlssnr/amd/PresentExperimental.h": (
        "fc11d8f88bb88f9f6e0f04454e95cf1a850565be", "cc53d30a18a956ca8f4584fd85c8aa18c8e14eb9", [
        (149, 179, b''),
        (261, 263, b''),
        (1129, 1130, b'               bool guides = false, bool terminal = false)\n'),
        (1169, 1174, b''),
        (1324, 1328, b'        if (record && lastNeural && (format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM) &&\n            foveationGrid.width == width &&\n            foveationGrid.height == height &&\n            (grid.workWidth != foveationGrid.workWidth || grid.workHeight != foveationGrid.workHeight) &&\n            mochizuki->HoldPresentGrid(foveationGrid.workWidth, foveationGrid.workHeight, grid.workWidth,\n                                       grid.workHeight,\n                                       grid.Active() && !foveationGrid.Active() ? UINT64(width) * height * 8 : 0,\n                                       format == DXGI_FORMAT_B8G8R8A8_UNORM\n                                           ? (grid.Active() ? DXGI_FORMAT_R8G8B8A8_UNORM : format)\n                                           : DXGI_FORMAT_UNKNOWN))\n'),
        (1329, 1361, b''),
        (1420, 1421, b''),
        (1424, 1425, b''),
        (1432, 1434, b'        const bool ghost503Requested = record && realDepth && flowValid && !f.reset && stableLast &&\n'),
        (1445, 1448, b'            in.frameReuseEligible = flowValid && !foveated;\n'),
        (1534, 1542, b''),
        (1544, 1545, b'            result = boil.Record(cmd.Get(), f, result, continuous, boilStrength, ghost503Ready && continuous);\n'),
        (1810, 1812, b''),
        (1818, 1819, b'                                      bindLate ? &BindReference : nullptr, this, split ? &splitOrigin : nullptr);\n'),
        (1847, 1847, b'        if (bench && modified)\n            LemmyBench222::ModelReady(bench);\n'),
        (1849, 1856, b'        gridWatch.Acknowledge(modified && ran && *ran);\n        DlssNr::Status222::monitor.Publish(statusTicket, [&] {\n'),
        (1860, 1868, b''),
        (2417, 2418, b'    bool CaptureDepth(UINT w, UINT h)\n'),
        (2503, 2517, b''),
        (2518, 2519, b''),
        (2592, 2594, b'        const bool realDepth = captureDepth && CaptureDepth(desc.Width, desc.Height);\n'),
        (2600, 2601, b'                                                realDepth ? sharedDepth12.Get() : nullptr, true, false, terminal);\n'),
        (2616, 2617, b'                                            realDepth ? sharedDepth12.Get() : nullptr, true, false, terminal);\n'),
    ]),
    "OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp": (
        "5a79b1bf77748cc6bd62d4d6c2c69857ba8e8afb", "30a70489442af50dc915252b16309ca6b787fd57", [
        (562, 564, b'    return config->OpenFGVulkanFinalImage.value_or_default() && !config->OpenFGVulkanNative.value_or_default() &&\n'),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.cpp": (
        "03d24ad84d39bdd19ad31877af9d61006eb014b5", "2ece82d0a42d622488439aa4405d822316ea18ce", [
        (3, 4, b''),
        (33, 35, b''),
        (320, 322, b'                                        DXGI_FORMAT targetColour)\n'),
        (326, 327, b'    if (!ownLists || !sessionReady || !session || !api || !api->holdPresentGrid || exiting.load())\n'),
        (328, 371, b'    if (targetColour != DXGI_FORMAT_UNKNOWN)\n        return api->holdGridTyped &&\n               api->holdGridTyped(session, oldWidth, oldHeight, width, height, extraBytes, targetColour) == 1;\n    return api->holdPresentGrid(session, oldWidth, oldHeight, width, height, extraBytes) == 1;\n'),
        (373, 374, b'void MochizukiBackend::SendControls()\n'),
        (376, 377, b'        return;\n'),
        (384, 385, b'        return;\n'),
        (398, 399, b'        return;\n'),
        (415, 416, b''),
        (499, 501, b''),
        (677, 678, b'    MochizukiCut::SetPendingEnqueue(session, jobHandle, api->table.EnqueueNetwork, api->table.GetLastError, recordCmd,\n'),
        (684, 687, b''),
        (742, 759, b''),
        (789, 791, b'            if (networkRan && pendingJobInfo.modelEnabled && api->table.GetLastError)\n'),
        (793, 797, b'                *networkRan = api->table.GetLastError(diagnostic, sizeof diagnostic) == MZ_NR_OK && !diagnostic[0];\n'),
        (798, 803, b'            if ((bind || networkRan) && api->getFrameOrigin)\n            {\n                MochizukiNrFrameOrigin out {};\n                out.struct_size = sizeof(out);\n                if (api->getFrameOrigin(session, pendingJobInfo.job, &out) == MZ_NR_OK &&\n                    out.struct_size >= sizeof(out) && out.current_id && out.current_id == pendingJobInfo.inputId &&\n                    out.age <= 2 && out.current_id > out.age &&\n                    (!out.source_id || out.source_id == out.current_id - out.age))\n                    origin = { out.current_id, out.source_id, out.age, out.source_id != 0 };\n            }\n'),
        (1044, 1046, b''),
        (1080, 1082, b''),
        (1158, 1160, b'        SendControls();\n'),
        (1201, 1204, b'        const MochizukiFrameSettings mz = MochizukiFrame(*Config::Instance());\n'),
        (1209, 1211, b'    const bool temporalOn = Config::Instance()->MochizukiTemporal.value_or_default();\n'),
        (1258, 1260, b'            const bool jitterOn = Config::Instance()->MochizukiJitterHistory.value_or_default();\n'),
        (1603, 1613, b''),
        (1642, 1652, b''),
        (1654, 1677, b''),
        (1754, 1761, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.h": (
        "2bda554e3e45934f0d916c20b44c5f98ca4591d4", "433a3705b3760922f8484e134ab70ad06d99438f", [
        (2, 3, b''),
        (43, 45, b"        uint64_t inputId = 0; // Own lists only, paired with PrepareFrame's frame_id.\n"),
        (50, 55, b''),
        (105, 106, b'    void SendControls();\n'),
        (126, 128, b'                         DXGI_FORMAT targetColour = DXGI_FORMAT_UNKNOWN);\n'),
        (131, 132, b''),
        (163, 165, b''),
        (166, 167, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiEvaluateCut.h": (
        "5838c38952b31dab61fa90f717c93f85d051dca9", "4a3cb77d95faaf28e2fa16b2131006fe9b1e2692", [
        (32, 34, b''),
        (114, 115, b''),
        (153, 154, b''),
        (167, 170, b'    if (getLastError)\n        getLastError(error.data(), static_cast<uint32_t>(error.size()));\n'),
        (227, 228, b'inline void SetPendingEnqueue(void* session, void* job, EnqueueNetworkFn enqueueNetwork, GetLastErrorFn getLastError,\n'),
        (238, 239, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiGuides.h": (
        "060a82a771e7ad113131d6ead9befd382667677e", "33743887fc2054c0b7fe55e5355380f73aba66b0", [
        (35, 36, b'    Resource motionOut, depthOut;\n'),
        (132, 141, b''),
        (162, 163, b'        if (!pipeline)\n'),
        (170, 172, b''),
        (173, 174, b'            motionOut = Make(mw, mh, DXGI_FORMAT_R32G32_FLOAT);\n'),
        (175, 177, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp": (
        "f5db2e0164c6abb1c9b1bef70225f401de1655d2", "7355d3f746ea9e426050909177f520d7d2e2b9ab", [
        (2587, 2591, b'    bool gridStale = false; // settings changed on the running grid while its replacement was being built\n'),
        (2656, 2657, b''),
        (4724, 4757, b''),
        (4760, 4762, b'                   DXGI_FORMAT target = DXGI_FORMAT_UNKNOWN)\n'),
        (4764, 4767, b'        const bool hold = HoldPresentGrid(oldW, oldH, w, h, extraBytes, target, &reason);\n        // The host serializes the optional request with Record. Log after leaving the build lock.\n        // A transient try-lock miss does not change the previous decision.\n'),
        (4778, 4823, b''),
        (4826, 4828, b'                         DXGI_FORMAT requestedFormat = DXGI_FORMAT_UNKNOWN, const char** reason = nullptr)\n'),
        (4829, 4830, b'        const auto decision = [reason](bool hold, const char* why)\n'),
        (4833, 4836, b'            return hold;\n'),
        (4837, 4841, b"        // The legacy export admits RGBA -> RGBA only. DX9's native BGRA becomes RGBA\n        // on the warped grid, and returns to BGRA when the warp is removed.\n"),
        (4844, 4845, b'            return decision(false, "format");\n'),
        (4849, 4850, b'            return true;\n'),
        (4854, 4881, b'                                   buildKey.format == ColourFormat(targetColour).vk;\n            gridWait = requested && !buildDone;\n            return decision(!requested || !buildDone || !built || !builtBuffers,\n                            !requested ? "superseded" : !buildDone ? "building" :\n                            !built || !builtBuffers ? "incomplete" : "ready");\n'),
        (4883, 4887, b'            return decision(true, "another_build");\n'),
        (4891, 4892, b'            geometry.width != oldW || geometry.height != oldH || geometry.bucketed || geometry.firstPass ||\n'),
        (4895, 4895, b'            // The typed Present bridge can run its jitter correction on both sides of a BGRA/RGBA\n            // switch. Keep its full RG32F precision. FrameBytes and the builder use the copied\n            // geometry below, and installation still requires an exact match to the current guides.\n'),
        (4896, 4902, b'             !(typed && geometry.motionFormat == DXGI_FORMAT_R32G32_FLOAT)) || geometry.motionWidth != oldW ||\n            geometry.motionHeight != oldH || std::abs(double(w) / h - double(oldW) / oldH) < .02)\n            return decision(false, vk.buildQueue == vk.queue ? "single_queue" :\n'),
        (4910, 4910, b'        if (buildHold.Holds(target, GetTickCount64()))\n            return decision(true, "previous_refusal");\n'),
        (4914, 4923, b''),
        (4924, 4929, b'        // Both complete networks, the new colour, motion and depth warp targets, and the usual safety margin.\n        // First enable also allocates a full-resolution FP16 unwarp output.\n        const UINT64 need =\n            NetworkBytes(target) + FrameBytes(next) + UINT64(w) * h * 12 + extraBytes + kVramMarginBytes;\n'),
        (4930, 4955, b'            return decision(false, buildBaseUsage ? "vram_low" : "vram_unknown");\n        auto buffers = std::make_unique<FrameBuffers>();\n        buffers->geometry = next;\n        buffers->resultDesc = ResultDesc(result, next);\n        buffers->resultDesc.Format = targetColour;\n        buffers->resultDesc.Width = w;\n        buffers->resultDesc.Height = h;\n        buildKey = target;\n        StartBuild({}, 0, std::move(buffers), true);\n'),
        (4957, 4958, b'        return decision(true, "building");\n'),
        (4962, 4963, b''),
        (4964, 4967, b''),
        (4968, 4972, b'        // A model change must first be applied at the current extent. Do not commit a grid for the old model.\n        if (Serves(key) && (!(net == key) || !(geometry == g)))\n'),
        (4974, 4975, b'        std::unique_lock lock(buildMutex, std::try_to_lock);\n'),
        (4977, 4978, b'        if (!lock || !buildDone || (keep && built && builtBuffers))\n'),
        (4985, 4987, b'        if (built && builtBuffers && buildKey == key && builtBuffers->geometry == g &&\n'),
        (4989, 4994, b''),
        (4995, 4996, b'            return EnsureNetwork(key, g, colour, why); // normal swap, history reset and resource retirement\n'),
        (4998, 5005, b'        builder.join(); // buildDone under buildMutex, as in EnsureNetwork\n        building = buildDone = false;\n        infoBuilding = false;\n        lock.unlock();\n'),
        (5016, 5018, b''),
        (5026, 5028, b''),
        (7085, 7086, b'            {\n                key.renodx = true;\n                nr::renodx::working_resolution(reno, g.width, g.height, motionW, motionH, &key.renoWidth,\n                                               &key.renoHeight);\n                key.sourceEncoding = reno.source_encoding;\n                key.linearNits = reno.linear_unit_nits;\n                key.maxPasses = nr::renodx::stack_passes(reno);\n                key.scale = 1.f;\n                key.prep = key.cascade = false;\n            }\n'),
        (7605, 7616, b''),
        (7723, 7741, b''),
    ]),
    "OptiScaler/dlssnr/person/PersonFiles.h": (
        "85f3c53bb88784ba303962cfd767834b3c0b399c", "ca5c7c4beac31d77ea09939beabb9c9544d9275d", [
        (3, 4, b''),
        (5, 6, b''),
        (9, 14, b'enum class Availability : unsigned { Unknown, MissingWorker, MissingRuntime, MissingModel, ReadError, Installed, Loading, Ready, Failed };\n'),
        (15, 34, b'inline Availability InspectFiles(const std::filesystem::path& folder, const std::wstring& model)\n'),
        (36, 47, b'    const auto probe = [&](const auto& name, Availability missing) {\n        const auto file = folder / name;\n        const auto info = std::filesystem::status(file, ec);\n        if (ec && ec != std::errc::no_such_file_or_directory)\n            return Availability::ReadError;\n        if (!std::filesystem::is_regular_file(info))\n            return missing;\n        const auto size = std::filesystem::file_size(file, ec);\n        return ec ? Availability::ReadError : size ? Availability::Installed : missing;\n    };\n    auto state = probe(L"person-worker.exe", Availability::MissingWorker);\n    if (state == Availability::Installed)\n        state = probe(L"onnxruntime.dll", Availability::MissingRuntime);\n    if (state == Availability::Installed)\n        state = probe(model, Availability::MissingModel);\n    return state;\n'),
        (49, 64, b'// A fixed DLL folder per process. Invalidate a probe explicitly after repairing the optional files.\n// In particular the frame path never waits for a menu probe.\n'),
        (66, 67, b'    std::atomic<Availability> cached[3] {};\n'),
        (68, 73, b''),
        (78, 85, b'        auto state = slot.load();\n        if (!refresh && state != Availability::Unknown)\n            return state;\n        if (state == Availability::Loading || !slot.compare_exchange_strong(state, Availability::Loading))\n            return state;\n        try { state = inspect(); }\n        catch (...) { state = Availability::ReadError; }\n        slot.store(state);\n'),
        (86, 88, b'        return state;\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonInference.h": (
        "7f29684dbd0cfae9731702fb09ee45b782bb73ff", "3fdc593ea08c954f836764a07fadc07ab61b7239", [
        (74, 75, b'            throw std::runtime_error("missing person-model/person-worker.exe; install the complete package");\n'),
        (143, 144, b'                        Fail("person worker protocol mismatch; install the complete package");\n'),
        (264, 265, b'    Availability Health()\n'),
        (267, 269, b''),
    ]),
    "OptiScaler/dlssnr/person/PersonModel.h": (
        "c68d9ae0ab1f9f72442361744fbc4899282142db", "84512961404a5f0d891b9d8cedc5e7ac99c11c2d", [
        (16, 17, b''),
        (21, 21, b'inline std::wstring ModelFileName(int modelIndex)\n{\n    if (modelIndex == 2)\n        return L"yunet.onnx";\n    return modelIndex == 1 ? L"yolo11n-seg.onnx" : L"pphumanseg.onnx";\n}\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonPartition.h": (
        "fa5499feeff57309de8a9bab2d617e35d312aedd", "954b166e4a2218449d85296ce6b5388e908994fd", [
        (285, 286, b'                           std::shared_ptr<const Mask> mask, Settings settings)\n'),
        (287, 288, b''),
        (345, 349, b'            unsigned age = 0;\n            bool accepted = mask && mask->values.size() == MaskSize * MaskSize && mask->epoch == epoch &&\n                            mask->width == w && mask->height == h && now - mask->tick <= 250 && mask->frame <= frame &&\n                            frame - mask->frame <= HistoryCount;\n            if (accepted)\n            {\n                age = unsigned(frame - mask->frame);\n                for (unsigned i = 1; i <= age && accepted; ++i)\n                    accepted = GuideFor(frame - i) != nullptr;\n            }\n            if (!accepted)\n                age = 0;\n'),
        (491, 492, b'                accepted ? (std::min) (MaskFreshness(now - mask->tick), age <= 20 ? 1.f : float(24 - age) / 4.f) : 0.f,\n'),
        (532, 534, b'            SetStatus(accepted ? "Person protection active" : "Person protection: waiting for a current mask");\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonSettings.h": (
        "047852f95d1c2fe8b4ec33682bba753eb312c507", "bc359386781e16bf262b0a30833f03d6eb3dbcbd", [
        (27, 39, b''),
        (50, 68, b''),
    ]),
    "OptiScaler/framegen/ffx/FSRFG_Vk.cpp": (
        "2de8685fbd7c12859a1a77d59e5136ab1b283324", "58fbbfe91e3758fb79063ff485ecb1c0b6b6e319", [
        (216, 219, b''),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.cpp": (
        "a4e07a7f293e668de74e90a933248605c3bdb86a", "5b4f9fc62400e74f0b4cf5a9b21f2b5c962dab80", [
        (2, 3, b''),
        (845, 851, b'        return "Vulkan native off (" + reason + "), D3D12 window: " + StatusD3D12();\n'),
        (1120, 1120, b"    // the INI keeps the key; this run goes on as with it off: OpenFGVulkanFinalImage's D3D12 window takes OpenFG\n"),
        (1126, 1130, b'    LOG_WARN("OpenFG Vulkan native: off on this device ({}), the D3D12 window (OpenFGVulkanFinalImage) takes OpenFG",\n             reason);\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.h": (
        "f42a68880cc35cc84812bbf38f57dc3558feac39", "c4f530d3fe490e2d5202b184bd0205d783cc0692", [
        (16, 17, b''),
        (58, 58, b"\n// FGOutput=OpenFG with this input runs under the game's DLSS-FG (Streamline) as its provider\ninline bool OnGameDlssg(FGInput input) { return input == FGInput::DLSSG || input == FGInput::NvngxFG; }\n\n// Profile values are preferences. Resolve them once for startup or after an explicit edit.\n// Never mutate the profile, the live backend or an existing restart warning during a preview.\nstruct Route\n{\n    FGInput input;\n    FGOutput output;\n    FGNvngxReplacement provider;\n    bool open;\n    bool blocked;\n};\n\ninline Route Resolve(FGInput input, FGOutput output, FGNvngxReplacement provider, bool present, bool finalImage)\n{\n    if (input > FGInput::ForceXeLL || output > FGOutput::OpenFG || provider > FGNvngxReplacement::OpenFG)\n        return { FGInput::NoFG, FGOutput::NoFG, FGNvngxReplacement::None, false, true };\n\n    const bool openOutput = output == FGOutput::OpenFG;\n    const bool guides = output == FGOutput::XeFG || output == FGOutput::DLSSG || (openOutput && finalImage);\n    if (present && guides && input == FGInput::NoFG)\n        input = FGInput::Upscaler;\n    if (present && !guides && input == FGInput::Upscaler)\n        return { FGInput::NoFG, FGOutput::NoFG, FGNvngxReplacement::None, false, true };\n\n    if (openOutput && OnGameDlssg(input))\n    {\n        input = FGInput::NvngxFG;\n        provider = FGNvngxReplacement::OpenFG;\n    }\n    else if (openOutput)\n        output = FGOutput::FSRFG;\n\n    if (output == FGOutput::NoFG && input != FGInput::NvngxFG && input != FGInput::ForceXeLL)\n        input = FGInput::NoFG;\n    if (input == FGInput::NvngxFG || (input == FGInput::NoFG && output == FGOutput::DLSSG) ||\n        (input == FGInput::XeFG && output == FGOutput::XeFG))\n        output = FGOutput::NoFG;\n    if (input != FGInput::NvngxFG && output != FGOutput::DLSSG)\n        provider = FGNvngxReplacement::None;\n    return { input, output, provider, openOutput || provider == FGNvngxReplacement::OpenFG, false };\n}\n"),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkNative.cpp": (
        "a8ded3072ad5204cbd7ca764467966a901e339f7", "8b76d7a8eb4eb056b1fcdd3d274576d3dd3547c1", [
        (234, 240, b''),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_VkNative.h": (
        "63813f7b485a91a2e1bea976c646ea703644d7d4", "2226e7760a1190bf1839708bd6cb5a3a6a4c14f2", [
        (13, 14, b''),
    ]),
    "OptiScaler/hooks/FG_Hooks.cpp": (
        "a58e92b759b77fdf3371ce52e18fd639e5fe0a0e", "002dec0fc371785bc2fbb149d11a645b0d5966c9", [
        (5, 6, b''),
        (105, 112, b''),
        (440, 443, b''),
    ]),
    "OptiScaler/hooks/GL_Hooks.cpp": (
        "1810e40d72389d87d69f05d165713907b8a7d55f", "dfc213b5833b66a6b840d285938c30555a6fcb84", [
        (5, 7, b''),
        (172, 174, b''),
    ]),
    "OptiScaler/hooks/Vulkan_Hooks.cpp": (
        "948f718d23098870c81f77b3543bdc07b7c50c58", "da869af85a4a05c34f17e3907c858844f4fe6912", [
        (32, 33, b''),
        (534, 538, b"    // OpenFG on the final image presents in a D3D12 window of its own; the game's swapchain stays the game's. The\n    // native route ([FrameGen] OpenFGVulkanNative) takes it instead.\n    if (state.openFgActive && Config::Instance()->OpenFGVulkanFinalImage.value_or_default() &&\n        Config::Instance()->DlssNrPresent.value_or_default() && !OpenFG::VkNative())\n"),
        (1420, 1428, b''),
    ]),
    "OptiScaler/menu/BenchmarkPanel222.h": (
        "ed1ba9e9ca24a0b77d7176359fe40acea9bb1acd", "8832c05227a321d4cc04e5f2f0d790219086dc45", [
        (90, 95, b''),
        (137, 138, b''),
        (140, 140, b'                changed |= visible || setup != initial;\n'),
    ]),
    "OptiScaler/menu/BenchmarkText222.h": (
        "22390f8b178d7f267bdea22978fdaae665e23f0a", "be1e9bb615fdb5ac50814fa67f0778750ab1ec74", [
        (50, 60, b'        line(u8"Kaynak ge\xc3\xa7 ba\xc5\x9flad\xc4\xb1 veya erken kesildi. Yaln\xc4\xb1z izlenen b\xc3\xb6l\xc3\xbcm hesapland\xc4\xb1.");\n'),
    ]),
    "OptiScaler/menu/Effective222.h": (
        "d7b87e9a94a09e420af55cc8163768f6f88c95ab", "aabba5f8c4ccbe20e9c4a11adcfd44aa021c53f7", [
        (3, 5, b''),
        (104, 106, b'    const auto v = monitor.Read(GetTickCount64());\n'),
        (111, 111, b'    const bool open = state.openFgActive || state.activeFgNvngx == FGNvngxReplacement::OpenFG;\n'),
        (112, 114, b''),
        (138, 155, b''),
        (159, 174, b'        const unsigned reasons = GhostReasons(v);\n        if (!silver || (confirmed && !n.optimized)) warn(T("#503 requires Silver Optimized.",u8"#503 i\xc3\xa7in Silver Optimized gerekir."));\n        if (!c.MochizukiUseDepth.value_or_default() || (reasons & MissingDepth))\n'),
        (175, 176, b'        if (!c.MochizukiApplyModel.value_or_default() || (reasons & NoResult))\n'),
        (179, 183, b'        if (reasons & Unconfirmed) warn(T("#503 was not accepted.",u8"#503 kabul edilmedi."));\n        if (reasons & Pending) warn(T("#503 waiting for a verified frame.",u8"#503 do\xc4\x9frulanm\xc4\xb1\xc5\x9f kare bekliyor."));\n        if (reasons & FirstFrame) warn(T("#503 initializing history.",u8"#503 ge\xc3\xa7mi\xc5\x9fi haz\xc4\xb1rlan\xc4\xb1yor."));\n'),
        (184, 197, b''),
        (203, 209, b'    if (nr && c.NrPersonPartition.value_or_default() && !DlssNr::AmdBridge::PersonRunning())\n        warn(T("Person protection unavailable. Check the NR page.",u8"Ki\xc5\x9fi korumas\xc4\xb1 haz\xc4\xb1r de\xc4\x9fil. NR sayfas\xc4\xb1n\xc4\xb1 kontrol edin."));\n'),
    ]),
    "OptiScaler/menu/i18n/cs.inl": (
        "b6f6bddf944f852a670ed9a1ced72c2c87d5da65", "613612f2c491b4d3a1ed9645baf3deaecdc3ab82", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Hry D3D12 a D3D11, Vulkan s [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Jeden pr\xc5\xafchod: aby ochrana n\xc4\x9bco d\xc4\x9blala, sni\xc5\xbe s\xc3\xadlu nebo detail." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "S NR bez upscalingu b\xc4\x9b\xc5\xbe\xc3\xad OptiFG jen na XeFG nebo DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/de.inl": (
        "3df8bfb7e15a11541dfa382c5adfdc1846d2a711", "3f9794f6bc0dac065770534499b63ba99e775eb6", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12- und D3D11-Spiele, Vulkan mit [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Ein Durchlauf: Senke St\xc3\xa4rke oder Detail, damit der Schutz etwas bewirkt." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Mit NR ohne Upscaling l\xc3\xa4uft OptiFG nur \xc3\xbcber XeFG oder DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/es.inl": (
        "a60846e93b8f2c2d9748d4481a40fc52b6120d19", "6639000759c31d24c4419024a06a31b4da7170d0", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Juegos D3D12 y D3D11, Vulkan con [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Una pasada: baja la intensidad o el detalle para que la protecci\xc3\xb3n haga algo." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Con NR sin escalado, OptiFG solo funciona con XeFG o DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/fr.inl": (
        "97a3e74fdf5e86dd405d34be00476656a04d6366", "f0d5e6b3971d9a580f2a4208bfad1e629717586c", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Jeux D3D12 et D3D11, Vulkan avec [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Une seule passe : baisser la force ou le d\xc3\xa9tail pour que la protection ait un effet." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Avec NR sans upscaling, OptiFG ne tourne que sur XeFG ou DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/hr.inl": (
        "433ab85f375dabfd583b1d4817646a248bd80516", "d96aa42f46517eed4981088517d1629b3a170c91", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Igre D3D12 i D3D11, Vulkan uz [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Jedan prolaz: smanji ja\xc4\x8dinu ili detalje da za\xc5\xa1tita i\xc5\xa1ta u\xc4\x8dini." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Uz NR bez upscalinga OptiFG radi samo na XeFG ili DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/hu.inl": (
        "70f30bb2d9e2d088685350e916aabeef8e304683", "221adaf239cbf301649b260b6fb6b973614f76a7", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 \xc3\xa9s D3D11 j\xc3\xa1t\xc3\xa9kok, Vulkan a [FrameGen] OpenFGVulkan kulccsal" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Egy menet: cs\xc3\xb6kkentsd az er\xc5\x91ss\xc3\xa9get vagy a r\xc3\xa9szletet, hogy a v\xc3\xa9delem b\xc3\xa1rmit is csin\xc3\xa1ljon." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Felsk\xc3\xa1l\xc3\xa1z\xc3\xa1s n\xc3\xa9lk\xc3\xbcli NR-rel az OptiFG csak XeFG-n vagy DLSSG-n fut" },\n'),
    ]),
    "OptiScaler/menu/i18n/id.inl": (
        "521d60d59324cbe9f4fd28870de97c5d94aeec25", "0caacd18deed99cb53181693be6a626a15fc3eb2", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Game D3D12 dan D3D11, Vulkan dengan [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Satu pass: turunkan kekuatan atau detail supaya proteksinya berpengaruh." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Dengan NR tanpa upscaling, OptiFG hanya berjalan di XeFG atau DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/it.inl": (
        "e65b069229b5d3b2a9919f0e117d78aa11e650d8", "58498d84e6f9bdf1b2f1bc6efbf5268281a7dd10", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Giochi D3D12 e D3D11, Vulkan con [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Una passata: abbassa l\'intensit\xc3\xa0 o il dettaglio perch\xc3\xa9 la protezione faccia qualcosa." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Con l\'NR senza upscaling, OptiFG gira solo su XeFG o DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/ja.inl": (
        "82fd7577f772bddaafe1791b845b47809f511a4c", "93ff44b9d53dcde3db3ec19f19c80452a0fcd631", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 \xe3\x81\xa8 D3D11 \xe3\x81\xae\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe3\x80\x81Vulkan \xe3\x81\xaf [FrameGen] OpenFGVulkan \xe3\x81\x8c\xe5\xbf\x85\xe8\xa6\x81" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "1 \xe3\x83\x91\xe3\x82\xb9\xef\xbc\x9a\xe4\xbf\x9d\xe8\xad\xb7\xe3\x82\x92\xe5\x8a\xb9\xe3\x81\x8b\xe3\x81\x9b\xe3\x82\x8b\xe3\x81\xab\xe3\x81\xaf\xe3\x80\x81\xe5\xbc\xb7\xe3\x81\x95\xe3\x81\x8b\xe3\x83\x87\xe3\x82\xa3\xe3\x83\x86\xe3\x83\xbc\xe3\x83\xab\xe3\x82\x92\xe4\xb8\x8b\xe3\x81\x92\xe3\x81\xa6\xe3\x81\x8f\xe3\x81\xa0\xe3\x81\x95\xe3\x81\x84\xe3\x80\x82" },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xaa\xe3\x83\xb3\xe3\x82\xb0\xe3\x81\xaa\xe3\x81\x97\xe3\x81\xae NR \xe3\x81\xa7\xe3\x81\xaf\xe3\x80\x81OptiFG \xe3\x81\xaf XeFG \xe3\x81\x8b DLSSG \xe3\x81\xa7\xe3\x81\xae\xe3\x81\xbf\xe5\x8b\x95\xe3\x81\x8d\xe3\x81\xbe\xe3\x81\x99" },\n'),
    ]),
    "OptiScaler/menu/i18n/keys.inl": (
        "3ff4af3de0c8bfe0a23b952fcb850c762899e5cf", "83772dd85b27c00e3d66ebae1b178ce5ca10c027", [
        (99, 100, b''),
        (250, 250, b'"Cannot read person files. Check access and retry.",\n'),
        (338, 338, b'"D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan",\n'),
        (975, 975, b'"Missing person-model/onnxruntime.dll.",\n"Missing person-model/person-worker.exe.",\n'),
        (1082, 1082, b'"One pass: lower the strength or the detail for the protection to do anything.",\n'),
        (1132, 1133, b''),
        (1197, 1197, b'"Person model ready.",\n'),
        (1200, 1200, b'"Person worker stopped. Check files and retry.",\n'),
        (1214, 1214, b'"Preparing person protection.",\n'),
        (1547, 1547, b'"The selected person model is missing.",\n'),
        (1731, 1731, b'"With NR without upscaling, OptiFG runs on XeFG or DLSSG only",\n'),
        (1743, 1743, b'"XeFG requires NR without upscaling on Mochizuki on Vulkan and OpenGL",\n'),
        (1799, 1800, b''),
        (1801, 1802, b''),
    ]),
    "OptiScaler/menu/i18n/ko.inl": (
        "d259558b4879abeb3a6d8cd2d2873441da29f878", "fdaf268d3898ce7e6b3a342f141cbc1e3c5c7a33", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 \xeb\xb0\x8f D3D11 \xea\xb2\x8c\xec\x9e\x84, Vulkan\xec\x9d\x80 [FrameGen] OpenFGVulkan \xed\x95\x84\xec\x9a\x94" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xed\x8c\xa8\xec\x8a\xa4 1\xea\xb0\x9c: \xeb\xb3\xb4\xed\x98\xb8\xea\xb0\x80 \xec\x9e\x91\xeb\x8f\x99\xed\x95\x98\xeb\xa0\xa4\xeb\xa9\xb4 \xea\xb0\x95\xeb\x8f\x84\xeb\x82\x98 \xeb\x94\x94\xed\x85\x8c\xec\x9d\xbc\xec\x9d\x84 \xeb\x82\xae\xec\xb6\x94\xec\x84\xb8\xec\x9a\x94." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\xa7\x81 \xec\x97\x86\xeb\x8a\x94 NR\xec\x97\x90\xec\x84\x9c\xeb\x8a\x94 OptiFG\xea\xb0\x80 XeFG\xeb\x82\x98 DLSSG\xec\x97\x90\xec\x84\x9c\xeb\xa7\x8c \xec\x9e\x91\xeb\x8f\x99" },\n'),
    ]),
    "OptiScaler/menu/i18n/lt.inl": (
        "3687e39aa06f2c71111c5e24aa23d9f698be489b", "24daca73e5a2dd7bc9ed578f25eb30ec6497ea41", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 ir D3D11 \xc5\xbeaidimai, Vulkan su [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Vienas pra\xc4\x97jimas: suma\xc5\xbeinkite stiprum\xc4\x85 arba detales, kad apsauga k\xc4\x85 nors daryt\xc5\xb3." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Su NR be upscalinimo OptiFG veikia tik su XeFG arba DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/nl.inl": (
        "26fd2c85e2afd0c594a3f098b52800ac0c8fd05b", "3249ef2c4ebfe7c7b0532dd3b9777d1bbe53d4d4", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12- en D3D11-games, Vulkan met [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "E\xc3\xa9n pass: verlaag de sterkte of het detail, anders doet de bescherming niets." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Met NR zonder upscaling draait OptiFG alleen op XeFG of DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/pl.inl": (
        "bc32c8c100526f1fe19a76fcc5d486becbf6e6bf", "a858ea906a0c3101b964e8d5a4597a43fe187420", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Gry D3D12 i D3D11, Vulkan z [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Jeden przebieg: obni\xc5\xbc si\xc5\x82\xc4\x99 albo detale, \xc5\xbceby ochrona cokolwiek robi\xc5\x82a." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Przy NR bez upscalingu OptiFG dzia\xc5\x82a tylko na XeFG lub DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/pt-BR.inl": (
        "7d44f27064a3598ab2d8fb990955f95762b7ed98", "9f614d6607f8b4cbeae8027e787876c22d492d37", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Jogos D3D12 e D3D11, Vulkan com [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Um passe: reduza a for\xc3\xa7a ou o detalhe para a prote\xc3\xa7\xc3\xa3o fazer algo." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Com NR sem upscaling, o OptiFG s\xc3\xb3 roda em XeFG ou DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/ro.inl": (
        "e3cb581c3f5f0fd8a682fabe72bd7f5c4ee31522", "2b06cbb73a8c7a2df35ee702c0c7effc1259b1e3", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Jocuri D3D12 \xc8\x99i D3D11, Vulkan cu [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "O singur\xc4\x83 trecere: scade intensitatea sau detaliul ca protec\xc8\x9bia s\xc4\x83 fac\xc4\x83 ceva." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Cu NR f\xc4\x83r\xc4\x83 upscaling, OptiFG ruleaz\xc4\x83 doar pe XeFG sau DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/ru.inl": (
        "36bc7a60825298d1bd8d6b36e63fa5f66ffd0d77", "092fde08754ab13b59b3e68ead9432df0eca549f", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "\xd0\x98\xd0\xb3\xd1\x80\xd1\x8b D3D12 \xd0\xb8 D3D11, Vulkan \xd1\x81 [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xd0\x9e\xd0\xb4\xd0\xb8\xd0\xbd \xd0\xbf\xd1\x80\xd0\xbe\xd1\x85\xd0\xbe\xd0\xb4: \xd1\x87\xd1\x82\xd0\xbe\xd0\xb1\xd1\x8b \xd0\xb7\xd0\xb0\xd1\x89\xd0\xb8\xd1\x82\xd0\xb0 \xd1\x87\xd1\x82\xd0\xbe-\xd1\x82\xd0\xbe \xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb0\xd0\xbb\xd0\xb0, \xd1\x83\xd0\xbc\xd0\xb5\xd0\xbd\xd1\x8c\xd1\x88\xd0\xb8\xd1\x82\xd0\xb5 \xd1\x81\xd0\xb8\xd0\xbb\xd1\x83 \xd0\xb8\xd0\xbb\xd0\xb8 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd0\xb8." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xd0\xa1 NR \xd0\xb1\xd0\xb5\xd0\xb7 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb8\xd0\xbd\xd0\xb3\xd0\xb0 OptiFG \xd1\x80\xd0\xb0\xd0\xb1\xd0\xbe\xd1\x82\xd0\xb0\xd0\xb5\xd1\x82 \xd1\x82\xd0\xbe\xd0\xbb\xd1\x8c\xd0\xba\xd0\xbe \xd0\xbd\xd0\xb0 XeFG \xd0\xb8\xd0\xbb\xd0\xb8 DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/th.inl": (
        "25cc48234978641f02f70b93ca43356b91b9ee9d", "b96a3a4e5332b09e6f1527f3323decc645dad61f", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1 D3D12 \xe0\xb9\x81\xe0\xb8\xa5\xe0\xb8\xb0 D3D11, Vulkan \xe0\xb8\x95\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xa1\xe0\xb8\xb5 [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xe0\xb8\xa3\xe0\xb8\xad\xe0\xb8\x9a\xe0\xb9\x80\xe0\xb8\x94\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\xa7: \xe0\xb8\xa5\xe0\xb8\x94\xe0\xb8\x84\xe0\xb8\xa7\xe0\xb8\xb2\xe0\xb8\xa1\xe0\xb9\x81\xe0\xb8\xa3\xe0\xb8\x87\xe0\xb8\xab\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad\xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x94\xe0\xb9\x80\xe0\xb8\x9e\xe0\xb8\xb7\xe0\xb9\x88\xe0\xb8\xad\xe0\xb9\x83\xe0\xb8\xab\xe0\xb9\x89\xe0\xb8\x81\xe0\xb8\xb2\xe0\xb8\xa3\xe0\xb8\x9b\xe0\xb8\x81\xe0\xb8\x9b\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\xa1\xe0\xb8\xb5\xe0\xb8\x9c\xe0\xb8\xa5" },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xe0\xb8\x81\xe0\xb8\xb1\xe0\xb8\x9a NR \xe0\xb9\x81\xe0\xb8\x9a\xe0\xb8\x9a\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88 upscale \xe0\xb8\x99\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x99 OptiFG \xe0\xb8\xa3\xe0\xb8\xb1\xe0\xb8\x99\xe0\xb8\x9a\xe0\xb8\x99 XeFG \xe0\xb8\xab\xe0\xb8\xa3\xe0\xb8\xb7\xe0\xb8\xad DLSSG \xe0\xb9\x80\xe0\xb8\x97\xe0\xb9\x88\xe0\xb8\xb2\xe0\xb8\x99\xe0\xb8\xb1\xe0\xb9\x89\xe0\xb8\x99" },\n'),
    ]),
    "OptiScaler/menu/i18n/tr.inl": (
        "a327282638b433eba1e63dbad10faf465200e125", "a943c795e17d6f0beef086f700be4df8d6499c77", [
        (98, 99, b''),
        (249, 249, b'{ "Cannot read person files. Check access and retry.", "Ki\xc5\x9fi dosyalar\xc4\xb1 okunamad\xc4\xb1. Eri\xc5\x9fimi kontrol edip tekrar deneyin." },\n'),
        (337, 337, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 ve D3D11 oyunlar\xc4\xb1, Vulkan i\xc3\xa7in [FrameGen] OpenFGVulkan" },\n'),
        (974, 974, b'{ "Missing person-model/onnxruntime.dll.", "person-model/onnxruntime.dll eksik." },\n{ "Missing person-model/person-worker.exe.", "person-model/person-worker.exe eksik." },\n'),
        (1081, 1081, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "Tek ge\xc3\xa7i\xc5\x9f: koruman\xc4\xb1n bir \xc5\x9fey yapmas\xc4\xb1 i\xc3\xa7in g\xc3\xbcc\xc3\xbc veya detay\xc4\xb1 d\xc3\xbc\xc5\x9f\xc3\xbcr\xc3\xbcn." },\n'),
        (1131, 1132, b''),
        (1196, 1196, b'{ "Person model ready.", "Ki\xc5\x9fi modeli haz\xc4\xb1r." },\n'),
        (1199, 1199, b'{ "Person worker stopped. Check files and retry.", "Ki\xc5\x9fi koruma i\xc5\x9flemi durdu. Dosyalar\xc4\xb1 kontrol edip tekrar deneyin." },\n'),
        (1213, 1213, b'{ "Preparing person protection.", "Ki\xc5\x9fi korumas\xc4\xb1 haz\xc4\xb1rlan\xc4\xb1yor." },\n'),
        (1546, 1546, b'{ "The selected person model is missing.", "Se\xc3\xa7ilen ki\xc5\x9fi modeli eksik." },\n'),
        (1730, 1730, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "Y\xc3\xbckseltmesiz NR kullan\xc4\xb1rken OptiFG yaln\xc4\xb1zca XeFG veya DLSSG ile \xc3\xa7al\xc4\xb1\xc5\x9f\xc4\xb1r" },\n'),
        (1742, 1742, b'{ "XeFG requires NR without upscaling on Mochizuki on Vulkan and OpenGL", "Vulkan ve OpenGL\xe2\x80\x99de XeFG i\xc3\xa7in Mochizuki ile y\xc3\xbckseltmesiz NR a\xc3\xa7\xc4\xb1k olmal\xc4\xb1." },\n'),
        (1798, 1799, b''),
        (1800, 1801, b''),
    ]),
    "OptiScaler/menu/i18n/uk.inl": (
        "f5712936787256a8aa5f3f73220a7faa522c5958", "5bf328a0ec9a117adc878bd7daa22a766c433a31", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "\xd0\x86\xd0\xb3\xd1\x80\xd0\xb8 D3D12 \xd1\x96 D3D11, Vulkan \xd0\xb7 [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xd0\x9e\xd0\xb4\xd0\xb8\xd0\xbd \xd0\xbf\xd1\x80\xd0\xbe\xd1\x85\xd1\x96\xd0\xb4: \xd0\xb7\xd0\xbc\xd0\xb5\xd0\xbd\xd1\x88\xd1\x82\xd0\xb5 \xd1\x81\xd0\xb8\xd0\xbb\xd1\x83 \xd1\x87\xd0\xb8 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd1\x96, \xd1\x89\xd0\xbe\xd0\xb1 \xd0\xb7\xd0\xb0\xd1\x85\xd0\xb8\xd1\x81\xd1\x82 \xd1\x89\xd0\xbe\xd1\x81\xd1\x8c \xd1\x80\xd0\xbe\xd0\xb1\xd0\xb8\xd0\xb2." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xd0\x97 NR \xd0\xb1\xd0\xb5\xd0\xb7 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd1\x96\xd0\xbd\xd0\xb3\xd1\x83 OptiFG \xd0\xbf\xd1\x80\xd0\xb0\xd1\x86\xd1\x8e\xd1\x94 \xd0\xbb\xd0\xb8\xd1\x88\xd0\xb5 \xd0\xbd\xd0\xb0 XeFG \xd0\xb0\xd0\xb1\xd0\xbe DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/vi.inl": (
        "7e55251c372982b12a7dfb85df3cfa65115f4831", "6db425d50d75a9a5a946a21fbe51e335a948d0f1", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "Game D3D12 v\xc3\xa0 D3D11, Vulkan c\xe1\xba\xa7n [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "M\xe1\xbb\x99t l\xc6\xb0\xe1\xbb\xa3t: h\xe1\xba\xa1 c\xc6\xb0\xe1\xbb\x9dng \xc4\x91\xe1\xbb\x99 ho\xe1\xba\xb7c chi ti\xe1\xba\xbft th\xc3\xac ph\xe1\xba\xa7n b\xe1\xba\xa3o v\xe1\xbb\x87 m\xe1\xbb\x9bi c\xc3\xb3 t\xc3\xa1c d\xe1\xbb\xa5ng." },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "V\xe1\xbb\x9bi NR kh\xc3\xb4ng upscaling, OptiFG ch\xe1\xbb\x89 ch\xe1\xba\xa1y tr\xc3\xaan XeFG ho\xe1\xba\xb7c DLSSG" },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-CN.inl": (
        "e9875a8939f47a75718695466d0f83d4e5058204", "1a6bf55fc48659a74d4db2569a3d9574777f9170", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 \xe5\x92\x8c D3D11 \xe6\xb8\xb8\xe6\x88\x8f\xef\xbc\x8cVulkan \xe9\x9c\x80 [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xe5\x8f\xaa\xe6\x9c\x89\xe4\xb8\x80\xe9\x81\x8d\xef\xbc\x9a\xe8\xa6\x81\xe8\xae\xa9\xe4\xbf\x9d\xe6\x8a\xa4\xe8\xb5\xb7\xe4\xbd\x9c\xe7\x94\xa8\xef\xbc\x8c\xe8\xaf\xb7\xe8\xb0\x83\xe4\xbd\x8e\xe5\xbc\xba\xe5\xba\xa6\xe6\x88\x96\xe7\xbb\x86\xe8\x8a\x82\xe3\x80\x82" },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xe4\xbd\xbf\xe7\x94\xa8\xe4\xb8\x8d\xe5\xb8\xa6\xe8\xb6\x85\xe5\x88\x86\xe7\x9a\x84 NR \xe6\x97\xb6\xef\xbc\x8cOptiFG \xe5\x8f\xaa\xe8\x83\xbd\xe5\x9c\xa8 XeFG \xe6\x88\x96 DLSSG \xe4\xb8\x8a\xe8\xbf\x90\xe8\xa1\x8c" },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-TW.inl": (
        "a5e7119fc706b2ba94ec635d93358ffd04d59c12", "347c3d7acf2f2d08b32bfb58e2e558b64558cb3f", [
        (302, 302, b'{ "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan", "D3D12 \xe5\x92\x8c D3D11 \xe9\x81\x8a\xe6\x88\xb2\xef\xbc\x8cVulkan \xe9\x9c\x80 [FrameGen] OpenFGVulkan" },\n'),
        (979, 979, b'{ "One pass: lower the strength or the detail for the protection to do anything.", "\xe5\x8f\xaa\xe6\x9c\x89\xe4\xb8\x80\xe9\x81\x8d\xef\xbc\x9a\xe8\xa6\x81\xe8\xae\x93\xe4\xbf\x9d\xe8\xad\xb7\xe6\x9c\x89\xe4\xbd\x9c\xe7\x94\xa8\xef\xbc\x8c\xe8\xab\x8b\xe8\xaa\xbf\xe4\xbd\x8e\xe5\xbc\xb7\xe5\xba\xa6\xe6\x88\x96\xe7\xb4\xb0\xe7\xaf\x80\xe3\x80\x82" },\n'),
        (1559, 1559, b'{ "With NR without upscaling, OptiFG runs on XeFG or DLSSG only", "\xe4\xbd\xbf\xe7\x94\xa8\xe7\x84\xa1\xe5\x8d\x87\xe9\xa0\xbb\xe7\x9a\x84 NR \xe6\x99\x82\xef\xbc\x8cOptiFG \xe5\x8f\xaa\xe8\x83\xbd\xe5\x9c\xa8 XeFG \xe6\x88\x96 DLSSG \xe4\xb8\x8a\xe5\x9f\xb7\xe8\xa1\x8c" },\n'),
    ]),
    "OptiScaler/menu/menu_common.cpp": (
        "dc5ab14f79091bc4bfb66957bfe65b8b0769c115", "459996e20f83d09c4a35dc27d424b47f2a208d50", [
        (6645, 6650, b''),
        (6651, 6652, b'    const bool childWindowFinalImageFg =\n        childWindowFgApi && config->DlssNrPresent.value_or_default() && DlssNr::Backend::PresentRuntimeSupported();\n'),
        (6654, 6659, b'    const auto chosenInput = config->FGInput.value_as_chosen().value_or(FGInput::NoFG);\n    const auto chosenOutput = config->FGOutput.value_as_chosen().value_or(FGOutput::NoFG);\n    const auto chosenProvider = config->FGNvngxReplacement.value_as_chosen().value_or(\n        config->FGNvngxReplacement.value_or_default());\n    const auto route = OpenFG::Resolve(chosenInput, chosenOutput, chosenProvider,\n                                       config->DlssNrPresent.value_or_default(),\n                                       config->OpenFGFinalImage.value_or_default());\n    const bool finalImageOptiFg = config->DlssNrPresent.value_or_default() &&\n                                  (chosenInput == FGInput::Upscaler || route.input == FGInput::Upscaler);\n'),
        (6719, 6721, b'    // XeFG output requirements\n    auto constexpr xefgOutputIndex = (uint32_t) FGOutput::XeFG;\n    outputOptions[xefgOutputIndex].set_disabled(childWindowFgApi && !childWindowFinalImageFg,\n                                                "XeFG requires NR without upscaling on Mochizuki on Vulkan and OpenGL");\n\n    // FSR FG output requirements\n    auto constexpr fsrfgOutputIndex = (uint32_t) FGOutput::FSRFG;\n    outputOptions[fsrfgOutputIndex].set_disabled(state.swapchainApi == API::OpenGL, "Unsupported API");\n\n    // D3D9 presents generated frames through its XeFG presenter only\n    const bool d3d9Route = state.swapchainApi == API::DX9 || state.swapchainInteropApi == SwapchainInteropApi::Dx9wDx12;\n    outputOptions[fsrfgOutputIndex].set_disabled(d3d9Route, "Unsupported API");\n\n    // OpenFG output requirements: D3D12, or D3D11 on the D3D11 -> D3D12 bridge, through the FSR FG output, or Vulkan\n    // with [FrameGen] OpenFGVulkan (experimental)\n    auto constexpr openfgOutputIndex = (uint32_t) FGOutput::OpenFG;\n    const bool openFgVulkan = state.swapchainApi == API::Vulkan && (config->OpenFGVulkan.value_or_default() ||\n                                                                    config->OpenFGVulkanFinalImage.value_or_default() ||\n                                                                    config->OpenFGVulkanNative.value_or_default());\n    const bool openFgDx11 =\n        state.swapchainApi == API::DX11 || state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12;\n    outputOptions[openfgOutputIndex].set_disabled((state.swapchainApi != API::DX12 && !openFgDx11 && !openFgVulkan) ||\n                                                      d3d9Route,\n                                                  "D3D12 and D3D11 games, Vulkan with [FrameGen] OpenFGVulkan");\n    outputOptions[dlssgOutputIndex].set_disabled(d3d9Route, "Unsupported API");\n\n    if (finalImageOptiFg)\n'),
        (6722, 6727, b'        const std::string xefgOnly = "With NR without upscaling, OptiFG runs on XeFG or DLSSG only";\n        outputOptions[fsrfgOutputIndex].set_disabled(true, xefgOnly);\n        // OpenFG takes the same guides on D3D12 and on the D3D11 -> D3D12 bridge with [FrameGen] OpenFGFinalImage\n        // (experimental), and on Vulkan in the D3D12 child window with OpenFGVulkanFinalImage or on the game\'s\n        // swapchain with OpenFGVulkanNative\n        const bool openFgFinalImage =\n            (config->OpenFGFinalImage.value_or_default() &&\n             (((state.swapchainApi == API::DX12 || state.swapchainApi == API::DX11) &&\n               state.swapchainInteropApi == SwapchainInteropApi::None) ||\n              state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 ||\n              (state.swapchainApi == API::Vulkan && config->OpenFGVulkanFinalImage.value_or_default()))) ||\n            (state.swapchainApi == API::Vulkan && config->OpenFGVulkanNative.value_or_default());\n        outputOptions[openfgOutputIndex].set_disabled(!openFgFinalImage, xefgOnly);\n\n'),
        (6784, 6788, b'    nvngxOptions[fgNvngxOpenFgIndex].set_disabled(state.swapchainApi == API::Vulkan, "Unsupported API");\n'),
        (6791, 6793, b'    const auto displayedProvider = replaceFgOutputWithNvngx ? route.provider : chosenProvider;\n'),
        (6847, 6848, b'            const auto next = OpenFG::Resolve(input, output, provider != displayedProvider ? provider : chosenProvider,\n                                               config->DlssNrPresent.value_or_default(),\n                                               config->OpenFGFinalImage.value_or_default());\n            state.fgSettingsChanged = next.input != state.activeFgInput || next.output != state.activeFgOutput ||\n                                      next.provider != state.activeFgNvngx || next.open != state.openFgActive;\n'),
        (6865, 6867, b''),
        (6872, 6876, b''),
        (12329, 12330, b'    const bool neural = c->DlssNrEnabled.value_or_default() &&\n'),
        (12343, 12350, b'        Divider222::control.Enabled()\n'),
    ]),
    "OptiScaler/misc/Benchmark222.h": (
        "29a6f323077c52b8f07fc277f386cec963429486", "881cc7ebc7a89c0d94d10ae697cb776a61807dc4", [
        (47, 50, b'    unsigned p99 = 0;\n'),
        (66, 69, b''),
        (96, 99, b''),
        (148, 150, b'        samples.run.waiting = waitModel;\n'),
        (161, 165, b'    void Ready(Ticket id, Tick now) noexcept\n'),
        (166, 169, b'        if (!Enter(id))\n            return;\n        if (samples.run.waiting)\n'),
        (170, 193, b'            samples.run.waiting = false;\n            start.store(now + Settle, std::memory_order_release);\n'),
        (196, 197, b''),
        (289, 291, b'inline void ModelReady(Ticket id) noexcept\n'),
        (292, 294, b'    if (id && !meter.Start())\n        meter.Ready(id, Now());\n'),
    ]),
    "OptiScaler/with_dx12/dx9_with_dx12.cpp": (
        "c150afb4f6272890e26cbc61f8b2c6ced73b3730", "fb9a76c3a9bad344cbe90faa27bfa9b34c12c6b1", [
        (5, 6, b''),
        (953, 955, b''),
    ]),
    "OptiScaler/wrapped/wrapped_swapchain.cpp": (
        "11850025cc6291c7051d51ce4248d4a72558e690", "35317c5a1d707cbc4fb5cab8c1e7a3af4b50e097", [
        (8, 9, b''),
        (429, 431, b''),
        (445, 447, b''),
    ]),
}
for file, (before, after, edits) in REVIEW_FIXES222.items():
    if file in REVIEW:
        if before != REVIEW[file][1]:
            raise ValueError("Unexpected parent of the 2.1.22 follow-up " + file)
        before = REVIEW[file][0]
    REVIEW[file] = (before, after, edits)


# Final audit on top of 780a7420. Restore this exact tree first.
# Never replace the existing 2.1.22 -> 2.1.21 pins. See evidence/2.1.22/SON-DENETIM.md.
REVIEW_AUDIT222 = {
    "OptiScaler/dlssnr/DlssNr_Menu.cpp": (
        "58bef1e5fd6320ae62bd5d3bd91448f5bc4465f2", "b151e566944753310a80f3e16b7557ad842ec5d0", [
        (1473, 1476, b'                           "\\nNeeds Temporal history. No effect without an upscaler.");\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "081758e20b79cdd27b22cf972936e985fe38533b", "be55f31a27e1890487dd47f6b4162c85282ac20b", [
        (398, 409, b''),
        (895, 914, b''),
        (1176, 1176, b'    params->Get(NVSDK_NGX_Parameter_Reset, &reset);\n'),
        (1186, 1186, b'    const auto& cfg = *Config::Instance();\n    const bool jitteredMotion = cfg.JitterCancellation.has_value()\n                                    ? cfg.JitterCancellation.value()\n                                    : haveFlags && (flags & NVSDK_NGX_DLSS_Feature_Flags_MVJittered) != 0;\n    if (!jitteredMotion)\n    {\n        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_X, &f.jitterX);\n        params->Get(NVSDK_NGX_Parameter_Jitter_Offset_Y, &f.jitterY);\n    }\n'),
        (1259, 1265, b''),
        (1266, 1269, b'                             DlssNr::Person::Prepare(installed, Directory(), personModel, faceSize) && !continuity.keep;\n'),
        (1318, 1321, b'    if (foveated)\n'),
        (1351, 1352, b'    else\n'),
        (1368, 1370, b''),
        (1374, 1374, b'    const auto independentDepth = [&] { return f.depth && f.depth != f.colour && f.depth != f.motion; };\n    const auto currentMotion = [&] {\n        return renderWidth && renderHeight && haveFlags && f.motion && scaleXKnown && scaleYKnown &&\n               f.motionScaleX && f.motionScaleY && (afterUpscale ? f.postMotionConfirmed :\n                   (flags & NVSDK_NGX_DLSS_Feature_Flags_MVLowRes) || displayMotionDeclared);\n    };\n'),
        (1381, 1399, b'        replacement = b->Record(cmd, in, s);\n'),
        (1431, 1433, b''),
        (1461, 1462, b'    if (!duplicate && (bench || DlssNr::Status222::monitor.Wanted()))\n'),
        (1479, 1480, b'            static_cast<DlssNr::Backend::MochizukiBackend*>(b)->ObserveRecord(cmd, view, bench);\n'),
        (1519, 1521, b''),
        (1545, 1547, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.h": (
        "ee137d694a86ad501191bd82b0bd9f8791a6c9c7", "30de2ed7e6216e47f920f9fd6d14550f2821e4ba", [
        (32, 34, b''),
    ]),
    "OptiScaler/dlssnr/amd/AmdPreSr.h": (
        "e3f3024b841f31bc80fd225e6c2734a61c169d6c", "a6540cc1dda7c2ac0f740ffa08726078d9d8d3d1", [
        (49, 51, b''),
        (60, 62, b''),
    ]),
    "OptiScaler/dlssnr/amd/BoilFilter.h": (
        "9223462d81f43c36c49afba8bb1643bd3d378660", "a8bcdce886e0232247d09865b90a7486009fdddd", [
        (129, 130, b'    mutable UINT64 observedFence = 0; // renderer only, the same value already read for slot retirement\n'),
        (133, 135, b''),
        (212, 213, b'        return completed != UINT64_MAX && (drain ? completed == submitted : submitted - completed < kSets);\n'),
        (299, 301, b''),
        (303, 308, b''),
        (314, 328, b''),
        (370, 386, b''),
    ]),
    "OptiScaler/dlssnr/amd/BoilPass.h": (
        "1270a39451d14d6115d37518db23a8ff33b8521e", "1175f3a13a3e98eab4741aef613b51aaec6b5ff2", [
        (114, 120, b''),
    ]),
    "OptiScaler/dlssnr/amd/PresentExperimental.h": (
        "cc53d30a18a956ca8f4584fd85c8aa18c8e14eb9", "fd9f8ad97760a55e5962fcc32831d0695cb59b1f", [
        (364, 365, b''),
        (1330, 1331, b'        const bool gridTransition = record && sameSurface &&\n'),
        (1334, 1337, b'        if (gridTransition)\n'),
        (1339, 1344, b'            if (mochizuki->HoldPresentGrid(foveationGrid.workWidth, foveationGrid.workHeight, grid.workWidth,\n                                          grid.workHeight,\n                                          grid.Active() && !foveationGrid.Active() ? UINT64(width) * height * 8 : 0,\n                                          target, input.Get(), settings.firstPass, gridSettings))\n'),
        (1345, 1346, b'            else if (grid.Active() && gridSettings.passes)\n'),
        (1364, 1367, b''),
        (1368, 1371, b''),
        (1864, 1865, b'                                        statusTicket, in.width, in.height, unsigned(DlssNr::Status222::Path::Present));\n'),
    ]),
    "OptiScaler/dlssnr/amd/VulkanPresentExperimental.cpp": (
        "30a70489442af50dc915252b16309ca6b787fd57", "0f3f13fd059e5f1dc8f6158432268f71a03a8e68", [
        (607, 615, b''),
        (617, 618, b'        if (window)\n            Show(false);\n'),
        (1435, 1437, b'        if (wantFg && !background && !fgFailed && fgGuides.motion && fgGuides.depth)\n'),
        (1454, 1462, b'        else if (fg.window && !fgGuides.motion)\n            fg.Pause();\n'),
        (1482, 1486, b''),
        (1487, 1488, b''),
        (1714, 1718, b''),
        (1745, 1746, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.cpp": (
        "2ece82d0a42d622488439aa4405d822316ea18ce", "e767ad30faa6223fa304e292dd68edeaace9a296", [
        (60, 64, b''),
        (335, 336, b''),
        (338, 340, b''),
        (359, 362, b''),
        (660, 661, b''),
        (1083, 1086, b'        const LastFrame& lf = lastFrame;\n        const bool jittered = frame.jitterX != 0.f || frame.jitterY != 0.f;\n        const ULONGLONG elapsed = GetTickCount64() - lf.tick;\n        const bool sameFrame = !frame.reset && frame.colour == lf.colour && frame.width == lf.width &&\n                               frame.height == lf.height && frame.jitterX == lf.jitterX &&\n                               frame.jitterY == lf.jitterY && (jittered || (lf.interval && elapsed * 2 < lf.interval));\n'),
        (1181, 1187, b'        lastFrame = { frame.colour,\n                      frame.width,\n                      frame.height,\n                      frame.jitterX,\n                      frame.jitterY,\n'),
        (1220, 1224, b'    const bool temporal = temporalOn && frame.motion;\n'),
        (1270, 1276, b'            const bool jitterOn = frame.grid.passes ? frame.grid.jitter :\n                                                      Config::Instance()->MochizukiJitterHistory.value_or_default();\n'),
        (1486, 1496, b''),
        (1497, 1498, b''),
        (1695, 1696, b'                                v.frame.height, unsigned(v.frame.path));\n'),
        (1800, 1801, b''),
    ]),
    "OptiScaler/dlssnr/backend/MochizukiBackend.h": (
        "433a3705b3760922f8484e134ab70ad06d99438f", "6ee511358227651aa866880ac98d537b352c9d40", [
        (85, 93, b''),
        (130, 140, b''),
    ]),
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp": (
        "7355d3f746ea9e426050909177f520d7d2e2b9ab", "9c981b58cdada324b070ba94aa99feeeff47ad66", [
        (2589, 2592, b''),
        (4788, 4799, b''),
        (4914, 4917, b'            std::abs(double(w) / h - double(oldW) / oldH) < .02)\n'),
        (4919, 4920, b'                            w && h && oldW && oldH && std::abs(double(w) / h - double(oldW) / oldH) < .02\n'),
        (4937, 4939, b'        if (buildHold.Holds(target, GetTickCount64()))\n'),
        (4950, 4951, b'                buildHold.Refused(target, cause);\n'),
        (4969, 4970, b'            buildHold.Refused(target, "grid start");\n'),
        (4982, 4986, b'            if (voted && !building && runtime && !failed && result && Serves(key) && geometry == g)\n                return true; // optional change deferred, no rebuild at the old extent\n'),
        (5010, 5011, b''),
        (5025, 5026, b''),
        (5030, 5031, b'            buildHold.Failed(buildKey, buildErrorKind, buildError);\n'),
        (5036, 5037, b'                buildHold.Refused(buildKey, "Present grid buffers unavailable");\n'),
        (5038, 5039, b'                buildHold.Refused(buildKey, "Present grid declined before warp");\n'),
        (7019, 7027, b''),
        (7028, 7029, b''),
        (7764, 7774, b'            return int32_t(static_cast<Session*>(context)->SelectGrid(oldW, oldH, w, h, extraBytes, target, outer,\n                                                                      flags, vectors));\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonPartition.h": (
        "954b166e4a2218449d85296ce6b5388e908994fd", "bc0bc466ac9b0de1a39b15b48bcc0aa390e5e1c9", [
        (59, 61, b'            Submitted\n'),
        (63, 68, b''),
        (220, 222, b''),
        (226, 229, b"            bool finished = c.state == Capture::Submitted && completed >= c.fence;\n            // A list never seen at submission (a layer wrapping the game's lists): its capture writes the frame\n            // number last, so once that reached the readback the copy has.\n            if (c.state == Capture::Recorded && frame > c.frame + 2)\n            {\n                float* marker = nullptr;\n                D3D12_RANGE range { kCapture * 4, (kCapture + 1) * 4 };\n                if (SUCCEEDED(c.readback->Map(0, &range, reinterpret_cast<void**>(&marker))))\n                {\n                    finished = marker[kCapture] == float(c.frame % (1u << 24));\n                    D3D12_RANGE none {};\n                    c.readback->Unmap(0, &none);\n                }\n                if (!finished && frame > c.frame + 120)\n                    c.state = Capture::Free; // the list was dropped unexecuted\n            }\n            if (!finished)\n"),
        (265, 267, b''),
        (268, 269, b''),
        (294, 309, b'        if (!first || !final || !f.colour || !f.motion || depthFormat == DXGI_FORMAT_UNKNOWN || jitteredMotion ||\n            c->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT)\n'),
        (397, 398, b'                for (auto& cap : captures)\n                {\n                    // The game recorded this list again: the capture it held was never submitted.\n                    if (cap.state == Capture::Recorded && cap.list == c)\n                        cap.state = Capture::Free;\n'),
        (399, 399, b'                }\n'),
        (446, 447, b'            srv(f.motion, AmdPreSr::ReadFormat(f.motion->GetDesc().Format));\n'),
        (549, 559, b''),
        (563, 565, b''),
        (566, 567, b'        bool signal = false;\n'),
        (572, 578, b'                        if (!signal && FAILED(q->Signal(fence.Get(), fenceValue + 1)))\n                            return;\n                        signal = true;\n                        cap.state = Capture::Submitted;\n                        cap.fence = fenceValue + 1;\n'),
        (579, 595, b'        fenceValue += signal;\n'),
    ]),
    "OptiScaler/dlssnr/person/PersonSettings.h": (
        "bc359386781e16bf262b0a30833f03d6eb3dbcbd", "c60ed2acf0c6224c217da4c9117ee655f178d179", [
        (3, 4, b''),
        (40, 51, b''),
    ]),
    "OptiScaler/dlssnr/person/PersonSummary.h": (
        "3c736528f3895add57ba97dea02ff62554ce2736", "7a402c014cf1a90d506d6a11e20aeaf3bd99e873", [
        (20, 22, b'    if (state == Availability::Ready && v.valid && v.frame.result && v.frame.personModel == model &&\n'),
    ]),
    "OptiScaler/framegen/ffx/FSRFG_Vk.cpp": (
        "58fbbfe91e3758fb79063ff485ecb1c0b6b6e319", "c7abaec973a9c869f42fd0a5b17d02fb718d8b81", [
        (347, 348, b''),
        (357, 358, b"// The native route ([FrameGen] OpenFGVulkanNative) never leaves OpenFG waiting for a swapchain it can't get\n"),
        (360, 361, b'    if (OpenFG::VkNative())\n'),
        (458, 459, b''),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.cpp": (
        "5b4f9fc62400e74f0b4cf5a9b21f2b5c962dab80", "9e5166511cdd5fd406eb7dfdf83adeeb1f539a6b", [
        (1117, 1119, b'    if (!Config::Instance()->OpenFGVulkanNative.value_or_default())\n'),
        (1121, 1124, b'    Config::Instance()->OpenFGVulkanNative.set_volatile_value(false);\n'),
        (1131, 1132, b'    LOG_WARN("OpenFG Vulkan native: off on this device ({}), {}", reason,\n'),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Bridge.h": (
        "c4f530d3fe490e2d5202b184bd0205d783cc0692", "d22e290c006a4976af6bd6c50d29b939ab3e3b19", [
        (118, 119, b"// The native route could not get FSR FG's swapchain: off for this run, as if the key were false\n"),
    ]),
    "OptiScaler/framegen/openfg/OpenFG_Route.h": (
        "d899434b121875cf600068127a9bc9ccda4d02bb", "34d5677043a4382b70d067b433bbf8c19f6d1ffc", [
        (1, 2, b''),
        (11, 12, b'enum class Path { Ordinary, AwaitApi, Game, Direct, Bridge, VkUpscaler, VkChild, VkNative, ChildXe, Dx9Xe };\n'),
        (54, 64, b''),
        (67, 71, b'    if (vk && output == FGOutput::XeFG && !opti)\n'),
        (72, 78, b'    if (openOutput && input == FGInput::NoFG)\n'),
        (115, 117, b'            else if (vulkan || native) path = Path::VkUpscaler;\n'),
        (141, 142, b'    if (input == FGInput::NvngxFG || (input == FGInput::NoFG && output == FGOutput::DLSSG) ||\n        (input == FGInput::XeFG && output == FGOutput::XeFG))\n'),
        (153, 158, b''),
        (162, 163, b''),
        (192, 195, b'    state.fgSettingsChanged = route.input != old.input || route.output != old.output ||\n'),
        (198, 200, b'                               launched.input == FGInput::Upscaler)) || next.finalImage != launched.finalImage;\n'),
        (207, 208, b'        state.activeFgOutput == FGOutput::FSRFG)\n'),
        (225, 242, b'    auto route = Resolve(launched, api, state.swapchainInteropApi, runtime,\n                         api == API::Vulkan && launched.native && !c.OpenFGVulkanNative.value_or_default());\n'),
        (251, 254, b'    if (route.blocked && (state.openFgActive || state.activeFgInput == FGInput::Upscaler))\n'),
        (263, 264, b'    case Reason::Input: return tr ? Utf8(u8"OpenFG i\xc3\xa7in ge\xc3\xa7erli bir FG giri\xc5\x9fi se\xc3\xa7in.") : "Choose a compatible FG input for OpenFG.";\n'),
        (275, 277, b'    case Reason::Device: return tr ? Utf8(u8"Vulkan Native kullan\xc4\xb1lam\xc4\xb1yor. \xc4\xb0zin verilen \xc3\xa7ocuk pencere yolu yok.") :\n                                      "Vulkan Native unavailable. No permitted child window fallback.";\n'),
    ]),
    "OptiScaler/hooks/Vulkan_Hooks.cpp": (
        "da869af85a4a05c34f17e3907c858844f4fe6912", "92cf0470ab65e4cf9ecc7468646b990c592e1804", [
        (1424, 1426, b'        if (route.path == OpenFG::Path::VkNative && !State::Instance().currentVkFG)\n'),
    ]),
    "OptiScaler/menu/BenchmarkText222.h": (
        "be1e9bb615fdb5ac50814fa67f0778750ab1ec74", "76124b0686ba693f32cc45417d660bf77eabc1c2", [
        (53, 55, b''),
        (57, 58, b'    if (!r.usable || r.changed || r.waiting)\n'),
    ]),
    "OptiScaler/menu/Effective222.h": (
        "aabba5f8c4ccbe20e9c4a11adcfd44aa021c53f7", "93b517fb0b4bc45649df19792a38f255e0fd324d", [
        (112, 115, b''),
        (116, 117, b'                      (!native && state.openFgActive && state.activeFgOutput == FGOutput::FSRFG);\n'),
        (141, 141, b'    const bool runtime = DlssNr::Backend::PresentRuntimeSupported();\n'),
        (144, 147, b'    const auto session = OpenFG::Session(c, state, state.swapchainApi, runtime);\n'),
        (149, 152, b''),
        (154, 154, b'        using P = OpenFG::Path;\n'),
        (160, 162, b''),
        (163, 166, b''),
    ]),
    "OptiScaler/menu/i18n/cs.inl": (
        "613612f2c491b4d3a1ed9645baf3deaecdc3ab82", "79766ec9b700de4784cdc4178ec33b68b049c902", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "S upscalerem se sn\xc3\xadmek, kter\xc3\xbd NR vid\xc3\xad, ka\xc5\xbed\xc3\xbd sn\xc3\xadmek posune o zlomek pixelu (jitter\\nkamery), co\xc5\xbe pohybov\xc3\xa9 vektory hry vynech\xc3\xa1vaj\xc3\xad. P\xc5\x99i zapnut\xc3\xad se historie\\nbere tam, kde vzorek minul\xc3\xa9ho sn\xc3\xadmku opravdu byl: jemn\xc4\x9bj\xc5\xa1\xc3\xad detail m\xc5\xaf\xc5\xbee dr\xc5\xbeet stabiln\xc4\x9bji.\\nVy\xc5\xbeaduje Tempor\xc3\xa1ln\xc3\xad historie. Bez upscaleru nem\xc3\xa1 vliv." },\n'),
    ]),
    "OptiScaler/menu/i18n/de.inl": (
        "3f9794f6bc0dac065770534499b63ba99e775eb6", "699cd0e8390e4ec3bb2e1acc7d1ae7c57487b426", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Mit einem Upscaler verschiebt sich der Frame, den NR sieht, in jedem Frame um den Bruchteil\\neines Pixels (der Kamera-Jitter), den die Bewegungsvektoren des Spiels auslassen. An: Der\\nVerlauf wird dort abgerufen, wo das Sample des letzten Frames wirklich war; feineres Detail\\nbleibt eventuell ruhiger. Braucht Zeitlicher Verlauf. Ohne Upscaler wirkungslos." },\n'),
    ]),
    "OptiScaler/menu/i18n/es.inl": (
        "6639000759c31d24c4419024a06a31b4da7170d0", "e259814af4b78c9ac3a7115801c06b1cc6273344", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Con un escalador, el fotograma que ve NR se mueve una fracci\xc3\xb3n de p\xc3\xadxel en cada fotograma\\n(el jitter de c\xc3\xa1mara), algo que los vectores de movimiento del juego no incluyen. Activado,\\nel historial se toma de donde estaba realmente la muestra del fotograma anterior: el detalle\\nfino puede mantenerse m\xc3\xa1s estable. Necesita Historial temporal. Sin efecto sin un escalador." },\n'),
    ]),
    "OptiScaler/menu/i18n/fr.inl": (
        "f0d5e6b3971d9a580f2a4208bfad1e629717586c", "b823fbeb71f2082dd469838eceb847f7375a3061", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Avec un upscaler, l\'image que NR voit bouge d\'une fraction de pixel \xc3\xa0 chaque image (le jitter\\nde la cam\xc3\xa9ra), ce que les vecteurs de mouvement du jeu n\'incluent pas. Activ\xc3\xa9, l\'historique est lu\\nl\xc3\xa0 o\xc3\xb9 \xc3\xa9tait vraiment l\'\xc3\xa9chantillon de l\'image pr\xc3\xa9c\xc3\xa9dente : les d\xc3\xa9tails fins peuvent mieux tenir.\\nN\xc3\xa9cessite Historique temporel. Sans effet sans upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/hr.inl": (
        "d96aa42f46517eed4981088517d1629b3a170c91", "6595ce5ce7f6f9f8e7c22dd86c53b6c8041c2630", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "S upscalerom se okvir koji NR vidi svaki okvir pomi\xc4\x8de za djeli\xc4\x87 piksela (jitter\\nkamere), \xc5\xa1to motion vectors igre izostavljaju. Uklju\xc4\x8deno, povijest se\\ndohva\xc4\x87a tamo gdje je uzorak pro\xc5\xa1log okvira stvarno bio: finiji detalj mo\xc5\xbee biti mirniji.\\nTreba Temporalnu povijest. Bez u\xc4\x8dinka bez upscalera." },\n'),
    ]),
    "OptiScaler/menu/i18n/hu.inl": (
        "221adaf239cbf301649b260b6fb6b973614f76a7", "83040a4825ebb69bd31c62064c12834ac538a1eb", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Felsk\xc3\xa1l\xc3\xa1z\xc3\xb3val a k\xc3\xa9pkocka, amit az NR l\xc3\xa1t, minden k\xc3\xa9pkock\xc3\xa1ban a pixel t\xc3\xb6rtr\xc3\xa9sz\xc3\xa9vel mozdul el (a\\nkamera jittere), amit a j\xc3\xa1t\xc3\xa9k mozg\xc3\xa1svektorai kihagynak. Bekapcsolva az el\xc5\x91zm\xc3\xa9nyeket onnan\\nveszi, ahol az el\xc5\x91z\xc5\x91 k\xc3\xa9pkocka mint\xc3\xa1ja val\xc3\xb3ban volt: a finomabb r\xc3\xa9szletek stabilabbak lehetnek.\\nId\xc5\x91beli el\xc5\x91zm\xc3\xa9nyek kellenek hozz\xc3\xa1. Felsk\xc3\xa1l\xc3\xa1z\xc3\xb3 n\xc3\xa9lk\xc3\xbcl nincs hat\xc3\xa1sa." },\n'),
    ]),
    "OptiScaler/menu/i18n/id.inl": (
        "0caacd18deed99cb53181693be6a626a15fc3eb2", "007f19595c8616c7e518ddb503fa52e4f8008589", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Dengan upscaler, frame yang dilihat NR bergeser sepersekian piksel tiap frame (jitter\\nkamera), yang tidak tercakup motion vector game. On, riwayat diambil\\ndi tempat sampel frame terakhir sebenarnya berada: detail lebih halus bisa lebih stabil.\\nButuh Riwayat temporal. Tidak berpengaruh tanpa upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/it.inl": (
        "58498d84e6f9bdf1b2f1bc6efbf5268281a7dd10", "1a8b56a6d47142e966df34f4efd14eca8f514b19", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Con un upscaler il fotogramma che l\'NR vede si sposta di una frazione di pixel a ogni fotogramma\\n(il jitter della camera), cosa che i motion vector del gioco non includono. Se attivo, lo storico\\nviene preso dove si trovava davvero il campione dell\'ultimo fotogramma: il dettaglio fine pu\xc3\xb2\\nrestare pi\xc3\xb9 stabile. Serve Storico temporale. Nessun effetto senza un upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/ja.inl": (
        "93ff44b9d53dcde3db3ec19f19c80452a0fcd631", "c24e711274f5b100ee5b253aa1efc7467b62fdb5", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xbc\xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8b\xe3\x81\xa8\xe3\x80\x81NR \xe3\x81\x8c\xe8\xa6\x8b\xe3\x82\x8b\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\xaf\xe6\xaf\x8e\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0 1 \xe3\x83\x94\xe3\x82\xaf\xe3\x82\xbb\xe3\x83\xab\xe6\x9c\xaa\xe6\xba\x80\xe3\x81\x9a\xe3\x81\xa4\xe5\x8b\x95\xe3\x81\x8d\xe3\x81\xbe\xe3\x81\x99\\n\xef\xbc\x88\xe3\x82\xab\xe3\x83\xa1\xe3\x83\xa9\xe3\x82\xb8\xe3\x83\x83\xe3\x82\xbf\xe3\x83\xbc\xef\xbc\x89\xe3\x80\x82\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\xae\xe3\x83\xa2\xe3\x83\xbc\xe3\x82\xb7\xe3\x83\xa7\xe3\x83\xb3\xe3\x83\x99\xe3\x82\xaf\xe3\x82\xbf\xe3\x83\xbc\xe3\x81\xab\xe3\x81\xaf\xe5\x90\xab\xe3\x81\xbe\xe3\x82\x8c\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93\xe3\x80\x82\xe3\x82\xaa\xe3\x83\xb3\xe3\x81\xab\xe3\x81\x99\xe3\x82\x8b\xe3\x81\xa8\xe3\x80\x81\\n\xe5\x89\x8d\xe3\x81\xae\xe3\x83\x95\xe3\x83\xac\xe3\x83\xbc\xe3\x83\xa0\xe3\x81\xae\xe3\x82\xb5\xe3\x83\xb3\xe3\x83\x97\xe3\x83\xab\xe3\x81\x8c\xe5\xae\x9f\xe9\x9a\x9b\xe3\x81\xab\xe3\x81\x82\xe3\x81\xa3\xe3\x81\x9f\xe4\xbd\x8d\xe7\xbd\xae\xe3\x81\x8b\xe3\x82\x89\xe5\xb1\xa5\xe6\xad\xb4\xe3\x82\x92\xe5\x8f\x96\xe5\xbe\x97\xe3\x81\x99\xe3\x82\x8b\xe3\x81\xae\xe3\x81\xa7\xe3\x80\x81\xe7\xb4\xb0\xe3\x81\x8b\xe3\x81\x84\xe3\x83\x87\xe3\x82\xa3\xe3\x83\x86\xe3\x83\xbc\xe3\x83\xab\xe3\x81\x8c\\n\xe3\x82\x88\xe3\x82\x8a\xe5\xae\x89\xe5\xae\x9a\xe3\x81\x99\xe3\x82\x8b\xe3\x81\x93\xe3\x81\xa8\xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x99\xe3\x80\x82\xe3\x80\x8c\xe3\x83\x86\xe3\x83\xb3\xe3\x83\x9d\xe3\x83\xa9\xe3\x83\xab\xe5\xb1\xa5\xe6\xad\xb4\xe3\x80\x8d\xe3\x81\x8c\xe5\xbf\x85\xe8\xa6\x81\xe3\x81\xa7\xe3\x81\x99\xe3\x80\x82\xe3\x82\xa2\xe3\x83\x83\xe3\x83\x97\xe3\x82\xb9\xe3\x82\xb1\xe3\x83\xbc\xe3\x83\xa9\xe3\x83\xbc\xe3\x81\xaa\xe3\x81\x97\xe3\x81\xa7\xe3\x81\xaf\\n\xe5\x8a\xb9\xe6\x9e\x9c\xe3\x81\x8c\xe3\x81\x82\xe3\x82\x8a\xe3\x81\xbe\xe3\x81\x9b\xe3\x82\x93\xe3\x80\x82" },\n'),
    ]),
    "OptiScaler/menu/i18n/keys.inl": (
        "83772dd85b27c00e3d66ebae1b178ce5ca10c027", "8ff11a36211a0f72bd501900d5657cbdd1d5299a", [
        (1732, 1733, b'"With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.",\n'),
    ]),
    "OptiScaler/menu/i18n/ko.inl": (
        "fdaf268d3898ce7e6b3a342f141cbc1e3c5c7a33", "40829e083b6fbb69a70b1f5b95b6157fb8a48e3f", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\x9f\xac\xeb\xa5\xbc \xec\x93\xb0\xeb\xa9\xb4 NR\xec\x9d\xb4 \xeb\xb3\xb4\xeb\x8a\x94 \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84\xec\x9d\xb4 \xeb\xa7\xa4 \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84 1\xed\x94\xbd\xec\x85\x80 \xeb\xaf\xb8\xeb\xa7\x8c\xec\x9c\xbc\xeb\xa1\x9c \xec\x9b\x80\xec\xa7\x81\xec\x9d\xb4\xeb\x8a\x94\xeb\x8d\xb0(\xec\xb9\xb4\xeb\xa9\x94\xeb\x9d\xbc\\n\xec\xa7\x80\xed\x84\xb0), \xea\xb2\x8c\xec\x9e\x84\xec\x9d\x98 \xeb\xaa\xa8\xec\x85\x98 \xeb\xb2\xa1\xed\x84\xb0\xec\x97\x90\xeb\x8a\x94 \xec\x9d\xb4\xea\xb2\x83\xec\x9d\xb4 \xeb\xb9\xa0\xec\xa0\xb8 \xec\x9e\x88\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4. \xec\xbc\x9c\xeb\xa9\xb4 \xec\xa7\x81\xec\xa0\x84 \xed\x94\x84\xeb\xa0\x88\xec\x9e\x84\xec\x9d\x98 \xec\x83\x98\xed\x94\x8c\xec\x9d\xb4\\n\xec\x8b\xa4\xec\xa0\x9c\xeb\xa1\x9c \xec\x9e\x88\xeb\x8d\x98 \xec\x9c\x84\xec\xb9\x98\xec\x97\x90\xec\x84\x9c \xed\x9e\x88\xec\x8a\xa4\xed\x86\xa0\xeb\xa6\xac\xeb\xa5\xbc \xea\xb0\x80\xec\xa0\xb8\xec\x98\xa4\xeb\xaf\x80\xeb\xa1\x9c, \xeb\xaf\xb8\xec\x84\xb8 \xeb\x94\x94\xed\x85\x8c\xec\x9d\xbc\xec\x9d\xb4 \xeb\x8d\x94 \xec\x95\x88\xec\xa0\x95\xec\xa0\x81\xec\x9c\xbc\xeb\xa1\x9c \xec\x9c\xa0\xec\xa7\x80\xeb\x90\xa0 \xec\x88\x98\\n\xec\x9e\x88\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4. \xed\x85\x9c\xed\x8f\xac\xeb\x9f\xb4 \xed\x9e\x88\xec\x8a\xa4\xed\x86\xa0\xeb\xa6\xac\xea\xb0\x80 \xed\x95\x84\xec\x9a\x94\xed\x95\xa9\xeb\x8b\x88\xeb\x8b\xa4. \xec\x97\x85\xec\x8a\xa4\xec\xbc\x80\xec\x9d\xbc\xeb\x9f\xac \xec\x97\x86\xec\x9d\xb4\xeb\x8a\x94 \xed\x9a\xa8\xea\xb3\xbc\xea\xb0\x80 \xec\x97\x86\xec\x8a\xb5\xeb\x8b\x88\xeb\x8b\xa4." },\n'),
    ]),
    "OptiScaler/menu/i18n/lt.inl": (
        "24daca73e5a2dd7bc9ed578f25eb30ec6497ea41", "47c445f2df1393308354d077f50a36420e7aee09", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Su upscaleriu kadras, kur\xc4\xaf mato NR, kiekviename kadre pasislenka pikselio dalimi (kameros\\njitter), o \xc5\xbeaidimo judesio vektoriai to ne\xc4\xaftraukia. \xc4\xaejungus istorija\\nimama ten, kur i\xc5\xa1 tikr\xc5\xb3j\xc5\xb3 buvo paskutinio kadro m\xc4\x97ginys: smulkesn\xc4\x97s detal\xc4\x97s gali laikytis stabiliau.\\nReikia Laikin\xc4\x97 istorija. Be upscalerio neveikia." },\n'),
    ]),
    "OptiScaler/menu/i18n/nl.inl": (
        "3249ef2c4ebfe7c7b0532dd3b9777d1bbe53d4d4", "c0f2d2fda814e0bb4a07349a898095221c06e90e", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Met een upscaler verschuift het frame dat NR ziet elk frame een fractie van een pixel (de\\ncamera-jitter), wat de motion vectors van de game weglaten. Aan: de geschiedenis wordt\\nopgehaald waar de sample van het vorige frame echt was: fijner detail kan stabieler blijven.\\nVereist Temporele geschiedenis. Geen effect zonder upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/pl.inl": (
        "a858ea906a0c3101b964e8d5a4597a43fe187420", "c9e805e4e22f063943c21b83fb61830d9e726b2b", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Z upscalerem klatka, kt\xc3\xb3r\xc4\x85 widzi NR, przesuwa si\xc4\x99 w ka\xc5\xbcdej klatce o u\xc5\x82amek piksela (jitter\\nkamery), czego wektory ruchu gry nie uwzgl\xc4\x99dniaj\xc4\x85. W\xc5\x82\xc4\x85czone: historia jest pobierana tam,\\ngdzie naprawd\xc4\x99 by\xc5\x82a pr\xc3\xb3bka z poprzedniej klatki: drobne detale mog\xc4\x85 by\xc4\x87 stabilniejsze.\\nWymaga opcji Historia temporalna. Bez efektu bez upscalera." },\n'),
    ]),
    "OptiScaler/menu/i18n/pt-BR.inl": (
        "9f614d6607f8b4cbeae8027e787876c22d492d37", "73c8678850db0dbae531f4a22181eb4fd52dd909", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Com um upscaler, o quadro que o NR v\xc3\xaa se desloca uma fra\xc3\xa7\xc3\xa3o de pixel a cada quadro (o\\njitter da c\xc3\xa2mera), que os motion vectors do jogo deixam de fora. Ligado, o hist\xc3\xb3rico \xc3\xa9\\nbuscado onde a amostra do \xc3\xbaltimo quadro realmente estava: o detalhe fino pode ficar mais est\xc3\xa1vel.\\nPrecisa de Hist\xc3\xb3rico temporal. Sem efeito sem upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/ro.inl": (
        "2b06cbb73a8c7a2df35ee702c0c7effc1259b1e3", "75c6302b6e4ebac1647e5b9ce65abc7b8f6c0ac8", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Cu un upscaler, cadrul v\xc4\x83zut de NR se mi\xc8\x99c\xc4\x83 la fiecare cadru cu o frac\xc8\x9biune de pixel\\n(jitterul camerei), pe care vectorii de mi\xc8\x99care ai jocului \xc3\xael las\xc4\x83 deoparte. Pornit, istoricul e\\nluat de unde a fost cu adev\xc4\x83rat e\xc8\x99antionul ultimului cadru: detaliul mai fin se poate \xc8\x9bine mai stabil.\\nNecesit\xc4\x83 Istoric temporal. F\xc4\x83r\xc4\x83 efect f\xc4\x83r\xc4\x83 un upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/ru.inl": (
        "092fde08754ab13b59b3e68ead9432df0eca549f", "d6cf773b245eed5614496b11dd01ba30ab918f8f", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xd0\xa1 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xbe\xd0\xbc \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80, \xd0\xba\xd0\xbe\xd1\x82\xd0\xbe\xd1\x80\xd1\x8b\xd0\xb9 \xd0\xb2\xd0\xb8\xd0\xb4\xd0\xb8\xd1\x82 NR, \xd0\xba\xd0\xb0\xd0\xb6\xd0\xb4\xd1\x8b\xd0\xb9 \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80 \xd1\x81\xd0\xb4\xd0\xb2\xd0\xb8\xd0\xb3\xd0\xb0\xd0\xb5\xd1\x82\xd1\x81\xd1\x8f \xd0\xbd\xd0\xb0 \xd0\xb4\xd0\xbe\xd0\xbb\xd1\x8e \xd0\xbf\xd0\xb8\xd0\xba\xd1\x81\xd0\xb5\xd0\xbb\xd1\x8f (\xd0\xb4\xd0\xb6\xd0\xb8\xd1\x82\xd1\x82\xd0\xb5\xd1\x80\\n\xd0\xba\xd0\xb0\xd0\xbc\xd0\xb5\xd1\x80\xd1\x8b), \xd0\xb0 \xd0\xb2\xd0\xb5\xd0\xba\xd1\x82\xd0\xbe\xd1\x80\xd1\x8b \xd0\xb4\xd0\xb2\xd0\xb8\xd0\xb6\xd0\xb5\xd0\xbd\xd0\xb8\xd1\x8f \xd0\xb8\xd0\xb3\xd1\x80\xd1\x8b \xd1\x8d\xd1\x82\xd0\xbe \xd0\xbd\xd0\xb5 \xd1\x83\xd1\x87\xd0\xb8\xd1\x82\xd1\x8b\xd0\xb2\xd0\xb0\xd1\x8e\xd1\x82. \xd0\x92\xd0\xba\xd0\xbb.: \xd0\xb8\xd1\x81\xd1\x82\xd0\xbe\xd1\x80\xd0\xb8\xd1\x8f \xd0\xb1\xd0\xb5\xd1\x80\xd1\x91\xd1\x82\xd1\x81\xd1\x8f\\n\xd1\x82\xd0\xb0\xd0\xbc, \xd0\xb3\xd0\xb4\xd0\xb5 \xd0\xbd\xd0\xb0 \xd1\x81\xd0\xb0\xd0\xbc\xd0\xbe\xd0\xbc \xd0\xb4\xd0\xb5\xd0\xbb\xd0\xb5 \xd0\xb1\xd1\x8b\xd0\xbb \xd1\x81\xd1\x8d\xd0\xbc\xd0\xbf\xd0\xbb \xd0\xbf\xd1\x80\xd0\xbe\xd1\x88\xd0\xbb\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd0\xb0: \xd0\xbc\xd0\xb5\xd0\xbb\xd0\xba\xd0\xb8\xd0\xb5 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd0\xb8 \xd0\xbc\xd0\xbe\xd0\xb3\xd1\x83\xd1\x82 \xd0\xb4\xd0\xb5\xd1\x80\xd0\xb6\xd0\xb0\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f \xd1\x81\xd1\x82\xd0\xb0\xd0\xb1\xd0\xb8\xd0\xbb\xd1\x8c\xd0\xbd\xd0\xb5\xd0\xb5.\\n\xd0\x9d\xd1\x83\xd0\xb6\xd0\xbd\xd0\xb0 \\"\xd0\x92\xd1\x80\xd0\xb5\xd0\xbc\xd0\xb5\xd0\xbd\xd0\xbd\xd0\xb0\xd1\x8f \xd0\xb8\xd1\x81\xd1\x82\xd0\xbe\xd1\x80\xd0\xb8\xd1\x8f\\". \xd0\x91\xd0\xb5\xd0\xb7 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0 \xd0\xbd\xd0\xb5 \xd0\xb4\xd0\xb5\xd0\xb9\xd1\x81\xd1\x82\xd0\xb2\xd1\x83\xd0\xb5\xd1\x82." },\n'),
    ]),
    "OptiScaler/menu/i18n/th.inl": (
        "b96a3a4e5332b09e6f1527f3323decc645dad61f", "1c404651f6d2b0b6ffc7531b455dcf10da8e442b", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xe0\xb9\x80\xe0\xb8\xa1\xe0\xb8\xb7\xe0\xb9\x88\xe0\xb8\xad\xe0\xb8\xa1\xe0\xb8\xb5 upscaler \xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88 NR \xe0\xb9\x80\xe0\xb8\xab\xe0\xb9\x87\xe0\xb8\x99\xe0\xb8\x88\xe0\xb8\xb0\xe0\xb8\x82\xe0\xb8\xa2\xe0\xb8\xb1\xe0\xb8\x9a\xe0\xb9\x80\xe0\xb8\xa8\xe0\xb8\xa9\xe0\xb8\xaa\xe0\xb9\x88\xe0\xb8\xa7\xe0\xb8\x99\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\x9e\xe0\xb8\xb4\xe0\xb8\x81\xe0\xb9\x80\xe0\xb8\x8b\xe0\xb8\xa5\xe0\xb8\x97\xe0\xb8\xb8\xe0\xb8\x81\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1 (jitter\\n\xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb8\x81\xe0\xb8\xa5\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x87) \xe0\xb8\x8b\xe0\xb8\xb6\xe0\xb9\x88\xe0\xb8\x87 motion vector \xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x81\xe0\xb8\xa1\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\xa3\xe0\xb8\xa7\xe0\xb8\xa1\xe0\xb9\x84\xe0\xb8\xa7\xe0\xb9\x89 \xe0\xb9\x80\xe0\xb8\xa1\xe0\xb8\xb7\xe0\xb9\x88\xe0\xb8\xad\xe0\xb9\x80\xe0\xb8\x9b\xe0\xb8\xb4\xe0\xb8\x94 \xe0\xb8\x9b\xe0\xb8\xa3\xe0\xb8\xb0\xe0\xb8\xa7\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb8\xb4\xe0\xb8\x88\xe0\xb8\xb0\xe0\xb8\x96\xe0\xb8\xb9\xe0\xb8\x81\\n\xe0\xb8\x94\xe0\xb8\xb6\xe0\xb8\x87\xe0\xb8\x88\xe0\xb8\xb2\xe0\xb8\x81\xe0\xb8\x95\xe0\xb8\xb3\xe0\xb9\x81\xe0\xb8\xab\xe0\xb8\x99\xe0\xb9\x88\xe0\xb8\x87\xe0\xb8\x97\xe0\xb8\xb5\xe0\xb9\x88 sample \xe0\xb8\x82\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x80\xe0\xb8\x9f\xe0\xb8\xa3\xe0\xb8\xa1\xe0\xb8\x81\xe0\xb9\x88\xe0\xb8\xad\xe0\xb8\x99\xe0\xb8\xad\xe0\xb8\xa2\xe0\xb8\xb9\xe0\xb9\x88\xe0\xb8\x88\xe0\xb8\xa3\xe0\xb8\xb4\xe0\xb8\x87: \xe0\xb8\xa3\xe0\xb8\xb2\xe0\xb8\xa2\xe0\xb8\xa5\xe0\xb8\xb0\xe0\xb9\x80\xe0\xb8\xad\xe0\xb8\xb5\xe0\xb8\xa2\xe0\xb8\x94\xe0\xb9\x80\xe0\xb8\xa5\xe0\xb9\x87\xe0\xb8\x81\xe0\xb8\xad\xe0\xb8\xb2\xe0\xb8\x88\xe0\xb8\x99\xe0\xb8\xb4\xe0\xb9\x88\xe0\xb8\x87\xe0\xb8\x82\xe0\xb8\xb6\xe0\xb9\x89\xe0\xb8\x99\\n\xe0\xb8\x95\xe0\xb9\x89\xe0\xb8\xad\xe0\xb8\x87\xe0\xb9\x83\xe0\xb8\x8a\xe0\xb9\x89 \xe0\xb8\x9b\xe0\xb8\xa3\xe0\xb8\xb0\xe0\xb8\xa7\xe0\xb8\xb1\xe0\xb8\x95\xe0\xb8\xb4 temporal \xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\xa1\xe0\xb8\xb5\xe0\xb8\x9c\xe0\xb8\xa5\xe0\xb8\x96\xe0\xb9\x89\xe0\xb8\xb2\xe0\xb9\x84\xe0\xb8\xa1\xe0\xb9\x88\xe0\xb8\xa1\xe0\xb8\xb5 upscaler" },\n'),
    ]),
    "OptiScaler/menu/i18n/tr.inl": (
        "a943c795e17d6f0beef086f700be4df8d6499c77", "b961ad5f84707dfa2538d3372cfeb2bbf7fd5474", [
        (1731, 1732, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Y\xc3\xbckseltici a\xc3\xa7\xc4\xb1kken NR g\xc3\xb6r\xc3\xbcnt\xc3\xbcs\xc3\xbc her karede alt piksel d\xc3\xbczeyinde kayar.\\nOyun hareket vekt\xc3\xb6rleri bu kamera kaymas\xc4\xb1n\xc4\xb1 i\xc3\xa7ermez. Bu se\xc3\xa7enek, ge\xc3\xa7mi\xc5\x9fi bir \xc3\xb6nceki\\n\xc3\xb6rne\xc4\x9fin ger\xc3\xa7ek konumundan al\xc4\xb1r. \xc4\xb0nce ayr\xc4\xb1nt\xc4\xb1lar daha kararl\xc4\xb1 g\xc3\xb6r\xc3\xbcnebilir.\\nZamansal ge\xc3\xa7mi\xc5\x9f gerekir. Y\xc3\xbckseltici kapal\xc4\xb1yken etkisizdir." },\n'),
    ]),
    "OptiScaler/menu/i18n/uk.inl": (
        "5bf328a0ec9a117adc878bd7daa22a766c433a31", "0c3bfd66c69dae1bd3ebbbb9598c464a1bc56e92", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xd0\x97 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xbe\xd0\xbc \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80, \xd1\x8f\xd0\xba\xd0\xb8\xd0\xb9 \xd0\xb1\xd0\xb0\xd1\x87\xd0\xb8\xd1\x82\xd1\x8c NR, \xd1\x89\xd0\xbe\xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83 \xd0\xb7\xd1\x81\xd1\x83\xd0\xb2\xd0\xb0\xd1\x94\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f \xd0\xbd\xd0\xb0 \xd1\x87\xd0\xb0\xd1\x81\xd1\x82\xd0\xba\xd1\x83 \xd0\xbf\xd1\x96\xd0\xba\xd1\x81\xd0\xb5\xd0\xbb\xd1\x8f (\xd0\xb4\xd0\xb6\xd0\xb8\xd1\x82\xd0\xb5\xd1\x80\\n\xd0\xba\xd0\xb0\xd0\xbc\xd0\xb5\xd1\x80\xd0\xb8), \xd1\x87\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xb2\xd0\xb5\xd0\xba\xd1\x82\xd0\xbe\xd1\x80\xd0\xb8 \xd1\x80\xd1\x83\xd1\x85\xd1\x83 \xd0\xb3\xd1\x80\xd0\xb8 \xd0\xbd\xd0\xb5 \xd0\xb2\xd1\x80\xd0\xb0\xd1\x85\xd0\xbe\xd0\xb2\xd1\x83\xd1\x8e\xd1\x82\xd1\x8c. \xd0\xaf\xd0\xba\xd1\x89\xd0\xbe \xd0\xb2\xd0\xb2\xd1\x96\xd0\xbc\xd0\xba\xd0\xbd\xd0\xb5\xd0\xbd\xd0\xbe, \xd1\x96\xd1\x81\xd1\x82\xd0\xbe\xd1\x80\xd1\x96\xd1\x8f \xd0\xb1\xd0\xb5\xd1\x80\xd0\xb5\xd1\x82\xd1\x8c\xd1\x81\xd1\x8f\\n\xd1\x82\xd0\xb0\xd0\xbc, \xd0\xb4\xd0\xb5 \xd0\xbd\xd0\xb0\xd1\x81\xd0\xbf\xd1\x80\xd0\xb0\xd0\xb2\xd0\xb4\xd1\x96 \xd0\xb1\xd1\x83\xd0\xb2 \xd1\x81\xd0\xb5\xd0\xbc\xd0\xbf\xd0\xbb \xd0\xbc\xd0\xb8\xd0\xbd\xd1\x83\xd0\xbb\xd0\xbe\xd0\xb3\xd0\xbe \xd0\xba\xd0\xb0\xd0\xb4\xd1\x80\xd1\x83: \xd0\xb4\xd1\x80\xd1\x96\xd0\xb1\xd0\xbd\xd1\x96 \xd0\xb4\xd0\xb5\xd1\x82\xd0\xb0\xd0\xbb\xd1\x96 \xd0\xbc\xd0\xbe\xd0\xb6\xd1\x83\xd1\x82\xd1\x8c \xd1\x82\xd1\x80\xd0\xb8\xd0\xbc\xd0\xb0\xd1\x82\xd0\xb8\xd1\x81\xd1\x8f \xd1\x81\xd1\x82\xd0\xb0\xd0\xb1\xd1\x96\xd0\xbb\xd1\x8c\xd0\xbd\xd1\x96\xd1\x88\xd0\xb5.\\n\xd0\x9f\xd0\xbe\xd1\x82\xd1\x80\xd1\x96\xd0\xb1\xd0\xbd\xd0\xb0 \xd0\xa7\xd0\xb0\xd1\x81\xd0\xbe\xd0\xb2\xd0\xb0 \xd1\x96\xd1\x81\xd1\x82\xd0\xbe\xd1\x80\xd1\x96\xd1\x8f. \xd0\x91\xd0\xb5\xd0\xb7 \xd0\xb0\xd0\xbf\xd1\x81\xd0\xba\xd0\xb5\xd0\xb9\xd0\xbb\xd0\xb5\xd1\x80\xd0\xb0 \xd0\xbd\xd0\xb5 \xd0\xb4\xd1\x96\xd1\x94." },\n'),
    ]),
    "OptiScaler/menu/i18n/vi.inl": (
        "6db425d50d75a9a5a946a21fbe51e335a948d0f1", "9dcd73c3d388677f4cb99003565c3f0d82030301", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "Khi c\xc3\xb3 upscaler, khung h\xc3\xacnh NR th\xe1\xba\xa5y d\xe1\xbb\x8bch m\xe1\xbb\x99t ph\xe1\xba\xa7n pixel m\xe1\xbb\x97i khung h\xc3\xacnh (jitter\\nc\xe1\xbb\xa7a camera), th\xe1\xbb\xa9 m\xc3\xa0 motion vector c\xe1\xbb\xa7a game kh\xc3\xb4ng t\xc3\xadnh. B\xe1\xba\xadt th\xc3\xac l\xe1\xbb\x8bch s\xe1\xbb\xad \xc4\x91\xc6\xb0\xe1\xbb\xa3c\\nl\xe1\xba\xa5y \xc4\x91\xc3\xbang \xe1\xbb\x9f n\xc6\xa1i m\xe1\xba\xabu c\xe1\xbb\xa7a khung h\xc3\xacnh tr\xc6\xb0\xe1\xbb\x9bc th\xe1\xbb\xb1c s\xe1\xbb\xb1 n\xe1\xba\xb1m: chi ti\xe1\xba\xbft nh\xe1\xbb\x8f c\xc3\xb3 th\xe1\xbb\x83 \xe1\xbb\x95n \xc4\x91\xe1\xbb\x8bnh h\xc6\xa1n.\\nC\xe1\xba\xa7n L\xe1\xbb\x8bch s\xe1\xbb\xad temporal. Kh\xc3\xb4ng c\xc3\xb3 t\xc3\xa1c d\xe1\xbb\xa5ng khi kh\xc3\xb4ng c\xc3\xb3 upscaler." },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-CN.inl": (
        "1a6bf55fc48659a74d4db2569a3d9574777f9170", "a77c3de5b6f92dc319656e07fb0697468b78e58f", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xe6\x9c\x89\xe8\xb6\x85\xe5\x88\x86\xe6\x97\xb6\xef\xbc\x8cNR \xe7\x9c\x8b\xe5\x88\xb0\xe7\x9a\x84\xe7\x94\xbb\xe9\x9d\xa2\xe6\xaf\x8f\xe5\xb8\xa7\xe9\x83\xbd\xe4\xbc\x9a\xe7\xa7\xbb\xe5\x8a\xa8\xe4\xb8\x8d\xe5\x88\xb0\xe4\xb8\x80\xe4\xb8\xaa\xe5\x83\x8f\xe7\xb4\xa0\xef\xbc\x88\xe7\x9b\xb8\xe6\x9c\xba\xe6\x8a\x96\xe5\x8a\xa8\xef\xbc\x89\xef\xbc\x8c\\n\xe8\x80\x8c\xe6\xb8\xb8\xe6\x88\x8f\xe7\x9a\x84\xe8\xbf\x90\xe5\x8a\xa8\xe7\x9f\xa2\xe9\x87\x8f\xe4\xb8\x8d\xe5\x8c\x85\xe5\x90\xab\xe8\xbf\x99\xe9\x83\xa8\xe5\x88\x86\xe3\x80\x82\xe5\xbc\x80\xe5\x90\xaf\xe5\x90\x8e\xef\xbc\x8c\xe5\x8e\x86\xe5\x8f\xb2\xe4\xbc\x9a\xe4\xbb\x8e\xe4\xb8\x8a\xe4\xb8\x80\xe5\xb8\xa7\xe9\x87\x87\xe6\xa0\xb7\\n\xe7\x9c\x9f\xe6\xad\xa3\xe6\x89\x80\xe5\x9c\xa8\xe7\x9a\x84\xe4\xbd\x8d\xe7\xbd\xae\xe8\xaf\xbb\xe5\x8f\x96\xef\xbc\x9a\xe7\xb2\xbe\xe7\xbb\x86\xe7\xbb\x86\xe8\x8a\x82\xe5\x8f\xaf\xe8\x83\xbd\xe6\x9b\xb4\xe7\xa8\xb3\xe3\x80\x82\\n\xe9\x9c\x80\xe8\xa6\x81\xe2\x80\x9c\xe6\x97\xb6\xe5\x9f\x9f\xe5\x8e\x86\xe5\x8f\xb2\xe2\x80\x9d\xe3\x80\x82\xe6\xb2\xa1\xe6\x9c\x89\xe8\xb6\x85\xe5\x88\x86\xe6\x97\xb6\xe6\x97\xa0\xe6\x95\x88\xe3\x80\x82" },\n'),
    ]),
    "OptiScaler/menu/i18n/zh-TW.inl": (
        "347c3d7acf2f2d08b32bfb58e2e558b64558cb3f", "a18b20abfc59baaba0b3982ffc861b5768784b3e", [
        (1560, 1561, b'{ "With an upscaler the frame NR sees moves by a fraction of a pixel every frame (the\\ncamera jitter), which the game\'s motion vectors leave out. On, the history is\\nfetched where the last frame\'s sample really was: finer detail may hold steadier.\\nNeeds Temporal history. No effect without an upscaler.", "\xe6\x9c\x89\xe5\x8d\x87\xe9\xa0\xbb\xe5\x99\xa8\xe6\x99\x82\xef\xbc\x8cNR \xe7\x9c\x8b\xe5\x88\xb0\xe7\x9a\x84\xe7\x95\xab\xe9\x9d\xa2\xe6\xaf\x8f\xe5\x80\x8b\xe5\xbd\xb1\xe6\xa0\xbc\xe9\x83\xbd\xe6\x9c\x83\xe7\xa7\xbb\xe5\x8b\x95\xe4\xb8\x8d\xe5\x88\xb0\xe4\xb8\x80\xe5\x80\x8b\xe5\x83\x8f\xe7\xb4\xa0\xef\xbc\x88\xe6\x94\x9d\xe5\xbd\xb1\xe6\xa9\x9f\xe6\x8a\x96\xe5\x8b\x95\xef\xbc\x89\xef\xbc\x8c\\n\xe8\x80\x8c\xe9\x81\x8a\xe6\x88\xb2\xe7\x9a\x84\xe5\x8b\x95\xe6\x85\x8b\xe5\x90\x91\xe9\x87\x8f\xe4\xb8\x8d\xe5\x8c\x85\xe5\x90\xab\xe9\x80\x99\xe9\x83\xa8\xe5\x88\x86\xe3\x80\x82\xe9\x96\x8b\xe5\x95\x9f\xe6\x99\x82\xef\xbc\x8c\xe6\xad\xb7\xe5\x8f\xb2\xe6\x9c\x83\xe5\xbe\x9e\xe4\xb8\x8a\xe4\xb8\x80\xe5\x80\x8b\xe5\xbd\xb1\xe6\xa0\xbc\xe7\x9a\x84\xe5\x8f\x96\xe6\xa8\xa3\\n\xe7\x9c\x9f\xe6\xad\xa3\xe6\x89\x80\xe5\x9c\xa8\xe7\x9a\x84\xe4\xbd\x8d\xe7\xbd\xae\xe8\xae\x80\xe5\x8f\x96\xef\xbc\x9a\xe7\xb4\xb0\xe5\xbe\xae\xe7\xb4\xb0\xe7\xaf\x80\xe5\x8f\xaf\xe8\x83\xbd\xe6\x9b\xb4\xe7\xa9\xa9\xe3\x80\x82\\n\xe9\x9c\x80\xe8\xa6\x81\xe3\x80\x8c\xe6\x99\x82\xe5\x9f\x9f\xe6\xad\xb7\xe5\x8f\xb2\xe3\x80\x8d\xe3\x80\x82\xe6\xb2\x92\xe6\x9c\x89\xe5\x8d\x87\xe9\xa0\xbb\xe5\x99\xa8\xe6\x99\x82\xe6\xb2\x92\xe6\x9c\x89\xe4\xbd\x9c\xe7\x94\xa8\xe3\x80\x82" },\n'),
    ]),
    "OptiScaler/menu/menu_common.cpp": (
        "459996e20f83d09c4a35dc27d424b47f2a208d50", "4a122b17383c05fcb2c7eed18494c7ccb9d861bb", [
        (6867, 6868, b'                state.fgSettingsChanged = true;\n'),
    ]),
    "OptiScaler/misc/Benchmark222.h": (
        "881cc7ebc7a89c0d94d10ae697cb776a61807dc4", "c371425ca1779a32de4fd239ce979ccf1670e35b", [
        (50, 58, b''),
        (76, 77, b'                   (!r.needsModel || (r.validModel && !r.interrupted && Duration - r.lastModel <= Break));\n'),
        (172, 173, b'               unsigned w, unsigned h, unsigned route) noexcept\n'),
        (178, 179, b'            if (!valid || !w || !h || !generationId)\n'),
        (196, 207, b''),
        (215, 216, b'    void Reject(Ticket id) noexcept { Model(id, 0, false, false, 0, 0, 0, 0); }\n'),
        (242, 249, b''),
        (316, 317, b'                        unsigned width, unsigned height, unsigned path) noexcept\n'),
        (319, 320, b'        meter.Model(id, Now(), valid, delayed, epoch, width, height, path);\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_AUDIT222.items():
    if file in REVIEW:
        if before != REVIEW[file][1]:
            raise ValueError("Unexpected parent of the 2.1.22 follow-up " + file)
        before = REVIEW[file][0]
    REVIEW[file] = (before, after, edits)


# Pending present setting and active provider readout only. Preserve the complete audited source as parent.
REVIEW_MENU222 = {
    "OptiScaler/framegen/openfg/OpenFG_Route.h": (
        "34d5677043a4382b70d067b433bbf8c19f6d1ffc", "3de20ea9c731deb2227ee06b4ec441514917eaca", [
        (206, 209, b''),
        (210, 211, b'        (state.activeFgOutput == FGOutput::FSRFG || launched.input == FGInput::NoFG))\n'),
    ]),
    "OptiScaler/menu/Effective222.h": (
        "93b517fb0b4bc45649df19792a38f255e0fd324d", "c4757d6c9678be15ccf8559f612f742c9e2e4c74", [
        (249, 252, b'    const float real = native && open && Nvngx_OpenFG::Generating() ? Nvngx_OpenFG::RealFps() : 0.f;\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_MENU222.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of the 2.1.22 menu correction " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


# Reviewed camera metadata, Nvngx output formats and queue ownership.
# Each inverse edit is constrained to its exact pre- and post-image.
REVIEW_COMPAT222 = {
    "OptiScaler/OptiScaler.vcxproj": (
        "d6162ca01c4ce3f94fa8cebb79f33e7f8cf7fe18", "13cdfe2d8c9abdb0c33105424bb8109f7c404ce1", [
        (542, 545, b''),
        (874, 875, b''),
    ]),
    "OptiScaler/OptiScaler.vcxproj.filters": (
        "0cc5748e762b27eb2c9415a7f9e52e5890780e70", "d5d6b58a00a091e5aa4d4fb348e1c6165dadf240", [
        (461, 470, b''),
        (1040, 1042, b''),
        (1112, 1114, b''),
        (1492, 1495, b''),
        (1859, 1861, b''),
        (1904, 1906, b'      <Filter>Header Files</Filter>\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "be55f31a27e1890487dd47f6b4162c85282ac20b", "57bbb1cbbcdfe7fcf8ddbd8ac8104aa5e3937e9b", [
        (142, 143, b'    void Clear()\n    {\n        std::lock_guard lock(mu_);\n        if (queue_)\n        {\n            queue_->Release();\n            queue_ = nullptr;\n        }\n    }\n'),
        (145, 158, b'        std::lock_guard lock(mu_);\n        if (queue_ == q)\n            return;\n        if (q)\n            q->AddRef();\n        if (queue_)\n            queue_->Release();\n        queue_ = q;\n'),
        (168, 177, b'        std::lock_guard lock(mu_);\n        if (!queue_ || !q)\n            return queue_ == q;\n        if (queue_ == q)\n            return true;\n'),
        (179, 180, b'        queue_->QueryInterface(IID_IUnknown, reinterpret_cast<void**>(&id1));\n'),
        (186, 187, b''),
    ]),
    "OptiScaler/dlssnr/amd/AwaitingListTracker.h": (
        "0582ce0c9e0b7a16f305562354f94d9f6413393f", "d19f4e07663d5494caca6c8e481d9c94d7d235ed", [
        (2, 3, b''),
        (13, 20, b'    std::vector<ID3D12GraphicsCommandList*> lists_;\n'),
        (29, 31, b''),
        (53, 57, b'        for (auto* existing : lists_)\n            if (existing == cmd)\n'),
        (58, 59, b''),
        (61, 62, b'        lists_.push_back(cmd);\n'),
        (66, 84, b''),
        (86, 87, b'        for (auto it = lists_.begin(); it != lists_.end();)\n'),
        (88, 89, b'            if (ContainsTargetList(n, c, *it))\n'),
        (90, 95, b'                matched = *it;\n                it = lists_.erase(it);\n            }\n            else\n            {\n                ++it;\n'),
        (109, 111, b'        for (auto* existing : lists_)\n            if (existing == cmd)\n'),
    ]),
    "OptiScaler/framegen/IFGFeature.cpp": (
        "b7c6b2022b7a44dd026ba2218e65ec215fb0fe47", "d37ce53bd48f031fa200c072a6b368c75cf840bd", [
        (1, 2, b''),
        (377, 383, b''),
    ]),
    "OptiScaler/framegen/dlssg/DLSSG_Common.cpp": (
        "90abc88c285e4bd3675e12d31417fcb27bbad931", "83f0a823f50c2fbfce419882661689ea88e42e7b", [
        (1, 2, b''),
        (193, 197, b'        // XMMatrixPerspectiveFovRH will fail if input values are incorrect\n        if (cameraNear > 0.f && std::isfinite(cameraFar) && !XMScalarNearEqual(vFov, 0.0f, 0.00001f) &&\n            !XMScalarNearEqual(_cameraAspectRatio[fIndex], 0.0f, 0.00001f))\n'),
        (198, 214, b"            if (XMScalarNearEqual(cameraNear, cameraFar, 0.00001f))\n                cameraFar++;\n\n            // A reverse-Z projection for inverted depth, like the game's. DLSSG replacements like Nukem's read near\n            // and far back out of it, a regular one loses the far plane to float precision.\n            auto projectionNear = IsInvertedDepth() ? cameraFar : cameraNear;\n            auto projectionFar = IsInvertedDepth() ? cameraNear : cameraFar;\n\n            cameraViewToClip =\n                XMMatrixPerspectiveFovRH(vFov, _cameraAspectRatio[fIndex], projectionNear, projectionFar);\n"),
    ]),
    "OptiScaler/framegen/nvngx/Nvngx_FFX.cpp": (
        "4dab3352a7a12ad6317ba469eeed2770ae2b4522", "ea4c6493a583a06c426b40532c146159169d0698", [
        (1, 2, b''),
        (167, 172, b''),
        (238, 422, b''),
        (430, 431, b'    if (!InParameters || !InOurHandle)\n'),
        (436, 436, b'    ID3D12Resource* backbuffer = nullptr;\n    ID3D12Resource* hudless = nullptr;\n    ID3D12Resource* depth = nullptr;\n    ID3D12Resource* motionVectors = nullptr;\n    ID3D12Resource* output = nullptr;\n\n    InParameters->Get("DLSSG.Backbuffer", &backbuffer);\n    InParameters->Get("DLSSG.HUDLess", &hudless);\n    InParameters->Get("DLSSG.Depth", &depth);\n    InParameters->Get("DLSSG.MVecs", &motionVectors);\n    InParameters->Get("DLSSG.OutputInterpolated", &output);\n\n'),
        (438, 503, b'    auto outputFfx = ffxApiGetResourceDX12(output, FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);\n'),
        (510, 510, b'    float cameraNear {};\n    float cameraFar {};\n    float cameraFovAngleVertical {};\n\n    bool depthPlaneInfinite = false;\n\n'),
        (511, 517, b'\n    auto loadCameraMatrix = [&]()\n'),
        (518, 523, b'        return false;\n\n        uint32_t isOrthographicProjection = 0;\n        InParameters->Get("DLSSG.OrthoProjection", &isOrthographicProjection);\n\n        if (isOrthographicProjection)\n            return false;\n\n        float (*cameraViewToClip)[4] = nullptr;\n        InParameters->Get("DLSSG.CameraViewToClip", reinterpret_cast<void**>(&cameraViewToClip));\n\n        if (!cameraViewToClip)\n            return false;\n\n        float projMatrix[4][4];\n        memcpy(projMatrix, cameraViewToClip, sizeof(projMatrix));\n\n        // BUG: Various RTX Remix-based games pass in an identity matrix which is completely useless. No\n        // idea why.\n        const bool isEmptyOrIdentityMatrix = [&]()\n        {\n            float m[4][4] = {};\n            if (memcmp(projMatrix, m, sizeof(m)) == 0)\n                return true;\n\n            m[0][0] = m[1][1] = m[2][2] = m[3][3] = 1.0f;\n            return memcmp(projMatrix, m, sizeof(m)) == 0;\n        }();\n\n        if (isEmptyOrIdentityMatrix)\n            return false;\n\n        // a 0 0 0\n        // 0 b 0 0\n        // 0 0 c e\n        // 0 0 d 0\n        const double b = projMatrix[1][1];\n        const double c = projMatrix[2][2];\n        const double d = projMatrix[3][2];\n        const double e = projMatrix[2][3];\n\n        if (e < 0.0)\n        {\n            cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (d / c));\n            cameraFar = static_cast<float>(d / (c + 1.0));\n        }\n        else\n        {\n            cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (-d / c));\n            cameraFar = static_cast<float>(-d / (c - 1.0));\n        }\n\n        if (depthInverted)\n            std::swap(cameraNear, cameraFar);\n\n        cameraFovAngleVertical = static_cast<float>(2.0 * std::atan(1.0 / b));\n        return true;\n    };\n\n    if (!loadCameraMatrix())\n    {\n        // Some games pass in CameraFOV as degrees. Some games pass in CameraFOV as radians. Which is\n        // correct? Who knows. I sure as hell don\'t.\n        InParameters->Get("DLSSG.CameraFOV", &cameraFovAngleVertical);\n\n        // BUG: RTX Remix-based games pass in a FOV of 0. This is a kludge.\n        if (cameraFovAngleVertical == 0.0f)\n            cameraFovAngleVertical = 90.0f;\n\n        if (cameraFovAngleVertical > 10.0f)\n            cameraFovAngleVertical *= std::numbers::pi_v<float> / 180.0f;\n\n        InParameters->Get("DLSSG.CameraNear", &cameraNear);\n        InParameters->Get("DLSSG.CameraFar", &cameraFar);\n'),
        (524, 525, b"\n    if (cameraNear != 0.0f && cameraFar == 0.0f)\n    {\n        // A CameraFar value of zero indicates an infinite far plane. Due to a bug in FSR's\n        // setupDeviceDepthToViewSpaceDepthParams function, CameraFar must always be greater than\n        // CameraNear when in use.\n        depthPlaneInfinite = true;\n        cameraFar = cameraNear + 1.0f;\n    }\n"),
        (530, 551, b'    auto backbufferFormatFfx = ffxApiGetSurfaceFormatDX12(backbuffer->GetDesc().Format);\n    uint32_t hudlessFormatFfx = 0;\n    static auto expectedHudlessFormatFfx = backbufferFormatFfx;\n    if (hudless)\n'),
        (552, 618, b'        hudlessFormatFfx = ffxApiGetSurfaceFormatDX12(hudless->GetDesc().Format);\n'),
        (620, 621, b'    if (expectedHudlessFormatFfx != hudlessFormatFfx)\n'),
        (622, 625, b'        State::Instance().fgChanged = true;\n        expectedHudlessFormatFfx = hudlessFormatFfx;\n        LOG_DEBUG("Hudless format different than expected, reiniting to adjust");\n'),
        (627, 629, b'    const bool outputMismatch = outputFfx.description.width != InOurHandle->swapchainWidth ||\n                                outputFfx.description.height != InOurHandle->swapchainHeight;\n'),
        (630, 701, b'    if (State::Instance().fgChanged || outputMismatch)\n'),
        (702, 710, b''),
        (712, 712, b'\n    if ((State::Instance().fgChanged || outputMismatch) && InOurHandle->fgContext && InOurHandle->fgContext->ctx)\n    {\n        if (outputMismatch)\n        {\n            InOurHandle->swapchainWidth = outputFfx.description.width;\n            InOurHandle->swapchainHeight = outputFfx.description.height;\n        }\n\n        Util::DelayedDestroy(std::move(InOurHandle->fgContext));\n    }\n'),
        (720, 721, b''),
        (741, 742, b'        createFg.maxRenderSize = { outputFfx.description.width, outputFfx.description.height };\n\n        // TODO: consider grabbing that in some other way, maybe depth and reinit if higher than what we set\n        // createFg.maxRenderSize = { fgConstants.displayWidth, fgConstants.displayHeight };\n'),
        (753, 754, b'        if (uint32_t mvsJittered = 0;\n            InParameters->Get("DLSSG.MvecJittered", &mvsJittered) == NVSDK_NGX_Result_Success && mvsJittered)\n        {\n'),
        (755, 755, b'        }\n'),
        (756, 757, b'        uint32_t mvsWidth = 0;\n        InParameters->Get("DLSSG.MVecsSubrectWidth", &mvsWidth);\n\n        uint32_t mvsHeight = 0;\n        InParameters->Get("DLSSG.MVecsSubrectHeight", &mvsHeight);\n\n        if (mvsWidth == InOurHandle->swapchainWidth && mvsHeight == InOurHandle->swapchainHeight)\n        {\n'),
        (758, 758, b'        }\n'),
        (768, 769, b'        createFg.backBufferFormat = ffxApiGetSurfaceFormatDX12(backbuffer->GetDesc().Format);\n'),
        (783, 791, b'            // Currently 0 is non-ML FG and 1 is ML FG\n            if (Config::Instance()->FfxFGIndex.value_or_default() < 0 ||\n                Config::Instance()->FfxFGIndex.value_or_default() >= State::Instance().ffxFGVersionIds.size())\n'),
        (792, 794, b''),
        (797, 798, b'            override.versionId = State::Instance().ffxFGVersionIds[Config::Instance()->FfxFGIndex.value_or_default()];\n'),
        (802, 803, b'                State::Instance().ffxFGVersionNames[Config::Instance()->FfxFGIndex.value_or_default()]);\n'),
        (809, 810, b''),
        (812, 813, b''),
        (838, 841, b'    if (InParameters->Get("DLSSG.BackbufferSubrectBaseX", &configureDesc.generationRect.left) !=\n            NVSDK_NGX_Result_Success ||\n        InParameters->Get("DLSSG.BackbufferSubrectBaseY", &configureDesc.generationRect.top) !=\n            NVSDK_NGX_Result_Success ||\n        InParameters->Get("DLSSG.BackbufferSubrectWidth", &configureDesc.generationRect.width) !=\n            NVSDK_NGX_Result_Success ||\n        InParameters->Get("DLSSG.BackbufferSubrectHeight", &configureDesc.generationRect.height) !=\n            NVSDK_NGX_Result_Success)\n    {\n        // Fallback\n        configureDesc.generationRect = { 0, 0, (int) InOurHandle->swapchainWidth, (int) InOurHandle->swapchainHeight };\n    }\n\n    if (hudless)\n        configureDesc.HUDLessColor = ffxApiGetResourceDX12(hudless, FFX_API_RESOURCE_STATE_COPY_DEST);\n'),
        (846, 847, b''),
        (888, 889, b'    // Assumes that we never get dilated depth\n    InParameters->Get("DLSSG.DepthSubrectWidth", &dispatchPrepareDesc.renderSize.width);\n    InParameters->Get("DLSSG.DepthSubrectHeight", &dispatchPrepareDesc.renderSize.height);\n'),
        (893, 894, b'    InParameters->Get("DLSSG.MvecScaleX", &dispatchPrepareDesc.motionVectorScale.x);\n    InParameters->Get("DLSSG.MvecScaleY", &dispatchPrepareDesc.motionVectorScale.y);\n'),
        (898, 901, b'    dispatchPrepareDesc.cameraNear = cameraNear;\n    dispatchPrepareDesc.cameraFar = cameraFar;\n    dispatchPrepareDesc.cameraFovAngleVertical = cameraFovAngleVertical;\n'),
        (902, 904, b'    dispatchPrepareDesc.motionVectors = ffxApiGetResourceDX12(motionVectors, FFX_API_RESOURCE_STATE_COPY_DEST);\n    dispatchPrepareDesc.depth = ffxApiGetResourceDX12(depth, FFX_API_RESOURCE_STATE_COPY_DEST);\n'),
        (909, 910, b''),
        (938, 940, b'    dispatchDesc.presentColor = ffxApiGetResourceDX12(backbuffer, FFX_API_RESOURCE_STATE_COMPUTE_READ);\n    dispatchDesc.reset = reset;\n\n'),
        (943, 944, b'\n'),
        (947, 947, b'        // return NVSDK_NGX_Result_Fail;\n    }\n\n    ID3D12Resource* outputReal = nullptr;\n    InParameters->Get("DLSSG.OutputReal", &outputReal);\n    auto outputRealFfx = ffxApiGetResourceDX12(outputReal, FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);\n\n    // Copy backbuffer to output real\n    if (outputReal)\n    {\n        // Only fake frames gets the debug view, copy the fake frame to output to prevent flickering\n        if (configureDesc.flags & FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_VIEW)\n            CopyTexture(InCmdList, &outputRealFfx, &dispatchDesc.outputs[0]);\n        else\n            CopyTexture(InCmdList, &outputRealFfx, &dispatchDesc.presentColor);\n\n        if (retCode != FFX_API_RETURN_OK)\n        {\n            CopyTexture(InCmdList, &dispatchDesc.outputs[0], &dispatchDesc.presentColor);\n        }\n    }\n\n    if (retCode != FFX_API_RETURN_OK)\n    {\n        // LOG_ERROR("Failed to dispatch[2] FFX");\n'),
    ]),
    "OptiScaler/framegen/nvngx/Nvngx_FFX.h": (
        "f5978c082a1073a6048530398b533fc02943dfa8", "aefafe5b55d15385a009a8ee66638f1301a7f5cc", [
        (5, 18, b''),
        (45, 60, b''),
    ]),
    "OptiScaler/hooks/Streamline_Hooks.cpp": (
        "23b967d9ef99cdafde93e7ea87fc9836c8138584", "314238cf6ffa519982f705a8346080fea3fbc8b4", [
        (1075, 1075, b'\n    State::Instance().slFGInputs.reportEngineType(localPref.engine);\n'),
    ]),
    "OptiScaler/inputs/FG/Streamline_Inputs.cpp": (
        "1035b592068f1bbf451454d49b80d0d805587bb3", "5ad8b9d19f68165d0855e9556b7111ceccabfba2", [
        (1, 2, b''),
        (133, 135, b"        // XeFG can dispatch an earlier slot. The recovered camera below carries\n        // its far plane in that slot, never in the previous token's global flag.\n"),
        (136, 140, b'        if (!xeCamera && infiniteDepth)\n'),
        (193, 195, b'        // Nukem\'s function, licensed under GPLv3\n        auto loadCameraMatrix = [&]()\n        {\n            if (data.orthographicProjection)\n                return false;\n\n            float projMatrix[4][4];\n            memcpy(projMatrix, (void*) &data.cameraViewToClip, sizeof(projMatrix));\n\n            // BUG: Various RTX Remix-based games pass in an identity matrix which is completely useless. No\n            // idea why.\n            const bool isEmptyOrIdentityMatrix = [&]()\n            {\n                float m[4][4] = {};\n                if (memcmp(projMatrix, m, sizeof(m)) == 0)\n                    return true;\n\n                m[0][0] = m[1][1] = m[2][2] = m[3][3] = 1.0f;\n                return memcmp(projMatrix, m, sizeof(m)) == 0;\n            }();\n\n            if (isEmptyOrIdentityMatrix)\n                return false;\n\n            // a 0 0 0\n            // 0 b 0 0\n            // 0 0 c e\n            // 0 0 d 0\n            const double b = projMatrix[1][1];\n            const double c = projMatrix[2][2];\n            const double d = projMatrix[3][2];\n            const double e = projMatrix[2][3];\n\n            if (e < 0.0)\n            {\n                data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (d / c));\n                data.cameraFar = static_cast<float>(d / (c + 1.0));\n            }\n            else\n            {\n                data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (-d / c));\n                data.cameraFar = static_cast<float>(-d / (c - 1.0));\n            }\n\n            if (data.depthInverted)\n                std::swap(data.cameraNear, data.cameraFar);\n\n            data.cameraFOV = static_cast<float>(2.0 * std::atan(1.0 / b));\n            return true;\n        };\n\n        static bool dontRecalc = false;\n\n        LOG_TRACE("Camera from SL pre recalc near: {}, far: {}", data.cameraNear, data.cameraFar);\n\n        // UE seems to not be passing the correct cameraViewToClip\n        // and we can\'t use it to calculate cameraNear and cameraFar.\n        if (engineType != sl::EngineType::eUnreal && !dontRecalc)\n            loadCameraMatrix();\n\n        // Workaround for more games with broken cameraViewToClip\n        if (!dontRecalc && (data.cameraNear < 0.0f || data.cameraFar < 0.0f))\n            dontRecalc = true;\n\n        infiniteDepth = false;\n        if (data.cameraNear != 0.0f && data.cameraFar == 0.0f)\n        {\n            // A CameraFar value of zero indicates an infinite far plane. Due to a bug in FSR\'s\n            // setupDeviceDepthToViewSpaceDepthParams function, CameraFar must always be greater than\n            // CameraNear when in use.\n\n            infiniteDepth = !xeCamera;\n            data.cameraFar = xeCamera ? std::numeric_limits<float>::infinity() : data.cameraNear + 1.0f;\n        }\n\n        fgOutput->SetCameraValues(data.cameraNear, data.cameraFar, data.cameraFOV, data.cameraAspectRatio, 0.0f);\n\n'),
    ]),
    "OptiScaler/inputs/FG/Streamline_Inputs.h": (
        "3a0cd0011c66eb525fa9257e1dc4be5bc57b4966", "d003da0cd199c21ae4cf31b3f57061f1990461e3", [
        (12, 12, b'    bool infiniteDepth = false;\n    sl::EngineType engineType = sl::EngineType::eCount;\n'),
        (38, 38, b'    void reportEngineType(sl::EngineType type) { engineType = type; };\n'),
    ]),
    "OptiScaler/inputs/FG/Streamline_Inputs_Sl1_Dx12.cpp": (
        "5f078f8d59cc77fc440b3db74889932b2d87e237", "8cca5c8303f6386ad7d08bee4a1435e5f8dba48c", [
        (1, 2, b''),
        (114, 121, b'    if (infiniteDepth)\n'),
        (160, 162, b'    auto loadCameraMatrix = [&]()\n    {\n        if (IsTrue(data.orthographicProjection))\n            return false;\n\n        float projMatrix[4][4];\n        memcpy(projMatrix, &data.cameraViewToClip, sizeof(projMatrix));\n\n        const bool isEmptyOrIdentityMatrix = [&]()\n        {\n            float m[4][4] = {};\n            if (memcmp(projMatrix, m, sizeof(m)) == 0)\n                return true;\n\n            m[0][0] = m[1][1] = m[2][2] = m[3][3] = 1.0f;\n            return memcmp(projMatrix, m, sizeof(m)) == 0;\n        }();\n\n        if (isEmptyOrIdentityMatrix)\n            return false;\n\n        const double b = projMatrix[1][1];\n        const double c = projMatrix[2][2];\n        const double d = projMatrix[3][2];\n        const double e = projMatrix[2][3];\n\n        if (e < 0.0)\n        {\n            data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (d / c));\n            data.cameraFar = static_cast<float>(d / (c + 1.0));\n        }\n        else\n        {\n            data.cameraNear = static_cast<float>((c == 0.0) ? 0.0 : (-d / c));\n            data.cameraFar = static_cast<float>(-d / (c - 1.0));\n        }\n\n        if (IsTrue(data.depthInverted))\n            std::swap(data.cameraNear, data.cameraFar);\n\n        data.cameraFOV = static_cast<float>(2.0 * std::atan(1.0 / b));\n        return true;\n    };\n\n    static bool dontRecalc = false;\n\n    LOG_TRACE("SL1 Camera from SL pre recalc near: {}, far: {}, frameIndex: {}, id: {}", data.cameraNear,\n              data.cameraFar, frameIndex, id);\n\n    if (!dontRecalc)\n        loadCameraMatrix();\n\n    if (!dontRecalc && (data.cameraNear < 0.0f || data.cameraFar < 0.0f))\n        dontRecalc = true;\n\n    infiniteDepth = false;\n    if (data.cameraNear != 0.0f && data.cameraFar == 0.0f)\n    {\n        infiniteDepth = true;\n        data.cameraFar = data.cameraNear + 1.0f;\n    }\n\n    fgOutput->SetCameraValues(data.cameraNear, data.cameraFar, data.cameraFOV, data.cameraAspectRatio, 0.0f);\n'),
    ]),
    "OptiScaler/inputs/FG/Streamline_Inputs_Sl1_Dx12.h": (
        "cbd34ea40dff4eb3de610fb144543e15e0d2bd3b", "cf1a52c689e18b382da5e969ed127dabfcb6cdf4", [
        (23, 23, b'    bool infiniteDepth = false;\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_COMPAT222.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of compatibility edit " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# Boiling shared FP32 tiles and internal descriptor lifetime.
# Each inverse edit is constrained to its exact pre- and post-image.
REVIEW_BOIL222 = {
    "OptiScaler/dlssnr/amd/BoilFilter.h": (
        "a8bcdce886e0232247d09865b90a7486009fdddd", "09255be251be4aee42dbada4b2c15e03d9cc7f7b", [
        (5, 7, b'// The shader is unchanged. The host validates inputs, tracks actual submissions and allocates on demand.\n'),
        (15, 16, b''),
        (64, 70, b'[numthreads(8,8,1)]void Filter(uint3 id:SV_DispatchThreadID){\n'),
        (71, 89, b''),
        (90, 92, b' float4 o=result.Load(int3(id.xy,0));\n if(id.x>=w||id.y>=h){output[id.xy]=o;return;}\n int2 p=int2(id.xy);float3 e=curIn.Load(int3(p,0)).rgb,eo=E(o.rgb),r=eo-e;float2 x=Last(id.xy);float keep=0;\n'),
        (95, 96, b'   float2 d=change.Load(int3(Clamp(p+int2(i,j)),0));float g=exp(-.173*float(i*i+j*j));\n'),
        (99, 103, b'  for(int b=-1;b<=1;++b)for(int a=-1;a<=1;++a){int2 q=Clamp(p+int2(a,b));\n   float3 v=E(result.Load(int3(q,0)).rgb);lo=min(lo,v);hi=max(hi,v);\n   float y=dot(curIn.Load(int3(q,0)).rgb,luma);ilo=min(ilo,y);ihi=max(ihi,y);}\n'),
        (132, 136, b''),
        (426, 427, b''),
        (516, 519, b'        for (int t : { LastIn, LastEdit, NextIn, Change })\n            srv(textures[t].Get(), TextureFormat(t));\n        for (int t : { Output, NextEdit, NextIn, Change })\n'),
        (520, 522, b''),
        (523, 523, b'            u.Format = TextureFormat(t);\n'),
        (524, 531, b'            device->CreateUnorderedAccessView(textures[t].Get(), nullptr, &u, cpu);\n            cpu.ptr += stride;\n'),
        (556, 565, b'        for (int t : { NextIn, Change })\n            Barrier(c, textures[t].Get(), read, write);\n'),
        (567, 570, b'        for (int t : { NextIn, Change })\n            Barrier(c, textures[t].Get(), write, read);\n        for (int t : { Output, NextEdit })\n            Barrier(c, textures[t].Get(), read, write);\n'),
        (572, 575, b'        for (int t : { Output, NextEdit })\n            Barrier(c, textures[t].Get(), write, read);\n'),
        (577, 578, b''),
    ]),
}
for file, (before, after, edits) in REVIEW_BOIL222.items():
    if file in REVIEW and before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of Boiling edit " + file)
    REVIEW[file] = (REVIEW[file][0] if file in REVIEW else before, after, edits)


# Drain wait error reporting only. Retain the reviewed 2.1.22 source as the exact parent.
REVIEW_DRAIN223 = {
    "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp": (
        "9c981b58cdada324b070ba94aa99feeeff47ad66", "d09b5a0375d89ecc8077d8aac8b1bdf88e8c7a1c", [
        (2802, 2803, b'    HRESULT DrainD3D12(ID3D12CommandQueue* q)\n'),
        (2817, 2829, b'        if (SUCCEEDED(hr) && WaitForSingleObject(ev, atExit ? kDrainWaitMs : 30000) != WAIT_OBJECT_0)\n            hr = HRESULT_FROM_WIN32(ERROR_TIMEOUT);\n'),
        (2838, 2839, b''),
        (2873, 2874, b'            if (const HRESULT hr = DrainD3D12(q); FAILED(hr))\n'),
        (2933, 2935, b'            throw NrError(hr == HRESULT_FROM_WIN32(ERROR_TIMEOUT) ? NrError::DeviceLost : KindOf(hr), text, VK_SUCCESS,\n                          hr);\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_DRAIN223.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent of drain edit " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


REVIEW_STATUS223 = {
    "OptiScaler/menu/Effective222.h": (
        "c4757d6c9678be15ccf8559f612f742c9e2e4c74", "5f37d72b4df825dd004a4d7a749d0244c10df9ec", [
        (174, 175, b'        if (!silver) reasons |= NoSilver;\n'),
        (183, 184, b'        if ((reasons & NoSilver) || (confirmed && !n.optimized)) warn(T("#503 requires Silver Optimized.",u8"#503 i\xc3\xa7in Silver Optimized gerekir."));\n'),
        (192, 193, b'        if (reasons == Pending) warn(T("#503 waiting for a verified frame.",u8"#503 do\xc4\x9frulanm\xc4\xb1\xc5\x9f kare bekliyor."));\n'),
        (194, 195, b'        if (!reasons) warn(f.combined ? "#503 + Boiling" : "#503");\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_STATUS223.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent in REVIEW_STATUS223 for " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


REVIEW_ADVICE223 = {
    "OptiScaler/menu/Effective222.h": (
        "5f37d72b4df825dd004a4d7a749d0244c10df9ec", "64578916a33119102be194fca89feed1fc34272e", [
        (2, 3, b''),
        (222, 223, b''),
    ]),
}
for file, (before, after, edits) in REVIEW_ADVICE223.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent in REVIEW_ADVICE223 for " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


REVIEW_TRIAL223 = {
    "OptiScaler/dlssnr/backend/MochizukiBackend.cpp": (
        "e767ad30faa6223fa304e292dd68edeaace9a296", "2c819699eb06b9583c142b9d2e3d0d5bfb52fa77", [
        (272, 274, b'                info.pass_path, info.network, info.build_stage, info.building != 0, info.failed != 0 });\n'),
    ]),
    "OptiScaler/dlssnr/amd/AmdBridge.cpp": (
        "57bbb1cbbcdfe7fcf8ddbd8ac8104aa5e3937e9b", "017437f769d3f9fa9a756568cf6fd30875866792", [
        (1470, 1474, b''),
    ]),
    "OptiScaler/menu/menu_common.cpp": (
        "4a122b17383c05fcb2c7eed18494c7ccb9d861bb", "41778f6eef0e707a887ea9059fa90a38eabf5eb8", [
        (11902, 11903, b'        Effective222::Draw(*ctx.config, ctx.state, basic);\n'),
    ]),
    "OptiScaler/dlssnr/amd/PresentExperimental.h": (
        "fd9f8ad97760a55e5962fcc32831d0695cb59b1f", "d6c1681ef6308cbee490067c86d288b2fe591413", [
        (1864, 1865, b'                                        statusTicket, in.width, in.height, unsigned(DlssNr::Status222::Path::Present), proof.input);\n'),
        (1877, 1879, b''),
    ]),
    "OptiScaler/dlssnr/Status222.h": (
        "e501f1fb3be49200b05c4a5419c3ac95068bcdb5", "7224601c558668374ac4206a6dacd43356ac8970", [
        (40, 42, b''),
        (53, 55, b''),
    ]),
    "OptiScaler/menu/BenchmarkPanel222.h": (
        "8832c05227a321d4cc04e5f2f0d790219086dc45", "dcbc662fef925bb307c6a0c9b9ded60d17ac1c82", [
        (16, 17, b''),
        (57, 59, b'                worker.summary = Text(worker.samples.Summarize());\n'),
        (106, 113, b'    Tick launched = 0;\n'),
        (153, 154, b''),
        (204, 205, b'                phase = Phase::Armed;\n'),
    ]),
    "OptiScaler/menu/Effective222.h": (
        "64578916a33119102be194fca89feed1fc34272e", "9a28b37d987cb7d8b0b7ca63efc46d897a1308d5", [
        (102, 103, b'inline void Draw(Config& c, State& state, bool basic)\n'),
        (222, 223, b'    GameAdvice::Panel(c, state, v, now, Turkish());\n'),
    ]),
    "OptiScaler/misc/Benchmark222.h": (
        "c371425ca1779a32de4fd239ce979ccf1670e35b", "93169d1cdd18f8af1e7bace99ac283e3ee4d62a0", [
        (50, 52, b''),
        (174, 175, b'               unsigned w, unsigned h, unsigned route, Ticket input) noexcept\n'),
        (191, 196, b''),
        (198, 199, b'                r.changed |= epoch != generationId || width != w || height != h || path != route;\n'),
        (323, 324, b'                        unsigned width, unsigned height, unsigned path, Ticket input) noexcept\n'),
        (326, 327, b'        meter.Model(id, Now(), valid, delayed, epoch, width, height, path, input);\n'),
    ]),
}
for file, (before, after, edits) in REVIEW_TRIAL223.items():
    if before != REVIEW[file][1]:
        raise ValueError("Unexpected parent in REVIEW_TRIAL223 for " + file)
    REVIEW[file] = (REVIEW[file][0], after, edits)


def reverse(path, data):
    for layer in (REVIEW_TRIAL223, REVIEW_ADVICE223, REVIEW_STATUS223, REVIEW_DRAIN223, REVIEW_BOIL222, REVIEW_COMPAT222, REVIEW_MENU222, REVIEW_AUDIT222, REVIEW_FIXES222, REVIEW_222, REVIEW_221, REVIEW_220_FAST, REVIEW_220_TEST3, REVIEW_220_TEST2, REVIEW_220_CONTROL, REVIEW_220, REVIEW_219_RDNA4, REVIEW_219_TIP, REVIEW_219_NR_MENU, REVIEW_219_ONR, REVIEW_219, REVIEW_218_SADE, REVIEW_EDGE_LINE, REVIEW_SADE_VERSIONS, REVIEW_OPENNR081, REVIEW_RENK, REVIEW_REPAIR, REVIEW_RELEASE, REVIEW_SADE, REVIEW_EXTRAPOLATION, FINAL_217, EARLY_217):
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
