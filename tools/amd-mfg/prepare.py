"""Build the MIT-tagged DX12 frame generator, with a private, pinned RDNA4-only core."""
import hashlib
import subprocess
import sys
from pathlib import Path

REV = "795c5c85e5bbc1c87328dd7a438d011c8e6ba51e"
CORE = "e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6"
def adapt(src):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(src), *args])
    if git("rev-parse", "HEAD").decode().strip() != REV or git("status", "--porcelain").strip():
        raise ValueError("Expected a clean NoExcuse-FG v1.5.5.1 checkout")
    if b"MIT License" not in git("show", "HEAD:LICENSE"):
        raise ValueError("Missing original licence")
    cpp = src/"src"/"wrapper.cpp"
    c = cpp.read_text(encoding="utf-8")
    if hashlib.sha256(c.encode()).hexdigest() != "b7fa8ba8ec5f4bbfd2846d4b1d873e9407c9f0ea62967102ea045b2982afabeb":
        raise ValueError("Unreviewed wrapper")
    # Do not modify hardware or OS eligibility. Avoid a second input hook on the
    # game's FFX DLL. No cache lookup, system fallback or unverified core.
    c = c[:c.index("        // In Monolithic mode",c.index("mfg::initEngine"))] + r'''
        wchar_t base[32768] = {};
        DWORD count = GetModuleFileNameW(g_selfMod, base, 32768);
        if (!count || count >= 32768) return;
        std::wstring core(base, count);
        auto sep = core.find_last_of(L"\\/");
        if (sep == std::wstring::npos) return;
        core.resize(sep + 1);
        core += L"LemmyFsr402.dll";
        HANDLE locked = CreateFileW(core.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                                    FILE_ATTRIBUTE_NORMAL, nullptr);
        if (locked == INVALID_HANDLE_VALUE) return;
        char digest[65] = {};
        if (computeFileSha256Hex(core, digest) && !_stricmp(digest, kExpectedOrigSha256))
            g_origDll = LoadLibraryExW(core.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
        CloseHandle(locked);
        if (!g_origDll) {
            logMsg("[Lemmylevni] AMD MLFG 4.0.2 missing or SHA-256 mismatch\n");
            return;
        }
        g_isFsr402Core = true;
        if (!mfg::installAmdPacerHook(g_origDll)) {
            logMsg("[Lemmylevni] AMD MLFG pacing unavailable\n");
            return;
        }

''' + c[c.index("        g_origCreateContext  = (PFN_ffxCreateContext)"):]
    c = c.replace("computeFileSha256Hex(const std::string&", "computeFileSha256Hex(const std::wstring&")
    c = c.replace("HANDLE hFile = CreateFileA(filePath.c_str(),", "HANDLE hFile = CreateFileW(filePath.c_str(),")
    c = c.replace('LoadLibraryA("bcrypt.dll")', 'LoadLibraryExW(L"bcrypt.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32)')
    c = c.replace("int vmode = mfg::VRR_AUTO;", "int vmode = mfg::VRR_OFF;")
    c = c.replace('g_cfgForceRdna2        = readBoolEnvOrIni("MLFG_FORCE_RDNA2",   iniPath.c_str(), "ForceRDNA2",        false);',
                  'g_cfgForceRdna2 = false;')
    c = c.replace('mfg::OverlaySettings initOverlayCfg{};', '''g_cfgNeuralScale = 0; // native resolution, no emulation
        g_cfgRdna2Int8 = 0;
        mfg::OverlaySettings initOverlayCfg{};''')
    # Every FG request must keep its explicit ML provider. Never retry with another version.
    start = c.index("{", c.index("static ffxReturnCode_t callOrigCreateContextUpgrade("))
    c = c[:start+1] + "\n    return g_origCreateContext(context, desc, memCb);" + c[c.index("\n}", start):]
    c = c[:c.index("    const bool isExplicit316 =")] + "    if (reqVer != 0xF600000001000002ULL) return 4;\n" + c[c.index("    std::lock_guard<std::mutex> lk(g_hookMtx);", c.index("    const bool isExplicit316 =")):]
    c = c.replace("    g_gpuPath = detectGpuPath(dev);", "    g_gpuPath = detectGpuPath(dev);\n    if (g_gpuPath != GpuPath::RDNA4_NATIVE) return 4;")
    c += '''
extern "C" __declspec(dllexport) unsigned LemmyAmdMultiplier22() {
    return static_cast<unsigned>(mfg::g_mfg.submittedBatch22.load(std::memory_order_acquire));
}
extern "C" __declspec(dllexport) unsigned LemmyAmdReady22() {
    ensureLoaded();
    return g_isFsr402Core && g_origCreateContext && g_origDestroyContext && g_origConfigure &&
           g_origQuery && g_origDispatch ? 22u : 0u;
}
'''
    if "0x1060B0" in c or "CreateFileW(filePath.c_str()" not in c or CORE.upper() not in c:
        raise ValueError("Unexpected loader edit")
    cpp.write_bytes(c.encode())
    patch = Path(__file__).resolve().with_name("queue.patch")
    if not patch.is_file():
        raise FileNotFoundError(patch)
    subprocess.run(["git", "-C", str(src), "apply", "--whitespace=nowarn", "-"],
                   input=patch.read_bytes().replace(b"\r\n", b"\n"), check=True)

    # Publish the batch accepted by the FIFO, not the requested maximum.
    header = src / "src" / "mfg_swapchain.h"
    code = header.read_text(encoding="utf-8")
    # Publish a generation only after the provider accepted the batch. Failed
    # dispatches must still allow the subsequent real-only present to be queued.
    publish = "    g_mfg.dispatchedFrameSeq.fetch_add(1, std::memory_order_acq_rel);"
    if code.count(publish) != 2:
        raise ValueError("Unexpected dispatch counters")
    code = code.replace(publish + "\n", "")
    for anchor, addition in (
        ("    std::atomic<int> multiplier{2};", "    std::atomic<int> submittedBatch22{2};"),
        ("    if (enabled && !prev) {", "        g_mfg.submittedBatch22.store(2, std::memory_order_release);"),
        ("        g_mfg.presentQueueFifo.push_back({false, m, -1, 0});",
         "        g_mfg.submittedBatch22.store(m, std::memory_order_release);\n    " + publish),
        ("    g_mfg.presentQueueFifo.push_back({false, 2, -1, 0});",
         "    g_mfg.submittedBatch22.store(2, std::memory_order_release);\n" + publish),
        ("        g_mfg.presentQueueFifo.push_back({false, 1, -1, 0});",
         "        g_mfg.submittedBatch22.store(1, std::memory_order_release);"),
    ):
        if code.count(anchor) != 1:
            raise ValueError("Batch marker not unique: " + anchor)
        code = code.replace(anchor, anchor + "\n" + addition)
    header.write_bytes(code.encode())


if __name__ == "__main__":
    adapt(Path(sys.argv[1]).resolve())
