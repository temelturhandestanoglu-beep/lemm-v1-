// GPL-3.0. Count real presents, never ticks on a wall clock during a pause.
// One presenter owns the trial. UI and SDK callback threads use atomics only.
#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <functional>
#include <locale>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <vector>

namespace Game213
{
inline std::atomic<unsigned> notice { 0 }, edits { 0 }, warnings { 0 }, errors { 0 };
inline std::atomic<bool> blind { false };

struct Motion
{
    bool valid = false, live = false;
    float x = 0, y = 0; // per-frame median displacement in 1440p pixels
};

struct Phase
{
    double ms = 0, measured = 0, distance = 0, fastMs = 0, reverseMs = 0, longest = 0;
    double edgeMs = 0, edgeMax = 0, hudMs = 0, hudMax = 0, transitionMs = 0;
    uint64_t edgePixels = 0, memory = 0, maskChanges = 0, hudPixels[2] {}, samples[2] {}, area[2] {};
    unsigned presented = 0, fast = 0, reversals = 0, marks = 0, markedFast = 0, markedReverse = 0;
    unsigned edited = 0, contexts = 0, longGaps = 0, drops = 0, failures = 0, notes = 0, edgeFrames = 0, hudFrames = 0;
    unsigned hudTagged = 0, edgeTagged = 0, sdrRead = 0, sdrSkipped = 0;
    unsigned stalls = 0, unavailable = 0, late = 0;
    bool conflict = false, blocked = false;
    std::vector<float> times;

    void Hud(bool moving, unsigned count, unsigned size, unsigned changes, double dt, uint64_t bytes)
    {
        if (size == 0 || count > size || changes > size || dt <= 0 || !std::isfinite(dt))
        {
            ++unavailable;
            return;
        }
        ++hudFrames;
        ++samples[moving];
        hudPixels[moving] += count;
        area[moving] += size;
        maskChanges += changes;
        hudMs += dt;
        hudMax = (std::max) (dt, hudMax);
        memory = (std::max) (memory, bytes);
    }

    void Edge(unsigned pixels, double dt)
    {
        if (dt <= 0 || !std::isfinite(dt))
        {
            ++unavailable;
            return;
        }
        ++edgeFrames;
        edgePixels += pixels;
        edgeMs += dt;
        edgeMax = (std::max) (dt, edgeMax);
    }
};

struct Frame
{
    double now = 0;
    bool generated = false, foreground = true, menu = false, reset = false, mark = false;
    bool conflict = false, blocked = false, hud = false, edge = false;
    unsigned shown = 0, edited = 0, bad = 0, warn = 0;
    uintptr_t context = 0;
    Motion motion;
};

struct Session
{
    // Two independent permutations, no repeated neighbour, 8 x 165 s = 22 active minutes.
    static constexpr double duration = 165000, warmup = 5000;
    std::string order;
    uint64_t id = 0;
    unsigned part = 0;
    double last = 0, nextSdr = 0, previousSpeed = 0, directionAge = 0, directionX = 0, directionY = 0;
    bool paired = false, wasFast = false, reversed = false, sampling = false, done = false, turning = false;
    double nextReport = 0, retrySdr = 0;
    uintptr_t context = 0;
    Phase stats;

    bool On() const { return part && !done; }
    char Mode() const { return On() ? order[part - 1] : 'A'; }
    bool Hud() const { return Mode() == 'B' || Mode() == 'D'; }
    bool Edge() const { return Mode() == 'C' || Mode() == 'D'; }

    std::string Fields() const
    {
        return " sid=" + std::to_string(id) + " part=" + std::to_string(part) + " mode=" + Mode();
    }

    template <class Emit> void Start(uint64_t seed, const std::string& info, Emit emit)
    {
        if (id || done)
            return;
        id = seed ? seed : 1;
        std::mt19937_64 rng(id);
        std::string a = "ABCD", b = a;
        std::shuffle(a.begin(), a.end(), rng);
        do
        {
            std::shuffle(b.begin(), b.end(), rng);
        } while (a.back() == b.front());
        order = a + b;
        emit("LemmyTest start sid=" + std::to_string(id) + " version=2.1.3 order=" + order + " seconds=165 warm=5 " +
             info);
        blind.store(true);
        notice.store(1);
        Begin(emit);
    }

