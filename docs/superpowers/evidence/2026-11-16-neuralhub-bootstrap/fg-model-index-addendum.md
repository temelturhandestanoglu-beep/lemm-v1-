# NeuralHub pre3: imported FG model index and directory isolation

## Decision

**The exact supplied pre3 host supports separate settings and imported-model roots in HostStart ABI1.** `StoreDirectory` (+0x08) supplies `settings.ini`; `DataDirectory` (+0x18) supplies `index.ini` and the indexed model file. Therefore a private per-mod StoreDirectory can isolate host-wide settings such as Overlay.ToggleKey while DataDirectory points at the user's existing imported model directory. This is a static path-contract finding, not a game/GPU acceptance result or a guarantee that the entire host never writes anywhere under DataDirectory.

Only the previously hash-verified supplied `neuralhub_host.dll` was inspected:

`5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b`, 12,127,744 bytes. All offsets below are RVAs; image base is 0x180000000. No DLL was loaded or executed. No product source was edited.

## Exact index contract

The FG model preparation function calls RVA **0x8a190** at **0x4db75**, passing section `"fg"` in RCX and an output record in RDX. The output record contains three 32-byte `std::string` values: File at +0x00, Sha256 at +0x20, FileVersion at +0x40. This is an observed internal data flow, not a proposed external function ABI.

The index is **DataDirectory + `index.ini`**. It is an INI, not JSON. The lookup keys and checks are:

| INI field | Evidence | Host check at this parser boundary |
|---|---|---|
| `[fg]` | Caller 0x4db68..0x4db75; saved section 0x8a1b6, passed as R8 at 0x8a2b7 / 0x8a365 / 0x8a417 | Same section for all three lookups |
| `File` | Literal RVA 0xb10971; call 0x8a2ba to INI string helper 0xb67a0 | String length must be nonzero, 0x8a4b2 |
| `Sha256` | Literal RVA 0xb1939a; call 0x8a368 | String length must be exactly 64, 0x8a4bb |
| `FileVersion` | Literal RVA 0xb0b656; call 0x8a41a | Read into record; no nonempty/version constraint in this parser's success expression |

Missing fields use the empty-string default at literal RVA 0xb285b9. The final return at 0x8a4fe..0x8a501 is `(File.length != 0) && (Sha256.length == 64)`. The length test alone is not proof that the model bytes match the SHA text. An adapter creating or checking this record should calculate and verify the real SHA-256 itself; inventing 64 characters would not establish model identity.

Template, with deliberately non-runnable placeholder values:

```ini
[fg]
File=<existing relative model path under DataDirectory>
Sha256=<actual 64-hex-character SHA-256 of that model>
FileVersion=<existing imported model version text>
```

The supplied index reader does not require extra fields to pass this import-record check. Further weight parsing and GPU preparation can still fail. This finding does not claim that every NVIDIA DLSSG file or version contains compatible weights.

## Why DataDirectory is the root

In common bootstrap RVA 0x5e7e0, the matched HostArgs pointer is held in R14:

1. **0x5e998..0x5e99b** records whether HostArgs is non-null into host-mode byte **0xb7a940**.
2. **0x5e9a4** loads `[R14+0x18]`, the matched stub's DataDirectory field.
3. **0x5e9c2** converts that UTF-16 string to UTF-8 through 0xa2db0.
4. **0x5eb07 / 0x5eb0e** store the converted string in global **0xb7a8e0** (length at 0xb7a8f0, capacity at 0xb7a8f8).
5. **0x8a1ba / 0x8a1d7 / 0x8a1de** read that same string. **0x8a27f..0x8a294** append the literal `index.ini`.

