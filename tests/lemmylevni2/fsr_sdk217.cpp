// A starred 4.1.2 provider can appear before or after the SDK in the version query.
// Directly exercise the selection and retry policy with IDs from the driver log.
#include <fsr4/AutoProvider.h>
#include <algorithm>
#include <cassert>
#include <cstdio>

int main()
{
    using namespace FsrProvider;
    constexpr uint64_t driver = 0xf5a5ca1e81001002ull;
    constexpr uint64_t sdk4 = 0xf5a5ca1e01001002ull;
    constexpr uint64_t sdk3 = 0xf5a5ca1e00c01005ull;
    std::vector<uint64_t> ids { driver, sdk4, sdk3 };
    std::sort(ids.begin(), ids.end());
    unsigned orders = 0;
    do
    {
        const int chosen = Select(ids, driver, true, {}, 0);
        assert(ids[chosen] == driver);
        const auto sdk = SdkRetry(ids, driver, chosen, {}, false);
        assert(sdk && *sdk == (chosen == 0 ? 1 : 0));
        assert(!SdkRetry(ids, driver, chosen, {}, true)); // partially created
        assert(!SdkRetry(ids, driver, *sdk, {}, false)); // no chained retries
        for (int i = 0; i < 3; ++i)
        {
            assert(Select(ids, driver, true, i, 0) == i);
            assert(!SdkRetry(ids, driver, i, i, false));
        }
        ++orders;
    } while (std::next_permutation(ids.begin(), ids.end()));
    assert(orders == 6);
    assert(!SdkRetry({}, driver, 0, {}, false));
    assert(!SdkRetry(ids, driver, -1, {}, false));
    assert(!SdkRetry(ids, driver, 3, {}, false));
    assert(!SdkRetry({ 0, sdk3 }, 0, 0, {}, false));
    assert(!SdkRetry({ driver }, driver, 0, {}, false));
    assert(!SdkRetry({ driver, driver }, driver, 0, {}, false));
    assert(!SdkRetry({ driver, driver + 1, 0, 1 }, driver, 0, {}, false));
    assert(SdkRetry({ driver, 0, driver, driver + 1, sdk3 }, driver, 0, {}, false) == 4);
    std::puts("FSR DX12 provider retry: six orders, manual and partial context, missing/duplicate IDs OK");
}
