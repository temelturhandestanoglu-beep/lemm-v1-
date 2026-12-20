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
        "7af7fcc2fb4b9b9760f9def82447cf765e517f29", "e64eebb2c72f77a815f6db59a44f5ab0799ed307", (
            (3, 4, b''),
            (1599, 1601, b''),
            (1689, 1692, b''),
            (1698, 1705, b''),
            (2345, 2348, b''),
            (2349, 2350, b''),
        )),
    "OptiScaler/dlssnr/FrameEvents213.h": (
        "0c29a22607d4f90d41d34209d3fda947cdba2ccd", "0d63ad7d573a7dee4fa322de0a93bf8166748d81", (
            (22, 49, b''),
            (55, 58, b''),
            (64, 65, b''),
            (76, 80, b''),
            (100, 102, b''),
            (158, 175, b''),
            (182, 186, b''),
            (188, 190, b'        if (old->owner == owner && old->id == id && stamp >= old->stamp && stamp - old->stamp < 250000)\n'),
            (194, 196, b'        if (old->owner != owner || old->id >= id)\n'),
            (198, 203, b''),
            (204, 214, b''),
            (224, 225, b'        if (e.owner != owner)\n'),
            (250, 272, b''),
            (277, 279, b'        if (e && !e->fg && stamp >= e->stamp && stamp - e->stamp < 250000)\n'),
            (280, 281, b'            tracks[path].slots[tag % Delay].source = current;\n'),
            (345, 347, b'                 "gpu_slot_us={} xefg_submit_offset_us={} dropped_total={} nr_calls=all",\n'),
            (349, 350, b'                 e.gpu, e.fg, drops.load(std::memory_order_relaxed));\n'),
        )),
}


def oid(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def reverse(path, data):
    if path not in REVIEW:
        return data
    before, reviewed, spans = REVIEW[path]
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
        raise ValueError("Reverse patch did not restore 07107a5 " + path)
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
