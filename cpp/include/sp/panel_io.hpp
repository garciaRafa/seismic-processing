#pragma once
// 2D float32 panels + axis JSON (n1 = fast axis).
#include <string>
#include <vector>

namespace sp {

struct Axis {
    int n;
    double d, o;
    std::string label;
};

// writes <base>.bin and <base>.json; data[i2 * n1 + i1]
void write_panel(const std::string& base, const std::vector<float>& data,
                 const Axis& a1, const Axis& a2, const std::string& extra_json = "");

std::string ensure_dir(const std::string& dir);   // mkdir -p, returns the same path

}  // namespace sp
