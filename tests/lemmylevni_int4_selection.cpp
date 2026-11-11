#include <cassert>
#include <iostream>
#if __has_include("../OptiScaler/dlssnr/backend/LemmylevniModelChoice.h")
#include "../OptiScaler/dlssnr/backend/LemmylevniModelChoice.h"
using namespace DlssNr::LemmylevniControls;
int main()
{
    assert(SelectedModel(1, false, true) == 3); // INT4 overrides a stale FP8 ini.
    assert(SelectedModel(1, true, true) == 3);
    assert(SelectedModel(1, true, false) == 2);
    assert(SelectedModel(1, false, false) == 1);
    assert(SelectedModel(0, false, false) == 0);
    for (int selected = 0; selected < 4; ++selected)
    {
        const auto flags = ModelFlags(selected);
        assert(flags.int4 == (selected == 3));
        assert(flags.original == (selected == 2 || selected == 3));
        assert(SelectedModel(selected < 2 ? selected : 2, flags.original, flags.int4) == selected);
    }
    assert(!ModelFlags(-1).int4 && !ModelFlags(99).original);
    std::cout << "INT4/old/FP8 host flags and stale ini precedence passed\n";
}
#else
int main() { assert(false && "Lemmylevni model selection mapping is missing"); }
#endif
