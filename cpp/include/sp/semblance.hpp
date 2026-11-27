#pragma once
// Conventional semblance (Neidell & Taner, 1971) over a CDP gather.
//
//   S(t0, v) = Σ_w (Σ_i a_i)^2 / ( N Σ_w Σ_i a_i^2 )
//
// a_i = sample of trace i at the hyperbolic time t = sqrt(t0^2 + x_i^2 / v^2),
// linearly interpolated; Σ_w = sum over a time window centered at t0.
#include <vector>

#include "sp/dataset.hpp"

namespace sp {

struct SemblanceParams {
    float vmin = 1400.f;   // m/s
    float vmax = 5000.f;
    float dv = 25.f;
    float window = 0.020f; // s, full window length
    float stretch = 0.5f;  // NMO stretch mute: discards (t - t0)/t0 > stretch; <=0 disables
};

struct SemblancePanel {
    int nt = 0, nv = 0;
    float dt = 0.f, vmin = 0.f, dv = 0.f;
    std::vector<float> data;   // data[iv * nt + it]  (t0 is the fast axis)
};

SemblancePanel semblance(const Gather& g, const SemblanceParams& p);

}  // namespace sp
