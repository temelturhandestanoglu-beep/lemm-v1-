# XeFG per-output producer role: inspected contract

Product baseline: `b3327ed3adf1a177d1e7f2fe4b363a048979b1f5`. Inspection date: 2026-11-25.

The previous code supplied only a repeated game frame ID to AntiLag2. Its first output was therefore inferred to be original. The packaged XeFG producer normally schedules generated outputs before the original. Short groups and interpolation-only debug output also make a guessed last-slot rule insufficient, especially when the aggregate SDK status arrives after presentation.

`XeFGFrameRoleHook` observes the explicit role argument at the native-attempt function. This function publishes the same role through the provider's PresentMon event and calls the selected swapchain's `Present1`. No ETW session or aggregate-count inference is used.

## Binary identity and call contract

| Property | Inspected value |
| --- | --- |
| DLL | `libxess_fg.dll`, 1.3.1.78 |
| File bytes | 22957432 |
| File SHA-256 | `ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27` |
| PE SizeOfImage / TimeDateStamp | `0x15ed000` / `0x69cb0f4d` |
| Function RVA / exclusive end | `0x21f730` / `0x21f9b4` |
| Function bytes / SHA-256 | 644 / `52686e22c2ba7356e9d50f0dfffd0aed1a49608a7b0c8479b4a5146daefbdb25` |
| Relocations in function body | None |

```cpp
std::int32_t present(
    void* context, std::uint32_t sync, std::uint32_t flags,
    std::uint64_t frame, void* parameters, void* admitted,
    std::uint64_t generated);
```

The seventh argument's low byte is the role: zero is original, one is generated. The six preceding arguments and all bits of the seventh are passed unchanged. The native result is returned through EAX; the observer preserves its 32-bit status bits. Names describe observed data flow and do not claim recovered vendor type definitions.

`context+0x18` contains the swapchain. At `0x21f773–0x21f780`, the function first checks the QWORD through argument six and returns when it is zero. The observer mirrors this admission check before adding any COM metadata read. It does not touch a retired swapchain from a closed native record.

The role event selects Original (1) or Intel XeFG (50) from the explicit byte. The call through the swapchain's Present1 vtable slot is at `0x21f95f`. The attached `xefg-native-present.asm` contains the decoded function and instruction bytes. Existing MFG/pacing thunk interception at `0x25c0` is left intact; this hook targets the native body. Both immutable file identity and the complete mapped function are checked before the Detours transaction. A successful installation retains that module for the process lifetime.

## Receipt boundary

The producer creates a thread-local, single-use receipt containing provider, swapchain identity/generation and role. An invalid role or unavailable source creates an invalid receipt, never an inferred original frame. The native call can consume it only at the actual forwarded Present boundary. Local deferrals and DXGI tests do not consume it. Failure and retry each have their own native-attempt scope; there is no phase counter to roll back.

COM metadata lookup is reentrant. The observer masks any enclosing scope before `ReadSource`. At LocalPresent entry, `Scope::Boundary` retains the enclosing receipt and masks it throughout optional work, COM lookups and safety checks. Its `ReadAndTake` checks and consumes that retained receipt only at actual forwarding. A same-source nested callback cannot steal its caller's receipt; a nested producer can still publish its own distinct observation. A generation change during lookup instead yields an unmatched result.

Paused or inactive XeFG can still supply an original output. With AntiLag2 selected, LocalPresent obtains its output queue for that exact-role notification even when interpolation is inactive; the multiplier is then one. The explicit role also remains independent of whether a XeLL batch-marker context is still alive. Reflex's batch attribution and FSR's own explicit AntiLag2 integration keep their separate paths. An unknown role sends no guessed AntiLag2 frame type; it does not switch off the latency provider or change rendering settings.

## Regression evidence and limits

- The baseline producer-consumer probe failed four of six sequences: full/short/generated-only output and a group whose count arrived late.
- After explicit producer observations, the consumer covers full, short, original-only, generated-only, late-count, missing-role, no-batch and no-XeLL cases.
- The actual XeFG Observe body plus production TLS scope covers all seven arguments, exact result, low-byte role, invalid role, missing/foreign/changed source, nested calls, thread isolation, unconsumed expiry, retry, closed admission and metadata reentry.
- The complete production LocalPresent, DLSSG consumer and AntiLag2 marker function are replayed for Present and Present1, including native errors, nonblocking calls, local safety deferrals, resize, route changes, unknown roles, paused XeFG and metadata reentry.

Focused receipts record their exact source hashes and extraction boundaries. The final clean-source CPU/build evidence is authoritative for the delivered revision. CPU substitutes cover Win32, COM, provider and driver boundaries; neither the vendor DLL nor a Windows GPU/display was executed by these local tests. The correction removes a demonstrated wrong-role inference. It is not a physical FPS or latency measurement.
