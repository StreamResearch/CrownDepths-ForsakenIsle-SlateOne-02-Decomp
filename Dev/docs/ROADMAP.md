# Roadmap

Versioning: **Rolling / Date-Stamped** | Last Updated: **2026-12-05** | Active focus: **D3 / S4** | See [CHANGELOG.md](../../CHANGELOG.md) for dated history.

## Vision

- **S5 (Gold Reference):** Certify *CrownDepths ForsakenIsle (SlateOne) 02 Decomp* (`SLUS-00158`) as a self-contained clean-room reference repository featuring verified container decoders, complete binary format specifications (`0` unresolved fields), deterministic fixed-point GTE and 4-executable behavioral trace parity, and complete technical manuals.
- **D5 (Byte-Exact Matching):** Optional `1:1` retail byte-matching verification across `SLUS_001.58`, `OPEN.EXE`, `GAME.EXE`, and `END.EXE` using a matching MIPS32 C compiler with a fail-closed fallback when the matching toolchain is absent.

> This repository stays strictly self-contained and non-gating toward downstream native PC recompilation projects.

```mermaid
flowchart LR
    M1["2026-11-15: Graduated Baseline"] --> M2["2026-11-18: Integrity Gate, .decomp, Decoders, Specs & Public Scrub"]
    M2 --> M3["2026-12-05: Idiomatic Clean C Rewrite & reSlate Cutover"]
    M3 --> M4["D3 / S4: Fixed-Point Q12 GTE & 4-EXE Trace Parity"]
    M4 --> M5["S5: Gold Reference"]
    M5 --> M6["D5: 1:1 Byte-Exact Matching"]
```

## Next Milestone: D3 / S4 — Fixed-Point Q12 GTE & 4-Executable Trace Parity

- [ ] **Deterministic Integer `COP2` Math & 4-EXE Trace Parity (`T10`):** Implement exact integer Q12 saturation arithmetic (`RTPS`, `RTPT`, frustum culling at `0x800342D8`, and fog `DQA`/`DQB`) in `Dev/scripts/d4_harness/kf_gte_cop2.h` and verify stitched `SLUS_001.58 -> OPEN.EXE -> GAME.EXE -> END.EXE` handoff traces across map zones `0..7` both offline (`--offline-synthetic`) and against `--data-dir` / `Corpus/work/`.

## Upcoming Milestones

- **S5 — Gold Reference:** Certify the complete research container (`s5_gold_report.json` with `0` unresolved format fields, gated on upstream verifier and schema alignment) alongside finalized technical manuals.
- **D5 — Byte-Exact Matching:** Add an optional `1:1` retail byte-matching verification track (`d5_byte_match.json`, isolated from the functional C rewrite) across `SLUS_001.58`, `OPEN.EXE`, `GAME.EXE`, and `END.EXE`, failing closed with `MISSING_TOOLCHAIN` when matching MIPS C compilers are absent.

## Completed Milestones

- [x] **2026-12-05 (Clean C Rewrite & `reSlate` Cutover):** Snapshot multi-tier corpus (`D1_Raw..D4_CleanSource`), authored `7` `(program, address)` rewrite shards (`1,757` symbols across `27` cohesive modules) and typed array headers, rewrote all `27` modules to clean idiomatic C (`0` decompiler tells, `0` `-Wall -Wextra -Wno-unused-parameter` warnings across `28` ELF32 MIPS objects and `10/10` LP32 host parity), stripped all `17` `.clangd` diagnostic suppressions, certified `D4_CleanSource` / `D4a`, and cut `CrownDepths-ForsakenIsle-SlateOne-02.decomp` over to `reSlate` (`0.4.0` / `0.4.x`). ([Notes](../../CHANGELOG.md#2026-12-05))

- [x] **2026-12-04 (Clean-Room Packaging & Pages Hosting):** Resolved slimmed-root clean-room test doc paths (`Dev/docs/` + `.github/`) with release staging coverage, switched `materialize_decomp_tiers.py` SDK prefix routing to `PurePosixPath`, cleared all `STY-001`/`STY-002` style findings across C harness and Python decoder modules, added `Dev/scripts/package_release.py`, and deployed visibility-gated `.github/workflows/pages.yml` documentation hosting. ([Notes](../../CHANGELOG.md#2026-12-04))
- [x] **2026-11-18 (Integrity Gate, Decoders, Specs & Scrub):** Installed the `23`-file + `.bin` SHA-256 disc gate, honestly re-opened clean C rewrite certification pending the clean C rewrite, added `materialize_decomp_tiers.py` to preserve multi-tier local C trees and coalesce `259` fragments into `27` cohesive modules (`28` ELF32 MIPS objects), modularized `d4_harness/` + `verify_track_d4.py` (`0`-warning harness), renamed `.code-workspace` to `CrownDepths-ForsakenIsle-SlateOne-02-Decomp.code-workspace` with multi-tier roots, authored `CrownDepths-ForsakenIsle-SlateOne-02.decomp` (`reStation` `0.2.x`), delivered `6` modular container/audio/save decoders (`VAB.T` `.vh` fix), mapped `96/96` spec fields across `6` spec spokes + `3` findings spokes, added synthetic `unittest` suites, and scrubbed local paths/strings/UUIDs across the repository. ([Notes](../../CHANGELOG.md#2026-11-18))
- [x] **2026-11-15 (3-Folder Layout Standardization):** Standardized the 3-folder research repository layout, ignore rules, and clean-room exclusions. ([Notes](../../CHANGELOG.md#2026-11-15))
- [x] **2026-11-14 (Graduated Baseline):** Established the standalone research repository with `1,757` indexed functions across `4` MIPS32 executables, `1,549` mapped globals, LP32 C headers, initial MIPS ELF32 object build plus `10` host parity checks, and `/CD/COM/*.T` container unpacker. ([Notes](../../CHANGELOG.md#2026-11-14))

## Icebox

- **Regional Revisions (`SLPS-00069` / `SCES-00510`):** Comparative binary offset, localization, and container notes for Japanese and European PAL releases. *(The 1994 Japanese release `SLPS-00017` is a separate title and remains out of scope.)*
