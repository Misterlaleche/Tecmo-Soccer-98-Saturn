# Bounded hash follow-up

Keep existing first XOR second hash; all alternatives increase transition metadata batches and fail the required reduction of at least 4. No further tuning.

All payload replays use cap 96, the frozen B ISO, and the same initial CAPA span, six boot files, and eleven transition files. Each passes 108 actual-reader source-byte and guard checks under AddressSanitizer and UndefinedBehaviorSanitizer. Exact isolated links use the frozen combined kernel objects; the unchanged XOR baseline relinks byte-identically. No production or frozen artifact was edited.

| Hash | Native boot batches | Transition metadata batches | Total transition batches | Extra bytes vs XOR | Kernel end | Free bytes | Link |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `((twc_cd_u8)name[0] ^ (twc_cd_u8)name[1]) & 7` | 44 | 20 | 46 | 0 | `0x6003cf4` | 12 | Pass |
| `(((twc_cd_u8)name[0] << 1) ^ (twc_cd_u8)name[1]) & 7` | 41 | 28 | 54 | 16 | `0x6003d04` | -4 | Rejected |
| `(((twc_cd_u8)name[0] * 3) ^ (twc_cd_u8)name[1]) & 7` | 44 | 22 | 48 | 20 | `0x6003d08` | -8 | Rejected |
| `((twc_cd_u8)name[0] + (twc_cd_u8)name[1]) & 7` | 42 | 22 | 48 | 0 | `0x6003cf4` | 12 | Pass |

The requested acceptance threshold was at most 16 metadata batches, boot no worse than 44, and no more than 12 additional resident bytes. None reaches the metadata threshold. The shifted and multiplied alternatives also fail the unchanged resident memory limit. Their end addresses are from rejected linker maps, not usable kernels.

All variants keep the same parser, exact-name matching, bounded scans, reset behavior, and failure checks; only the key expression differs.

CE and SE collide under every allowed hash: C and S differ by 16, so modulo-8 addition, multiplication, or fixed left shift preserves their equivalence when the second character is E. The other collisions change, but none improves the measured transition.