    template <class Emit> void Begin(Emit emit)
    {
        ++part;
        stats = Phase {};
        stats.times.reserve(20000);
        sampling = paired = wasFast = reversed = turning = false;
        previousSpeed = directionAge = 0;
        nextSdr = warmup;
        retrySdr = 0;
        nextReport = 15000;
        emit("LemmyTest begin" + Fields());
    }

    bool SdrDue() const { return On() && sampling && stats.ms >= nextSdr && stats.ms >= retrySdr; }
    void SdrRetry()
    {
        retrySdr = stats.ms + 1000;
        ++stats.sdrSkipped;
    }
    void SdrSent() { nextSdr += 30000; }

    template <class Emit> void Report(bool complete, Emit emit)
    {
        auto& s = stats;
        auto& v = s.times;
        // Checkpoints never sort or copy the frame history on a running section.
        if (complete)
            std::sort(v.begin(), v.end(), std::greater<float>());
        const auto ratio = [](double a, double b) { return b > 0 ? a / b : -1.; };
        const auto low = [&](double share)
        {
            if (!complete || v.empty())
                return -1.;
            auto n = size_t(std::ceil(v.size() * share));
            return ratio(1000. * n, std::accumulate(v.begin(), v.begin() + n, 0.0));
        };
        std::ostringstream o;
        o.imbue(std::locale::classic());
        o << std::fixed << std::setprecision(6) << (complete ? "LemmyTest summary" : "LemmyTest checkpoint") << Fields()
          << " ms=" << s.measured << " frames=" << v.size() << " shown=" << s.presented
          << " fps=" << ratio(v.size() * 1000., s.measured) << " display=" << ratio(s.presented * 1000., s.measured)
          << " mean_ms=" << ratio(s.measured, v.size()) << " low1=" << low(.01) << " low01=" << low(.001)
          << " max_ms=" << s.longest << " stalls=" << s.stalls << " errors=" << s.failures << " warnings=" << s.notes
          << " gaps=" << s.longGaps << " drops=" << s.drops << " hud_frames=" << s.hudFrames
          << " stationary=" << ratio(s.hudPixels[0], s.area[0]) << " moving=" << ratio(s.hudPixels[1], s.area[1])
          << " still_n=" << s.samples[0] << " moving_n=" << s.samples[1] << " flips=" << s.maskChanges
          << " flip_ratio=" << ratio(s.maskChanges, s.area[0] + s.area[1])
          << " flips_s=" << ratio(s.maskChanges * 1000., s.measured) << " hud_avg_ms=" << ratio(s.hudMs, s.hudFrames)
          << " hud_max_ms=" << s.hudMax << " hud_bytes=" << s.memory << " edge_frames=" << s.edgeFrames
          << " edge_pixels=" << s.edgePixels << " edge_avg_ms=" << ratio(s.edgeMs, s.edgeFrames)
          << " edge_max_ms=" << s.edgeMax << " fast=" << s.fast << " fast_ms=" << s.fastMs << " reverse=" << s.reversals
          << " reverse_ms=" << s.reverseMs << " speed=" << ratio(s.distance * 1000., s.measured) << " marks=" << s.marks
          << " fast_marks=" << s.markedFast << " reverse_marks=" << s.markedReverse << " edited=" << s.edited
          << " resets=" << s.contexts << " transition_ms=" << s.transitionMs << " conflict=" << s.conflict
          << " hud_tagged=" << s.hudTagged << " edge_tagged=" << s.edgeTagged << " blocked=" << s.blocked
          << " unavailable=" << s.unavailable << " late=" << s.late << " t_ms=" << s.ms << " sdr_read=" << s.sdrRead
          << " sdr_retries=" << s.sdrSkipped << " hud_ok=" << (!Hud() || (s.hudFrames && s.hudTagged >= .95 * v.size()))
          << " edge_ok=" << (!Edge() || (s.edgeFrames && !s.blocked && s.edgeTagged >= .95 * v.size()));
        emit(o.str());
        if (!complete)
            return;
        if (part < 8)
            Begin(emit);
        else
        {
            done = true;
            sampling = false;
            blind.store(false);
            notice.store(2);
            emit("LemmyTest end sid=" + std::to_string(id) + " restored=A");
        }
    }

