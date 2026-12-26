#!/usr/bin/env python3
"""Lemmylevni 2.0 tests.

    run.py [--root DIR] [--expect-fail] [--out DIR]

Every *.cpp here is one program, built with g++ (C++20, AddressSanitizer and UndefinedBehaviorSanitizer) against
DIR/OptiScaler and run. A *.cpp.in takes production code cut out of DIR by anchors first. The static checks below
read DIR's sources and package scripts.

--root defaults to this checkout. With --expect-fail every test must fail: that is how CI shows each test is red on
the OpenNR v0.7.1 import and green on Lemmylevni 2.0.
"""
import argparse
import os
import re
import subprocess
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CXX = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Wno-unused-parameter', '-Wno-unused-function',
       '-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def cut(text, start, end):
    """The text from the line holding `start` up to (not including) the line holding `end`; None when absent."""
    i = text.find(start)
    if i < 0:
        return None
    i = text.rfind('\n', 0, i) + 1
    j = text.find(end, i)
    if j < 0:
        return None
    j = text.rfind('\n', 0, j) + 1
    return text[i:j]


MOCHI = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
PRESENT = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
EXTRACTS = {
    'present_skip.cpp.in': {
        '@FORMATS@': (PRESENT, 'inline bool SdrBackBuffer(', 'inline const char* UnsupportedNote('),
        '@PRE@': (PRESENT, '        if (stopped && !Resume())', '        if (neural && !mochizuki && !runtimeLoaded'),
        '@HISTORY@': (PRESENT, '        if (mochizuki && (sceneCut ||', '        AmdPreSr::Frame f {};'),
        '@GETTER@': (PRESENT, 'inline bool LastFrameModified()', 'inline void BeforeResize()'),
    },
    'ffx_lifetime.cpp.in': {
        '@ALLOCATE@': ('OptiScaler/inputs/FfxApi_Dx12.cpp', '    NVSDK_NGX_Parameter* params = nullptr;',
                       '    ffxCreateContextDescUpscale ccd'),
        '@RELEASE@': ('OptiScaler/inputs/FfxApi_Dx12.cpp', '    bool upscalerContext =', '    if (upscalerContext &&'),
    },
    'optional_inputs.cpp.in': {
        '@DX_BIAS@': ('OptiScaler/inputs/FfxApi_Dx12.cpp', 'params->Set(NVSDK_NGX_Parameter_ExposureTexture, dispatchDesc->exposure.resource);',
                      '    params->Set(NVSDK_NGX_Parameter_Color, dispatchDesc->color.resource);'),
        '@DX_MASKS@': ('OptiScaler/inputs/FfxApi_Dx12.cpp', 'params->Set("FSR.viewSpaceToMetersFactor"',
                       '    params->Set(NVSDK_NGX_Parameter_Sharpness, dispatchDesc->sharpness);'),
        '@VK_MASKS@': ('OptiScaler/inputs/XeSS_Vulkan.cpp', '    if (pExecParams->exposureScaleTexture.image',
                       '    if (pExecParams->colorTexture.image'),
    },
    'nr_disabled.cpp.in': {
        '@DONE@': ('OptiScaler/upscalers/Dx12Retirement.h', 'inline bool FrameComplete(', '} // namespace Dx12Retirement'),
        '@RELEASE@': ('OptiScaler/dlssnr/amd/PresentExperimental.h', '    bool ReleaseNetwork(',
                      '    Context(ID3D12Device* d, ID3D12CommandQueue* q)'),
    },
    'sr_lifetime.cpp.in': {
        '@ERASE@': ('OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp',
                    '// Remove feature from context map', '// Fallback Error Handling'),
    },
    'exposure_hold.cpp.in': {
        '@NOTE@': ('OptiScaler/dlssnr/DlssNr_ExposureScan.cpp', 'void Adopt(ID3D12Resource* resource', 'void Tick(ID3D12Device* device'),
    },
    'upscaler_time_api.cpp.in': {
        '@READ@': ('OptiScaler/hooks/FG_Hooks.cpp', '            std::optional<double> upscalerTimeOpt {};',
                   '            if (upscalerTimeOpt.has_value())\n            {\n                auto upscalerTime'),
    },
    'streamline_tags.cpp.in': {
        '@TAGS@': ('OptiScaler/inputs/FG/Streamline_Inputs.cpp',
                   'void Sl_Inputs::reportTagState(', 'bool Sl_Inputs::reportResource('),
    },
    'fsr_choice.cpp.in': {
        '@OPTION@': ('OptiScaler/Config.h', 'enum HasDefaultValue', 'enum FpsOverlayPos'),
        '@SAVE@': ('OptiScaler/Config.cpp', 'ini.SetValue("FSR", "UpscalerIndex"', 'ini.SetValue("FSR", "FGIndex"'),
    },
    'network_switch.cpp.in': {
        '@DELAYS@': (MOCHI, 'constexpr ULONGLONG kOomRetryMs', '// The VRAM check: what a network costs'),
        '@HOLD@': (MOCHI, 'template <class Key> struct Hold', 'struct Session\n{'),
        '@FAILED@': (MOCHI, '    void BuildFailed()', "    // The frames' network, taken from them"),
        '@INSTALL@': (MOCHI, '    bool Serves(const NetworkKey&', '    // True once a network for `key` is ready'),
        '@ADMIT@': (MOCHI, '    bool VramAdmits(', "    // Passthrough k's copy"),
        '@SWITCH@': (MOCHI, '    bool EnsureNetwork(', '    // A frame like g before it comes'),
    },
    'xefg_count_save.cpp.in': {
        '@CUSTOM_OPTIONAL@': ('OptiScaler/Config.h', 'enum HasDefaultValue', 'enum FpsOverlayPos'),
        '@LOAD_XEFG@': ('OptiScaler/Config.cpp', 'FGXeFGInterpolationCount.set_from_config(readInt("XeFG"',
                        'FGXeFGUnlockEnabled.set_from_config(readBool("XeFG"'),
        '@SAVE_XEFG@': ('OptiScaler/Config.cpp', 'ini.SetValue("XeFG", "InterpolationCount",',
                        'ini.SetValue("XeFG", "UnlockMFG"'),
    },
    'f5_engine_select.cpp.in': {
        '@RECORD_MOTION@': ('OptiScaler/dlssnr/amd/PresentExperimental.h',
                            '    // Lemmylevni 2.0: the motion engine asked for.',
                            '    // With neural off only the optical-flow guides are made'),
    },
}


