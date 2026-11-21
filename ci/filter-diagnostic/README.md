# Standalone D3D12 storage-filter diagnostic

Purpose: identify the actual filter fields behind native run 44908858137's
`storage filter did not match requested serious severities` failure.

This standalone program enables the real D3D12 debug layer, creates a WARP
device, requires ID3D12InfoQueue1, and writes four JSON snapshots to stdout:
`fresh`, `after_add`, `after_clear`, and `after_clear_add`. Every snapshot
includes all Allow/Deny category, severity and ID counts and numeric values,
in the order returned by GetStorageFilter. No filtering assumption is used
as an acceptance condition. The requested severity order is CORRUPTION, ERROR.

It also prints the SDK's D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS enum value,
registers and unregisters a callback using that value, and records completion.
Exit zero only means these API calls and dumps completed. This program does
not load product code, submit GPU work, test resource lifetime, run a game,
or establish product/vendor/physical-GPU acceptance.

The branch-scoped Windows-2025 workflow has read-only contents permission.
MSVC compiler/SDK, source SHA256, binary SHA256, hosting commit and run ID are
written directly to the job log. No artifact upload is used.

Microsoft references:
- https://learn.microsoft.com/en-us/windows/win32/api/d3d12sdklayers/nf-d3d12sdklayers-id3d12infoqueue-getstoragefilter
- https://learn.microsoft.com/en-us/windows/win32/api/d3d12sdklayers/nf-d3d12sdklayers-id3d12infoqueue-addstoragefilterentries
- https://learn.microsoft.com/en-us/windows/win32/api/d3d12sdklayers/nf-d3d12sdklayers-id3d12infoqueue-clearstoragefilter
- https://github.com/microsoft/DirectX-Specs/blob/master/d3d/MessageCallback.md
