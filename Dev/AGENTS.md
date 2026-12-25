# Context: KingsField-PlayStation

- **Human-Authored Trial (2026-12-19–26):** Finalized code/art/models/public text are Stream-authored; Miles makes concepts/drafts & runs requested automation ([Std 20](file:///D:/Projects/Personal/_DevBible/20_AGENT_GOVERNANCE.md)).
- **Tier R (`ps1`, rolling-dated):** `D2/S3/R0` (`P: none`, `goalDecompTier: D4`, `goalStudyTier: S5`, `goalRecompTier: R3`, target engine `reSlate`). Zero `Builds`/`Installers`/`Releases`; `Corpus` & `Dev/data/` gitignored (`-xr!Corpus\*`, `standalone/` RO).
- **Control:** [research.manifest.json](research.manifest.json) | [CrownDepths-ForsakenIsle-SlateOne-02-Decomp.code-workspace](CrownDepths-ForsakenIsle-SlateOne-02-Decomp.code-workspace) | Downstream: `KingsFieldRecomp` (`read-only`)

## 1. Quartet, Security & State
- [README.md](../README.md) | [FEATURES.md](docs/FEATURES.md) | [ROADMAP.md](docs/ROADMAP.md) | [CHANGELOG.md](../CHANGELOG.md) | [SECURITY.md](../.github/SECURITY.md) | [active.state](../active.state)

## 2. Manuals (`Dev/docs/`)
- **Charter & Design:** [CHARTER.md](docs/CHARTER.md) | [DESIGN.md](docs/DESIGN.md)
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [SPECIFICATIONS.md](docs/SPECIFICATIONS.md) | [FINDINGS.md](docs/FINDINGS.md) | [OPERATIONS.md](docs/OPERATIONS.md)
- **Specs, Spokes, Plans & Reports:** [specifications/](docs/specifications/) | [findings/](docs/findings/) | [stages/](docs/stages/) | Local-only gitignored: `Dev/docs/plans/`, `Dev/docs/reports/`

## 3. Governance & Notion
- **Notion:** `<NOTION_PROJECT_PAGE_ID>` (`<NOTION_TASK_LIST_COLLECTION>` — local IDs in gitignored `Dev/data/notion_hub.local.json`)
- **Commit `/post` Hook:** Every commit & release pushes `/post` via `active.state` -> `discordPost` (`DISCORD_WEBHOOK_FOUNDATION`), tagging `@StreamDoesDev`.
- **Collection Hub:** [`Research/Decomps/AGENTS.md`](../../AGENTS.md) *(shared family parity & clean-room rules)*
