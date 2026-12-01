#!/usr/bin/env python3
"""1.1.6 C2 gate: do the calibrator's seven settings reach the user's NR paths?

Source reachability over the whole OptiScaler tree (no build needed):
- DlssNrSkinDetail, DlssNrSkinColour, DlssNrEnvironmentDetail, DlssNrEnvironmentColour and DlssNrMaxRatio are read only
  by Config and by DlssNr_Dx12::Dispatch, whose only instance (g_compose) is never constructed, so their resolve never
  runs; no AMD bridge, engine backend or Mochizuki runtime file reads them.
- DlssNrTransferStrength and DlssNrColourStrength additionally reach the Mochizuki compatibility host
  (LmxxfBackend, transfer_strength / color_strength).
Result printed as the gate finding; the test fails if any of this changes (then C2 has to be looked at again)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEAD = ('DlssNrSkinDetail', 'DlssNrSkinColour', 'DlssNrEnvironmentDetail', 'DlssNrEnvironmentColour', 'DlssNrMaxRatio')
LIVE = ('DlssNrTransferStrength', 'DlssNrColourStrength')
DX12 = 'OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp'


def sources():
    for path in (ROOT / 'OptiScaler').rglob('*'):
        if path.suffix in ('.h', '.hpp', '.cpp', '.inc') and path.is_file():
            yield path.relative_to(ROOT).as_posix(), path.read_text(errors='replace')


def body(text, signature):
    start = text.index(signature)
    open_brace = text.index('{', start)
    depth, end = 1, open_brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    files = dict(sources())
    users = {key: sorted(p for p, t in files.items() if key in t) for key in DEAD + LIVE}
    for key in DEAD:
        assert users[key] == sorted(['OptiScaler/Config.cpp', 'OptiScaler/Config.h', DX12]), (key, users[key])
    for key in LIVE:
        assert users[key] == sorted(['OptiScaler/Config.cpp', 'OptiScaler/Config.h', DX12,
                                     'OptiScaler/dlssnr/backend/LmxxfBackend.cpp']), (key, users[key])
    dx12 = files[DX12]
    dispatch = body(dx12, 'void DlssNr_Dx12::Dispatch(ID3D12GraphicsCommandList* cmdList')
    outside = dx12.replace(dispatch, '')
    for key in DEAD + LIVE:
        assert key not in outside, key          # read only inside the composition pass
    constructed = [p for p, t in files.items()
                   if re.search(r'g_compose\s*=|g_compose\.reset\(\s*new|make_unique<DlssNr_Dx12>|new DlssNr_Dx12', t)]
    assert not constructed, constructed       # the composition pass is never created
    assert 'g_compose->' not in dx12 and 'DlssNr_Dx12::Dispatch' not in ''.join(t for p, t in files.items() if p != DX12)
    lmxxf = files['OptiScaler/dlssnr/backend/LmxxfBackend.cpp']
    assert 'fi.transfer_strength' in lmxxf and 'fi.color_strength' in lmxxf
    print('GATE: SkinDetail, SkinColour, EnvironmentDetail, EnvironmentColour, MaxRatio -> no effect on the user path '
          '(only DlssNr_Dx12::Dispatch, never constructed)')
    print('GATE: TransferStrength, ColourStrength -> reach the Mochizuki compatibility host (LmxxfBackend)')
    print('PASS test_calibrator_gate116')


if __name__ == '__main__':
    sys.exit(main())
