#pragma once
// Reader for the internal sp-v1 format (docs/data-format.md).
#include <cstdint>
#include <string>
#include <vector>

namespace sp {

#pragma pack(push, 1)
struct TraceHeader {
    int32_t cdp;
    int32_t shot;
    float sx;
    float gx;
    float offset;
};
struct CdpEntry {
    int32_t cdp;
    int32_t ntr;
    int64_t first;
};
#pragma pack(pop)
static_assert(sizeof(TraceHeader) == 20, "TraceHeader must be 20 bytes");
static_assert(sizeof(CdpEntry) == 16, "CdpEntry must be 16 bytes");

// CDP gather: contiguous traces, data[i * nt + k] = sample k of trace i.
struct Gather {
    int cdp = 0;
    int nt = 0;
    float dt = 0.f;   // s
    std::vector<float> data;
    std::vector<TraceHeader> headers;
    int ntr() const { return static_cast<int>(headers.size()); }
    const float* trace(int i) const { return data.data() + static_cast<size_t>(i) * nt; }
};

class Dataset {
public:
    explicit Dataset(const std::string& dir);

    int nt() const { return nt_; }
    float dt() const { return dt_; }
    int64_t ntraces() const { return ntraces_; }
    float cdp_spacing() const { return cdp_spacing_; }
    const std::string& source() const { return source_; }
    const std::string& dir() const { return dir_; }
    const std::vector<CdpEntry>& cdps() const { return index_; }

    Gather gather(int cdp) const;   // throws std::out_of_range if missing

private:
    std::string dir_, source_;
    int nt_ = 0;
    float dt_ = 0.f, cdp_spacing_ = 0.f;
    int64_t ntraces_ = 0;
    std::vector<CdpEntry> index_;
};

// Flat JSON (scalar keys only) — enough for header.json.
double json_number(const std::string& text, const std::string& key);
std::string json_string(const std::string& text, const std::string& key);
std::string read_text(const std::string& path);

}  // namespace sp