No directory separator is inserted at this boundary. Supply a normalized DataDirectory with a trailing `\`, as the official matching stub does.

The model path is similarly a plain concatenation. **0x4dd53..0x4dd76** selects and copies DataDirectory; **0x4dd7b..0x4dd87** appends the `File` value; 0x4dd8c terminates it. It is **DataDirectory + File**, not a filesystem API that discards the root when File is absolute. Therefore preserve the existing relative `File` value. Putting a full absolute model path into File is not a supported redirection at this boundary.

The composed path is retained at **0x4de12..0x4de19**, converted for filesystem access at **0x4de3f**, and leads to the actual FG weight parser call **0x4df69 → 0x19b680 → 0x1a2420**. The parser's result is stored in FG weights-ready byte **0xb78ec1** at **0x4df6e**. An index accepted by 0x8a190 is consequently only an earlier gate.

In HostStart mode, import lookup failure is terminal for this model preparation attempt: **0x4db7a..0x4dbc3** tests the false result and host-mode byte, then selects the message `nvngx_dlssg.dll not imported (import it in NeuralHub: Settings)` and returns through the failure path. The later hardcoded `nvngx_dlssg.dll` fallback belongs to the non-HostStart legacy path. Mere presence of a file named `data/nvngx_dlssg.dll` cannot replace a valid `[fg]` index record in HostStart mode.

## Why settings can remain private

**0x5ed4c** separately loads `[R14+0x08]`, the matched stub's StoreDirectory. It is converted at 0x5ed6e and kept in a different local string. In host mode **0x5fb98..0x5fc85** copies this string, **0x5fc8a..0x5fca1** appends `settings.ini`, and **0x5fd01** saves the result in global **0xb7a8a0**.

Settings lookup uses this separate global: **0xd61ce..0xd61e9** selects 0xb7a8a0 in host mode and calls the INI lookup helper. Initial settings loading also explicitly uses 0xb7a8a0 at **0xf1785..0xf179a**. Neither use redirects the imported-model global 0xb7a8e0.

Like DataDirectory, StoreDirectory needs a trailing separator for this plain concatenation. The custom IniPath (+0x20), LogPath (+0x28), and matching RuntimeDirectory (+0x10) remain separate bootstrap inputs; changing StoreDirectory is not a substitute for supplying those fields correctly.

## Reuse versus strict no-write model storage

**Established:** a private StoreDirectory plus the original DataDirectory reuses the existing `[fg]` record and original indexed model without editing the user's global `settings.ini`. The observed index function performs INI reads; the path concatenation does not rewrite the index.

**Not established:** the entire host is guaranteed never to write under the original DataDirectory. A general helper **0x8a560** constructs `DataDirectory + "cache\\" + kind + "-" + record.Sha256 + ".bin"` (root read 0x8a583, `cache\` append 0x8a656..0x8a666, SHA append 0x8a75f onward, suffix 0x8a840). Its direct callers in the full disassembly are 0x15c3b, 0x213a3, 0x228cd, 0x427f3 and 0x43d1d. The directly inspected FG weights path 0x4df69 → 0x19b680 does not call this helper. That absence does not prove an exhaustive absence of writes after global bootstrap, other feature registration, shader preparation, or later rendering.

If strict isolation of user model storage is required before running the candidate, the bounded alternative is **private DataDirectory containing a verified copy of the existing indexed FG model and a private `[fg]` index**, with its File entry relative to that private root. Calculate/verify the copied file's actual SHA, preserve the original version text, and keep the user's original model/index untouched. A minimal private index that merely puts an absolute original model path in File will not work with the observed concatenation. Do not use a hard link to claim isolation from possible writes to the original file.

This alternative isolates file modifications; it does not resolve the separately documented NGX/global hook, first-Present, or real MFG output acceptance questions.

## Evidence files and bounded checks

- `fg-model-index-and-path.asm`: full index reader, INI helper call boundary, FG model path and early import gate.
- `host-data-and-settings-roots.asm`: HostArgs field-to-global assignments and settings read callsites.
- `host-model-cache-path.asm`: cache name construction and its direct callers, plus FG parser entry.
- `referenced-strings.json`: literal File/Sha256/FileVersion values extracted from the supplied binary.
- `extract_evidence.py`: reproduces the excerpts after verifying exact host/stub hashes.

Before bootstrap, the candidate can check original DataDirectory/index.ini, parse `[fg]`, require a nonempty confined relative File, verify the file exists and its actual SHA matches Sha256, and report unsupported/missing models truthfully. Real acceptance still requires a supported model, successful bootstrap and weights readiness, correct queue/resource/Present behavior, and measured generated output frames in a game. No such runtime result was produced by this read-only task.
