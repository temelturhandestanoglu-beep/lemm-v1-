#include "../third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"
#include <cassert>
#include <iostream>

namespace {
nr::gpu::Ticket observed;
void observe(const nr::gpu::Ticket& ticket) { observed = ticket; }
void expire(const nr::gpu::Ticket& ticket) {
    ticket->touched -= nr::gpu::kFallbackTime * 2;
    nr::gpu::submissions.fetch_add(nr::gpu::kFallbackSubmissions);
}
}
int main() {
    using namespace nr::gpu;
    // An owned submission cannot retire from age or a later unrelated submit.
    auto pending = std::make_shared<Recording>();
    pending->allow_fallback = false;
    bool complete = false;
    pending->submitted([&] { return complete; });
    pending->seal();
    expire(pending);
    assert(!pending->ready() && !pending->strict_ready() && !pending->quiet_ready());
    complete = true;
    assert(pending->ready() && pending->strict_ready());
    // A sealed secondary still belongs to an executable primary.
    int a = 1, b = 2;
    auto parent = recording(&a), child = recording(&b);
    parent->allow_fallback = child->allow_fallback = false;
    inherit(&a, &b);
    bool parent_complete = false;
    parent->submitted([&] { return parent_complete; });
    reset(&b);
    parent_complete = true;
    assert(!child->strict_ready());
    reset(&a);
    assert(child->strict_ready());
    // A submission with no receipt is never ownership proof.
    auto unknown = std::make_shared<Recording>();
    unknown->allow_fallback = false;
    unknown->submitted({}); unknown->seal(); expire(unknown);
    assert(!unknown->ready() && !unknown->strict_ready() && !unknown->quiet_ready());
    // The embedded owner sees the same ticket as the core, before recording.
    recording_observer = observe;
    { Scope outer(pending); assert(observed == pending && current() == pending);
      { Scope inner(child); assert(observed == child && current() == child); }
      assert(current() == pending); }
    recording_observer = nullptr;
    assert(!current());
    // Saturation cannot silently reuse a pending native descriptor set.
    struct Slot { Ticket gpu; };
    std::vector<Slot> ring(8192, Slot{unknown});
    bool refused = false;
    try { (void)strict_slot(ring, 0); } catch (const std::runtime_error&) { refused = true; }
    assert(refused);
    std::cout << "PASS strict completion, parent ownership, observer and bounded refusal\n";
}
