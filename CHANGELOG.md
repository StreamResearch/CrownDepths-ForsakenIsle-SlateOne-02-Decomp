# Changelog

All notable changes to this repository are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses rolling date-stamped tracking (`YYYY-MM-DD` + Git commit SHA).

## [Unreleased]


### Changed
- **Workspace Hygiene (`/clean` -- 2026-12-06)**: purged 165.45 KB of disposable caches.

## [2026-12-21]

### Changed
- Switched project versioning from Semantic Versioning to rolling date-stamped tracking (`YYYY-MM-DD` + Git commit SHA; `versioningPolicy: "rolling-dated"`).

## [2026-12-05]

### Added
- **Multi-Tier Snapshots & `(program, address)` Rewrite Shards:** Added `Dev/scripts/coalesce_d4_modules.py`, `Dev/scripts/craftsmanship_d4_*.py` (`7` modular pipeline helpers), `Dev/schemas/d4_symbol_overrides.json`, and `7` `(program, address)` rewrite shards under `Dev/schemas/d4_rewrites/` preserving `Corpus/tiers/{D1_Raw,D2_Structured,D3_Mapped,D4_CleanSource}/` locally and eliminating `0x80011000` cross-executable address collisions.
- **Typed Lookup Arrays & ABI Headers:** Converted scalar lookup tables into typed C arrays in `Dev/schemas/globals_map.json` and `Dev/schemas/types/`, replacing remaining placeholder types and raw hex-named globals and functions.

### Changed
- **Full `1,757`-Function Idiomatic C Rewrite (`D4_CleanSource` / `D4a`):** Rewrote all `27` cohesive modules (`SLUS_001.58`, `sdk/`, `OPEN.EXE`, `END.EXE`, and `GAME.EXE`) down to `0` decompiler tells (`55,791` -> `0`) and `0` errors/warnings under strict `-Wall -Wextra -Wno-unused-parameter` across `28` ELF32 MIPS objects (`libkings_field_d4.a`, `1,574,194` bytes) and `10/10` LP32 host parity checks.
- **Strict Compiler & `.clangd` Hygiene:** Flipped `Dev/scripts/build_and_verify_d4.py` to enforce `STRICT_FLAGS` (`strict_corpus=True`, removing `-Wno-everything`), tightened `Dev/scripts/verify_track_d4.py` for `D4` parity tier, strict flags, and clean `.clangd` checks, fixed absolute `compile_commands.json` path generation in `Dev/scripts/materialize_decomp_tiers.py`, and stripped all `17` suppressed diagnostics from `.clangd`.
- **`reSlate` (`0.4.0` / `0.4.x`) `.decomp` Cutover:** Certified `currentDecompTier: "D4"` / `d4ParityTier: "D4a"` (`gates.D4.passed: true`) in `Dev/research.manifest.json` and cut `Dev/schemas/decomp_recipe.json` + `CrownDepths-ForsakenIsle-SlateOne-02.decomp` over to `engineId: "reSlate"`, `engineVersion: "0.4.0"`, `compatibleEngineTrack: "0.4.x"`, `targetDecompTier: "D4"`, and `packageVersion: "0.3.0"`.

## [2026-12-04]

### Added
- **Clean-Room Release Packager & GitHub Pages Docs Workflow:** Added `Dev/scripts/package_release.py` (10-invariant stage builder/validator emitting `Latest/` ZIP, `.decomp`, `SHA256SUMS.txt`, and optional `.7z` snapshots) and `.github/workflows/pages.yml` (visibility-gated static documentation generator for GitHub Pages covering root docs, `Dev/docs/`, and `.github/`).

### Changed
- **Path Normalization & Code Style Cleanup:** Replaced string prefix checks in `Dev/scripts/materialize_decomp_tiers.py` with `PurePosixPath` part matching (`LOG-001`), split multi-statement lines across `Dev/scripts/d4_harness/` and `Dev/scripts/kf_t_archives.py`, and wrapped dense dictionary expressions in `Dev/scripts/kf_items_magic_talk.py` and `Dev/scripts/kf_meshes_mo_rtmd.py` for zero static scanner findings.
- **Workspace Hygiene Snapshot:** Recorded the `2026-11-20` local source archive snapshot ahead of the `v0.2.1` release snapshot.

### Fixed
- **Clean-Room Test Doc Resolution:** Updated `Dev/scripts/tests/test_kf_decomp_cleanroom.py` to resolve `FEATURES.md` / `ROADMAP.md` under `Dev/docs/` and `SECURITY.md` / `CONTRIBUTING.md` / `workflows/pages.yml` under `.github/`, plus added clean-room release staging test coverage.

## [2026-11-18]

