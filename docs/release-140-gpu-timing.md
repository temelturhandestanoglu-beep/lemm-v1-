# 1.4.0 completed Stage and Vulkan bridge GPU timing

The runtime measures completed command intervals using its existing three command slots and their completion fences. Timing is optional: unsupported timestamps, invalid timestamp properties or query-pool allocation failure leave NR available and timing unknown. No extra fence wait, device-idle wait or query `WAIT` flag is introduced.

Each slot owns four timestamp endpoints in one bounded 12-query pool. Its recorded reset does **not** establish freshness. Pending identity is armed only after `vkQueueSubmit` succeeds; the dropped-submit hook never arms it. The existing slot-reuse fence wait or successful Drain is the completion authority. Query results are consumed once before fence/query reuse. A failed subsequent D3D12 queue `Wait` does not erase a real submitted job. Timeout retains the pending job; lost-device publication is rejected. Cancellation/unsubmitted recordings cannot inherit old ready results.

Stage endpoints enclose all of `RecordReno`: exposure, codec, actual neural/warm-up work, first-candidate work and Stage final transfer. Bridge endpoints additionally enclose upload/padding, native or Stage work, output conversion/copies and optional first-output copy. Native mode has bridge timing only. TOP/BOTTOM pipeline timestamps include dependencies/overlap within the interval; these are elapsed GPU command intervals, not exclusive per-kernel sums. They exclude external D3D12/game/FG/Present/scanout and do not measure physical input/display latency or prove frame-cap headroom.

Timestamp availability, positive finite `timestampPeriod`, and `timestampValidBits` (36–64) are checked. Arithmetic masks the hardware counter, including a separate 64-bit-safe mask. An actual host monotonic interval from **before submit** to **after completed-query retrieval**, plus a conservative 2 ms clock-resolution margin, must be shorter than one hardware-counter wrap. The GPU delta must also fit that bound. Otherwise timing is unknown; a modular delta alone cannot rule out multiple wraps. Host elapsed time is only a validity bound, never substituted for GPU milliseconds.

Statistics contain up to 120 unique valid completions of one session/model/settings/extent/actual-pass/actual-dispatch/reset/route class. Dispatch count includes observed warm-up work. New prepared model/settings/extent/route invalidates the previous window before recording; recording selects the actual work class. A submission-serial floor prevents late jobs from an earlier instance of the same class reviving a window. Reads do not add samples. Latest flags may be unknown while historical valid sample counts remain available.

Legacy `gpu_ms_median`/`gpu_ms_p95` remain network-callback fields. The core accessor lacks submit/fence-linked recording identity, so these fields are now zero/unavailable. They are never repurposed as whole-Stage fields. UI and runtime text explicitly call this unknown.

## Append-only ABI

Controls remain **524 bytes**. Info is **728 bytes**; all existing offsets through byte 623 remain unchanged. `MOCHIZUKI_NR_FEATURE_STAGE_TIMING=4` advertises the new protocol, not device-specific availability. Existing capability bits remain `ANY_QUEUE=1` and `OBSERVED_WORK=2`; bit 8 is unallocated by this task. New Fast methods/controls/capacity are not implemented here.

| Offset | Field | Type / meaning |
|---:|---|---|
| 624 | timing_flags | u32; bit 0 latest Stage valid, bit 1 latest bridge valid |
| 628 | stage_samples | u32; bounded valid Stage count |
| 632 | bridge_samples | u32; bounded valid bridge count |
| 636 | timing_passes | u32; actual applied output passes |
| 640 | timing_dispatches | u32; observed network dispatches, including warm-up |
| 644 | timing_class | u32; bit 0 reset class, bit 1 RenoDX Stage route |
| 648 | stage_ms_median | float |
| 652 | stage_ms_p95 | float |
| 656 | bridge_ms_median | float |
| 660 | bridge_ms_p95 | float |
| 664 | timing_session | u64; session lifetime |
| 672 | timing_job | u64; prepared job generation |
| 680 | timing_frame | u64; source frame ID |
| 688 | timing_model_generation | u64; selected installed model |
| 696 | timing_settings_generation | u64; immutable prepared settings |
| 704 | timing_width | u32; actual source width |
| 708 | timing_height | u32; actual source height |
| 712 | timing_completed_serial | u64; real successful submit serial |
| 720 | timing_stage_ms | float; latest completed Stage, requires flag |
| 724 | timing_bridge_ms | float; latest completed bridge, requires flag |

`MOCHIZUKI_NR_INFO_TIMING_BYTES=728`. Whole-field ends after the old 624-byte layout are: 628, 632, 636, 640, 644, 648, 652, 656, 660, 664, 672, 680, 688, 696, 704, 708, 712, 720, 724, 728. GetInfo writes only complete fields fitting caller capacity. Consumers should require the complete extension before using timing. Zero milliseconds with a valid flag is a measured zero at the device's precision; clear flags mean unknown.

Capture schema v1 writers retain the supported runtime-declared Info length (and zero absent tails); readers preserve exact 616- and 624-byte historical Info records, add 728, read declared bytes only and zero absent tails. Unknown/partial layouts remain rejected. The model-telemetry owner copies only its historical extension through byte 623 so it cannot overwrite the appended timing owner.

## Reproducible focused verification

`python tests/test_nr_stage_timing_140.py --out <evidence>` executes production state/ABI/optional-resource fixtures under UBSan and actual SwiftShader query/fence execution. Software Vulkan confirms that a newly recorded, unsubmitted reset leaves old results available, but those results cannot become a new sample. Its synthetic buffer fill is **not** a shipping Stage/model/hardware execution claim.

`tests/test_mochizuki_fast_status.py` executes production GetInfo and submit-tail bodies, including dropped-submit, submit failure and successful submit followed by D3D queue-Wait failure. Capture fixtures cover old/new records and malformed/truncated bodies. Turkish catalogue/format/glyph tests and Windows x64 runtime/menu compilation provide separate UI/build evidence. Physical Windows/game/RX 9070 XT latency or performance is not measured by these tests.
