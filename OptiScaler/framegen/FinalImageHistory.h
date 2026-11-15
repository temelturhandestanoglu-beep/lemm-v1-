#pragma once
#include <atomic>
#include <array>
#include <cstdint>
#include <mutex>

namespace fg {
// Only generic final-image consumers use this latch. Native XeFG keeps its
// stronger source/cut admission proof. A tag/dispatch is not a present receipt.
class FinalImageHistory
{
  public:
    static constexpr int SlotCount=4;
    struct Ticket
    {
        std::uint64_t owner=0,frame=0,generation=0;
        int ring=-1;
        bool operator==(const Ticket&) const = default;
    };

  private:
    inline static std::atomic<std::uint64_t> nextOwner{0};
    const std::uint64_t owner=++nextOwner;
    mutable std::mutex mutex;
    std::uint64_t requested=1,acknowledged=0;
    std::array<Ticket,SlotCount> staged{};

  public:
    void Observe(bool discontinuity)
    {
        std::lock_guard lock(mutex);
        // A clean newer input does not invalidate a reset-bearing older input
        // that the provider may still legitimately select from its queue.
        if(discontinuity) { ++requested; staged={}; }
    }

    bool Prepare(std::uint64_t frame,int ring)
    {
        std::lock_guard lock(mutex);
        if(ring<0 || ring>=SlotCount || !frame) return true;
        staged[ring]={owner,frame,requested,ring};
        return requested!=acknowledged;
    }

    Ticket Capture(std::uint64_t frame,int ring) const
    {
        std::lock_guard lock(mutex);
        if(ring<0 || ring>=SlotCount) return {};
        const auto& ticket=staged[ring];
        return ticket.frame==frame && ticket.ring==ring ? ticket : Ticket{};
    }

    bool Acknowledge(Ticket ticket,bool prepared,std::int64_t result)
    {
        std::lock_guard lock(mutex);
        if(!prepared || result!=0 || !ticket.frame || ticket.owner!=owner ||
           ticket.ring<0 || ticket.ring>=SlotCount || ticket.generation!=requested ||
           ticket!=staged[ticket.ring])
            return false;
        acknowledged=ticket.generation;
        staged[ticket.ring]={};
        return true;
    }
};
}
