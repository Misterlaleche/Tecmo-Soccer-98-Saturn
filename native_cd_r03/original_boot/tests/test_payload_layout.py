"""Check real split-ELF exports, including damaged or mislabeled payloads."""
import importlib.util
from pathlib import Path
import unittest

BOOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_payload", BOOT / "prepare_payload.py")
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)
PROTOTYPE = BOOT / "prototypes/boot_transfer/full_timing_build"


class PayloadLayout(unittest.TestCase):
    def verify(self, kernel=None, transfer=None, transient=True, symbols=None):
        self.assertTrue(hasattr(prepare, "verify_boot_layout"),
                        "Payload preparation must reject incomplete or mismatched ELF exports")
        elf = PROTOTYPE / "combined.elf"
        return prepare.verify_boot_layout(
            elf, prepare.elf_symbols(elf) if symbols is None else symbols,
            (PROTOTYPE / "kernel.bin").read_bytes() if kernel is None else kernel,
            (PROTOTYPE / "transfer.bin").read_bytes() if transfer is None else transfer,
            transient)

    def test_whole_checked_transfer_is_required(self):
        report = self.verify()
        self.assertEqual(report["resident_entry"], 0x06000d00)
        self.assertEqual(report["boot_body_entry"], 0x002ff054)
        self.assertEqual(report["transfer_bytes"], 536)

    def test_old_84_byte_transfer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "TRANSFER"):
            self.verify(transfer=(PROTOTYPE / "transfer.bin").read_bytes()[:84])

    def test_truncated_kernel_export_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "KERNEL"):
            self.verify(kernel=(PROTOTYPE / "kernel.bin").read_bytes()[:-4])

    def test_altered_entry_target_is_rejected(self):
        kernel = bytearray((PROTOTYPE / "kernel.bin").read_bytes())
        kernel[11] ^= 4
        with self.assertRaises(ValueError):
            self.verify(kernel=bytes(kernel))

    def test_transient_elf_cannot_be_labeled_legacy(self):
        with self.assertRaisesRegex(ValueError, "Transient"):
            self.verify(transient=False)

    def test_private_window_boundary_cannot_move(self):
        symbols = prepare.elf_symbols(PROTOTYPE / "combined.elf")
        symbols["_kernel_end"]["address"] = 0x06003d04
        with self.assertRaisesRegex(ValueError, "reservation"):
            self.verify(symbols=symbols)

    def test_boot_body_cannot_be_truncated_in_symbols(self):
        symbols = prepare.elf_symbols(PROTOTYPE / "combined.elf")
        symbols["_twc_kernel_boot"]["bytes"] -= 4
        with self.assertRaisesRegex(ValueError, "body"):
            self.verify(symbols=symbols)


if __name__ == "__main__":
    unittest.main()