def build_and_run(root, source, work):
    text = source.read_text(encoding='utf-8')
    if source.name.endswith('.cpp.in'):
        for marker, (path, start, end) in EXTRACTS[source.name].items():
            file = root / path
            if not file.is_file():
                return False, f'{path} missing'
            piece = cut(file.read_text(encoding='utf-8'), start, end)
            if piece is None:
                return False, f'anchor not found in {path}'
            text = text.replace(marker, piece)
        source = work / source.name[:-3]
        source.write_text(text, encoding='utf-8')
    exe = work / (source.stem + '.bin')
    # --root may be a historical checkout. Resolve the GPU header there, never
    # relative to the test source, which lives in the current checkout.
    includes = ['-I', str(root / 'OptiScaler')]
    if source.name == 'mochizuki011_gpu_completion.cpp':
        includes += ['-I', str(root / 'third_party/mochizuki/windows/src/core')]
    built = subprocess.run(CXX + includes + ['-I', str(HERE), str(source), '-o', str(exe)],
                           capture_output=True, text=True)
    if built.returncode:
        return False, 'build failed:\n' + built.stderr[-3000:]
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if ran.returncode:
        return False, 'run failed:\n' + (ran.stdout + ran.stderr)[-3000:]
    return True, ran.stdout.strip()


# --- static checks: each returns None when it holds, else what is wrong -----------------------------------------
def read(root, path):
    file = root / path
    return file.read_text(encoding='utf-8', errors='replace') if file.is_file() else None


