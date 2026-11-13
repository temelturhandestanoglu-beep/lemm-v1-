# Host frame generation live transition implementation plan

> Execution: implement sequentially in the isolated fg-live-fix worktree; root authorized the scope.

Goal: ANR / XeMFG selection applies in the existing x86 bridge host without restarting either process.

Design: the host calls an optional export after Present and completion of the shared-frame copy. The existing Dx11wDx12SC wrapper keeps its D3D11 device, hidden swapchain, IPC and shared textures. Only its visible D3D12 presenter is replaced. A request is tied to wrapper identity and producer generation. A single candidate creation is followed by one attempt to restore the previous provider, then a plain D3D12 presenter if necessary. This is rollback, not preservation of the old provider instance after destructive retirement.

Constraints: only the registered OptiScalerDx9Host / Upscaler-input path supports live transitions. Native/game-owned paths retain restart-required text. No process exit, DLL unload, process relaunch, IPC change, fake FG activation or cleared-warning-only changes. Save the new selection after actual presenter creation and hook registration; restore prior configuration on failure. Generated-frame proof still requires a subsequent real frame and SDK telemetry.

Files: new framegen/HostFgSwitch.h contains bounded request and transaction policy; menu_common.cpp queues supported selections; dx11_with_dx12_sc.cpp executes transition and exports the host boundary; FG_Hooks owns checked hook detach/rebind; DLSSG_Dx12 supplies checked Streamline disable/free; host.cpp calls the optional export. Existing capture code is reserved for the NR agent.

- [x] RED: run production selection body and show that it saves config without scheduling a transition. Add production policy tests covering stale generation, competing request, preflight failure, retire failure, candidate failure/rollback and fallback.
- [x] Implement request status, host boundary and actual wrapper rebind with checked GPU fences and provider retirement. Keep prior guides/resources alive until retirement completes.
- [x] Implement checked provider hook detach and creation success checks; restore bindings on rollback.
- [x] Queue menu selection, display applied/pending/failure status, preserve restart text for unsupported paths.
- [x] GREEN: CPU production-body tests, existing FG/menu tests, Windows cross compilation of the five touched core units; the parent rebuilds the host/helper at the final integrated SHA. Windows/GPU runtime tests remain unexecuted.

Review focus: candidate init failure must not persist new config; timeout must precede destructive retirement; stale wrapper/generation must never target a replacement; hook failure must not claim applied; rollback failure must explicitly report plain rendering. SDK calls themselves cannot be canceled safely; bounded waits/attempt counts do not claim a hard end-to-end SDK execution deadline.


Approved terminal recovery: when SDK retirement or candidate cleanup cannot safely release its HWND/context, retain that unsafe provider and its guide resources until process termination, block further live switching, and present through the existing host-owned D3D11 swapchain. Verify the cached HWND, exact class, host PID, parent and client size before retirement; temporarily route that existing hidden window under the existing visible host surface. Recovery requires the window to become visible and returns the actual native Present HRESULT. FG and D3D12 NR are unavailable on this terminal route and are explicitly logged. No new window, process or wire-protocol message is introduced.

Failure limit: ordinary SDK retirement failures use the validated native route without a restart. If the operating system subsequently refuses to show or present that window, the actual failure propagates through the existing Failed acknowledgement and bridge fault handling; recovery may require a restart. This patch does not promise process survival after real device/window failure and never fabricates successful presentation.

Verification: the original menu shortcut first failed because it only saved config (queued=0, saves=1). The final CPU suite executes the real menu shortcut, mailbox/transition policy, complete host boundary, native Present entry and host Reply handling: 12 success/failure/stale cases pass. Seven cases execute the actual fallback window method bodies with modeled Win32 boundaries. The actual hidden-window header is compiled and linked from two translation units at O0/O2, proving shared HWND identity. Existing FG menu policy (17), swapchain hook and lifetime suites also pass. Windows-target compilation passed DLSSG_Dx12, FG_Hooks, dx11_with_dx12_sc, wrapped_swapchain and menu_common; final factory/wrapper/menu recompilation passed after recovery changes. These checks prove code-level provider replacement and failure routing, not actual generated frames or hardware compatibility.

Integration contract: rebuild the x64 OptiScalerDx9Host executable as well as the core/runtime DLL. The sole added optional export is `uint32_t OptiScalerHostPresentBoundary(IUnknown*, uint64_t)`; existing IPC layouts, producer generation, game/host process IDs and shared textures remain unchanged. Old helpers continue working but cannot apply these transitions live.
