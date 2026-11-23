#pragma once
#include "FoveationMath.h"
#include "../backend/LegacyFrameHistory.h"
#include <mutex>
#include <string_view>

namespace AmdPreSr::Foveation
{
enum class Reason { Off, Unsupported, WaitingForGpu, Recorded, Submitted, Failed, UnprovenOwnership };
struct Snapshot
{
    Reason reason = Reason::Off;
    // Requested shape and the actual input returned to the runtime are separate.
    // On a safe bypass grid is the identity grid, even with an active requestedGrid.
    Grid requestedGrid{}, grid{};
    std::uint64_t recordings = 0, submissions = 0;
};
inline bool Supported(DlssNr::LegacyFrame::Transport route, std::string_view drsMode = "auto", bool ownedD3D12 = false)
{
    // The runtime's "always" DRS mode can retain its historical maximum allocation
    // after the host starts submitting smaller inputs. That does not prove lower
    // network work, so leave the user's DRS setting intact and bypass this feature.
    if (drsMode != "auto" && drsMode != "exact") return false;
    if (route == DlssNr::LegacyFrame::Transport::Dx11 || route == DlssNr::LegacyFrame::Transport::Dx12) return true;
    // These origins are supported only after the existing bridge has produced
    // an owned D3D12 recording queue/resource with the return fence chain. This
    // is an execution capability, not a claim of native Vulkan/GL warp shaders.
    return ownedD3D12 && (route == DlssNr::LegacyFrame::Transport::Dx9 ||
        route == DlssNr::LegacyFrame::Transport::Dx9Host || route == DlssNr::LegacyFrame::Transport::OpenGL ||
        route == DlssNr::LegacyFrame::Transport::Vulkan);
}
struct Report
{
    std::uintptr_t context = 0;
    int selectedProfile = 0;
    bool pathSupported = false, networkRecorded = false, imageRecorded = false;
    bool publicOutputRecorded = false;
    double atMs = 0;
    Snapshot pass{};
    // Accept a reduced input and its unwarp with either network recording or public output evidence.
    // It does NOT prove GPU completion, screen presentation, image quality or a speedup.
    bool ReductionRecorded() const
    {
        return selectedProfile >= 1 && selectedProfile <= 3 && pathSupported &&
               (networkRecorded || publicOutputRecorded) && imageRecorded && pass.grid.Active() &&
               (pass.reason == Reason::Recorded || pass.reason == Reason::Submitted);
    }
};
class ReportStore
{
    mutable std::mutex mutex;
    Report report{};
  public:
    void Publish(const Report& value) {std::lock_guard lock(mutex); report=value;}
    Report Read() const {std::lock_guard lock(mutex); return report;}
    void Reset(std::uintptr_t context)
    {std::lock_guard lock(mutex); if(report.context==context)report={};}
};
// The menu reads a copied CPU report. It never locks the recording/GPU-pass owner.
inline ReportStore PublishedReport;
} // namespace AmdPreSr::Foveation
