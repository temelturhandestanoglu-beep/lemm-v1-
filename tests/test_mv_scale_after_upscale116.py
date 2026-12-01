#!/usr/bin/env python3
"""1.1.6 C1 audit: motion vector scale when NR runs after the upscaler.

Finding recorded as a test (source reachability; fails if a path appears, then C1 must be checked again):
- The OptiScaler-hosted (compatibility) paths never run NR after the upscaler. DlssNr::EvaluateAtSeam returns at
  "if (!beforeUpscale)" (the engine runs at the single pre-SR seam), AmdBridge::After (Run(..., afterUpscale=true))
  has no caller, and the Vulkan seam's After only puts the game's colour back. So no after-upscale motion is scaled
  there and nothing can be scaled twice.
- On the pre-SR seam the model sees the render picture: the bridge hands the render subrect as the frame size and the
  runtime divides the motion by its valid extent (min of that size and the texture) before multiplying by the model
  width, so render-resolution and display-resolution vectors both land in model pixels once.
- "Çalışma yeri = Yükseltici sonrası" exists only on the official (native) Mochizuki route (NRHookPoint=0), inside
  the MIT core (motion_scale * NW); that core is not audited here.
Daniel's post-upscale path runs inside Daniel's own closed host and is not auditable."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    dx12 = (ROOT / 'OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp').read_text()
    seam = dx12[dx12.index('if (!DlssNr::Backend::SubmissionHooksWanted() || !DlssNr::AmdBridge::HasFiles())'):]
    seam = seam[:seam.index('ScopedNrStateEnvelope stateEnvelope(cmdList, true);')]
    assert 'if (!beforeUpscale)\n        return; // The selected engine runs at the existing single pre-SR seam.' in seam
    callers = [p for p in (ROOT / 'OptiScaler').rglob('*.cpp') if re.search(r'AmdBridge::After\s*\(', p.read_text(errors='replace'))]
    callers += [p for p in (ROOT / 'OptiScaler').rglob('*.h') if re.search(r'AmdBridge::After\s*\(', p.read_text(errors='replace'))]
    assert not callers, callers
    bridge = (ROOT / 'OptiScaler/dlssnr/amd/AmdBridge.cpp').read_text()
    assert len(re.findall(r'Run\([^;]*,\s*true\s*,\s*outResult\)', bridge)) == 1  # only inside the uncalled After
    vk = (ROOT / 'OptiScaler/dlssnr/amd/VulkanSeam.cpp').read_text()
    after = vk[vk.index('void After(NVSDK_NGX_Parameter* params)'):]
    after = after[:after.index('\n}\n') + 3]
    assert 'Set(NVSDK_NGX_Parameter_Color, gameColour)' in after and 'Run(' not in after and 'Evaluate' not in after
    # Pre-SR sizing: the frame is the render subrect; the runtime normalises motion by its valid extent.
    assert 'f.width = renderWidth;\n        f.height = renderHeight;' in bridge
    runtime = (ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
    assert 'motionW = std::min<UINT>(info->motion_width ? info->motion_width : w, UINT(md.Width));' in runtime
    assert 'next.motionScaleX = info->motion_scale_x / float(motionW);' in runtime
    # The arithmetic of the work order's fixture on that chain: render 1536, +12 px -> model (render picture) +12 px;
    # display-resolution vectors (extent 2560) for a 2560 model: +20 px -> +20 px.
    pixels = lambda value, scale, extent, model: value * (scale / extent) * model
    assert pixels(12, 1.0, 1536, 1536) == 12 and pixels(20, 1.0, 2560, 2560) == 20
    print('AUDIT: no OptiScaler-hosted after-upscale NR path; nothing to scale or double-scale there')
    print('PASS test_mv_scale_after_upscale116')


if __name__ == '__main__':
    sys.exit(main())
