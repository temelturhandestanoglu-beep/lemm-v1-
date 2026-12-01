#!/usr/bin/env python3
"""1.1.6 H3: the D3D12 menu records ImGui texture uploads on its own frame command list, with no CPU wait.

Source check of OptiScaler/include/imgui/imgui_impl_dx12.cpp (the D3D12 backend cannot be built without the Windows
SDK here): RenderDrawData routes texture updates to the frame's list; on that path the upload copy is recorded and the
function returns before any Close / ExecuteCommandLists / Signal / WaitForSingleObject, and no fence, event, allocator
or list is created for it; the upload buffer is released only frames later (and all of them on invalidate/shutdown).
The public ImGui_ImplDX12_UpdateTexture keeps the old waiting path."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'OptiScaler/include/imgui/imgui_impl_dx12.cpp'


def body(text, signature):
    start = text.rindex(signature)  # the definition follows any forward declaration
    open_brace = text.index('{', start)
    depth, end = 1, open_brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[open_brace:end]


def main():
    text = SOURCE.read_text()
    render = body(text, 'void ImGui_ImplDX12_RenderDrawData(ImDrawData* draw_data, ID3D12GraphicsCommandList* command_list)')
    assert 'ImGui_ImplDX12_UpdateTextureOnList(tex, command_list);' in render
    assert 'ImGui_ImplDX12_UpdateTexture(tex);' not in render
    assert render.index('ImGui_ImplDX12_ReleaseRetiredUploads(bd, false);') < render.index('UpdateTextureOnList')

    public = body(text, 'void ImGui_ImplDX12_UpdateTexture(ImTextureData* tex)')
    assert 'ImGui_ImplDX12_UpdateTextureOnList(tex, nullptr);' in public

    update = body(text, 'static void ImGui_ImplDX12_UpdateTextureOnList(ImTextureData* tex, ID3D12GraphicsCommandList* target_list)')
    early = update.index('if (target_list != nullptr)')
    early_block = update[early:update.index('return;', early)]
    for waiting in ('->Close()', 'ExecuteCommandLists', '->Signal(', 'WaitForSingleObject', 'SetEventOnCompletion'):
        first = update.find(waiting)
        assert first == -1 or first > early, waiting
        assert waiting not in early_block, waiting
    assert 'RetiredUploads.push_back(uploadBuffer);' in early_block and 'uploadBuffer = nullptr;' in early_block
    # Fence, event, allocator and list exist only on the caller-less path.
    own = update[update.index('if (cmdList == nullptr)'):]
    own = own[:own.index('cmdList = cleanup.list;')]
    for created in ('CreateFence(', 'CreateEvent(', 'CreateCommandAllocator(', 'CreateCommandList('):
        assert update.count(created) == own.count(created) == 1, created

    release = body(text, 'static void ImGui_ImplDX12_ReleaseRetiredUploads(ImGui_ImplDX12_Data* bd, bool all)')
    assert re.search(r'bd->RetiredUploadsFrame\[i\] \+ bd->numFramesInFlight \+ 2 <= bd->UploadFrame', release)
    assert 'ImGui_ImplDX12_ReleaseRetiredUploads(bd, true);' in body(text, 'void    ImGui_ImplDX12_InvalidateDeviceObjects()')
    assert 'ImGui_ImplDX12_ReleaseRetiredUploads(bd, true);' in body(text, 'void ImGui_ImplDX12_Shutdown(')
    print('PASS test_imgui_dx12_upload116 (source only)')


if __name__ == '__main__':
    sys.exit(main())