    // Called after Present. An inactive frame breaks both the time interval and the turn detector.
    template <class Emit> bool Tick(const Frame& f, Emit emit)
    {
        if (!On())
            return false;
        auto& s = stats;
        if (f.edited)
        {
            s.edited += f.edited;
            emit("LemmyTest edit" + Fields() + " t_ms=" + std::to_string(s.ms) +
                 " changes=" + std::to_string(f.edited));
        }
        if (f.conflict && !s.conflict)
        {
            s.conflict = true;
            emit("LemmyTest ui_conflict" + Fields() + " action=reject_native_ui");
        }
        if (Edge() && f.blocked && !s.blocked)
        {
            s.blocked = true;
            emit("LemmyTest guard" + Fields() + " action=retain_raw");
        }
        double dt = f.now - last;
        last = f.now;
        const bool rebuilt = context && f.context && f.context != context;
        if (f.context)
            context = f.context;
        if (rebuilt)
        {
            ++s.contexts;
            emit("LemmyTest context" + Fields() + " gap_ms=" + std::to_string(dt));
        }
        if (!s.transitionMs && dt > 0 && part > 1)
            s.transitionMs = (std::max) (s.transitionMs, dt);
        const bool eligible = f.generated && f.shown >= 2 && f.foreground && !f.menu && !f.reset && !rebuilt &&
                              f.motion.valid && f.motion.live;
        if (f.generated && f.shown < 2)
            ++s.drops;
        if (paired && dt > 500)
        {
            ++s.longGaps;
            emit("LemmyTest gap" + Fields() + " ms=" + std::to_string(dt));
        }
        const bool clock = paired && eligible && dt > 0 && dt <= 500;
        paired = eligible;
        sampling = false;
        if (clock)
        {
            const auto before = s.ms;
            s.ms += dt;
            sampling = before >= warmup;
        }
        if (!sampling)
        {
            wasFast = reversed = turning = false;
            previousSpeed = directionAge = 0;
        }
        else
        {
            const double x = f.motion.x, y = f.motion.y;
            const double length = std::sqrt(x * x + y * y);
            const double speed = 1000 * length / dt;
            const bool fast = speed >= (wasFast ? 850 : 1200);
            turning = speed >= 100;
            if (fast && !wasFast)
                ++s.fast;
            if (fast)
                s.fastMs += dt;
            if (!turning)
            {
                directionAge += dt;
                reversed = false;
                if (directionAge > 350)
                    previousSpeed = 0;
            }
            else
            {
                const double dot = (directionX * x + directionY * y) / length;
                if (previousSpeed >= 450 && speed >= 450 && dot < -.55)
                {
                    ++s.reversals;
                    reversed = true;
                }
                if (speed < 250)
                    reversed = false;
                if (speed >= 450)
                {
                    directionX = x / length;
                    directionY = y / length;
                    directionAge = 0;
                    previousSpeed = speed;
                }
                else if ((directionAge += dt) > 350)
                    previousSpeed = 0;
            }
            if (reversed)
                s.reverseMs += dt;
            wasFast = fast;
            s.distance += length;
            s.measured += dt;
            s.times.push_back(float(dt));
            s.presented += f.shown;
            s.longest = (std::max) (s.longest, dt);
            if (dt > 50)
                ++s.stalls;
            s.hudTagged += f.hud;
            s.edgeTagged += f.edge;
            if ((Hud() && !f.hud) || (Edge() && !f.edge))
                ++s.unavailable;
        }
        if (s.ms >= warmup && f.foreground && !f.menu && !f.reset)
        {
            s.failures += f.bad;
            s.notes += f.warn;
        }
        if (f.mark)
        {
            if (sampling)
            {
                ++s.marks;
                s.markedFast += wasFast;
                s.markedReverse += reversed;
            }
            emit("LemmyTest mark" + Fields() + " t_ms=" + std::to_string(s.ms) + " clock_ms=" + std::to_string(f.now) +
                 " valid=" + std::to_string(sampling) + " fast=" + std::to_string(wasFast) +
                 " reverse=" + std::to_string(reversed) + " hud_applied=" + std::to_string(f.hud) +
                 " edge_applied=" + std::to_string(f.edge) + " blocked=" + std::to_string(f.blocked));
        }
        if (s.ms < duration)
        {
            if (s.ms >= nextReport)
            {
                nextReport += 15000;
                Report(false, emit);
            }
            return false;
        }
        Report(true, emit);
        return true;
    }
};

inline Session trial;
inline Motion sample;
inline bool tagged = false, guided = false, guard = false, conflict = false;

} // namespace Game213
