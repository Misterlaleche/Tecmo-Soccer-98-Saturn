// SPDX-License-Identifier: MIT
// Host glue for the separately licensed BSD-3-Clause MAME-derived decoder.
#include "vendor/native_crypt5881.hpp"
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using Bytes = std::vector<std::uint8_t>;
static constexpr std::uint64_t kChipBytes = 0x400000;
static constexpr std::uint64_t kFsBytes = 4 * kChipBytes;

static std::uint64_t number(const char *s) {
    std::size_t used = 0;
    const auto value = std::stoull(s, &used, 0);
    if (s[used] != '\0') throw std::runtime_error("Invalid numeric argument");
    return value;
}

static Bytes load_filesystem(const std::string &directory) {
    static const char *names[] = {"mpr20821.12", "mpr20822.13", "mpr20823.14", "mpr20824.15"};
    Bytes fs(kFsBytes);
    for (unsigned index = 0; index < 4; ++index) {
        std::ifstream input(directory + "/" + names[index], std::ios::binary | std::ios::ate);
        if (!input || input.tellg() != static_cast<std::streamoff>(kChipBytes))
            throw std::runtime_error(std::string("Missing/wrong-size verified chip: ") + names[index]);
        input.seekg(0);
        Bytes raw(kChipBytes);
        if (!input.read(reinterpret_cast<char *>(raw.data()), raw.size()))
            throw std::runtime_error("Chip read failed");
        const auto base = index * kChipBytes;
        for (std::size_t p = 0; p < raw.size(); ++p) fs[base + (p ^ 1u)] = raw[p];
    }
    return fs;
}

struct Stats {
    std::uint64_t reads = 0, min_fs = std::numeric_limits<std::uint64_t>::max(), max_fs_end = 0;
    std::uint64_t outside_resource_words = 0, nonsequential_words = 0, produced = 0;
    std::uint32_t previous_word = 0;
};

static void write_stats(const std::string &path, const Stats &s, const std::string &status,
                        const std::string &error, std::uint64_t requested) {
    std::ofstream out(path);
    if (!out) throw std::runtime_error("Cannot write decoder statistics");
    out << "{\n  \"status\": " << std::quoted(status)
        << ",\n  \"error\": " << std::quoted(error)
        << ",\n  \"requested_output_bytes\": " << requested
        << ",\n  \"produced_output_bytes\": " << s.produced
        << ",\n  \"source_word_reads\": " << s.reads
        << ",\n  \"source_bytes_read\": " << s.reads * 2
        << ",\n  \"source_min_fs\": " << (s.reads ? s.min_fs : 0)
        << ",\n  \"source_max_fs_end_exclusive\": " << s.max_fs_end
        << ",\n  \"source_reads_outside_resource_span\": " << s.outside_resource_words
        << ",\n  \"nonsequential_source_reads\": " << s.nonsequential_words
        << ",\n  \"full_filesystem_bytes\": " << kFsBytes << "\n}\n";
    if (!out) throw std::runtime_error("Failed writing decoder statistics");
}

int main(int argc, char **argv) {
    if (argc != 8) {
        std::cerr << "Usage: decode_stream CHIP_DIR SOURCE_WORD OUTPUT_BYTES RESOURCE_FS_START RESOURCE_FS_END OUTPUT STATS_JSON\n";
        return 2;
    }
    Stats stats;
    std::uint64_t requested = 0;
    try {
        const auto source_word = number(argv[2]);
        requested = number(argv[3]);
        const auto resource_start = number(argv[4]), resource_end = number(argv[5]);
        if (source_word > UINT32_MAX || requested == 0 || requested > kFsBytes || (requested & 3u)
            || resource_start >= resource_end || resource_end > kFsBytes)
            throw std::runtime_error("Invalid source/output/span bounds");
        const Bytes fs = load_filesystem(argv[1]);
        auto reader = [&](std::uint32_t address) -> std::uint16_t {
            const std::uint64_t cart_offset = std::uint64_t(address) * 2;
            if (cart_offset < 0x400000 || cart_offset - 0x400000 + 2 > fs.size())
                throw std::runtime_error("Protection callback attempted an out-of-ROM read at word " + std::to_string(address));
            if (stats.reads >= fs.size() / 2)
                throw std::runtime_error("Protection callback read budget exhausted");
            const auto offset = cart_offset - 0x400000;
            if (stats.reads && address != stats.previous_word + 1) ++stats.nonsequential_words;
            stats.previous_word = address;
            ++stats.reads;
            stats.min_fs = std::min(stats.min_fs, offset);
            stats.max_fs_end = std::max(stats.max_fs_end, offset + 2);
            if (offset < resource_start || offset + 2 > resource_end) ++stats.outside_resource_words;
            return std::uint16_t(fs[offset] | (std::uint16_t(fs[offset + 1]) << 8));
        };
        tecmo98::NativeCrypt5881 decoder(0x05200913, reader);
        decoder.set_addr_low(static_cast<std::uint16_t>(source_word));
        decoder.set_addr_high(static_cast<std::uint16_t>(source_word >> 16));
        decoder.set_subkey(0x1212);
        Bytes output;
        output.reserve(requested);
        while (output.size() < requested) {
            const auto value = decoder.next();
            output.push_back(static_cast<std::uint8_t>(value));
            output.push_back(static_cast<std::uint8_t>(value >> 8));
            stats.produced += 2;
        }
        std::ofstream out(argv[6], std::ios::binary);
        if (!out || !out.write(reinterpret_cast<const char *>(output.data()), output.size()))
            throw std::runtime_error("Cannot write decoded output");
        out.close();
        write_stats(argv[7], stats, "ok", "", requested);
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "decode_stream: " << error.what() << '\n';
        try { write_stats(argv[7], stats, "error", error.what(), requested); }
        catch (const std::exception &report_error) { std::cerr << report_error.what() << '\n'; }
        return 1;
    }
}
