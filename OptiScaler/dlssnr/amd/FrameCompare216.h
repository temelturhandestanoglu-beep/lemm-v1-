#pragma once
// 2.1.16. One SDR frame, three lossless RGB views. No image library or browser script needed.
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <vector>

namespace LemmyCapture216
{
struct Plane
{
    const uint8_t* pixels;
    unsigned pitch;
    bool bgra;
};

struct Band
{
    uint64_t count = 0;
    int64_t nr = 0, shown = 0;
};

// The same code-value luma and source bands as PassiveSdr.h. Use integers so a grey 32 or 192 is never misclassified.
inline int Luma(const Plane& p, unsigned x, unsigned y)
{
    const uint8_t* c = p.pixels + size_t(y) * p.pitch + x * 4;
    return 2126 * c[p.bgra ? 2 : 0] + 7152 * c[1] + 722 * c[p.bgra ? 0 : 2];
}

inline bool Bitmap(const std::filesystem::path& file, const Plane& p, unsigned w, unsigned h)
{
    // 24-bit, top-down. Never copy alpha, unrelated parts of a padded NR texture or GPU row padding.
    const unsigned pitch = (w * 3 + 3) & ~3u;
    std::array<uint8_t, 54> header { 'B', 'M' };
    auto put = [&](unsigned at, unsigned value)
    {
        for (unsigned i = 0; i < 4; ++i)
            header[at + i] = uint8_t(value >> (8 * i));
    };
    put(2, 54 + pitch * h);
    put(10, 54);
    put(14, 40);
    put(18, w);
    put(22, 0u - h);
    header[26] = 1;
    header[28] = 24;
    put(34, pitch * h);
    std::ofstream out(file, std::ios::binary);
    out.write(reinterpret_cast<const char*>(header.data()), header.size());
    std::vector<uint8_t> row(pitch);
    for (unsigned y = 0; y < h && out; ++y)
    {
        const auto* src = p.pixels + size_t(y) * p.pitch;
        for (unsigned x = 0; x < w; ++x, src += 4)
        {
            row[x * 3] = src[p.bgra ? 0 : 2];
            row[x * 3 + 1] = src[1];
            row[x * 3 + 2] = src[p.bgra ? 2 : 0];
        }
        out.write(reinterpret_cast<const char*>(row.data()), pitch);
    }
    out.close();
    return bool(out);
}

inline bool Compare(const std::filesystem::path& freshFolder, const Plane (&images)[3], unsigned w, unsigned h)
{
    if (!w || !h || w > 8192 || h > 8192)
        return false;
    for (const auto& p : images)
        if (!p.pixels || p.pitch < w * 4)
            return false;
    if (!std::filesystem::create_directory(freshFolder))
        return false; // Never reuse another capture, even after a failed write.
    const char* files[] = { "oyun.bmp", "nr.bmp", "sonuc.bmp" };
    for (unsigned i = 0; i < 3; ++i)
        if (!Bitmap(freshFolder / files[i], images[i], w, h))
            return false;
    Band bands[3] {};
    for (unsigned y = 0; y < h; ++y)
        for (unsigned x = 0; x < w; ++x)
        {
            const auto source = Luma(images[0], x, y);
            auto& b = bands[source <= 320000 ? 0 : source < 1920000 ? 1 : 2];
            ++b.count;
            b.nr += Luma(images[1], x, y) - source;
            b.shown += Luma(images[2], x, y) - source;
        }
    std::ofstream html(freshFolder / "karsilastir.html", std::ios::binary);
    html << R"HTML(<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
<title>Lemmylevni · Kare karşılaştırması</title>
<style>body{background:#121518;color:#f2f6f8;font:16px system-ui;margin:2vw auto;width:96vw}
label{display:inline-block;padding:.55em .8em;border-radius:5px;cursor:pointer}
input:checked+label{background:#a9ebc8;color:#13271f} main{overflow:auto;margin:.75em 0}
img{max-width:100%;height:auto;display:none} #tam:checked~main img{max-width:none}
#a:checked~main .a,#b:checked~main .b,#c:checked~main .c{display:block}
table{border-collapse:collapse}td,th{text-align:right;padding:.5em;border-bottom:1px solid #485159}
td:first-child,th:first-child{text-align:left}p{color:#b8c2c8}</style>
<h2>Aynı karenin üç görünümü</h2>
<input type=radio name=k id=a checked><label for=a>Oyun</label>
<input type=radio name=k id=b><label for=b>Ham NR</label>
<input type=radio name=k id=c><label for=c>Sonuç</label>
<input type=checkbox id=tam><label for=tam>Tam boyut</label>
<main><img class=a src="oyun.bmp" alt="Oyun"><img class=b src="nr.bmp" alt="Ham NR">
<img class=c src="sonuc.bmp" alt="Sonuç"></main><p>)HTML"
         << w << " × " << h << R"HTML( · 8 bit SDR · Sonuç, menü ve kare üretiminden önceki son oyun görüntüsüdür.</p>
<table><tr><th>Kaynak</th><th>Piksel</th><th>NR − oyun</th><th>Sonuç − oyun</th></tr>)HTML";
    const char* names[] = { "Gölgeler", "Orta tonlar", "Parlaklar" };
    html << std::fixed << std::setprecision(2);
    for (unsigned i = 0; i < 3; ++i)
    {
        const auto& b = bands[i];
        html << "<tr><td>" << names[i] << "</td><td>" << b.count << "</td>";
        for (auto delta : { b.nr, b.shown })
        {
            html << "<td>";
            if (b.count)
                html << delta / (10000.0 * b.count);
            else
                html << "—";
            html << "</td>";
        }
        html << "</tr>";
    }
    html << "</table><p>0–255 aralığında ortalama parlaklık farkı. Eksi değer koyulaşmayı, artı değer açılmayı "
            "gösterir. "
            "Sıfıra yakın ortalama, her pikselin aynı olduğunu göstermez.</p></html>";
    html.close();
    return bool(html);
}
} // namespace LemmyCapture216
