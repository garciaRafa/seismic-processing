#include "sp/dataset.hpp"

#include <algorithm>
#include <fstream>
#include <regex>
#include <sstream>
#include <stdexcept>

namespace sp {

std::string read_text(const std::string& path) {
    std::ifstream f(path);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

double json_number(const std::string& text, const std::string& key) {
    std::regex re("\"" + key + "\"\\s*:\\s*([-+0-9.eE]+)");
    std::smatch m;
    if (!std::regex_search(text, m, re)) throw std::runtime_error("missing key: " + key);
    return std::stod(m[1]);
}

std::string json_string(const std::string& text, const std::string& key) {
    std::regex re("\"" + key + "\"\\s*:\\s*\"([^\"]*)\"");
    std::smatch m;
    return std::regex_search(text, m, re) ? std::string(m[1]) : std::string();
}

template <typename T>
static std::vector<T> read_records(const std::string& path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) throw std::runtime_error("cannot open " + path);
    const auto bytes = static_cast<size_t>(f.tellg());
    std::vector<T> v(bytes / sizeof(T));
    f.seekg(0);
    f.read(reinterpret_cast<char*>(v.data()), static_cast<std::streamsize>(v.size() * sizeof(T)));
    return v;
}

Dataset::Dataset(const std::string& dir) : dir_(dir) {
    const std::string h = read_text(dir + "/header.json");
    if (json_string(h, "format") != "sp-v1")
        throw std::runtime_error(dir + ": format is not sp-v1");
    nt_ = static_cast<int>(json_number(h, "nt"));
    dt_ = static_cast<float>(json_number(h, "dt"));
    ntraces_ = static_cast<int64_t>(json_number(h, "ntraces"));
    cdp_spacing_ = static_cast<float>(json_number(h, "cdp_spacing"));
    source_ = json_string(h, "source");
    index_ = read_records<CdpEntry>(dir + "/cdp_index.bin");
}

Gather Dataset::gather(int cdp) const {
    auto it = std::lower_bound(index_.begin(), index_.end(), cdp,
                               [](const CdpEntry& e, int c) { return e.cdp < c; });
    if (it == index_.end() || it->cdp != cdp)
        throw std::out_of_range("CDP " + std::to_string(cdp) + " does not exist");

    Gather g;
    g.cdp = cdp;
    g.nt = nt_;
    g.dt = dt_;
    g.headers.resize(it->ntr);
    g.data.resize(static_cast<size_t>(it->ntr) * nt_);

    std::ifstream fh(dir_ + "/headers.bin", std::ios::binary);
    fh.seekg(it->first * static_cast<int64_t>(sizeof(TraceHeader)));
    fh.read(reinterpret_cast<char*>(g.headers.data()), it->ntr * sizeof(TraceHeader));

    std::ifstream ft(dir_ + "/traces.bin", std::ios::binary);
    ft.seekg(it->first * static_cast<int64_t>(nt_) * static_cast<int64_t>(sizeof(float)));
    ft.read(reinterpret_cast<char*>(g.data.data()),
            static_cast<std::streamsize>(g.data.size() * sizeof(float)));
    if (!fh || !ft) throw std::runtime_error("error reading CDP " + std::to_string(cdp));
    return g;
}

}  // namespace sp
