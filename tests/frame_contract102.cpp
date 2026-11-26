#include "OptiScaler/inputs/FG/StreamlineXeFGFrame.h"
#include <cassert>
#include <cstdlib>
#include <iostream>

using namespace slxefg;

static void Complete(SlFrameTable<4>& table, const SlFrameRecord& frame, uintptr_t identity)
{
    assert(table.ConstantsFor(frame.key, {true, 1.f, -1.f}));
    Resource depth; depth.identity = identity; depth.rect = {0, 0, 1920, 1080}; depth.presentLifetime = true;
    Resource motion = depth; motion.identity = identity + 1;
    assert(table.ResourceFor(frame.key, 0, depth));
    assert(table.ResourceFor(frame.key, 1, motion));
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    const int scenario = std::atoi(argv[1]);
    SlFrameTable<4> table; table.Reset(7); table.SelectViewport(0, true);
    const auto first = *table.Open(0, 100, 1);
    if (scenario == 1)
    {
        // Simulation/render N+1 may start before the exact present marker for N.
        const auto second = *table.Open(0, 101, 2);
        Complete(table, first, 10);
        assert(table.MarkPresent(100));
        const auto present = table.TakePresent();
        assert(present && present->key == first.key && present->resources[0].identity == 10);
        Complete(table, second, 20);
        assert(table.MarkPresent(101));
        const auto next = table.TakePresent();
        assert(next && next->key == second.key && next->resources[0].identity == 20);
    }
    else if (scenario == 2)
    {
        Complete(table, first, 10);
        assert(!table.TakePresent());
        assert(!table.MarkPresent(100));
        assert(!table.TakePresent()); // Expired UNTIL_PRESENT data cannot be revived by a late marker.
    }
    else if (scenario == 3)
    {
        Complete(table, first, 10);
        assert(!table.MarkPresent(99));
        assert(!table.TakePresent());
        assert(!table.MarkPresent(100));
        assert(!table.TakePresent());
    }
    else if (scenario == 4)
    {
        Complete(table, first, 10);
        table.ResetSource(8);
        assert(!table.ConstantsFor(first.key, {true, 1.f, 1.f}));
        assert(!table.MarkPresent(100));
        assert(!table.TakePresent());
        const auto fresh = *table.Open(0, 101, 2);
        Complete(table, fresh, 20);
        assert(table.MarkPresent(101)); assert(table.TakePresent());
        assert(!table.MarkPresent(101)); assert(!table.TakePresent());
    }
    else if (scenario == 5)
    {
        Complete(table, first, 10);
        const auto second = *table.Open(0, 101, 2);
        Complete(table, second, 20);
        assert(table.MarkPresent(101)); assert(table.TakePresent());
        assert(!table.MarkPresent(100)); assert(!table.TakePresent()); // No backwards vendor present IDs.
    }
    else if (scenario == 6)
    {
        for (unsigned i=1; i<=4; ++i) assert(table.Open(0, 100+i, 1+i));
        assert(!table.ConstantsFor(first.key, {true, 1.f, 1.f}));
        assert(!table.MarkPresent(100)); assert(!table.TakePresent());
    }
    else if (scenario == 7)
    {
        Complete(table, first, 10);
        assert(table.Open(0, 101, 2));
        assert(!table.Global(0)); // Global tags can't guess between two exact frames.
        const auto reopened = table.Open(0, 100, 999);
        assert(reopened && reopened->localSerial == 1 && reopened->ringIndex == 1);
    }
    else if (scenario == 8)
    {
        Complete(table, first, 10);
        const auto second=*table.Open(0,101,2);
        Complete(table,second,20);
        assert(table.MarkPresent(100));assert(table.TakePresent());
        assert(table.MarkPresent(101));
        assert(!table.Prepare()); // Its UNTIL_PRESENT texture may have been reused at the previous boundary.
        Complete(table,second,30);assert(table.TakePresent());
    }
    else if (scenario == 9)
    {
        Complete(table, first, 10);
        const auto second = *table.Open(0, 101, 2);
        Complete(table, second, 20);
        assert(table.MarkPresent(100)); assert(table.TakePresent());
        assert(table.SnapshotCurrent(first.key));
        table.DiscardPresentBoundary();
        assert(!table.SnapshotCurrent(first.key)); // Revokes an in-progress selected snapshot too.
        assert(!table.Inspect().presentToken);
        assert(table.Find(101)->consumed && !table.Find(101)->resources[0].identity);
        table.DiscardPresentBoundary(); // Duplicate fallback cannot lower the consumed watermark.
        table.ResetSource(8);
        assert(!table.Open(0, 100, 3) && !table.Open(0, 101, 3));
        const auto fresh = *table.Open(0, 102, 3);
        Complete(table, fresh, 30); assert(table.MarkPresent(102)); assert(table.TakePresent());
    }
    else return 2;
    std::cout << "PASS frame contract case " << scenario << '\n';
}
