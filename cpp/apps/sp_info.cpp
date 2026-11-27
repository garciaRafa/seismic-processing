// sp_info <data/interim/dataset> — internal dataset summary.
#include <algorithm>
#include <cstdio>
#include <exception>

#include "sp/dataset.hpp"

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: %s <data/interim/dataset>\n", argv[0]);
        return 1;
    }
    try {
        sp::Dataset ds(argv[1]);
        const auto& c = ds.cdps();
        int fmin = 1 << 30, fmax = 0;
        for (const auto& e : c) {
            fmin = std::min(fmin, e.ntr);
            fmax = std::max(fmax, e.ntr);
        }
        std::printf("dataset     : %s (%s)\n", ds.dir().c_str(), ds.source().c_str());
        std::printf("samples     : nt=%d  dt=%.1f ms  (%.2f s)\n", ds.nt(), ds.dt() * 1e3,
                    (ds.nt() - 1) * ds.dt());
        std::printf("traces      : %lld\n", static_cast<long long>(ds.ntraces()));
        std::printf("CDPs        : %zu  (%d to %d, spacing %.2f m)\n", c.size(),
                    c.front().cdp, c.back().cdp, ds.cdp_spacing());
        std::printf("fold        : %d to %d\n", fmin, fmax);
    } catch (const std::exception& e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
    return 0;
}
