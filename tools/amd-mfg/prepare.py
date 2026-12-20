"""Build the MIT-tagged DX12 frame generator, with a private, pinned RDNA4-only core."""
import hashlib
import subprocess
import sys
from pathlib import Path

REV = "795c5c85e5bbc1c87328dd7a438d011c8e6ba51e"
CORE = "e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6"


def without_overlay(src, code):
    # Keep only the original texture copies. No native overlay, keyboard sampler,
    # F7 shortcut, badge, diagnostic popup or injected test settings.
    def omit(source, first, after):
        at = source.index(first)
        return source[:at] + source[source.index(after, at):]

    code = code.replace('#include "mfg_overlay.h"', '#include "mfg_controls221.h"')
    code = code.replace('OverlaySettings', 'Settings221')
    code = code.replace('std::clamp(cfg.vrrManualHz, 30, 600)', 'std::clamp(cfg.vrrManualHz, 40, 600)')
    code = omit(code, '    // Overlay renderer & comprehensive', '    OverlayRenderer overlay;')
    code = code.replace('    OverlayRenderer overlay;\n', '').replace('    g_mfg.overlay.releaseGpu();\n', '')
    code = code.replace('// Fused non-blocking GPU submission: optionally copies srcTex->bb and/or draws overlay!',
                        '// Copy the generated texture without drawing a second UI.')
    code = code.replace('D3D12_RESOURCE_STATES srcRestState,\n    bool drawOverlay,\n    bool fgActive)',
                        'D3D12_RESOURCE_STATES srcRestState)')
    code = omit(code, '    if (drawOverlay &&', '    submitPresentCmdAsync(slot);')
    code = omit(code, '    // 2. Poll Home / Arrows', '    int curMult = g_mfg.multiplier.load')
    code = code.replace('    int curMult = g_mfg.multiplier.load',
                        '    // OptiScaler 2.2.1 controls, one complete snapshot per Present.\n'
                        '    int curMult = g_mfg.multiplier.load')
    code = omit(code, '    bool toggleBench = false;', '    if (uiChanged) {')
    code = code.replace('    if (uiChanged) {', '''    const unsigned requested = requested221.load(std::memory_order_acquire);
    if (requested && requested != pack221(cfg) && unpack221(requested, cfg)) {''')
    code = omit(code, '    if (toggleBench) {', '    const bool fgOn = g_mfg.fgConfiguredEnabled')
    code = omit(code, '    if (collectLog) {', '    const double vrrMaxOutFps =')
    code = omit(code, '    const uint64_t nowTick = GetTickCount64();\n    const bool fgActive =',
                '    IDXGISwapChain4* sc4 = g_mfg.realSC')
    code = omit(code, '            if (needOverlay) {', '            bb0->Release();')
    code = omit(code, '    // Draw overlay if open', '    LARGE_INTEGER r0{}, r1{};')
    code = code.replace('D3D12_RESOURCE_STATE_COMMON, needOverlay, true);', 'D3D12_RESOURCE_STATE_COMMON);')
    # Only Set221 can queue INI changes. A racing Present must never overwrite a newer request.
    code = omit(code, '    if (!g_mfg.iniPath.empty()) {\n        std::lock_guard<std::mutex> ilk(',
                '    if (g_mfg.log) {\n        const char* vrrStr')
    code = code.replace('saveSettingsToIni(', 'applySettings221(').replace('Settings saved ->', 'Settings applied ->')
    if any(token in code for token in ('g_mfg.overlay', 'needOverlay', 'pollInput(', 'OverlayRenderer',
                                        'drawOverlay', 'mfg_overlay.h', 'toggleBench', 'collectLog')):
        raise ValueError('Unexpected independent UI or key handler')
    if code.count('submitSubFrameBlitAsync(') != 2 or code.count('const unsigned requested = requested221') != 1:
        raise ValueError('Unexpected submission or settings path')
    controls = Path(__file__).resolve().with_name('mfg_controls221.h')
    (src / 'src' / controls.name).write_bytes(controls.read_bytes().replace(b'\r\n', b'\n'))
    script = src / 'scripts' / 'build.ps1'
    build = script.read_text(encoding='utf-8')
    build = build.replace(', "gen_mfg_overlay"', '').replace(', mfg_overlay_shader.h', '')
    build = build.replace(', & Home overlay...', '...')
    build = omit(build, '    Invoke-Checked (Join-Path $ToolsDir "gen_mfg_overlay.exe")', '\n}')
    if 'gen_mfg_overlay' in build or 'mfg_overlay_shader' in build:
        raise ValueError('Overlay shader still requested')
    script.write_bytes(build.replace('\n', '\r\n').encode())
    return code


