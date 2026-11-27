// sp_semblance — semblance panel for one or more CDPs.
//
//   sp_semblance --in data/interim/layered_fs_test --cdp 160
//   sp_semblance --in data/interim/X --cdps 100:300:20 --vmin 1400 --vmax 4500 --dv 20
//
// Output: data/processed/<dataset>/semblance/cdp_<N>.bin/.json (t0 = fast axis).
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <string>
#include <vector>

#include "sp/dataset.hpp"
#include "sp/panel_io.hpp"
#include "sp/semblance.hpp"

namespace fs = std::filesystem;

static void usage(const char* p) {
    std::fprintf(stderr,
                 "usage: %s --in <data/interim/ds> (--cdp N | --cdps a:b[:step])\n"
                 "        [--vmin 1400] [--vmax 5000] [--dv 25] [--win-ms 20]\n"
                 "        [--stretch 0.5] [--out <dir>]\n",
                 p);
}

static std::string default_out(const std::string& in) {
    fs::path p = fs::path(in).lexically_normal();
    if (p.filename().empty()) p = p.parent_path();
    const std::string name = p.filename().string();
    fs::path root = p.parent_path().parent_path();   // .../data
    return (root / "processed" / name / "semblance").string();
}

int main(int argc, char** argv) {
    std::string in, out;
    std::vector<int> cdps;
    sp::SemblanceParams prm;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc) { usage(argv[0]); std::exit(1); }
            return argv[++i];
        };
        if (a == "--in") in = next();
        else if (a == "--out") out = next();
        else if (a == "--cdp") cdps.push_back(std::stoi(next()));
        else if (a == "--cdps") {
            int lo, hi, st = 1;
            if (std::sscanf(next().c_str(), "%d:%d:%d", &lo, &hi, &st) < 2) { usage(argv[0]); return 1; }
            for (int c = lo; c <= hi; c += st) cdps.push_back(c);
        }
        else if (a == "--vmin") prm.vmin = std::stof(next());
        else if (a == "--vmax") prm.vmax = std::stof(next());
        else if (a == "--dv") prm.dv = std::stof(next());
        else if (a == "--win-ms") prm.window = std::stof(next()) * 1e-3f;
        else if (a == "--stretch") prm.stretch = std::stof(next());
        else { usage(argv[0]); return 1; }
    }
    if (in.empty() || cdps.empty()) { usage(argv[0]); return 1; }
    if (out.empty()) out = default_out(in);

    try {
        sp::Dataset ds(in);
        sp::ensure_dir(out);
        for (int c : cdps) {
            const auto t0 = std::chrono::steady_clock::now();
            sp::Gather g;
            try { g = ds.gather(c); }
            catch (const std::out_of_range&) { std::fprintf(stderr, "CDP %d missing, skipping\n", c); continue; }

            const auto s = sp::semblance(g, prm);
            char base[64];
            std::snprintf(base, sizeof base, "cdp_%05d", c);
            char extra[256];
            std::snprintf(extra, sizeof extra,
                          "\"cdp\": %d, \"fold\": %d, \"window_s\": %g, \"stretch\": %g, \"units2\": \"m/s\"",
                          c, g.ntr(), prm.window, prm.stretch);
            sp::write_panel((fs::path(out) / base).string(), s.data,
                            {s.nt, s.dt, 0.0, "t0 (s)"}, {s.nv, s.dv, s.vmin, "v (m/s)"}, extra);
            const double ms = std::chrono::duration<double, std::milli>(
                                  std::chrono::steady_clock::now() - t0).count();
            std::printf("CDP %5d  fold %3d  %d x %d  %.1f ms\n", c, g.ntr(), s.nt, s.nv, ms);
        }
    } catch (const std::exception& e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
    return 0;
}
