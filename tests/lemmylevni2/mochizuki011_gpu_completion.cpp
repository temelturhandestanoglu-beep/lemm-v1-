#include <cassert>
#include <cstdint>
#include <iostream>
#include "../third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"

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
    auto count = split_runs_abandoned.load();
    split_runs_abandoned.fetch_add(1);
    assert(split_runs_abandoned.load() == count + 1);
    std::cout << "shared recording receipts, strict proof, unknown fallback, abandoned counter\n";
}
