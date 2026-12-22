"""The DX11 to DX12 bridge finds the size of a 0 x 0 resize before anything else uses it (tests/window_size217.cpp shows
on Windows what happened without it)."""
from pathlib import Path
import re

source = (Path(__file__).resolve().parents[1]/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text(encoding='utf-8-sig')
for name in ('ResizeBuffers', 'ResizeBuffers1'):
    start = source.index(f'HRESULT STDMETHODCALLTYPE Dx11wDx12SC::{name}(')
    body = source[start:source.index('\n}\n', start)]
    call = body.find('SizeOfWindow(_fgSwapChain, _handle, Width, Height);')
    assert call > 0, f'{name}: 0 x 0 reaches the hidden window'
    later = [m.start() for m in re.finditer(r'IsSame\(|_real3?->ResizeBuffers1?\(|_fgSwapChain->ResizeBuffers\(', body)]
    assert later and call < min(later), f'{name}: the size is used before it is known'
    # No swapchain call under the present lock.
    assert call < body.index('presentResizeLock'), name
print('PASS both resize entry points of the DX11 to DX12 bridge')
