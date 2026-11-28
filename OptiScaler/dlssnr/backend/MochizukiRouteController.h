#pragma once
#include <cstdint>
#include <memory>
#include <string>
#include "NrLiveSwitch.h"

namespace DlssNr::Backend
{
class LmxxfBackend;

// Called after an atomic settings transaction; never waits for a GPU or loads a
// DLL on the menu thread. Generation changes invalidate route admission first.
void MochizukiSettingsChanged() noexcept;
// A committed edit proven to contain only live compatibility controls. This
// wakes the file observer but never reopens or supersedes a pending generation.
void MochizukiLiveSettingsChanged() noexcept;
std::uint64_t MochizukiSettingsGeneration() noexcept;
bool MochizukiOpenNativeControls() noexcept;
std::string MochizukiRouteStatus();

// Starts the resident, Mochi-only route coordinator outside the loader lock.
// Compatibility-only/helper processes need no native plugin initialization.
void MochizukiStartRoutes() noexcept;
void MochizukiSelectionChanged() noexcept;
bool MochizukiNativeDrained() noexcept;
bool MochizukiCompatibilityRequested() noexcept;
inline Live::Request MochizukiFrameRequest(Live::Request request) noexcept
{
    if(request.kind==Kind::Mochizuki && !MochizukiCompatibilityRequested())request.kind=Kind::Off;
    return request;
}

std::uint64_t MochizukiFrameEnter(std::uintptr_t owner) noexcept;
void MochizukiFrameExit(std::uintptr_t owner,std::uint64_t call,bool retired) noexcept;
class MochizukiFrameOwnerScope
{
    const Live::Owner& owner_;
    const bool& pending_;
    std::uintptr_t identity_;
    std::uint64_t call_;
  public:
    MochizukiFrameOwnerScope(const Live::Owner& owner,const bool& retirementPending) noexcept
        :owner_(owner),pending_(retirementPending),identity_(reinterpret_cast<std::uintptr_t>(&owner)),
         call_(MochizukiFrameEnter(identity_)) {}
    ~MochizukiFrameOwnerScope()
    {
        // Cancel clears Source; its explicit retirement flag stays set until
        // both actual GPU quiescence and RetireGeneration have succeeded.
        const bool retired=owner_.Active()==Kind::Off && !pending_ &&
            (owner_.CurrentPhase()==Live::Phase::Running || !owner_.CurrentSource().identity);
        MochizukiFrameExit(identity_,call_,retired);
    }
    MochizukiFrameOwnerScope(const MochizukiFrameOwnerScope&)=delete;
    MochizukiFrameOwnerScope& operator=(const MochizukiFrameOwnerScope&)=delete;
};

struct MochizukiRouteRegistration;
std::shared_ptr<MochizukiRouteRegistration> MochizukiRegisterCompatibility(LmxxfBackend*);
void MochizukiBeginCompatibilityDetach(const std::shared_ptr<MochizukiRouteRegistration>&) noexcept;
void MochizukiDetachCompatibility(const std::shared_ptr<MochizukiRouteRegistration>&,
                                  bool drained) noexcept;

class MochizukiCompatibilityLease
{
    bool held_ = false;
  public:
    MochizukiCompatibilityLease() noexcept;
    ~MochizukiCompatibilityLease();
    MochizukiCompatibilityLease(const MochizukiCompatibilityLease&) = delete;
    MochizukiCompatibilityLease& operator=(const MochizukiCompatibilityLease&) = delete;
    explicit operator bool() const noexcept { return held_; }
};
}