def checked_blits(code):
    # No extra wait on a free slot. A failed Signal follows ExecuteCommandLists,
    # so that slot has no completion proof until the next verified queue drain.
    def edit(old, new):
        nonlocal code
        if code.count(old) != 1:
            raise ValueError("Unexpected AMD command path: " + old[:64])
        code = code.replace(old, new)

    edit("    return done != UINT64_MAX && done >= target;", """    if (done == UINT64_MAX || done < target) return false;
    for (auto& pending : g_mfg.cmdFenceVal) pending = 0;
    return true;""")
    edit("            g_mfg.cmdList[i]->Close();", """            if (FAILED(g_mfg.cmdList[i]->Close())) {
                g_mfg.cmdList[i]->Release();
                g_mfg.cmdList[i] = nullptr;
                return false;
            }""")
    edit("    if (needed > 0 && g_mfg.fence->GetCompletedValue() < needed) {", """    if (needed == UINT64_MAX) return nullptr;
    UINT64 done = g_mfg.fence->GetCompletedValue();
    if (done == UINT64_MAX) return nullptr;
    if (done < needed) {""")
    edit("""        g_mfg.fence->SetEventOnCompletion(needed, g_mfg.fenceEv);
        WaitForSingleObject(g_mfg.fenceEv, 500);""", """        if (FAILED(g_mfg.fence->SetEventOnCompletion(needed, g_mfg.fenceEv)) ||
            WaitForSingleObject(g_mfg.fenceEv, 500) != WAIT_OBJECT_0) return nullptr;
        done = g_mfg.fence->GetCompletedValue();
        if (done == UINT64_MAX || done < needed) return nullptr;""")
    edit("""    g_mfg.cmdAlloc[outSlot]->Reset();
    g_mfg.cmdList[outSlot]->Reset(g_mfg.cmdAlloc[outSlot], nullptr);""",
         """    if (FAILED(g_mfg.cmdAlloc[outSlot]->Reset())) return nullptr;
    if (FAILED(g_mfg.cmdList[outSlot]->Reset(g_mfg.cmdAlloc[outSlot], nullptr))) {
        g_mfg.cmdList[outSlot]->Release();
        g_mfg.cmdList[outSlot] = nullptr;
        return nullptr;
    }""")
    edit("""static void submitPresentCmdAsync(uint32_t slot) {
    g_mfg.cmdList[slot]->Close();""", """static bool submitPresentCmdAsync(uint32_t slot) {
    if (FAILED(g_mfg.cmdList[slot]->Close())) {
        g_mfg.cmdList[slot]->Release();
        g_mfg.cmdList[slot] = nullptr;
        return false;
    }""")
    edit("""    g_mfg.presentQueue->Signal(g_mfg.fence, fv);
    g_mfg.cmdFenceVal[slot] = fv;""", """    if (FAILED(g_mfg.presentQueue->Signal(g_mfg.fence, fv))) {
        g_mfg.cmdFenceVal[slot] = UINT64_MAX;
        return false;
    }
    g_mfg.cmdFenceVal[slot] = fv;
    return true;""")
    edit("static void submitSubFrameBlitAsync(", "static bool submitSubFrameBlitAsync(")
    edit("    ID3D12GraphicsCommandList* cl = beginPresentCmd(slot);",
         """    if (!srcTex || !bb) return false;
    ID3D12GraphicsCommandList* cl = beginPresentCmd(slot);
    if (!cl) return false;""")
    edit("    submitPresentCmdAsync(slot);", "    return submitPresentCmdAsync(slot);")
    edit("                return SUCCEEDED(hr) &&", "                return hr == S_OK &&")
    edit("""                if (SUCCEEDED(sc4->GetBuffer(idxE, IID_PPV_ARGS(&bbE))) && bbE) {
                    submitSubFrameBlitAsync(bbE, g_mfg.extraRing[ent.ringSlot][e], D3D12_RESOURCE_STATE_COMMON);
                    bbE->Release();""",
         """                if (FAILED(sc4->GetBuffer(idxE, IID_PPV_ARGS(&bbE))) || !bbE) {
                    if (bbE) bbE->Release();
                    break;
                }
                {
                    const bool copied = submitSubFrameBlitAsync(bbE, g_mfg.extraRing[ent.ringSlot][e], D3D12_RESOURCE_STATE_COMMON);
                    bbE->Release();
                    if (!copied || !canContinue()) break;""")
    # Real Present can run inside the proxy and consume its unlabelled
    # real-only frame. Do not leave a duplicate ahead of the next FG pair.
    edit("    std::atomic<int> submittedBatch22{2};", """    std::atomic<int> submittedBatch22{2};
    std::atomic<uint64_t> unmatchedReal221{0};""")
    edit("    HRESULT hr = callOrig();", """    const uint64_t emptyBefore221 = g_mfg.unmatchedReal221.load(std::memory_order_acquire);
    HRESULT hr = callOrig();""")
    edit("""    if (SUCCEEDED(hr) && !frameDispatched) {
        std::lock_guard<std::mutex> qlk(g_mfg.queueMtx);
        while (g_mfg.presentQueueFifo.size() > 8) g_mfg.presentQueueFifo.pop_front();
        g_mfg.presentQueueFifo.push_back({false, 1, -1, 0});
        g_mfg.submittedBatch22.store(1, std::memory_order_release);
    }""", """    if (hr == S_OK && !frameDispatched) {
        std::lock_guard<std::mutex> qlk(g_mfg.queueMtx);
        if (emptyBefore221 == g_mfg.unmatchedReal221.load(std::memory_order_acquire)) {
            while (g_mfg.presentQueueFifo.size() > 8) g_mfg.presentQueueFifo.pop_front();
            g_mfg.presentQueueFifo.push_back({false, 1, -1, 0});
        }
        g_mfg.submittedBatch22.store(1, std::memory_order_release);
    }""")
    edit("""        }
        fifoLeft = g_mfg.presentQueueFifo.size();""", """        } else {
            g_mfg.unmatchedReal221.fetch_add(1, std::memory_order_release);
            ent.mult = 1;
        }
        fifoLeft = g_mfg.presentQueueFifo.size();""")
    return code


