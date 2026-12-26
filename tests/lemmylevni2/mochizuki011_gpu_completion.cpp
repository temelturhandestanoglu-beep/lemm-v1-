#include <cassert>
#include <cstdint>
#include <iostream>
#include "../../third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"

struct Fence {
    unsigned refs = 1;
    uint64_t value = 0;
    void AddRef() { assert(refs); ++refs; }
    void Release() { assert(refs > 1); --refs; }
    uint64_t GetCompletedValue() { assert(refs > 1); return value; }
};

int main()
{
    using namespace nr::gpu;
    int first = 0, second = 0;
    auto ticket = recording(&first);
    share(&second, ticket);
    assert(find(&first) == find(&second));
    std::atomic<bool> a{false}, b{false};
    find(&first)->submitted([&] { return a.load(); });
    find(&second)->submitted([&] { return b.load(); });
    Uses uses;
    {
        Scope scope(ticket);
        uses.touch();
        uses.touch();
    }
    assert(uses.tickets.size() == 1);
    ticket->seal();
    assert(!uses.proven());
    a = true;
    assert(!uses.proven());
    b = true;
    assert(uses.proven());
    uses.untracked = true;
    assert(!uses.proven());
    reset(&first);
    reset(&second);
    assert(!find(&first) && !find(&second));

    auto unknown = std::make_shared<Recording>();
    unknown->submitted({});
    unknown->seal();
    unknown->touched -= std::chrono::seconds(3);
    submissions.fetch_add(kFallbackSubmissions);
    Uses fallback;
    fallback.tickets.push_back(unknown);
    assert(fallback.ready());
    assert(!fallback.proven());

    int primaryKey = 0, tailKey = 0;
    auto primary = recording(&primaryKey);
    auto tail = recording(&tailKey);
    inherit(&primaryKey, &tailKey);
    bool finished = false;
    primary->submitted([&] { return finished; }, true);
    reset(&primaryKey);
    reset(&tailKey);
    primary->touched -= std::chrono::seconds(3);
    tail->touched -= std::chrono::seconds(3);
    submissions.fetch_add(kFallbackSubmissions);
    assert(!primary->ready() && !tail->ready());
    finished = true;
    assert(primary->ready() && tail->ready());

    auto open = std::make_shared<Recording>();
    open->submitted([] { return true; });
    Uses notSealed;
    notSealed.tickets.push_back(open);
    assert(!notSealed.proven());
    open->seal();
    assert(notSealed.proven());
    // A later list may finish first. Require every receipt, even beyond the old timeout.
    for (unsigned i=0;i<1000;++i) {
        Fence first, second;
        auto r=std::make_shared<Recording>();
        auto child=std::make_shared<Recording>();
        r->children.push_back(child);
        child->parents.push_back(r);
        r->submitted(Recording::fence_wait(&first, 2), true);
        r->submitted(Recording::fence_wait(&second, 8), true);
        r->seal(); child->seal();
        r->touched-=std::chrono::seconds(3);
        child->touched-=std::chrono::seconds(3);
        submissions+=kFallbackSubmissions;
        second.value=8;
        assert(!r->ready() && !child->ready());
        assert(first.refs==2 && second.refs==1);
        first.value=(i%2 ? 2 : UINT64_MAX);
        if (i%2) {
            assert(r->strict_ready() && child->ready() && !r->removed());
        } else {
            assert(r->removed() && !r->ready() && !r->strict_ready());
            assert(!r->quiet_ready() && !r->ran_ready() && !r->capture_ready());
            assert(child->removed() && !child->ready());
            first.value=5;
            r->submitted(Recording::fence_wait(&first, 3), true);
            assert(!r->ready() && !child->ready() && r->removed() && child->removed());
        }
        assert(first.refs==1 && second.refs==1);
        {
            Recording cancelled;
            cancelled.submitted(Recording::fence_wait(&first, 9), true);
            assert(first.refs==2);
        }
        assert(first.refs==1);
    }
    // Removal alone is not a cleanup permit for another queue's pending work.
    Fence lost, pending;
    Recording both;
    both.submitted(Recording::fence_wait(&lost, 1), true);
    both.submitted(Recording::fence_wait(&pending, 2), true);
    both.seal();
    lost.value=UINT64_MAX;
    assert(!both.removed() && !both.ready() && lost.refs==1 && pending.refs==2);
    pending.value=2;
    assert(both.removed() && !both.strict_ready() && pending.refs==1);
    std::cout << "PASS 1000 out-of-order and cancelled recordings, mixed loss and shared COM ownership\n";
    auto count = split_runs_abandoned.load();
    split_runs_abandoned.fetch_add(1);
    assert(split_runs_abandoned.load() == count + 1);
    std::cout << "shared recording receipts, strict proof, unknown fallback, abandoned counter\n";
}
