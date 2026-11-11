# Native final-image XeFG cut and continuity boundary

This change applies only to native D3D12 final-image processing with the Upscaler input and XeFG output. Game/NGX and Streamline reset inputs, DLSSG, and the D3D9/D3D11 bridge paths retain their existing behavior.

The final-image XeFG reset is selected from the current completed scene-cut event or a discontinuity relative to its last acknowledged real source. General guide low confidence and NR reset flags alone do not request a XeFG reset. The existing low-confidence continuation still requires current motion/depth and a matching submitted guide stamp.

FidelityFX bit 0 is the current cut. Its `0xf` history mask remains the NR/optical-flow reset policy: `1,2,4,8` gives one FG cut event; `1,3` gives two. The F5 event is stamped by its owning submitted fence and recorded source/guide epoch/serial. Peek/consume for NR is unchanged; a previous completed F5 sample is not relabeled as the current source. Only the existing nonpipelined completion branch supplies current cut evidence. No added fence/queue/idle wait is used.

A separate bounded per-provider source sequence observes qualifying real native source entries, including missing guides and real-only exits. It does not alter IFG FrameCount, SDK IDs, or global NR provenance. TEST, lower/generated calls, foreign-owner calls, and the existing rejected nonblocking early-forward path do not enter this sequence. Source/generation, guide epoch, nonincreasing submitted serial, and gaps are discontinuities. The first ordinary successful source starts clean; skipped/failed intervening attempts remain pending.

A candidate attaches its reset to the exact bound FrameKey before mandatory tagging and SDK commit. Last-accepted continuity changes only when that exact prepared owner/epoch/key returns `S_OK` from the original outer Present/Present1. Failed and occluded returns, missing guides, failed tags, old-epoch callbacks, and metadata-only recovery probes never acknowledge it. SDK status-query success and positive generated counts are not prerequisites. This is not scanout evidence. `FGSkipReset` still controls the final SDK constants.

Every scoped early real-only exit calls the existing admission suppression path, preventing an old ring slot from serving as the new source. Existing fresh-probe/later-source recovery is retained. Pending cut/gap state survives until a valid current source is prepared and its original Present succeeds.

For this scope, the existing FG ownership lease now starts before guide preparation and is released on the exact acquired provider after the original return. Owner code 2 alone is not ownership proof. New continuity metadata has a short per-operation mutex that is never held across Render, COM, SDK, diagnostics, or original Present. With explicit `FGUseMutexForSwapchain=false`, NR and original forwarding continue, while this scoped XeFG input stays real-only through existing admission suppression. Its real attempts preserve a pending gap for reenable. The inherited mutex-off SDK/lifetime behavior is not redesigned or claimed newly race-safe.

CPU fixtures exercise production helpers and extracted call seams; selected Windows units cross-compile. No physical GPU/game, AMD/TV latency, scanout, or artifact-elimination result is established.