def observe_222(src, code):
    """Instrument only admitted presents and AMD generation calls, never the pacing decisions."""
    def edit(old, new, n=1):
        nonlocal code
        if code.count(old) != n:
            raise ValueError("Unexpected AMD telemetry path: " + old[:64])
        code = code.replace(old, new)

    header = Path(__file__).resolve().with_name('mfg_stats222.h')
    (src / 'src' / header.name).write_bytes(header.read_bytes().replace(b'\r\n', b'\n'))
    edit('#include "mfg_controls221.h"', '#include "mfg_controls221.h"\n#include "mfg_stats222.h"')
    edit('    g_mfg.lastProxyExitQpc = p1.QuadPart;',
         '    g_mfg.lastProxyExitQpc = p1.QuadPart;\n    stats222.proxy(hr, p0.QuadPart, p1.QuadPart);')
    edit('    static thread_local bool tls_inRealPresent = false;',
         '    static thread_local bool tls_inRealPresent = false;\n    Stats222::Present observed222(stats222);')
    edit('        return hrP;', '        observed222.result(hrP);\n        return hrP;')
    edit('    const int64_t prevRealQpc = g_mfg.lastRealPresentQpc;',
         '    observed222.begin(ent.isGenerated, ent.mult, ent.extraCnt);\n'
         '    const int64_t prevRealQpc = g_mfg.lastRealPresentQpc;')
    edit('        if (rc == 0) pushFgPair(2, -1, 0);',
         '        if (rc == 0) pushFgPair(2, -1, 0);\n        stats222.dispatch(mult, 2, rc);', 2)
    edit('        else                       pushFgPair(2, -1, 0);\n    }',
         '        else                       pushFgPair(2, -1, 0);\n    }\n'
         '    stats222.dispatch(mult, g_mfg.dispatchedExtra ? effMult : 2, rc);')
    wrapper = src / 'src' / 'wrapper.cpp'
    instrumented = code
    code = wrapper.read_text(encoding='utf-8')
    # Initial FP16 upload may use the unhooked 2x path. Do not double-count the normal MFG branch.
    for indent, condition in (('            ', ' && !g_neuralScaleActive'), ('    ', '')):
        match = indent + 'if (rc == 0 && desc && desc->type == 0x00020003ULL' + condition + ') {'
        edit(match, indent + 'if (desc && desc->type == 0x00020003ULL' + condition + ') {\n'
             + indent + '    mfg::stats222.dispatch(mfg::g_mfg.multiplier.load(std::memory_order_acquire), 2, rc);\n'
             + indent + '    if (rc == 0) {')
        body = indent + '    mfg::onSlowPathFgDispatched();\n' + indent + '}'
        edit(body, indent + '        mfg::onSlowPathFgDispatched();\n' + indent + '    }\n' + indent + '}')
    code += """
extern "C" __declspec(dllexport) unsigned LemmyAmdRead222(uint64_t* out, unsigned count) {
    return LemmyAmdGet221() ? mfg::stats222.read(out, count) : 0;
}
"""
    wrapper.write_bytes(code.encode())
    return instrumented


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
    # One pacing owner. The upstream optional dispatch-side limiter must not
    # sleep a second time when the proxy Present loop already applies a cap.
    c = c[:c.index('static void pacingWaitTargetFps()')] + c[c.index('static void flushPacingReport('):]
    c = c.replace('            if (g_cfgTargetBaseFps > 0) pacingWaitTargetFps();\n', '')
    c = c.replace('g_cfgTargetBaseFps     = readIntEnvOrIni ("MLFG_TARGET_BASE_FPS", iniPath.c_str(), "TargetBaseFps",   0);',
                  'g_cfgTargetBaseFps = 0;')
    c = c.replace('mfg::OverlaySettings', 'mfg::Settings221').replace('initOverlayCfg', 'initialSettings')
    c = c.replace('"ManualVrrHz", 144), 30, 600)', '"ManualVrrHz", 144), 40, 600)')
    ready = c.index('        logMsg("[RDNA-MLFG] Loaded original DLL=')
    c = c[:ready] + ('        if (g_origCreateContext && g_origDestroyContext && g_origConfigure && g_origQuery && g_origDispatch)\n'
                     '            mfg::requested221.store(mfg::pack221(mfg::g_mfg.uiCfg), std::memory_order_release);\n') + c[ready:]
    c += '''
extern "C" __declspec(dllexport) unsigned LemmyAmdGet221() {
    return mfg::requested221.load(std::memory_order_acquire);
}
extern "C" __declspec(dllexport) unsigned LemmyAmdSet221(unsigned packed) {
    mfg::Settings221 cfg{};
    if (!LemmyAmdGet221() || !mfg::unpack221(packed, cfg)) return 0;
    const unsigned canonical = mfg::pack221(cfg);
    auto& state = mfg::g_mfg;
    std::lock_guard<std::mutex> lock(state.iniSaveMtx);
    if (canonical == mfg::requested221.load(std::memory_order_relaxed)) return 1;
    // Preserve the original delayed INI write, including a final flush without another Present.
    if (!state.iniPath.empty()) {
        state.pendingIniCfg = cfg;
        state.pendingIniMult = cfg.selectedMode == mfg::MODE_DFG
            ? state.multiplier.load(std::memory_order_acquire) : cfg.selectedMode;
        state.iniDirty = true;
        state.iniDirtyAtTick = GetTickCount64();
        state.iniDirtyAtomic.store(true, std::memory_order_release);
    }
    mfg::requested221.store(canonical, std::memory_order_release);
    return 1;
}
// End OptiScaler controls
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
    header.write_bytes(observe_222(src, checked_blits(without_overlay(src, code))).encode())


if __name__ == "__main__":
    adapt(Path(sys.argv[1]).resolve())
