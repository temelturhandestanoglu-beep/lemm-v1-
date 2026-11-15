#pragma once

namespace dlssnr::crashsnap
{
// Call from a normal thread, outside DllMain. A successful module pin is required:
// CrashSnap deliberately keeps this DLL mapped until process exit, including after
// Disable, because an already-dispatched VEH callback can still enter its code.
void EnableCrashSnap();

// May be called under the loader lock. It only latches stop and signals an existing
// event; it never joins a thread, closes a published handle or calls into DbgHelp.
void DisableCrashSnap();
}
