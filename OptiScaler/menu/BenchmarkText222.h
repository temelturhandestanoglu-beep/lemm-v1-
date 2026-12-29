#pragma once
#include "../misc/Benchmark222.h"
#include <cstdio>
#include <string>

namespace LemmyBench222
{
// Keep the UTF-8 bytes with either setting of MSVC's /Zc:char8_t.
template<class Char> inline const char* Tr(const Char* s) { return reinterpret_cast<const char*>(s); }

inline std::string Text(const Report& r)
{
    std::string out;
    const auto line = [&](const auto* format, auto... values)
    {
        if constexpr (sizeof...(values) == 0)
            out += Tr(format);
        else
        {
            char buffer[384] {};
            std::snprintf(buffer, sizeof(buffer), Tr(format), values...);
            out += buffer;
        }
        out += "\n";
    };
    if (r.host)
        line(u8"32 bit oyun • Yardımcı süreç ölçüldü. Oyunun kendi FPS değeri bilinmiyor.");
    if (r.kind == Source::Xe)
        line(u8"XeFG • SDK’nın bildirdiği kareler");
    else if (r.kind == Source::OpenInput)
        line(u8"OpenFG • FFX'e verilen gerçek kareler. Üretilen kare sayısı bilinmiyor.");
    else if (r.kind == Source::Open)
        line(u8"OpenFG • Başarılı Present çağrıları");
    else
        line(u8"Kare üretimi kapalı • Sunum çağrıları");
    if (r.dynamic)
        line(u8"Dinamik çarpan • Her örnekte sağlayıcının sayısı kullanıldı.");
    line(u8"Ekranda gösterilen kareler ve GPU süresi ölçülmedi.");
    if (r.changed)
        line(u8"Menü, ayar veya kaynak değişti. Karşılaştırmak için ölçümü tekrarlayın.");
    if (r.waiting)
        line(u8"NR modeli hazır olmadı. Oyun sahnesi başladıktan sonra tekrar deneyin.");
    line(u8"%u aralık • %.2f sn etkin süre • 3 sn üzeri kesinti %u • Kayıp %u",
         r.count, r.elapsed * 1e-6, r.breaks, r.dropped);
    if (r.count < 100)
    {
        line(u8"100 aralıktan az veri var. Aynı sahnede ölçümü tekrarlayın.");
        return out;
    }
    if (r.first > Break || Duration - r.finalTime > Break)
        line(u8"Kaynak geç başladı veya erken kesildi. Bu kayıt karşılaştırılamaz.");
    if (r.validModel)
        line(u8"Doğrulanmış NR çıktısı %u • Gecikmeli kaynak %u", r.validModel, r.delayed);
    if (!r.CompleteNR())
        line(u8"NR kapsamı eksik veya sıra belirsiz. Gerçek girdi %u • Doğrulanmış %u", r.realInputs, r.validModel);
    if (r.unknown)
        line(u8"Üretilen kare sayısı belirsiz olan aralıklar var.");
    if (!r.usable || r.changed || r.waiting || !r.CompleteNR())
    {
        line(u8"Geçersiz ölçüm. Kesintisiz aynı sahnede tekrar deneyin.");
        return out;
    }
    line(u8"Gerçek FPS %.2f • Ortalama %.3f ms", r.fps, r.elapsed / (1000.0 * r.count));
    if (r.kind != Source::Base)
    {
        if (r.totalFps > 0)
            line(u8"Üretim dahil %.2f FPS • %u ek kare", r.totalFps, r.generated);
        else
            line(u8"Üretim dahil hız belirsiz • Sayısı bilinmeyen %u aralık", r.unknown);
    }
    line(u8"En yavaş %%1 ortalaması %.2f FPS • P99 %.3f ms", r.low, r.p99 * .001);
    line(u8"50 ms üzeri %u • En uzun aralıklar ve bitiş anları", r.gaps);
    for (const auto& gap : r.worst)
        if (gap.us)
            line(u8"%.3f ms • %.3f sn", gap.us * .001, gap.end * 1e-6);
    return out;
}
} // namespace LemmyBench222
