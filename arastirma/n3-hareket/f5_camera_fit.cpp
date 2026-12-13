// Offline N3 experiment. Fits the rotation-only pinhole model to sparse F5 samples.
// Screen axes: x right, y down. Motion in pixels: previous position minus current.
#include <algorithm>
#include <cmath>
#include <limits>

namespace
{
bool solve(double a[4][5], double step[4])
{
    for (int j = 0; j < 4; ++j)
    {
        int p = j;
        for (int i = j + 1; i < 4; ++i)
            if (std::abs(a[i][j]) > std::abs(a[p][j]))
                p = i;
        if (std::abs(a[p][j]) < 1e-10)
            return false;
        for (int k = j; k < 5; ++k)
            std::swap(a[p][k], a[j][k]);
        for (int i = j + 1; i < 4; ++i)
        {
            const double m = a[i][j] / a[j][j];
            for (int k = j; k < 5; ++k)
                a[i][k] -= m * a[j][k];
        }
    }
    for (int j = 3; j >= 0; --j)
    {
        double v = a[j][4];
        for (int k = j + 1; k < 4; ++k)
            v -= a[j][k] * step[k];
        step[j] = v / a[j][j];
        if (!std::isfinite(step[j]))
            return false;
    }
    return true;
}

// Left rotation update using Rodrigues' formula.
void rotate(double* r, const double* v)
{
    const double x = v[0], y = v[1], z = v[2], t = std::sqrt(x*x+y*y+z*z);
    if (t < 1e-12)
        return;
    const double a = std::sin(t)/t, b = (1-std::cos(t))/(t*t);
    for (int j = 0; j < 3; ++j)
    {
        const double dx = y*r[j+6]-z*r[j+3], dy = z*r[j]-x*r[j+6], dz = x*r[j+3]-y*r[j];
        r[j]   += a*dx+b*(y*dz-z*dy);
        r[j+3] += a*dy+b*(z*dx-x*dz);
        r[j+6] += a*dz+b*(x*dy-y*dx);
    }
}
} // namespace

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

// Each sample is (centred x, centred y, dx, dy). Output: R[9], focal length, support.
extern "C" EXPORT int fit_camera(const float* samples, int count, double width, double initial, double* out)
{
    if (!samples || !out || count < 32 || !(width > 0) || !std::isfinite(width) ||
        !std::isfinite(initial) || initial < .2*width || initial > 4*width)
        return 0;
    double r[9] = {1,0,0, 0,1,0, 0,0,1};
    double f = initial;
    // Gradually tighten a Cauchy loss. The final pass only measures spatial support.
    constexpr double levels[] = {32., 12., 5., 2., 1., .75, .75, 0.};
    for (double scale : levels)
    {
        double a[4][5] {};
        int used = 0, inliers = 0, sectors[4] {};
        for (int i = 0; i < count; ++i)
        {
            const float* q = samples + 4*i;
            const double u = q[0], v = q[1], du = q[2], dv = q[3];
            if (!std::isfinite(u+v+du+dv))
                continue;
            const double x = u/f, y = v/f, z = r[6]*x+r[7]*y+r[8];
            if (z < .1)
                continue;
            const double X = (r[0]*x+r[1]*y+r[2])/z, Y = (r[3]*x+r[4]*y+r[5])/z;
            const double ex = u+du-f*X, ey = v+dv-f*Y, e2 = ex*ex+ey*ey;
            ++used;
            if (!scale)
            {
                if (e2 < 2.25)
                {
                    ++inliers;
                    ++sectors[(u >= 0) + 2*(v >= 0)];
                }
                continue;
            }
            const double w = scale*scale/(scale*scale+e2);
            // Jacobian for a left rotation and log focal length.
            const double jx[5] = {-f*X*Y, f*(1+X*X), -f*Y, f*(X+(r[2]-X*r[8])/z), ex};
            const double jy[5] = {-f*(1+Y*Y), f*X*Y, f*X, f*(Y+(r[5]-Y*r[8])/z), ey};
            for (int j = 0; j < 4; ++j)
                for (int k = j; k < 5; ++k)
                    a[j][k] += w*(jx[j]*jx[k]+jy[j]*jy[k]);
        }
        if (used < 32)
            return 0;
        if (!scale)
        {
            if (inliers < 32 || *std::min_element(sectors, sectors+4) < 4)
                return 0;
            std::copy(r, r+9, out);
            out[9] = f;
            out[10] = static_cast<double>(inliers)/count;
            return 1;
        }
        for (int j = 0; j < 4; ++j)
        {
            a[j][j] += .001;
            for (int k = 0; k < j; ++k)
                a[j][k] = a[k][j];
        }
        a[3][3] += 50.;
        a[3][4] += 50.*std::log(initial/f);
        double step[4] {};
        if (!solve(a, step))
            return 0;
        rotate(r, step);
        f = std::clamp(f*std::exp(std::clamp(step[3], -.25, .25)), .2*width, 4*width);
    }
    return 0;
}
