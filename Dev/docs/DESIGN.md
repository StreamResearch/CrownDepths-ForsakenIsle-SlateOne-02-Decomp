# Research & Investigation Design: KingsField-PlayStation

- **Design Profile:** `RESEARCH_LAB` (`LAB`)
- **Versioning:** `Rolling / Date-Stamped`
- **Last Updated:** `2026-12-05`
- **Active Target Horizon:** `D3 / S4` (`Deterministic Q12 Host GTE & 4-Executable Trace Parity`)
- **Charter & Roadmap Anchors:** [CHARTER.md](CHARTER.md) · [ROADMAP.md](ROADMAP.md) · [ARCHITECTURE.md](ARCHITECTURE.md)

---

## 1. Product Vision & Core Capabilities

Clean-room MIPS32 decompilation research, binary format specifications, and portable `.decomp` package for `SLUS-00158`.

### Shipped & Scoped Capability Pillars
- **4-Executable Indexing & Typed ABI Headers:** Maps `1,757` functions (`1,632` game + `125` runtime SDK) and `1,549` globals across `SLUS_001.58`, `OPEN.EXE`, `GAME.EXE`, and `END.EXE`, backed by `46` verified LP32 structs, `21` typedefs, and `3` enums.
- **Full Disc Gate & 6 Modular Decoders:** Validates all `23` extracted retail disc files (plus optional `258,183,744`-byte `.bin`) via chunked SHA-256 checksums before decoding `FDAT.T` (including the `FDAT[48]` master boot database), `ITEM.T`, `MO.T`, `RTIM.T`, `RTMD.T`, `TALK.T`, `VAB.T` (`.vh`/`.vb`/`.seq`), `CD/FN.D`, `OP/*`, and `BASLUS-00158` saves.
- **MIPS ELF32 Build & Modular Host Parity:** Organizes all `1,757` functions into `27` cohesive C domain and runtime SDK modules (while preserving raw and structured snapshots locally), compiles `28` ELF32 MIPS objects (`libkings_field_d4.a`), and runs `10` deterministic `x86-windows-gnu` LP32 host parity checks with zero warnings across `Dev/scripts/d4_harness/`.
- **Offline Synthetic Testing & `.decomp` Packaging:** Executes unit tests, parity builds, and clean-room `.decomp` validation without requiring retail disc media.

---

## 2. Clean-Room Methodology, Corpus Isolation & Parity Bar

- **Gitignored Local Corpus (`Corpus/`):** Immutable `Corpus/standalone/` retail extracts (`IsReadOnly = true`, anchored by SHA-256 in [Dev/schemas/](../schemas/)) and generated `Corpus/readable/` worktrees stay 100% local and untracked.
- **Tracked Clean-Room Engineering (`Dev/`):** Only clean-room header schemas, symbol/global maps, deterministic verification scripts, and empirical hardware/subsystem specifications are committed.
- **Parity Progression:** Advances methodically across structured decompilation (`D0–D5`) and hardware/system study (`S0–S5`) gates without overclaiming byte-exact or execution parity ahead of verified traces.

---

## 3. Data, Configuration & Failure-Mode Contracts

- **Configuration Precedence:** Explicit CLI flags (`--data-dir`, `--config`, `--log-dir`, `--port`) override environment variables, which override local workspace defaults—ensuring automated tests never touch live production state.
- **Graceful Degradation:** Missing optional inputs, offline endpoints, or corrupted local cache files surface clear recovery guidance rather than silent data loss or unhandled crashes.

---

## 4. Design Change Log

- **`2026-11-30` (`v0.2.0` -> `v0.2.0`):** Synthesized baseline living design specification from shipped architecture, feature registry, and roadmap horizons.
- **`2026-12-02` (`v0.2.0` -> `v0.2.1`):** Fixed `ROADMAP.md` anchor, removed stray prerequisite bullets, and aligned active target horizon to `v0.2.1` stabilization ahead of `v0.3.0`.
- **`2026-12-04` (`v0.2.1` Shipped):** Completed QA test path fixes, `PurePosixPath` cleanup, zero-warning/zero-`STY` code formatting, `Dev/scripts/package_release.py`, and `.github/workflows/pages.yml` GitHub Pages deployment.
- **`2026-12-04` (`v0.3.0` Scoped via `/scope`):** Locked the 3-wave `v0.3.0` execution breakdown into `0.3.0-alpha.1` (symbol overrides + `SLUS_001.58`/`sdk/`), `0.3.0-alpha.2` (disjoint `OPEN.EXE`/`END.EXE`/`GAME.EXE` clean C slices), and `0.3.0-beta.1` (strict `-Wall -Wextra`, `.clangd` suppression removal, `D4_CleanSource`/`D4a` certification, and `reSlate` `0.4.0` / `0.4.x` `.decomp` cutover).
- **`2026-12-05` (`v0.3.0` Shipped):** Completed all `3` `v0.3.0` waves (`0` decompiler tells and `0` `-Wall -Wextra -Wno-unused-parameter` errors/warnings across all `27` cohesive modules / `1,757` functions, `.clangd` suppression removal, `D4_CleanSource` / `D4a` certification, and `reSlate` `0.4.0` / `0.4.x` `.decomp` cutover).
- **`2026-12-21` (Rolling Tracking):** Switched project tracking from SemVer to rolling date-stamped tracking (`versioningPolicy: "rolling-dated"`).
