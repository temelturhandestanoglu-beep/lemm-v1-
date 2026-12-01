#!/usr/bin/env python3
"""1.1.6 H1: the D3D11 bridge waits only for the FG swapchain's own back buffers.

Runs the production WaitForFgBackBuffers (dx11_with_dx12_sc.cpp) against fake swapchains: with 3 buffers GetBuffer
is never called past index 2; an unknown count (GetDesc failing or 0) keeps the old 8; more than 8 is capped at 8."""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def block(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


PROGRAM = r'''#include <algorithm>
#include <cassert>
#include <cstdio>
#include <vector>
using UINT=unsigned;using HRESULT=long;
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define IID_PPV_ARGS(p) (p)
#define LOG_DEBUG(...) ((void)0)
#define LOG_WARN(...) ((void)0)
struct DXGI_SWAP_CHAIN_DESC{UINT BufferCount=0;};
struct ID3D12Resource{unsigned refs=1;unsigned Release(){return --refs;}};
struct IDXGISwapChain{
    UINT count=3;bool descFails=false;std::vector<UINT> asked;ID3D12Resource buffers[16];
    HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* d){if(descFails)return -1;d->BufferCount=count;return 0;}
    HRESULT GetBuffer(UINT i,ID3D12Resource** out){asked.push_back(i);*out=&buffers[i];buffers[i].refs=2;return 0;}
};
void Sleep(unsigned){}
// @FUNCTION@
UINT MaxAsked(IDXGISwapChain& s){UINT m=0;for(auto i:s.asked)m=std::max(m,i);return m;}
int main(){
    IDXGISwapChain three;WaitForFgBackBuffers(&three);
    assert(!three.asked.empty() && MaxAsked(three)==2);
    IDXGISwapChain unknown;unknown.descFails=true;WaitForFgBackBuffers(&unknown);assert(MaxAsked(unknown)==7);
    IDXGISwapChain zero;zero.count=0;WaitForFgBackBuffers(&zero);assert(MaxAsked(zero)==7);
    IDXGISwapChain many;many.count=12;WaitForFgBackBuffers(&many);assert(MaxAsked(many)==7);
    std::puts("PASS buffer count");
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    source = (ROOT / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
    function = block(source, 'void WaitForFgBackBuffers(IDXGISwapChain* swapchain)')
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        out.mkdir(parents=True, exist_ok=True)
        (out / 'buffers.cpp').write_text(PROGRAM.replace('// @FUNCTION@', function))
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', str(out / 'buffers.cpp'), '-o', str(out / 'buffers')], check=True)
        subprocess.run([str(out / 'buffers')], check=True, timeout=60)
    print('PASS test_fg_backbuffer_count116')


if __name__ == '__main__':
    sys.exit(main())
