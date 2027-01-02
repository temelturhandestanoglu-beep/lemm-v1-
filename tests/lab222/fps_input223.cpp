// Feed the same binary32 inputs to the menu predicate under /fp:fast or -ffast-math.
// The oracle is fixed, independent of floating point comparisons in this process.
#include "../../OptiScaler/PassStrengthIni.h"
#include <cstdio>

#if defined(_MSC_VER)
__declspec(noinline)
#else
__attribute__((noinline))
#endif
bool apply(float value)
{
    return PassStrengthIni::ValidCap(value);
}

int main()
{
    constexpr uint32_t limit = 0x3c23d70au; // nearest binary32 to 0.01
    static_assert(std::bit_cast<uint32_t>(0.01f) == limit);
    struct Sample
    {
        uint32_t bits;
        bool wanted;
    };
    const Sample inputs[] = {
        { 0, true }, { 0x80000000, true }, { 1, false }, { 0x80000001, false },
        { 0x007fffff, false }, { 0x00800000, false }, { limit - 1, false },
        { limit, true }, { limit + 1, true }, { 0x3f800000, true }, { 0x42700000, true },
        { 0x43100000, true }, { 0x7f7fffff, true }, { 0xbf800000, false },
        { 0x7f800000, false }, { 0xff800000, false }, { 0x7fc00000, false },
        { 0xffc00000, false }, { 0x7f800001, false }, { 0x800116c2, false }
    };
    int failed = 0;
    for (const auto& input : inputs)
    {
        const volatile uint32_t raw = input.bits;
        const auto value = std::bit_cast<float>(static_cast<uint32_t>(raw));
        const bool accepted = apply(value);
        if (accepted != input.wanted)
        {
            std::printf("CAP %08x accepted=%d expected=%d\n", input.bits, accepted, input.wanted);
            ++failed;
        }
    }
    std::printf("CAP inputs=%zu failures=%d\n", sizeof(inputs) / sizeof(inputs[0]), failed);
    return failed != 0;
}