def check_vcxproj(root):
    text = read(root, 'OptiScaler/OptiScaler.vcxproj')
    if text is None:
        return 'vcxproj missing'
    for f in ['dlssnr\\amd\\F5Flow.cpp', 'legacy_motion\\motion\\OpticalFlow_Dx12.cpp',
              'legacy_motion\\motion\\SceneCut_Dx12.cpp', 'legacy_motion\\motion\\TrustMask_Dx12.cpp']:
        if f'<ClCompile Include="{f}"><PrecompiledHeader>NotUsing</PrecompiledHeader></ClCompile>' not in text:
            return f'{f} not built without the precompiled header'
    for f in ['dlssnr\\backend\\MochizukiBackend.cpp', 'dlssnr\\backend\\Selector.cpp']:
        if f'<ClCompile Include="{f}" />' not in text:
            return f'{f} not built'
    if re.search(r'(?i)lmxxf|daniel|neuralhub|AmdPreSr\.cpp', text):
        return 'a retired engine remains in the build'
    return None


def check_f5_sources(root):
    for f in ['OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.cpp', 'OptiScaler/legacy_motion/motion/TrustMask_Dx12.cpp']:
        text = read(root, f)
        if text is None:
            return f'{f} missing'
        if 'FaultEvidenceOperations' in text or '#include "../EvidenceShim.h"' not in text:
            return f'{f} does not use EvidenceShim.h'
    notice = read(root, 'OptiScaler/legacy_motion/NOTICE.txt')
    if not notice or '4d72d53e521b34a5cda9dd4f63ee7f4cd0438035' not in notice:
        return 'F5 NOTICE with its source revision missing'
    lic = read(root, 'OptiScaler/legacy_motion/LICENSE')
    if not lic or 'GNU GENERAL PUBLIC LICENSE' not in lic:
        return 'F5 GPL licence missing'
    return None


def check_present_wiring(root):
    text = read(root, 'OptiScaler/dlssnr/amd/PresentExperimental.h')
    if text is None:
        return 'PresentExperimental.h missing'
    need = ['RecordMotion(realDepth, flowValid, sceneCut, flowJustValid, usedF5);',
            '(sceneCut || flowJustValid || (neural && !lastNeural) || gridChanged)',
            'std::make_unique<DlssNr::Backend::MochizukiBackend>',
            'result = mochizuki->Record(cmd.Get(), in, settings);',
            'mochizuki->SubmitOwnLists(',
            'const bool record = neural && mochizuki;']
    for n in need:
        if n not in text:
            return 'missing: ' + n
    return None


def check_legacy_frame_reuse(root):
    files = {
        'OptiScaler/dlssnr/amd/PresentExperimental.h': [
            r'in\.terminalImage\s*=\s*terminal && in\.frameReuseEligible &&',
            r'realDepth \? sharedDepth12\.Get\(\) : nullptr, true, false, terminal',
            r'FrameTexture\(back\.Get\(\), device, directory, settings, true, true\)',
            r'FrameTexture\(texture, device, directory, settings, false, true\)',
        ],
        'OptiScaler/with_dx12/dx9_with_dx12.cpp': [
            r'NrSettings\(\), nullptr, true, false, true',
            r'!Config::Instance\(\)->FGEnabled\.value_or_default\(\) && \(!fg \|\| !fg->IsActive\(\)\)',
            r'NrSettings\(\),\s*&guides, true, false, terminal',
        ],
        'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp': [
            r'const bool terminal = !fgOn && !_fg->IsActive\(\)',
            r'settings, &guides, neural, true, terminal',
        ],
    }
    for path, joins in files.items():
        source = read(root, path) or ''
        for join in joins:
            if not re.search(join, source):
                return f'{path}: missing legacy Frame Reuse wiring {join}'
    return None


