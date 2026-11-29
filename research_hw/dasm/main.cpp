// Analysis-only CLI: each stdin line contains hex PC and hex opcode; output is one decoded instruction.
#include "emu.h"
#include "sh_dasm.h"
#include <iostream>
#include <sstream>
int main() {
    sh_disassembler decoder(false); // SH-2, not SH-3/SH-4
    uint32_t pc, op;
    while (std::cin >> std::hex >> pc >> op) {
        if (op > 0xffff) return 2;
        std::ostringstream out;
        decoder.dasm_one(out,pc,static_cast<uint16_t>(op));
        std::cout << out.str() << '\n';
    }
}

