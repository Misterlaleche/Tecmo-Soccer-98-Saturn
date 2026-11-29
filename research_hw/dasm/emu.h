// Analysis-only compatibility shim for the unmodified BSD-3-Clause MAME SH disassembler.
#pragma once
#include <cstdint>
#include <cstdio>
#include <ostream>
#include <string>
#include <stdexcept>
using u16 = uint16_t;
using u32 = uint32_t;
using offs_t = uint32_t;
namespace util {
template<typename... Args>
void stream_format(std::ostream& stream, const char* fmt, Args... args) {
    int n = std::snprintf(nullptr, 0, fmt, args...);
    if (n < 0) throw std::runtime_error("format failed");
    std::string s(static_cast<size_t>(n), '\0');
    std::snprintf(s.data(), s.size()+1, fmt, args...);
    stream << s;
}
inline int32_t sext(uint32_t v, unsigned bits) {
    return static_cast<int32_t>((v ^ (1u << (bits-1))) - (1u << (bits-1)));
}
class disasm_interface {
public:
    class data_buffer { public: u16 r16(offs_t) const { throw std::runtime_error("unused data_buffer"); } };
    static constexpr uint32_t STEP_OUT=0x40000000, STEP_OVER=0x20000000, STEP_COND=0x10000000, SUPPORTED=0x80000000;
    static constexpr uint32_t step_over_extra(unsigned n) { return (n & 3) << 26; }
    virtual ~disasm_interface() = default;
    virtual u32 opcode_alignment() const = 0;
    virtual offs_t disassemble(std::ostream&,offs_t,const data_buffer&,const data_buffer&) = 0;
};
}

