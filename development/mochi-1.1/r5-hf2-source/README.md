# R5 HF2 source checkpoint

Original source commit: `43546e726a21f476821dba3357043e17deb9cd22`. Base source commit: `000512c3ee8a0e8dc6db5a396562ace22b37136d`.

This directory is a reproducible source delta, not a claim that the GitHub publication commit is the original source commit. Apply `r5-hf1-to-r5-hf2.patch` to the exact HF1 source; the resulting tree must be `4027a0de4fdbd5e1f04a18aaf7e4e76f025177c6`. The raw commit object is included so its exact identity can be verified. `checkpoint.json` records every changed file and `verification.json` records an isolated index/object-store reconstruction.

## Change and evidence limits

- A lifecycle frame whose worker times out before any WriteFile attempt retires locally without terminating the healthy host. A game-side hard poll before the worker starts remains nonblocking Pending until the worker retires. Input text is restored; no remote ACK or GPU completion is fabricated.
- Once any write attempt occurs, the existing hard-deadline and quarantine behavior remains. Control requests retain their old policy. Gameplay soft/hard deadlines remain 75/200 ms for actual I/O.
- Optional fixed-size shared progress journal preserves the last coherent host/core phase across host exit. It uses authenticated PID/session ownership, a single bound presentation thread, bounded double-buffer reads, and no per-frame disk write or added GPU query.
- Exact transfer/ACK/peer/termination evidence is captured separately. A local hard poll can precede the worker terminal report; in that case terminal=0/localHardExpired=1 is not a completed Win32 failure report.
- NR exceptions are recorded with bounded null-context repetition; E_FAIL is a generic exception marker.
- Existing core export names/ordinals are unchanged. The only new export is LemmylevniAttachHostProgress @1459.

The returned HF1 BOII logs still contain HostLost. The observed game failure cause remains unknown. The separately reproduced no-wire termination defect is fixed; actual Windows/GPU/game stability requires the user's next run.

Only changed BOII binaries are delivered: root x86 dxgi.dll, x64 OptiScaler64/OptiScalerDx9Host.exe and OptiScaler64/OptiScaler.dll. Runtime/model/INI assets are not part of the patch. Build, targeted regression, ABI, independent-review and delivery evidence are published alongside this checkpoint.
