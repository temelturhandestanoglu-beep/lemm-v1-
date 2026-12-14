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
EXTRACTS = {
    'nr_disabled.cpp.in': {
        '@DONE@': ('OptiScaler/upscalers/Dx12Retirement.h', 'inline bool FrameComplete(', '} // namespace Dx12Retirement'),
        '@RELEASE@': ('OptiScaler/dlssnr/amd/PresentExperimental.h', '    bool ReleaseNetwork(',
                      '    Context(ID3D12Device* d, ID3D12CommandQueue* q)'),
    },
    'sr_lifetime.cpp.in': {
        '@ERASE@': ('OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp',
                    '// Remove feature from context map', '// Fallback Error Handling'),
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
    built = subprocess.run(CXX + ['-I', str(root / 'OptiScaler'), '-I', str(HERE), str(source), '-o', str(exe)],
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
    for f in ['Backend.cpp', 'HostScope.cpp', 'Runtime.cpp']:
        if f'<ClCompile Include="dlssnr\\daniel010\\{f}" />' not in text:
            return f'daniel010\\{f} not built'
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
            'else if (DlssNr::Backend::ActiveKindFromConfig() == DlssNr::Backend::Kind::Daniel010)',
            'daniel010 = std::make_unique<Daniel010::Backend>(device.Get(), queue.Get());',
            'result = daniel010->Record(cmd.Get(), in);',
            'const bool record = neural && (backend || mochizuki || daniel010) && !failed && !busy;']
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
    text = read(root, 'OptiScaler/dlssnr/amd/AmdBridge.cpp')
    if text is None:
        return 'AmdBridge.cpp missing'
    if text.count('active == DlssNr::Backend::Kind::Daniel010') != 2:
        return 'the upscaler path and OpenNR\'s NeuralHub host must both stand aside for daniel010'
    sel = read(root, 'OptiScaler/dlssnr/backend/Selector.cpp') or ''
    if 'kind == Kind::Daniel || kind == Kind::Mochizuki || kind == Kind::Daniel010' not in sel:
        return 'PresentRuntimeSupported does not include daniel010'
    return None


def check_hooks(root):
    kernel = read(root, 'OptiScaler/hooks/Kernel_Hooks.cpp') or ''
    if kernel.count('Daniel010::IsHostCaller(_ReturnAddress())') < 4 or 'starts_with("NVSDK_NGX_")' not in kernel:
        return 'kernel hooks do not route NGX lookups on the NeuralHub host'
    load = read(root, 'OptiScaler/hooks/LibraryLoad_Hooks.cpp') or ''
    m = re.search(r'LoadLibraryCheckW\(std::wstring libName, LPCWSTR lpLibFullPath\)\s*\{(.*?)auto libNameA', load, re.S)
    if not m or 'Daniel010::IsNrCarrierLoad(libName)' not in m.group(1):
        return 'the carrier load is not exempted before any other library check'
    return None


def check_backend_proof(root):
    text = read(root, 'OptiScaler/dlssnr/daniel010/Backend.cpp')
    if text is None:
        return 'Backend.cpp missing'
    if '!o.sourceSubstituted || !IsHostCaller(reinterpret_cast<const void*>(o.dispatchCaller))' not in text:
        return 'NR is shown without the host\'s substitution being seen'
    if 'o.frameCookie != cookie' not in text or '!o.copyRecorded' not in text:
        return 'the carrier observation is not checked'
    # Record holds the backend's own mutex: a member Status()/Failed() call there would lock it again and hang the game.
    m = re.search(r'ID3D12Resource\* Backend::Record\((.*?)\n(?:void|bool|std::string) Backend::', text, re.S)
    if not m:
        return 'Backend::Record not found'
    if re.search(r'(?<!Daniel010::)(?<!\.)(?<!->)\b(Status|Failed)\(\)', m.group(1)):
        return 'Backend::Record calls a member that takes the mutex it already holds'
    runtime = read(root, 'OptiScaler/dlssnr/daniel010/Runtime.cpp') or ''
    for n in ['hostBytes != kHostSize', 'host.Open(hostPath, hostBytes, kHostSha256)', 'VerifyCarrier(carrier, CarrierPath())',
              'model.Open(modelPath, modelBytes, binding->nr.sha256)', 'Scope::Install(pinned, carrierModule']:
        if n not in runtime:
            return 'Runtime.cpp: missing ' + n
    if runtime.find('Scope::Install(pinned') > runtime.find('Contract::Bootstrap(api, s.args)'):
        return 'HostStart runs before the import scope is installed'
    return None


def check_package(root):
    text = read(root, 'tools/PACKAGE_RELEASE.ps1')
    if text is None:
        return 'PACKAGE_RELEASE.ps1 missing'
    for n in ["'exports/daniel010/amd_fidelityfx_dx12.dll'", "'OptiScaler/Daniel010'", 'F5_LICENSE.txt',
              "'KUR.bat', 'Kur.ps1', 'KALDIR.bat', 'Kaldir.ps1', 'OKU.md'", 'DanielNrModel=Auto', 'LegacyFlowEngine=0',
              'neuralhub_host\\.dll|neuralhub_stub\\.dll|neuralhub.*\\.exe']:
        if n not in text:
            return 'PACKAGE_RELEASE.ps1: missing ' + n
    carrier = read(root, 'tools/build-daniel010-carrier.cmd') or ''
    if 'DanielNrFfxIdentity.cpp' not in carrier or '.sha256' not in carrier:
        return 'carrier build script missing'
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
              "@('daniel010', 'mochizuki')", "NrBackend = $secim", '15724544', '2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89']:
        if n not in kur:
            return 'Kur.ps1: missing ' + n
    for bat in ['KUR.bat', 'KALDIR.bat']:
        data = (root / 'lemmylevni' / bat).read_bytes() if (root / 'lemmylevni' / bat).is_file() else None
        if data is None or any(b > 127 for b in data):
            return f'{bat} missing or not ASCII'
    return None


def check_menu_turkish(root):
    tr = read(root, 'OptiScaler/menu/i18n/tr.inl')
    menu = read(root, 'OptiScaler/dlssnr/DlssNr_Menu.cpp')
    if tr is None or menu is None:
        return 'menu sources missing'
    for key in ['"Motion engine"', '"F5 camera model"', '"Daniel model"', '"Daniel quality"', '"Daniel passes"',
                '"Daniel 0.10 (NeuralHub v0.10.0-pre.1)"']:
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
    for name, default in [('LegacyFlowEngine', '{ 0 }'), ('DanielNrModel', '{ "Auto" }'), ('DanielNrPasses', '{ 1 }')]:
        if not re.search(re.escape(name) + r'\s*' + re.escape(default), h):
            return f'Config.h: {name} default is not {default}'
    for key in ['"LegacyFlowEngine"', '"LegacyFlowCamera"', '"DanielNrQuality"', '"RuntimePath"', '"DataPath"']:
        if cpp.count(key) < 2:
            return f'Config.cpp: {key} not both read and saved'
    return None


def check_fg_preserved(root):
    """Frame generation is exactly OpenNR v0.7.2-opennr's and F5 is 2.0.2 with the approved Smooth fix (fg-korunan.txt)."""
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
    changed = [p for (blob, p), got in zip(rows, out.stdout.split()) if blob != got]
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
    if "if (-not $sameModel) { Install-One $src $rel }" not in setup:
        return 'the x64 setup copies (and backs up) an identical Mochizuki model again, unlike the 2.0.1 full installer'
    up = read(root, 'third_party/mochizuki/UPSTREAM.md') or ''
    if '94190508acf079c8aa330c7bd2d778fdc0ca24b9' not in up:
        return 'UPSTREAM.md does not record the hotfix pin'
    wf = read(root, '.github/workflows/lemmylevni-2.yml') or ''
    if 'sha=94190508acf079c8aa330c7bd2d778fdc0ca24b9' not in wf:
        return 'the upstream build is not pinned to the hotfix'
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