def check_upscaler_guard(root):
    text = read(root, 'OptiScaler/dlssnr/amd/AmdBridge.cpp') or ''
    sel = read(root, 'OptiScaler/dlssnr/backend/Selector.cpp') or ''
    if 'MochizukiNrRuntime.dll' not in text or 'new DlssNr::Backend::MochizukiBackend' not in text:
        return 'upscaler path lost Mochizuki'
    if 'ActiveKindFromConfig() == Kind::Mochizuki || openNrRr' not in sel:
        return 'OpenRR must keep its submission hooks even if NR is off'


def check_hooks(root):
    base = root / 'OptiScaler'
    if not (base / 'hooks/Kernel_Hooks.cpp').exists():
        return 'hook sources missing'
    for p in base.rglob('*'):
        if p.suffix not in ('.h', '.cpp', '.inl', '.inc') or 'include' in p.parts:
            continue
        if re.search(r'(?i)daniel010|danielblnc|neuralhub|lmxxf|dlssnr_amd_|Rdna2NrRuntime|hexneural',
                     p.read_text(encoding='utf-8', errors='replace')):
            return f'retired engine reference in {p}'


def check_backend_proof(root):
    prefix = 'OptiScaler/dlssnr/backend/'
    host = read(root, prefix + 'MochizukiBackend.cpp') or ''
    runtime = read(root, prefix + 'mochizuki_runtime/MochizukiNrRuntime.cpp') or ''
    if 'directory / L"MochizukiNrRuntime.dll"' not in host or '"MochizukiNrGetApi"' not in host:
        return 'host does not load the paired Vulkan runtime'
    if 'int32_t MochizukiNrGetApi(' not in runtime:
        return 'runtime export missing'
    if not all(token in host for token in ['MochizukiTemporal', 'MochizukiRdna2Int8', 'MochizukiAco',
                                            'MOCHIZUKI_NR_FEATURE_FRAME_REUSE', 'MochizukiNrDestroyAtExit']):
        return 'missing runtime controls or lifecycle'
    for p in ['third_party/lmxxf', 'OptiScaler/dlssnr/daniel010', prefix + 'lmxxf_runtime']:
        if (root / p).exists():
            return 'retired source remains: ' + p


def check_package(root):
    text = read(root, 'tools/PACKAGE_RELEASE.ps1')
    if text is None:
        return 'PACKAGE_RELEASE.ps1 missing'
    for n in ['MochizukiNrRuntime.dll', 'F5_LICENSE.txt', 'NrBackend=mochizuki', 'LegacyFlowEngine=0',
              "'KUR.bat', 'OKU.md'", "'Kur.ps1', 'Kaldir.ps1', 'ONAR.ps1'",
              "'install-amd-presr.ps1', 'uninstall-amd-presr.ps1'", "Join-Path $stage 'kurulum'"]:
        if n not in text:
            return 'PACKAGE_RELEASE.ps1: missing ' + n
    if re.search(r'(?i)(?:setup\.ps1|(?:setup|kaldir|mochizuki-onar|uninstall_optiscaler_nr)\.bat)', text):
        return 'the package has more than one installer entry point'
    if re.search(r'(?im)^(?!\$forbidden).*?(lmxxf|daniel|neuralhub)', text):
        return 'removed provider still in packaging'
    wf = read(root, '.github/workflows/lemmylevni-2.yml') or ''
    if 'build-mochizuki-runtime.cmd' not in wf or re.search('(?i)lmxxf|daniel', wf):
        return 'wrong runtime in CI'
    return None


