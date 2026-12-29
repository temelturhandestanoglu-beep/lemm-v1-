// Diagnostic replay of the stock synthetic CoD2 case. Include the SAME
// tests/latency219.cpp with either revision's tools/dx9-x86/Latency219.h.
// Gap i is generated[i+1] minus generated[i], not game input to display.
#define main original_latency219_main
#include "latency219.cpp"
#undef main

int main()
{
    const struct Scenario {
        const char* name;
        std::vector<Turn> turns;
    } cases[] {
        { "aba", { { 1000, 24.5, 350 }, { 1100, 16.5, 350 } } },
        { "same", { { 1000, 0, 300 } } },
        { "two_pauses", { { 1000, 0, 350 }, { 1100, 0, 350 } } },
        { "load_only", { { 1000, 24.5 }, { 1100, 16.5 } } },
        { "pause_at_1000", { { 1000, 24.5, 350 }, { 1100, 16.5 } } },
        { "pause_at_1100", { { 1000, 24.5 }, { 1100, 16.5, 350 } } },
    };
    std::puts("case,card,seed,gap,off_ms,beat_ms,delta_ms,late,stock_window");
    for (const auto& scenario : cases)
        for (const auto& card : Cards)
        {
            const Load load { scenario.name, 16.5, 2.4, 2.5, .9, .3, .6, .8, 0, .05 };
            const auto off = run(load, card, Off, 1400, 5, scenario.turns);
            const auto beat = run(load, card, Beat, 1400, 5, scenario.turns);
            if (off.gaps.size() != 1399 || beat.gaps.size() != 1399)
                return 2;
            for (size_t i = 0; i < off.gaps.size(); ++i)
            {
                const auto diff = beat.gaps[i] - off.gaps[i];
                if (!std::isfinite(diff))
                    return 3;
                std::printf("%s,%s,5,%zu,%.4f,%.4f,%.4f,%d,%d\n", scenario.name, card.name, i, off.gaps[i],
                            beat.gaps[i], diff, int(diff > 1.5), int(i >= 1001));
            }
        }
    return 0;
}
