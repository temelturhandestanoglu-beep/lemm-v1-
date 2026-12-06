#include <cassert>
#include <iostream>
#include "../third_party/mochizuki/windows/src/core/nr_frame_pair.hpp"

int main()
{
    using namespace nr::frame_pair;
    Sources src;
    uint64_t first = 0, second = 0;
    {
        Observation o(true);
        first = o.input;
        src.show(false, false);
        assert(o.output == first);
        {
            Observation ignored(false);
            assert(Observation::current == nullptr);
        }
        assert(Observation::current == &o);
    }
    {
        Observation o(true);
        second = o.input;
        src.show(true, false);
        assert(o.output == first);
    }
    {
        Observation o(true);
        src.show(true, true);
        assert(o.output == first && src.older == second);
    }
    assert(Observation::current == nullptr);
    {
        PresentAge outer;
        outer.in_group = true;
        outer.group_size = 2;
        outer.group_whole = true;
        outer.group_followed = true;
        outer.group_counted.push_back(0);
        outer.need_bridge();
        assert(outer.group_bridge());
        PresentAge::record(1);
        {
            PresentAge inner;
            assert(PresentAge::active == &inner && !inner.group_bridge());
            PresentAge::record(2);
        }
        assert(PresentAge::active == &outer && outer.frames == 1);
    }
    assert(PresentAge::active == nullptr);
    History history;
    auto slot = history.begin(1920, 1080, 10, true);
    assert(slot == 0);
    history.tags[slot] = first;
    assert(history.find(first) == slot);
    assert(history.begin(1920, 1080, 10, true) == 1);
    assert(history.begin(1280, 720, 10, true) == 0);
    assert(history.find(first) == -1);
    std::cout << "current/one/two-frame tags, scoped Present age, history reset\n";
}
