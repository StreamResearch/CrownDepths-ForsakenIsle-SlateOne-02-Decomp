# Project Charter: KingsField-PlayStation

- **Studio / Group:** `Research`
- **Project Lead:** `Stream`
- **Role & Cluster:** `research` · `Research Tracks` (`LAB`, `v0.2.0`)
- **Last Reviewed:** `2026-11-30`

---

## 1. Identity & Mission

Clean-room MIPS32 decompilation research, binary format specifications, and portable `.decomp` package for `SLUS-00158`.

### Core Value Pillars
- **4-Executable Indexing & Typed ABI Headers:** Maps `1,757` functions (`1,632` game + `125` runtime SDK) and `1,549` globals across `SLUS_001.58`, `OPEN.EXE`, `GAME.EXE`, and `END.EXE`, backed by `46` verified LP32 structs, `21` typedefs, and `3` enums.
- **Full Disc Gate & 6 Modular Decoders:** Validates all `23` extracted retail disc files (plus optional `258,183,744`-byte `.bin`) via chunked SHA-256 checksums before decoding `FDAT.T` (including the `FDAT[48]` master boot database), `ITEM.T`, `MO.T`, `RTIM.T`, `RTMD.T`, `TALK.T`, `VAB.T` (`.vh`/`.vb`/`.seq`), `CD/FN.D`, `OP/*`, and `BASLUS-00158` saves.
- **MIPS ELF32 Build & Modular Host Parity:** Organizes all `1,757` functions into `27` cohesive C domain and runtime SDK modules (while preserving raw and structured snapshots locally), compiles `28` ELF32 MIPS objects (`libkings_field_d4.a`), and runs `10` deterministic `x86-windows-gnu` LP32 host parity checks with zero warnings across `Dev/scripts/d4_harness/`.
- **Offline Synthetic Testing & `.decomp` Packaging:** Executes unit tests, parity builds, and clean-room `.decomp` validation without requiring retail disc media.
- **Python 3.12+** on your `PATH`

---

## 2. Explicit Non-Goals & Hard Boundaries

1. **Strict Clean-Room & BYO-Media Boundary:** Never store, commit, or redistribute retail ROMs, disc images, BIOS dumps, proprietary SDK headers, or copyrighted assets; users supply legally owned media locally.
2. **Zero Scope Creep Inside Active Milestones:** Secondary ideas and post-milestone enhancements route to Upcoming Milestones or the Icebox in [ROADMAP.md](../../ROADMAP.md) rather than destabilizing active builds.
3. **Zero Silent Secret or PII Exposure:** Credentials, tokens, and workstation-private paths remain strictly outside version control and release packages.

---

## 3. Engineering & Design Heuristics

- Reuse proven studio SDKs (`Foundation`, `OddlotKit`, `reEngine`) and clean modular slices (`<= 250–400` code-only SLOC) before introducing net-new infrastructure.
- Keep documentation (`README.md`, `FEATURES.md`, `ROADMAP.md`, `CHANGELOG.md`, and `Dev/docs/`) synchronized in lockstep with shipped code on every version cut.

---

## Department Ownership & Delegation (Tier 3 Project Roster)

Inherits Tier 1 (`47_DEPARTMENTS_AND_OWNERSHIP.md`) and Studio Tier 2 (`Research/_ResearchBible/R08_DEPARTMENTS_AND_OWNERSHIP.md`). Strictly 1 Accountable Lead per active department; unused departments carry an explicit `N/A` reason.

| ID | Department | 1 Accountable Lead | Delegated Sub-Duties & Helpers |
| :--- | :--- | :--- | :--- |
| `DEP-01` | Executive Vision & Governance (EXEC) | Stream | Portfolio ops rollup & compliance prep (Miles) |
| `DEP-02` | Project Management & Scheduling (PM) | Stream | Milestone pacing & state parity (Miles) |
| `DEP-03` | Research, R&D & Prior Art (RND) | Miles | Genre/product direction & greenlight calls (Stream) |
| `DEP-04` | Product & Game Design (DESIGN) | Stream | Living DESIGN*.md stewardship & systems math (Miles) |
| `DEP-05` | World, Narrative & Copy (NARRATIVE) | N/A — Clean-room technical specification | No narrative layer |
| `DEP-06` | Visual Art & Brand (ART) | N/A — Non-visual research/documentation/CLI target | Handled at studio _Marketing/_Assets tier |
| `DEP-07` | Audio & AV Signal (AUDIO) | N/A — No dedicated audio pipeline | No runtime audio subsystem |
| `DEP-08` | UI/UX & Controls (UX) | N/A — Headless schema/documentation repository | CLI and Markdown surfaces only |
| `DEP-09` | Systems & Software Architecture (ARCH) | Miles | Architectural scope & boundary review (Stream) |
| `DEP-10` | Core Engineering & Builds (ENG) | Miles | Zero-warning 250/400/600 SLOC builds; milestone sign-off (Stream) |
| `DEP-11` | Data, Schemas & Persistence (DATA) | Miles | Schema collision /grill-me decisions (Stream) |
| `DEP-12` | Performance & Optimization (PERF) | Miles | Target hardware & performance budget sign-off (Stream) |
| `DEP-13` | Quality Assurance & Testing (QA) | Miles | Stage 2 Sandbox E2E & 2-tier logs; v1.0.0 playtest sign-off (Stream) |
| `DEP-14` | Security, Clean-Room & Bible Gates (SEC_GOV) | Miles | Public visibility flips & exception sign-off (Stream) |
| `DEP-15` | Release Engineering & Packaging (REL) | Miles | Release push approval on gated/public repos (Stream) |
| `DEP-16` | Documentation & Knowledge (DOCS) | Miles | Root Quartet, Manual Shelf & manual Notion syncs (Stream) |
| `DEP-17` | Website & Storefronts (WEB_STORE) | Miles | Storefront pricing & reveal approval (Stream) |
| `DEP-18` | Marketing, Positioning & PR (MKT) | Miles | Trailers, positioning & Reveal Gate sign-off (Stream) |
| `DEP-19` | Socials, Community & Merch (SOC_COMM) | Miles | Explicit publish/blast & merch SKU approval (Stream) |
| `DEP-20` | Pre-Launch Analysis & Readiness (PRE_LAUNCH) | N/A — Non-commercial research/documentation hub | Evaluated upon Stage 3 graduation |
| `DEP-21` | Post-Launch Analysis & Live Support (POST_LAUNCH) | N/A — Non-commercial research/documentation hub | Issue intake via repository reports |
| `DEP-22` | Legal, Finance & Business Ops (BIZ_LEGAL) | Miles | Bank/payout execution, filings & legal signatures (Stream) |