### Added
- **Clean-Room `.decomp` Exporter:** Added `Dev/scripts/export_decomp_bundle.py`, `Dev/schemas/decomp_recipe.json`, and `Dev/schemas/decomp_local.example.json` emitting root-tracked `CrownDepths-ForsakenIsle-SlateOne-02.decomp` targeting `reStation` (`0.2.x`) with `--verify-cleanroom` checks.
- **Modular Container, Mesh, Audio & Save Decoders:** Added `6` pure-stdlib Python decoders (`kf_t_archives.py`, `kf_world_fdat.py`, `kf_items_magic_talk.py`, `kf_meshes_mo_rtmd.py`, `kf_audio_vab_seq.py`, `kf_save_memcard.py`) covering all `7` `/CD/COM/*.T` packs, `FDAT[48]` `9`-section boot database, `FDAT[49..66]` view-models, `CD/FN.D`, `OP/*`, and `BASLUS-00158` saves.
- **Multi-Tier Corpus Materializer & Cohesive Module Split:** Added `Dev/scripts/materialize_decomp_tiers.py` to preserve raw and structured C trees locally alongside `27` cohesive subsystem and runtime SDK modules under `Corpus/readable/`, supporting `--offline-synthetic` and failing closed with `MISSING_CORPUS_MEDIA` when absent.
- **Standalone Verifier, Synthetic Corpus & Unit Tests:** Added `Dev/scripts/verify_track_d4.py`, `Dev/scripts/d4_synthetic_corpus.py`, `Dev/scripts/ps1_compat_helpers.py`, `Dev/scripts/tests/test_kf_parsers.py`, and `Dev/scripts/tests/test_kf_decomp_cleanroom.py` supporting zero-disc `--offline-synthetic` execution.
- **Zero-Gap Specifications, Empirical Findings & Public Policy Docs:** Added `6` format specification spokes (`96/96` mapped fields, `0` unresolved in `Dev/schemas/spec_coverage.json`), `3` empirical findings spokes under `Dev/docs/findings/`, `10`-section `Dev/docs/ARCHITECTURE.md`, `Dev/schemas/s4_verify_report.json`, `SECURITY.md`, and `CONTRIBUTING.md`.

### Changed
- **Full `23`-File + `.bin` Disc Integrity Gate:** Upgraded `Dev/schemas/standalone_integrity.json` (`schemaVersion: 2`) to verify all `23` extracted `SLUS-00158` disc files (plus optional `258,183,744`-byte `.bin`) via `1 MiB`-chunked SHA-256 hashing in `psx_kf_unpack.py`, dropping legacy project-database references and failing closed with `MISSING_CORPUS_MEDIA` JSON when absent.
- **Honest Decomp Baseline & Modular Harness Split:** Split `parity_tests.c` into `4` warning-free C files under `Dev/scripts/d4_harness/` with Pass-2 globbing while keeping `28` ELF32 MIPS objects across `27` cohesive C modules and `10/10` LP32 parity active, and re-opened clean C rewrite certification until `v0.3.0` resolves `-Wall -Wextra` warnings and decompiler tells across the `1,757` functions.
- **Clean-Room Scrub & Portable Workspace:** Renamed the IDE workspace to `Dev/CrownDepths-ForsakenIsle-SlateOne-02-Decomp.code-workspace` with coded labels and multi-tier folders, cleared all `111` embedded retail string arrays from `Dev/schemas/call_graph.json`, neutralized vendor SDK brand labels across `Dev/schemas/` and `Dev/docs/`, moved local Notion IDs into gitignored `Dev/data/notion_hub.local.json`, scrubbed workstation paths and local file-scheme URIs across root docs, `AGENTS.md`, `patch_ps1_reexport_and_compat.py`, and archived reports, and updated `.gitignore`.

### Fixed
- **`VAB.T` `.vh` Header Unpacking:** Fixed `VAB.T` `.vh` header parsing (`<IIIHHHHBBBBI` at `+4` inside `kf_audio_vab_seq.py`), resolving the `programs=16511` misalignment (`programs=2, tones=23, vags=22` on `VAB.T[0]`).

## [2026-11-15]

### Changed
- Standardized the repository on the 3-folder clean-room layout (`Archive/`, `Corpus/`, `Dev/`), ignore rules, and documentation layout.

## [2026-11-14]

### Added
- Initial standalone clean-room repository for `SLUS-00158` indexing `1,757` functions (`1,632` named game + `125` runtime SDK across `SLUS_001.58`, `OPEN.EXE`, `GAME.EXE`, `END.EXE`), `1,549` mapped globals, LP32 C headers (`46` structs, `21` typedefs, `3` enums), `260` ELF32 MIPS objects (`libkings_field_d4.a`), `10/10` LP32 host parity checks, `/CD/COM/*.T` container unpacker, and technical manuals.
