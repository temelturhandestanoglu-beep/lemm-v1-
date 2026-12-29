#pragma once
#include <d3d12.h>
#include "../person/PersonFiles.h"
#include <dxgi.h>
#include <nvsdk_ngx.h>
#include <filesystem>
#include <string>
class Config;
namespace AmdPreSr
{
struct Settings;
}
namespace DlssNr::AmdBridge
{
AmdPreSr::Settings SettingsFromConfig(const Config& cfg, float modelScale);
bool HasFiles();
// The submission hook is shared by Mochizuki and OpenRR.
// Install submission expansion before the first wrapped list is exposed. No runtime/Vulkan initialization.
bool EnsureSubmissionHook(ID3D12CommandQueue*);
// [DlssNr] ReserveAtStart, from the game's first D3D12 Present: with NR on and mochizuki before or after the upscaler,
// its backend starts on this queue and builds the network for a frame of the swapchain's size, before the game sizes
// its streaming to the VRAM left. Once per process; a refusal leaves NR to start at its first frame as before.
void ReserveAtStart(IDXGISwapChain*, ID3D12CommandQueue*);
bool Before(ID3D12GraphicsCommandList*, NVSDK_NGX_Parameter*, ID3D12CommandQueue*);
// Post-upscale placement: runs the model over the frame the upscaler (or Ray Reconstruction) has
// already finished, and hands its answer back instead of substituting the upscaler's input. The
// caller owns writing it into the frame, because only it knows that surface's format and state.
// Returns true when the backend owns this frame (result may still be null on a skipped frame).
bool After(ID3D12GraphicsCommandList*, NVSDK_NGX_Parameter*, ID3D12CommandQueue*, ID3D12Resource** outResult);
void Restore(NVSDK_NGX_Parameter*);
bool HasReplacement(NVSDK_NGX_Parameter*);
void InvalidateHistory();
// Backend callback for a game list conclusively discarded without submission.
void DiscardRecording(ID3D12CommandList* list);
// Person protection's state and its worker's (model loaded, CPU time of the last mask), for the menu.
std::string PersonStatus();
Person::Availability PersonAvailability(int model, unsigned faceSize);
Person::Inspection PersonFiles(int model, bool refresh);
bool PersonRunning();
void TraceContextRelease(unsigned int handle, bool after);
std::string Status();
// A note from a path in front of the bridge (the Vulkan seam), shown as Status until the next frame reaches the
// runtime.
void Note(const std::string& text);
// When the stall watch (StallWatch.h) tripped: NR goes off for this session (the INI keeps it), the note below says
// why and the watch is cleared, so NR switched on again retries. Otherwise the note is cleared. True when it stood
// NR down. The upscaler path and NR without upscaling both ask before each frame.
bool StandDownIfTripped();
// Set when the stall watch switched NR off, cleared once NR runs again; what the menu shows next to Enabled.
std::string StandDownNote();
// The runtime's own status line (for mochizuki: network size and time, or the build in progress), refreshed by
// the render thread at most twice a second; empty until a session runs. Never waits on a frame being recorded.
std::string RuntimeStatus();
// True once the process-exit hook has run. Everything after it passes the original colour through.
bool Exiting();
std::string LocalVram(LUID luid);
// Smoothed GPU time the neural work takes on the game's queue per frame, all passes; 0 before the
// first reading.
float NeuralMs();
// The last frame's reading, unsmoothed; 0 when no model has run in the last second (off, refused,
// or another path). What the FPS overlay draws.
float NeuralMsLast();
bool ContinuityRecent();
// A reading the final image took itself (PresentExperimental.h), into the same menu line, overlay line and graph.
void ReportNeuralMs(float ms);
std::string NeuralRuntime();
bool GraphicsRestartNeeded(UINT activePasses);
// One reference, released by the caller. Can be null before an observed submission.
ID3D12CommandQueue* AcquireConfirmedRenderQueue();
void UpdateConfirmedRenderQueue(ID3D12CommandQueue* q);
} // namespace DlssNr::AmdBridge
