#pragma once
#include <atomic>
#include <cstdint>

// One word is the authority for both the picker and process-wide Daniel availability.
// Every new request or invalidation advances its generation. A worker may only
// replace the exact word it borrowed, including its origin and pending state.
namespace DlssNr::AssetValidity {
enum class Phase : unsigned { Unchecked, Pending, Checked, StartFailed };
enum class Origin : unsigned { None, Picker, Bootstrap, Daniel };
enum class Reason : unsigned { None, Verified, Restart, Binding, Host, Index, Model, Carrier, Error };
struct View {
    std::uint64_t word{};
    Phase State() const { return Phase(word & 3); }
    Origin Source() const { return Origin((word >> 2) & 3); }
    bool Mochi() const { return State()==Phase::Checked && (word & 16); }
    bool Daniel() const { return State()==Phase::Checked && (word & 32); }
    Reason Detail() const { return Reason((word >> 6) & 15); }
    std::uint64_t Ticket() const { return word >> 10; }
};
inline std::atomic<std::uint64_t> publication{};
static_assert(decltype(publication)::is_always_lock_free);
inline View Read() { return {publication.load(std::memory_order_acquire)}; }
constexpr std::uint64_t MaxTicket = UINT64_MAX >> 10;
inline View Advance(View previous, Phase state, Origin origin) {
    if(previous.Ticket()==MaxTicket)return {};
    const auto ticket=previous.Ticket()+1;
    const auto next=(ticket<<10) | (ticket==MaxTicket ? 0u : unsigned(state)|(unsigned(origin)<<2));
    if(!publication.compare_exchange_strong(previous.word,next,std::memory_order_acq_rel))return {};
    return {next};
}
inline void Invalidate() {
    for(auto old=Read();old.Ticket()!=MaxTicket;old=Read())
        if(Advance(old,Phase::Unchecked,Origin::None).word)return;
}
inline void Invalidate(View expected) { Advance(expected,Phase::Unchecked,Origin::None); }
inline bool Finish(View pending, Phase state, bool mochi, bool daniel, Reason reason) {
    if(pending.State()!=Phase::Pending)return false;
    const auto next=(pending.Ticket()<<10) | (unsigned(pending.Source())<<2) | unsigned(state) |
        (unsigned(mochi)<<4) | (unsigned(daniel)<<5) | (unsigned(reason)<<6);
    return publication.compare_exchange_strong(pending.word,next,std::memory_order_acq_rel);
}
}