def check_installer(root):
    for name in ['Kur.ps1', 'Kaldir.ps1']:
        file = root / 'lemmylevni' / name
        if not file.is_file():
            return f'{name} missing'
        raw = file.read_bytes()
        if not raw.startswith(b'\xef\xbb\xbf'):
            return f'{name} has no UTF-8 BOM (Windows PowerShell 5.1 would garble Turkish text)'
        text = raw.decode('utf-8-sig')
        if re.search(r'(?i)Copy-Item[^\n]*neuralhub', text):
            return f'{name} copies NeuralHub files'
    kur = (root / 'lemmylevni' / 'Kur.ps1').read_text(encoding='utf-8-sig')
    for n in ["Lemmylevni-yedek-$tarih", 'Lemmylevni-kurulum.txt', "OptiScaler64", "'x86\\OptiScalerDx9Host.exe'",
              "NrBackend = $secim", "return 'mochizuki'", "return 'off'"]:
        if n not in kur:
            return 'Kur.ps1: missing ' + n
    bat = root / 'lemmylevni' / 'KUR.bat'
    if not bat.is_file() or not bat.read_bytes().isascii() or b'kurulum\\Kur.ps1' not in bat.read_bytes():
        return 'KUR.bat missing, not ASCII, or not using the packaged controller'
    for item in ('Kaldir.ps1', 'ONAR.ps1', 'install-amd-presr.ps1', 'uninstall-amd-presr.ps1'):
        if item not in kur:
            return 'KUR.bat cannot reach ' + item
    return None


def check_menu_turkish(root):
    tr = read(root, 'OptiScaler/menu/i18n/tr.inl')
    menu = read(root, 'OptiScaler/dlssnr/DlssNr_Menu.cpp')
    if tr is None or menu is None:
        return 'menu sources missing'
    for key in ['"Motion engine"', '"F5 camera model"', '"Enable NR"']:
        if key not in menu:
            return 'menu: missing ' + key
        if '{ ' + key + ', ' not in tr:
            return 'no Turkish text for ' + key
    i18n = root / 'tools/i18n/i18n.py'
    checked = subprocess.run([sys.executable, '-B', str(i18n), 'check'], capture_output=True, text=True)
    if checked.returncode:
        return 'i18n.py check: ' + (checked.stdout + checked.stderr)[-500:]
    return None


def check_config(root):
    h = read(root, 'OptiScaler/Config.h') or ''
    cpp = read(root, 'OptiScaler/Config.cpp') or ''
    for name, default in [('LegacyFlowEngine', '{ 0 }'), ('NrBackend', '{ "mochizuki" }'), ('MochizukiTemporal', '{ true }')]:
        if not re.search(re.escape(name) + r'\s*' + re.escape(default), h):
            return f'Config.h: {name} default is not {default}'
    for key in ['"LegacyFlowEngine"', '"LegacyFlowCamera"', '"MochizukiTemporal"', '"NrBackend"']:
        if cpp.count(key) < 2:
            return f'Config.cpp: {key} not both read and saved'
    return None


