#include "sp/panel_io.hpp"

#include <filesystem>
#include <fstream>
#include <stdexcept>

namespace sp {

void write_panel(const std::string& base, const std::vector<float>& data,
                 const Axis& a1, const Axis& a2, const std::string& extra_json) {
    if (data.size() != static_cast<size_t>(a1.n) * a2.n)
        throw std::runtime_error("write_panel: size does not match the axes");
    std::ofstream b(base + ".bin", std::ios::binary);
    b.write(reinterpret_cast<const char*>(data.data()),
            static_cast<std::streamsize>(data.size() * sizeof(float)));

    std::ofstream j(base + ".json");
    j << "{\n"
      << "  \"n1\": " << a1.n << ", \"d1\": " << a1.d << ", \"o1\": " << a1.o
      << ", \"label1\": \"" << a1.label << "\",\n"
      << "  \"n2\": " << a2.n << ", \"d2\": " << a2.d << ", \"o2\": " << a2.o
      << ", \"label2\": \"" << a2.label << "\"";
    if (!extra_json.empty()) j << ",\n  " << extra_json;
    j << "\n}\n";
    if (!b || !j) throw std::runtime_error("error writing " + base);
}

std::string ensure_dir(const std::string& dir) {
    std::filesystem::create_directories(dir);
    return dir;
}

}  // namespace sp
