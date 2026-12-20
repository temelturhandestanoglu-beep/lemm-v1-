"""Passively check cadence and exercise native FG branches against CPU-only mocks."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN = runpy.run_path(str(HERE / 'run.py'))


def section(text, first, after):
    out = RUN['cut'](text, first, after)
    assert out, (first, after)
    return out


def check_native():
    fg = ROOT / 'OptiScaler/framegen'
    pacer = (fg / 'openfg/OpenFG_Pacer.cpp').read_text(encoding='utf-8-sig')
    dispatch = (fg / 'ffx/FSRFG_Dx12.cpp').read_text(encoding='utf-8-sig')
    common = (fg / 'IFGFeature_Dx12.cpp').read_text(encoding='utf-8-sig')
    base = (fg / 'IFGFeature.cpp').read_text(encoding='utf-8-sig')
    xe = (fg / 'xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8-sig')
    xe = xe[xe.index('bool XeFG_Dx12::Dispatch()'):]
    parts = {
        'GET': section(base, 'UINT IFGFeature::GetInterpolatedFrameCount()', 'int IFGFeature::GetMaxInterpolationCount()'),
        'TOGGLE': section(xe, 'void XeFG_Dx12::SetGenerationOff(', 'float XeFG_Dx12::DisplayRefreshFps('),
        'GUIDES': section(xe, 'const auto ready = [this, fIndex]', 'auto& state = State::Instance();'),
        'RESET': section(xe, 'if (!Config::Instance()->FGSkipReset', '// xefg_swapchain.h documents'),
        'SUCCESS': section(xe, 'LOG_DEBUG("Result: Ok");', 'void* XeFG_Dx12::FrameGenerationContext()'),
        'BEGIN': section(pacer, 'bool Begin(ID3D12Device* device,', '// At the end of the generation,'),
        'END_EMPTY': section(pacer[pacer.index('void End(const PacerFrame&'):], 'if (generated == 0)', 'if (_ready)'),
        'MULT': section(pacer, 'uint32_t PacerForwardFrames(', 'void PacerSetDynamic('),
        'SURFACES': section(pacer, 'ID3D12Resource* _gens[Sets][MaxGen]', 'ID3D12Resource* _marks ='),
        'GATES': section(dispatch, '    // check for status\n    if (!Config::Instance()->IsFGEnabled()', 'auto scFormat ='),
        'SUBMIT': section(dispatch, 'if (OpenFG::Active() && OpenFG::PacerFed())', '// OpenFG generates instead of'),
        'RELEASE': section(common, 'void IFGFeature_Dx12::ReleaseResourceCopies()', 'void IFGFeature_Dx12::FlipResource('),
        'AMD': '',
    }
    extra = []
    if 'AMD22_SRC' in os.environ:
        amd = (Path(os.environ['AMD22_SRC']) / 'src/mfg_swapchain.h').read_text(encoding='utf-8-sig')
        wrapper = (Path(os.environ['AMD22_SRC']) / 'src/wrapper.cpp').read_text(encoding='utf-8-sig')
        parts['AMD'] = '\n'.join([
            section(amd, 'static constexpr int  RING_SLOTS', 'static constexpr UINT MIN_REAL_SWAPCHAIN_BUFFERS'),
            section(amd, 'struct PresentQueueEntry {', 'typedef void (*LogFn)'),
            (HERE / 'cadence22_amd.inc').read_text(encoding='utf-8'),
        ])
        parts.update({
            'LAYERS': section(amd, 'static bool ensureExtraTextures(', 'static bool ensurePresentCmd('),
            'DRAIN': section(amd, 'static void releaseExtraTextures()', 'static void unhookSwapChainsLocked()'),
            'WAIT': section(amd, 'waitForActivePresentsZero(DWORD maxMs)', 'static void releasePass190Set('),
            'GUARD': section(amd, 'struct ActiveGuard {', 'struct ScopedBoolGuard {'),
            'RETIRE': section(amd, 'if (oldToRelease) {', 'beginDestroyContext(void* ctx)'),
            'DESTROY': section(amd, 'beginDestroyContext(void* ctx)', 'static void onPass190Created('),
            'CALL_DESTROY': section(wrapper, 'ffxReturnCode_t ffxDestroyContext(', 'static int g_queryLogCount').replace('mfg::', ''),
            'ADMIT_DISPATCH': section(wrapper, 'if (g_origDispatch && !g_isFsr402Core)', '// Capture live renderSize').replace('mfg::', ''),
            'RESIZE': section(amd, 'static HRESULT STDMETHODCALLTYPE hook_RealResizeBuffers(\n', 'static HRESULT STDMETHODCALLTYPE hook_RealSetMaxLatency('),
            'CONFIGURE': section(amd, 'static void onConfigureFg(', 'static void flushPendingIniSave(bool force ='),
            'PUSH': section(amd, 'auto pushFgPair =', 'const uint8_t* raw ='),
            'BEFORE': section(amd, 'const uint64_t emptyBefore221 =', 'HRESULT hr = callOrig();'),
            'SEQ': section(amd, 'const uint64_t curDispSeq =', '// Stall profiler:'),
            'SINGLE': section(amd, 'if (hr == S_OK && !frameDispatched)', '    return hr;'),
            'POP': section(amd, 'PresentQueueEntry ent = {false, 2, -1, 0}', 'LARGE_INTEGER enterQpc'),
        })
        extra.append('-DAMD_TEST')
    source = (HERE / 'cadence22_native.inc').read_text(encoding='utf-8')
    for key, part in parts.items():
        assert source.count('@' + key + '@') == 1
        source = source.replace('@' + key + '@', part)
    with TemporaryDirectory() as td:
        exe = Path(td) / 'cadence22'
        subprocess.run(RUN['CXX'] + extra + ['-no-pie', '-x', 'c++', '-', '-o', exe],
                       input=source, text=True, check=True)
        subprocess.run([exe], check=True)
    if not extra:
        print('AMD-specific tests skipped. Set AMD22_SRC to the patched source root.')


def check_display():
    tool = ROOT / 'tools/display217.py'
    analyze = runpy.run_path(str(tool))['analyze']
    header = 'ProcessID,SwapChainAddress,CPUStartQPC,DisplayLatency,DisplayedTime,FrameType'
    base, hz = 2**53+7, 10**9

    def csv(items):
        yield header
        stamp = base
        for ns, kind in items:
            if kind is not None:
                yield f'100,0xdead,{stamp},0,{ns//1000000}.{ns%1000000:06d},{kind}'
            stamp += ns

    for m in range(2, 9):
        group = analyze(csv((22_000_000 if i%60==31 else round(hz/(30*m)),
                             'Application' if not i%m else 'Intel XeSS-FG') for i in range(1200)),
                        hz=hz, base_fps='30', multiplier=m)['groups'][0]
        assert group['displayed_ms']['p99']==22 and group['long_frames']==0
        c = group['cadence']
        assert c['target_fps']==30*m and c['local_samples']==1192
        assert c['above_target_1_5x']==c['above_local_1_5x']==(0 if m==2 else 20)
        assert c['generated_between_application']=={str(m-1): 1199//m}
        expected = sum(i%m != 0 for i in range(31, 1200, 60)) if m>2 else 0
        assert c['by_type']['generated']['above_local_1_5x']==expected

    args = dict(hz=hz, base_fps='25.0', multiplier=8, refresh_hz='100')
    app, gen = 'Application', 'AMD AFMF'
    # Strict 1.5x boundary, wake-up, missing capture, then contaminated sequences.
    rows = list(csv([(10_000_000, app)]*8 + [(15_000_000, gen), (15_000_001, app),
                    (10_000_000, app), (10_000_000, app), (10_000_000, gen), (10_000_000, app),
                    (10_000_000, None), (100_000_000, app), (20_000_000, 'Repeated'),
                    (20_000_000, app), (20_000_000, 'XYZ'), (20_000_000, app)]))
    out = analyze([header]+rows[:0:-1], **args)
    assert out['cause']==out['display_to_game_frame']=='unknown'
    c = out['groups'][0]['cadence']
    assert c['target_fps']==100 and c['target_ms']==10
    assert c['above_target_1_5x']==6 and c['above_local_1_5x']==1
    assert c['local_samples']==6 and c['capture_gaps']==1
    assert c['by_type']['repeated']['displayed_ms']['max']==20
    assert c['by_type']['unknown']['displayed']==1
    assert c['generated_between_application']=={'0':9, '1':2}
    assert c['resumed_generated_runs']==1 and c['longest_zero_run_before_resume']==2
    # A long, unbroken slowdown breaches the nominal target but the local detector adapts.
    repeated = analyze(csv((20_000_000, 'Unreported') for _ in range(100000)), **args)['groups'][0]['cadence']
    assert repeated['above_target_1_5x']==100000 and not repeated['above_local_1_5x']
    assert repeated['generated_between_application']=={} and len(json.dumps(repeated))<1024
    mixed = analyze(csv([(1_000_000,app)]+[(1_000_000,gen)]*100+[(1_000_000,app)]), **args)
    assert mixed['groups'][0]['cadence']['generated_between_application']=={'8+':1}
    for bad in [dict(base_fps=None),dict(base_fps=0),dict(base_fps='nan'),dict(refresh_hz='1e2'),
                dict(refresh_hz=-1),dict(multiplier=0),dict(multiplier=9),dict(multiplier=None)]:
        try:
            analyze(rows, **(args|bad))
        except ValueError:
            continue
        raise AssertionError(bad)
    with TemporaryDirectory() as td:
        capture = Path(td)/'frame.csv'
        capture.write_text('\n'.join(rows), encoding='utf-8')
        cmd = [sys.executable,'-I','-B',str(tool),str(capture),'--hz',str(hz),'--base-fps','25',
               '--multiplier','8','--refresh-hz','100']
        assert json.loads(subprocess.check_output(cmd))==out
    print('Display 2-8x, 100k stable rows, QPC, median, strict boundaries and labelled sequences passed.')


if __name__ == '__main__':
    check_display()
    check_native()