def check_fg_preserved(root):
    """Pin every file including the five shared files affected by removing the host."""
    manifest = HERE / 'fg-korunan.txt'
    rows = [l.split(' ', 1) for l in manifest.read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
    if len(rows) < 100:
        return 'fg-korunan.txt is incomplete'
    paths = [p for _, p in rows]
    missing = [p for p in paths if not (root / p).is_file()]
    if missing:
        return f'{len(missing)} preserved FG files missing, first {missing[0]}'
    out = subprocess.run(['git', 'hash-object', '--'] + paths, cwd=root, capture_output=True, text=True)
    if out.returncode:
        return 'git hash-object failed: ' + out.stderr.strip()
    review = runpy.run_path(str(Path(__file__).resolve().with_name("timing_review217.py")))
    hashes = out.stdout.split()
    if len(hashes) != len(rows):
        return 'Incomplete FG hash list'
    changed = [p for (blob, p), got in zip(rows, hashes) if blob != review['worktree_oid'](root, p, got)]
    if changed:
        return f'{len(changed)} FG/F5 files differ from the pinned FG / F5 Smooth baseline: ' + ', '.join(changed[:5])
    return None


def check_mochizuki_hotfix(root):
    renodx = read(root, 'third_party/mochizuki/windows/src/core/nr_renodx.cpp') or ''
    m = re.search(r'uint8_t infer_hdr_mode\(VkFormat f\) \{(.*?)return 1;', renodx, re.S)
    if not m or 'VK_FORMAT_E5B9G9R9_UFLOAT_PACK32' not in m.group(1):
        return 'RenoDX does not take R9G9B9E5 as linear HDR (v0.1.1-alpha-hotfix)'
    if 'fr.colour.format == VK_FORMAT_E5B9G9R9_UFLOAT_PACK32) &&' not in renodx:
        return 'R9G9B9E5 is not read in place like R11G11B10 (v0.1.1-alpha-hotfix)'
    runtime = read(root, 'third_party/mochizuki/windows/src/core/nr_runtime.cpp') or ''
    if 'case VK_FORMAT_A8B8G8R8_SRGB_PACK32:\n            return Transfer::Encoded;' not in runtime:
        return 'A8B8G8R8 sRGB is not an encoded format (v0.1.1-alpha-hotfix)'
    if 'config.colour_format == VK_FORMAT_E5B9G9R9_UFLOAT_PACK32;' not in runtime:
        return 'R9G9B9E5 store does not match the blit (v0.1.1-alpha-hotfix)'
    setup = read(root, 'tools/install-amd-presr.ps1') or ''
    reuse = cut(setup, '    function Install-MochizukiFile(', '    Install-MochizukiFile $mzDll') or ''
    if not re.search(r'\$sameFile = .*?\(Get-Sha256 \$dest\) -eq \$expected.*?if \(\$sameFile\) \{.*?return\s+\}'
                     r'\s+Install-One \$src \$rel', reuse, re.S):
        return 'the x64 installer must reuse verified models, shaders and runtime files before calling Install-One'
    up = read(root, 'third_party/mochizuki/UPSTREAM.md') or ''
    if '94190508acf079c8aa330c7bd2d778fdc0ca24b9' not in up:
        return 'UPSTREAM.md does not record the hotfix pin'
    target = '561258f55ab1e220933597a01c2b7dd179d35269'
    tree = 'f78709d47344953851eb9fec07bb2f6130a3c0d7'
    if target not in up or tree not in up:
        return 'UPSTREAM.md does not record the v0.1.2-alpha commit and tree'
    wf = read(root, '.github/workflows/lemmylevni-2.yml') or ''
    job = cut(wf, '  mochizuki-kaynak:', '  hareket:') or ''
    hotfix = 'abefa733b86ade1a494f1a1d333a01c81adf4720'
    hot_tree = '89e0febface8be5294f6eb19b57b562fac6c12f3'
    if hotfix not in up or hot_tree not in up:
        return 'UPSTREAM.md does not record v0.1.2-alpha-hotfix and its source tree'
    for pin in ("NR_VERSION: '0.1.2-alpha-hotfix'", "NR_GE_PROTON: 'GE-Proton11-20'",
                'sha=' + hotfix, 'base_sha=' + target,
                'test "$(git -C "$src" rev-parse HEAD^)" = "$base_sha"',
                'test "$(git -C "$src" rev-parse HEAD^{tree})" = ' + hot_tree,
                'test "$(git -C "$src" rev-parse HEAD^^)" = 94190508acf079c8aa330c7bd2d778fdc0ca24b9',
                'test "$(git -C "$src" rev-parse HEAD~1^{tree})" = ' + tree):
        if pin not in (line.strip() for line in job.splitlines()):
            return 'mochizuki-kaynak is missing its upstream pin: ' + pin
    return None


def check_opennr072_picks(root):
    bridge = read(root, 'OptiScaler/dlssnr/amd/AmdBridge.cpp') or ''
    run = re.search(r'static bool Run\(ID3D12GraphicsCommandList\* cmd.*?AmdPresentExperimental::ReleaseForUpscaler\(\);', bridge, re.S)
    if not run:
        return 'the upscaler path does not free NR without upscaling\'s network first (OpenNR 0.7.2 1b67442)'
    present = read(root, 'OptiScaler/dlssnr/amd/PresentExperimental.h') or ''
    for n in ['inline void ReleaseForUpscaler()', 'bool ReleaseNetwork()', 'holdsNetwork = true;\n            result = mochizuki->Record(',
              'in.terminalImage = terminal && in.frameReuseEligible &&']:
        if n not in present:
            return 'PresentExperimental.h missing: ' + n.splitlines()[0]
    runtime = read(root, 'third_party/mochizuki/windows/src/core/nr_runtime.cpp') or ''
    if 'NR_WAIT_RECOVER' not in runtime:
        return 'the runtime does not recover after a wait runs out (OpenNR 0.7.2 5bcde34)'
    return None


def check_frame_reuse_anchor(root):
    """Mochizuki Frame Reuse: the network's history and its motion start from the same frame on every path our host
    can take (frame_reuse_anchor/anchor_test.cpp runs the real stage on a Vulkan stub), and the stage's own restarts
    that would break that stay out of reach (the host never records on a compute-only list, never hands the stage a
    submit_now, its network never reports failure)."""
    core = root / 'third_party/mochizuki/windows/src/core'
    if not (core / 'nr_frame_reuse.cpp').is_file():
        return 'no Frame Reuse stage'
    host = read(root, 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp') or ''
    for bad, why in [('ComputeOnly', 'records NR on a compute-only list'), ('submit_now', 'hands the stage submit_now'),
                     ('failed_calls', 'lets the network report failure')]:
        if bad in host:
            return f'the host {why}: the stage would restart without resetting the network (see anchor_test.cpp)'
    if 'if (!result.ok)\n                resetPending = true;' not in host:
        return 'the host does not reset the next job after a Frame Reuse recording that is not ok'
    headers = os.environ.get('LEMMYLEVNI_VULKAN_HEADERS', '')
    if not (Path(headers) / 'vulkan/vulkan_core.h').is_file():
        return 'LEMMYLEVNI_VULKAN_HEADERS does not point at Vulkan-Headers/include'
    d = HERE / 'frame_reuse_anchor'
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / 'anchor.bin'
        built = subprocess.run(CXX + ['-Wno-unused-variable', '-Wno-sign-compare', '-Wno-missing-field-initializers',
                                      '-I', headers, '-I', str(core), '-I', str(d), str(d / 'anchor_test.cpp'),
                                      str(core / 'nr_frame_reuse.cpp'), str(d / 'vk_stub.cpp'), '-o', str(exe),
                                      '-lpthread'], capture_output=True, text=True)
        if built.returncode:
            return 'build failed:\n' + built.stderr[-3000:]
        ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=600)
        lines = [l for l in ran.stdout.splitlines() if not l.startswith('[nr]')]
        if ran.returncode:
            return 'mismatch:\n' + '\n'.join(lines)[-4000:]
        print('\n'.join('    ' + l for l in lines))
    return None


STATIC = [check_vcxproj, check_f5_sources, check_present_wiring, check_upscaler_guard, check_hooks,
          check_backend_proof, check_package, check_installer, check_menu_turkish, check_config, check_legacy_frame_reuse,
          check_fg_preserved, check_mochizuki_hotfix, check_opennr072_picks, check_frame_reuse_anchor]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', type=Path, default=HERE.parents[1])
    ap.add_argument('--expect-fail', action='store_true')
    args = ap.parse_args()
    root = args.root.resolve()
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for source in sorted(list(HERE.glob('*.cpp')) + list(HERE.glob('*.cpp.in'))):
            ok, detail = build_and_run(root, source, work)
            results.append((source.name, ok, detail))
    for check in STATIC:
        try:
            problem = check(root)
        except Exception as e:  # a missing file in the base tree is a failure of the check, not of the runner
            problem = f'{type(e).__name__}: {e}'
        results.append((check.__name__, problem is None, problem or 'ok'))
    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        state = 'PASS' if ok else 'FAIL'
        first = detail.splitlines()[0] if detail else ''
        print(f'{state:4} {name}: {first}')
        if not ok and not args.expect_fail:
            print('     ' + detail.replace('\n', '\n     '))
    print(f'{passed}/{len(results)} passed in {root}')
    if args.expect_fail:
        if passed:
            print('EXPECTED EVERY TEST TO FAIL ON THIS TREE')
            return 1
        return 0
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
