#include "sp/semblance.hpp"

#include <algorithm>
#include <cmath>

namespace sp {

SemblancePanel semblance(const Gather& g, const SemblanceParams& p) {
    SemblancePanel s;
    s.nt = g.nt;
    s.dt = g.dt;
    s.vmin = p.vmin;
    s.dv = p.dv;
    s.nv = static_cast<int>(std::floor((p.vmax - p.vmin) / p.dv)) + 1;
    s.data.assign(static_cast<size_t>(s.nv) * s.nt, 0.f);

    const int nt = g.nt, ntr = g.ntr();
    const float dt = g.dt;
    const int hw = std::max(0, static_cast<int>(std::lround(0.5f * p.window / dt)));

#pragma omp parallel
    {
        std::vector<double> num(nt), den(nt);
        std::vector<int> cnt(nt);

#pragma omp for schedule(dynamic)
        for (int iv = 0; iv < s.nv; ++iv) {
            const double v = p.vmin + iv * p.dv;
            const double inv_v2 = 1.0 / (v * v);
            std::fill(num.begin(), num.end(), 0.0);
            std::fill(den.begin(), den.end(), 0.0);
            std::fill(cnt.begin(), cnt.end(), 0);

            // num(t0) = (Σ_i a_i)^2 ; den(t0) = Σ_i a_i^2   (accumulated trace by trace)
            std::vector<double> stack(nt, 0.0);
            for (int i = 0; i < ntr; ++i) {
                const float* tr = g.trace(i);
                const double x2 = static_cast<double>(g.headers[i].offset) * g.headers[i].offset;
                for (int it = 0; it < nt; ++it) {
                    const double t0 = it * dt;
                    const double t = std::sqrt(t0 * t0 + x2 * inv_v2);
                    if (p.stretch > 0.f && t0 > 0.0 && (t - t0) / t0 > p.stretch) continue;
                    const double f = t / dt;
                    const int k = static_cast<int>(f);
                    if (k + 1 >= nt) break;   // t grows with t0: past this point we are off the trace
                    const double w = f - k;
                    const double a = (1.0 - w) * tr[k] + w * tr[k + 1];
                    stack[it] += a;
                    den[it] += a * a;
                    ++cnt[it];
                }
            }
            for (int it = 0; it < nt; ++it) num[it] = stack[it] * stack[it];

            float* out = s.data.data() + static_cast<size_t>(iv) * nt;
            for (int it = 0; it < nt; ++it) {
                double sn = 0.0, sd = 0.0;
                const int a = std::max(0, it - hw), b = std::min(nt - 1, it + hw);
                for (int k = a; k <= b; ++k) {
                    sn += num[k];
                    sd += cnt[k] * den[k];
                }
                out[it] = sd > 1e-30 ? static_cast<float>(sn / sd) : 0.f;
            }
        }
    }
    return s;
}

}  // namespace sp
