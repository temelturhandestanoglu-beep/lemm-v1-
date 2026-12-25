#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
namespace canli
{
class Start
{
  public:
    static constexpr int Window = 64;
    static constexpr int64_t Rise = 100, Fall = 500;
    static constexpr int64_t LeastReserve = 3000, MostReserve = 7000;
    static constexpr int64_t Empty = 300, Shortest = 12000;
    static constexpr int FirstRest = 300, LongestRest = 20000, Good = 2000;
    static inline int64_t Room = 0, Tight = 500; static inline int Lost = 3, Proof = 600, Doubt = 3600;
    bool Held() const { return on; }
    int64_t After() const { return after; }
    void Reset() { *this = {}; }
    void Gap() { on = false; after = 0; at = seen = 0; good = 0; lost = 0; }
    int engaged = 0, dropped = 0;
    // could: ne kadar sonra baslayabilirdi (onceki vurustan); used: bu kare hangi x ile tutuldu, -1 tutulmadi
    void Frame(int64_t could, bool empty, int64_t period, int64_t used)
    {
        period = std::clamp<int64_t>(period, 0, 200000);
        mean = mean ? mean + (period - mean) / 32 : period;
        const int64_t reserve = Reserve();
        latest[at] = empty ? could - reserve : could;
        at = (at + 1) % Window;
        seen = std::min(seen + 1, Window);
        if (!empty) lost = 0;
        else if (used >= 0 && on)
        {
            ++lost;
            after = lost > 1 ? 0 : std::clamp<int64_t>(used - reserve, 0, after);
            if (lost >= Lost || !used) { Drop(); return; }
        }
        if (used >= 0) { ++stretch; if (++good >= Good) { good = 0; pause = FirstRest; } }
        if (rest) { --rest; return; }
        if (mean < Shortest) { if (on) { on = false; after = 0; } return; }
        if (seen < Window) return;
        auto sorted = latest;
        std::nth_element(sorted.begin(), sorted.begin() + 1, sorted.end());
        const int64_t spare = sorted[1], wanted = spare - reserve;
        if (!on)
        {
            if (wanted >= Room) { on = true; after = 0; stretch = 0; ++engaged; }
            return;
        }
        if (spare < Tight) { Drop(); return; }
        const int64_t to = std::max<int64_t>(wanted, 0);
        after = to > after ? std::min(to, after + Rise) : std::max(to, after - Fall);
    }
  private:
    void Drop() { if (stretch < Proof) pause = std::max(pause, Doubt); stretch = 0; on = false; after = at = seen = good = lost = 0; rest = pause; pause = std::min(2 * pause, LongestRest); ++dropped; }
    int64_t Reserve() const { return std::clamp(mean / 5, LeastReserve, MostReserve); }
    std::array<int64_t, Window> latest {};
    int64_t after = 0, mean = 0;
    int at = 0, seen = 0, good = 0, rest = 0, pause = FirstRest, lost = 0, stretch = 0;
    bool on = false;
};
}
