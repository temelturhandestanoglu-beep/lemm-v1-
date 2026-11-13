#include "../OptiScaler/dlssnr/amd/FoveationMath.h"
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <tuple>
#include <utility>

namespace Fov = AmdPreSr::Foveation;
static unsigned checks = 0;
static void Require(bool value, const char* message)
{
    ++checks;
    if (!value) throw std::runtime_error(message);
}

int main()
{
    try
    {
        for (const auto& [w, h] : {std::pair{1920u, 1080u}, {2560u, 1440u}, {3840u, 2160u},
                                 {1707u, 960u}, {641u, 481u}, {7680u, 2160u}, {16384u, 16384u}})
        {
            const auto off = Fov::MakeGrid(w, h, Fov::Preset(0));
            Require(off.Valid() && !off.Active() && off.Share() == 1.0, "Kapalı profil görüntüyü değiştirdi");
            for (int mode = 1; mode <= 3; ++mode)
            {
                const auto grid = Fov::MakeGrid(w, h, Fov::Preset(mode));
                Require(grid.Valid(), "Geçerli boyut reddedildi");
                Require(grid.Active() && grid.workWidth < w && grid.workHeight < h,
                        "Açık profil gerçek çalışma alanını küçültmedi");
                Require(grid.Share() <= 1.0 - Fov::kMinSaving, "Asgari piksel azalımı sağlanmadı");
                for (const auto& [full, work, axis] :
                     {std::tuple{w, grid.workWidth, grid.x}, {h, grid.workHeight, grid.y}})
                {
                    Require((full - work) % 2u == 0, "Merkez texel hizası bozuldu");
                    Require(work % 64u == 0 || (work + 1u) % 64u == 0, "Model padding hizası bozuldu");
                    Require(std::abs(Fov::Warp(0, axis)) < 2e-7 &&
                            std::abs(Fov::Warp(1, axis) - 1) < 2e-7, "Ekran uçları korunmadı");
                    double previous = -1;
                    for (unsigned i = 0; i <= 1000; ++i)
                    {
                        const double n = i / 1000.0;
                        const double warped = Fov::Warp(n, axis);
                        Require(warped >= previous, "Warp tekdüzeliği bozuldu");
                        previous = warped;
                        Require(std::abs(Fov::Unwarp(warped, axis) - n) < 3e-6,
                                "Warp/ters warp piksel konumu uyuşmadı");
                    }
                    // The centre is an untranslated full-density crop; these coordinates must
                    // land on the same texel centres after the integer-sized side margins.
                    const int centre = static_cast<int>(full / 2);
                    for (int pixel = centre - 10; pixel <= centre + 10; ++pixel)
                    {
                        const double workingPixel = Fov::Warp((pixel + .5) / full, axis) * work - .5;
                        Require(std::abs(workingPixel - (pixel - int((full - work) / 2))) < .002,
                                "Merkez bire bir örnekleme değil");
                    }
                    // Vector transport maps both endpoints, including positions outside the image.
                    for (const double n : {.02, .25, .5, .75, .98})
                    {
                        const double delta = .125;
                        const double moved = Fov::Warp(n + delta, axis) - Fov::Warp(n, axis);
                        Require(std::abs(Fov::Unwarp(Fov::Warp(n, axis) + moved, axis) - n - delta) < 3e-6,
                                "Hareket uç noktası taşınması tutarsız");
                    }
                }
            }
        }
        for (const auto& [w, h] : {std::pair{0u, 1080u}, {1920u, 0u}, {0u, 0u},
                                 {16385u, 2160u}, {UINT32_MAX, UINT32_MAX}})
        {
            const auto grid = Fov::MakeGrid(w, h, Fov::Preset(2));
            Require(!grid.Valid() && !grid.Active() && std::isfinite(grid.Share()),
                    "Bozuk boyut güvenli biçimde reddedilmedi");
        }
        Require(!Fov::MakeGrid(32, 32, Fov::Preset(3)).Active(), "Çok küçük görüntüye ek geçiş kaydedildi");
        Require(!Fov::MakeGrid(1920, 1080, Fov::Preset(2), 0).Active(), "Sıfır hizalama reddedilmedi");
        Require(!Fov::MakeGrid(1920, 1080, Fov::Preset(2), UINT32_MAX).Active(), "Bozuk hizalama reddedilmedi");
        for (int mode : {-999, -1, 4, 99})
            Require(!Fov::MakeGrid(1920, 1080, Fov::Preset(mode)).Active(), "Desteklenmeyen profil açık sayıldı");
        const float bad[] = {std::numeric_limits<float>::quiet_NaN(),
                             std::numeric_limits<float>::infinity(),
                             -std::numeric_limits<float>::infinity()};
        for (float value : bad)
        {
            Require(!Fov::Finite(value), "Hızlı kayan nokta derlemesinde bozuk değer kabul edildi");
            for (unsigned field = 0; field != 4; ++field)
            {
                auto p = Fov::Preset(2);
                switch (field) { case 0: p.centreWidth=value; break; case 1:p.centreHeight=value;break;
                                 case 2:p.falloff=value;break; default:p.edge=value;break; }
                const auto grid = Fov::MakeGrid(1920,1080,p);
                Require(!grid.Active() && std::isfinite(grid.Share()), "Sonlu olmayan ayar etkin kabul edildi");
            }
        }
        Require(!Fov::Finite(std::numeric_limits<double>::quiet_NaN()), "Double NaN kabul edildi");
        Require(!Fov::Finite(std::numeric_limits<double>::infinity()), "Double sonsuz kabul edildi");
        auto a = Fov::MakeGrid(1920,1080,Fov::Preset(2)), b = a;
        Require(a == b, "Aynı geçmiş anahtarı değişmiş sayıldı");
        b.x.a += .001f;
        Require(!(a == b), "Aynı boyutlu farklı yoğunluk profili geçmiş sıfırlamasını atlıyor");
        b=a; b.y.b+=.001f; Require(!(a==b), "Dikey geçiş değişimi geçmiş anahtarına yansımadı");
        b=a; b.x.e+=.001f; Require(!(a==b), "Kenar yoğunluğu geçmiş anahtarına yansımadı");
        b=a; b.y.g+=.001f; Require(!(a==b), "Çalışma yoğunluğu geçmiş anahtarına yansımadı");
        std::cout << "Odaklı NR matematik kontrolleri: " << checks << " başarılı. GPU ölçümü yapılmadı.\n";
        return 0;
    }
    catch (const std::exception& e) {std::cerr << e.what() << '\n'; return 1;}
}
