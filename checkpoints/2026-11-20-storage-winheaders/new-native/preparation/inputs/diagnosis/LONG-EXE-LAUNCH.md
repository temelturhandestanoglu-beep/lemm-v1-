# Long EXE process-launch boundary

## Actual second-attempt result

Run `44835183820` / job `136629653387`, hosting commit `4f84559bbd1efadf98904b74086411961812c75f`, completed exact source hash verification and MSVC compilation. `drive-root-parent`, `unicode-case-trailing`, `actual-exe-path` and `actual-dll-path` passed. The next `.NET Process.Start` call rejected the 368-UTF-16-unit EXE pathname with a filename/extension-too-long error. The long-EXE test body had not run. The long fixture DLL pathname was 369 units. This is a harness launch failure; it does not demonstrate a production storage-helper failure.

The recorded environment was Windows 10.0.26100.0, PowerShell 7.6.10 and MSVC tools 14.52.37025. The third attempt additionally records the .NET runtime description. Existing failed evidence is unchanged in `remote-run2-failed/`; the payload and receipt are preserved in `frozen-upload-attempt2/`. `attempt2-preserved/HISTORY-MANIFEST.json` binds 35 historical inputs.

## Primary sources and conclusion

- [Microsoft CreateProcessW contract](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): the command-line module token is limited to MAX_PATH when `lpApplicationName` is null. When both parameters are supplied, the application-name parameter identifies the executable and the command-line parameter carries its arguments. The Unicode command buffer must be writable; returned process/thread handles require closing.
- [Official .NET runtime v10.0.0 implementation](https://raw.githubusercontent.com/dotnet/runtime/v10.0.0/src/libraries/System.Diagnostics.Process/src/System/Diagnostics/Process.Windows.cs): `StartWithCreateProcess`, at the call around line 585, supplies null as the first `CreateProcess` argument and passes the constructed command line separately. This tagged implementation is primary source evidence for the launcher form; it is not claimed to be the exact installed runtime binary's source identity.

**Inference:** an explicit application name avoids the particular documented MAX_PATH condition reached by the current launcher. The public contract does not impose that same condition on this explicit-name form. That makes a native explicit-name launch the correct bounded next experiment. It is not proof that the real long-path child has already started successfully; only the third Windows run can provide that result.

## Narrow change and preserved assertions

The existing probe gains `--launch-long-exe`; no extra payload file or production change is introduced. PowerShell starts the probe at its ordinary short fixture path, and only this launcher mode starts the **real copied long EXE** through `CreateProcessW`, with the extended absolute path as `lpApplicationName`. The long child receives the same case/root/DLL arguments and executes the unchanged `Run` body. Its actual `GetModuleFileNameW` return must still be above 260 UTF-16 units, its file identity must match the child executable, and the unchanged production helper must need at least two buffer queries. A short alias does not stand in for this check.

The launcher duplicates the parent's redirected output/error handles as inheritable handles, supplies an inherited null input handle, and owns every created handle. It waits up to 50 seconds, requests termination for an unsuccessful wait and waits up to five further seconds; the outer PowerShell limit remains 60 seconds. The child's exit code is returned unchanged on normal completion.

The `native_long_exe_launch` event is flushed before process creation. The child then emits its existing `module_query` and `final` events. Only after the child has exited does the parent emit `native_long_exe_exit`. Passing requires exactly one explicit-name launch with a real application pathname above 260 units, exactly one successful-wait exit with child code zero, and all existing module-query/final conditions. Errors or timeouts cannot synthesize a passing final event.

No model, private host, physical GPU, game or full product execution is added. The complete 20-case native result remains pending until root runs the reviewed third-attempt payload.
