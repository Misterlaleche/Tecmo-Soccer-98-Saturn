# Credit publication and fresh-profile source contract

This bounded static audit identifies what produces the 20 bytes returned by service `660`, and where the eight profile bytes returned by `634` originate. It supplies a reproducible Python transcription, exact source ranges and hashes. It does not execute SH2 code, initialize the native kernel, or claim an observed game-entry state.

The source BIOS is the supplied **Japan `epr-20091.ic8`**, raw SHA256 `ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`, converted to CPU order by adjacent-byte swapping. The game header is read from the independently verified `epr20819.24`, SHA1 `f66cc955181720661a0334fe67fa5750ddf9758b`.

## What service660 actually returns

The leaf at BIOS CPU ROM `0x308e0`, runtime `0x060014e0`, copies 20 bytes from original RAM `0x06000740..0x06000753`. The next function at ROM `0x308fe`, runtime `0x060014fe`, publishes this state. The ordinary resident tick at runtime `0x06000d14` invokes it at `0x06000d3a`, following other state work. Calling the copy leaf alone does not produce these values.

This publisher represents **credits and eligibility status**, not the controller's raw button words. It reads:

| Source | Observed use |
|---|---|
| Byte `0x06000795` | Mode flags; bits0,1,2 select different publication branches. |
| Word `0x0600079a & 3` | Last active player index; loops cover0 through this index. |
| Byte `0x06000790` | Copied into the third byte of the applicable credit triple. |
| Byte `0x06000828 + player` | Changes the status threshold when mode bit1 is set. |
| Byte `0x20183d05 + 2*player` | First backup counter used by the status calculation. |
| Byte `0x20183d5d + 2*player` | Second backup counter used by the status calculation. |

The interpretation of the two backup counters as credit and remainder is supported by the surrounding coin-count update path, but their exact arithmetic meaning beyond the publisher's comparisons is not needed for this contract.

For mode bit2 set, the publisher writes one four-byte record per active player: the two backup counters, byte790, and a status. Without bit2, it writes the first three-byte counter record only at740..742, then each active player's status at743+4×player. Other counter triples retain their previous values. Both modes write byte750 and751; **bytes752/753 are untouched by this function**.

The status formula is:

```text
if mode bit0: status = 2
else if both backing counters are zero: status = 0
else:
    threshold = 2 when mode bit1 is set and session828[player] is zero
                1 otherwise
    status = 1 if threshold > first counter else 2
```

Byte750 is `(last_player << 3) | adjusted_mode`. The adjusted mode is `flags & 5` when bit0 is set, otherwise `flags & 7`. Byte751 is `0x12` when the adjusted mode has bit1, otherwise `0x11`.

`publisher_model()` in `audit_state.py` expresses these memory effects and preserves untouched bytes. Its inputs are explicit; it does not read or overwrite a Saturn's actual backup RAM. A native port needs an owned shadow or equivalent counter source. Pointing an unmodified ST-V routine at Saturn backup addresses could interpret unrelated saved data.

## Source-derived factory system configuration

BIOS ROM `0x4994` validates the signature and two checksummed configuration copies. On the invalid-configuration branch, `0x4a66..0x4a76` writes the signature and copies four longwords from ROM `0x672c` to RAM `0x0600078c`, using the copy routine at `0x3690`:

```text
00000000 01000101 00000000 000808fd
```

That conditional copy establishes byte790=1, byte795=0, and word79a=`0x08fd`. It does not directly fill the 20-byte snapshot. Existing valid settings can take another path, so these factory bytes must not be described as a captured current profile.

## The game supplies its own eight-byte defaults

BIOS ROM `0x4aa0` refreshes selected per-cartridge records at `0x0600079c + 10×slot_index`. Its helper at ROM `0x48b8`:

1. Reads that logical cartridge's first `0x1000` bytes into temporary RAM `0x06004000`, through BIOS reader `0x46ac`.
2. Copies the header word at logical offset `0xf40` to the record's first two bytes.
3. Copies four words from header offsets `0xf48..0xf4f` to the record's remaining eight bytes.

In the verified Tecmo program, the identifier is **`1a01`** and the eight defaults are **`0101010101010000`**. The complete ten-byte fresh record is `1a010101010101010000`. Service634 then reads the latter eight bytes for the selected index at byte650. These are genuine cartridge-supplied defaults; they are not inferred from the header's compressed assets or from an unrelated BIOS snapshot.

A CD port can explicitly select logical slot0 and construct this fresh profile as a product decision. This audit has not installed that policy or claimed it reproduces the user's previously saved arcade settings.

## Conditional example and remaining dependencies

The script reports a concrete example under stated assumptions: zeroed private state, the invalid-EEPROM factory branch, logical game slot0, no later configuration changes, and zero backing credit/remainder counters. In that example, service634 returns `0101010101010000`; publisher-plus-service660 returns `0000010000000000000000000000000008110000`.

This is a model result, not a captured or executed game state. Later configuration edits, the input/credit event producer, backing-counter ownership, and the producer or initialization policy for752/753 remain separate work. A controller mapper can use these contracts without pretending that copying a static snapshot implements a full resident tick.

## Reproduction

```sh
PYTHONDONTWRITEBYTECODE=1 python native_cd_r03/boot_analysis/state_contract/audit_state.py
```

Outputs are `state_contract.json` and focused `source_disassembly.txt`. The script reads the supplied local BIOS and verified program; it saves no firmware binary and makes no changes to the original game payload.
