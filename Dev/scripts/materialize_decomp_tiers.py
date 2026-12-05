#!/usr/bin/env python3
# @module: CrownDepths.Dev.scripts.materialize_decomp_tiers
# @purpose: Materialize Corpus/tiers/{D1_Raw,D2_Structured,D3_Mapped,D4_CleanSource} and 27 cohesive modules
# @depends-on: argparse, collections, importlib, json, logging, os, re, shutil, stat, sys, tempfile, time, pathlib, coalesce_d4_modules
# @exports: TIER_NAMES, classify_symbol, coalesce_d3_modules, materialize_tiers, main

from __future__ import annotations

import argparse
import collections
import importlib
import json
import logging
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
import time
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEV_DIR = SCRIPT_DIR.parent
REPO_ROOT = DEV_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from coalesce_d4_modules import coalesce_tier_dir, load_rewrite_symbol_map  # noqa: E402

TIER_NAMES = ("D1_Raw", "D2_Structured", "D3_Mapped", "D4_CleanSource")
_FUNC_RE = re.compile(r"^// Function:\s+(\S+)\s+@\s+0x([0-9a-fA-F]+)", re.M)
_DOMAIN_LABELS = {
    "boot_slus": "SLUS Boot Dispatcher", "game_core_and_math": "Game Main & Fixed Math",
    "game_cd_and_archives": "CD Streaming & MemCard", "game_world_and_entities": "World, AI & Player",
    "game_render_and_gfx": "GTE, TMD & GPU Packets", "game_ui_and_inventory": "Menus, Inventory & Dialogue",
    "game_audio_spu": "Audio SEQ & SPU Driver", "open_title_and_fmv": "Opening Title & FMV",
    "end_credits_and_str": "Credits & STR Playback", "sdk": "PS1 BIOS, CRT & Runtime SDK",
}


def _setup_logger(log_dir: Path | None) -> logging.Logger:
    logger = logging.getLogger("materialize_decomp_tiers")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_dir / "materialize_decomp_tiers.log", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(fh)
    else:
        logger.addHandler(logging.NullHandler())
    return logger


def _heartbeat(last_ts: float, msg: str, force: bool = False) -> float:
    now = time.monotonic()
    if force or (now - last_ts) >= 12.0:
        sys.stderr.write(f"\r\x1b[K[materialize_decomp_tiers] {msg}")
        sys.stderr.flush()
        return now
    return last_ts


def _rmtree_force(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, onexc=lambda fn, p, _: (os.chmod(p, stat.S_IWRITE | stat.S_IREAD), fn(p)))


def _clear_readonly(root: Path) -> int:
    cnt = 0
    for fp in root.rglob("*"):
        if fp.is_file():
            os.chmod(fp, stat.S_IWRITE | stat.S_IREAD)
            cnt += 1
    return cnt


def classify_symbol(src_rel: str, sym: str, rewrite_map: dict[str, dict[str, Any]] | None = None) -> str:
    """Map a function symbol to its cohesive D3/D4 module via Dev/schemas/d4_rewrites/*.json."""
    rmap = rewrite_map if rewrite_map is not None else load_rewrite_symbol_map(DEV_DIR / "schemas")
    if (rec := rmap.get(sym)) and rec.get("relpath"):
        return str(rec["relpath"])
    if PurePosixPath(src_rel).parts[:1] == ("sdk",) or not sym.startswith("kf_"):
        return "sdk/ps1_bios_kernel_and_events.c"
    if sym.startswith("kf_slus_"):
        return "src/boot_slus/slus_boot_dispatcher.c"
    if sym.startswith("kf_open_"):
        return "src/open_title_and_fmv/open_title_and_main.c"
    if sym.startswith("kf_end_"):
        return "src/end_credits_and_str/end_credits_and_main.c"
    return "src/game_core_and_math/game_main_and_sys.c"


def _rewrite_cdb_and_clangd(tree_dir: Path) -> None:
    root = tree_dir.resolve()
    inc, compat = (root / "include").as_posix(), (root / "include" / "ghidra_compat.h").as_posix()
    clangd_p = root / ".clangd"
    if clangd_p.is_file():
        txt = re.sub(r"(?m)^(\s*- -I).*$", rf"\1{inc}", clangd_p.read_text(encoding="utf-8", errors="replace"))
        txt = re.sub(r"(?m)^(\s*- ).*/include/ghidra_compat\.h$", rf"\1{compat}", txt)
        clangd_p.write_text(txt, encoding="utf-8", newline="\n")
    args = ["clang", "-target", "mipsel-unknown-none-elf", "-ffreestanding", "-std=gnu11", "-ferror-limit=0", f"-I{inc}", "-include", compat, "-c"]
    entries = [{"directory": root.as_posix(), "file": c.resolve().as_posix(), "arguments": [*args, c.resolve().as_posix()]} for c in sorted(root.rglob("*.c"))]
    (root / "compile_commands.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8", newline="\n")


def _extract_func_blocks(text: str) -> list[tuple[int, str, str]]:
    pos = [m.start() for m in _FUNC_RE.finditer(text)]
    starts: list[int] = []
    for i, idx in enumerate(pos):
        prev = pos[i - 1] if i > 0 else 0
        doc = text.rfind("\n/**", prev, idx)
        if doc >= 0 and "*/" in text[doc:idx]:
            starts.append(doc + 1)
        elif i == 0 and text.lstrip().startswith("/**") and "*/" in text[:idx]:
            starts.append(text.find("/**"))
        else:
            starts.append(idx)
    blocks: list[tuple[int, str, str]] = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        blk = text[st:end].strip()
        if m := _FUNC_RE.search(blk):
            blocks.append((int(m.group(2), 16), m.group(1), blk))
    return blocks


def coalesce_d3_modules(src_dir: Path, dst_dir: Path, schemas_dir: Path | None = None) -> dict[str, Any]:
    """Coalesce 259 structured chunks from src_dir into 27 cohesive D3 modules in dst_dir."""
    _rmtree_force(dst_dir)
    dst_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_dir, dst_dir, ignore=shutil.ignore_patterns(".cache", "__pycache__", "overlays", "sdk", "src"))
    rw_map = load_rewrite_symbol_map(schemas_dir or (DEV_DIR / "schemas"))
    grouped: dict[str, list[tuple[int, str, str]]] = collections.defaultdict(list)
    sym_to_rel: dict[str, str] = {}
    dom_counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    for cf in sorted(src_dir.rglob("*.c")):
        rel = cf.relative_to(src_dir).as_posix()
        for addr, sym, body in _extract_func_blocks(cf.read_text(encoding="utf-8", errors="replace")):
            target = classify_symbol(rel, sym, rw_map)
            grouped[target].append((addr, sym, body))
            sym_to_rel[sym] = target
    for target, items in sorted(grouped.items()):
        items.sort(key=lambda t: (t[0], t[1]))
        prefix = "../include/" if PurePosixPath(target).parts[:1] == ("sdk",) else "../../include/"
        hdr = f'#include "{prefix}kingsfield_types.h"\n#include "{prefix}kingsfield_globals.h"\n#include "{prefix}kingsfield_functions.h"\n\n'
        out_p = dst_dir / target
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(hdr + "\n\n".join(b for _, _, b in items) + "\n", encoding="utf-8", newline="\n")
        parts = PurePosixPath(target).parts
        top = "sdk" if parts[0] == "sdk" else (parts[1] if len(parts) > 1 else parts[0])
        dom_counts[top][0] += len(items)
        dom_counts[top][1] += 1
    if (sym_p := dst_dir / "SYMBOL_MAP.md").is_file():
        row_re = re.compile(r"^(\| `0x[0-9a-fA-F]+` \| `[^`]+` \| `[^`]+` \| \d+ \| `)([^`]+)(` \| )\[`[^`]+`\]\([^)]+\)( \| .*)$")
        rows = [f"{m.group(1)}{m.group(2)}{m.group(3)}[`{sym_to_rel[m.group(2)]}`]({sym_to_rel[m.group(2)]}){m.group(4)}" if (m := row_re.match(ln)) and m.group(2) in sym_to_rel else ln for ln in sym_p.read_text(encoding="utf-8").splitlines()]
        sym_p.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    rows_md = [f"| `{k}` | {_DOMAIN_LABELS.get(k, k)} | {v[0]} | {v[1]} |" for k, v in sorted(dom_counts.items())]
    (dst_dir / "ARCHITECTURE_WALKTHROUGH.md").write_text("\n".join([
        "# CrownDepths ForsakenIsle (SlateOne) 02 — Cohesive Architecture Walkthrough", "",
        "- **Game ID:** `kings-field` (`ps1` / `SLUS-00158`, ABI `ps1-mipsel`)",
        f"- **Coverage:** `{len(sym_to_rel)}` functions across `{len(grouped)}` cohesive modules", "",
        "## Cohesive Modules (`src/<subsystem>/` & `sdk/`)", "| Folder | Role | Functions | Modules |", "| --- | --- | ---: | ---: |", *rows_md, "",
    ]), encoding="utf-8", newline="\n")
    _rewrite_cdb_and_clangd(dst_dir)
    return {"cFiles": len(grouped), "functions": len(sym_to_rel), "files": sum(1 for p in dst_dir.rglob("*") if p.is_file())}


def _materialize_d1(corpus_dir: Path, tier_dir: Path, logger: logging.Logger) -> dict[str, Any]:
    if tier_dir.is_dir() and any(tier_dir.glob("*/functions.json")):
        return {"path": str(tier_dir), "files": sum(1 for p in tier_dir.rglob("*") if p.is_file()), "preserved": True}
    src = corpus_dir / "standalone" / "decompiled"
    if not src.is_dir() or not any(src.glob("*/functions.json")):
        raise FileNotFoundError(str(src))
    ts = _heartbeat(0.0, "Copying D1_Raw...", force=True)
    _rmtree_force(tier_dir)
    shutil.copytree(src, tier_dir)
    files = _clear_readonly(tier_dir)
    _heartbeat(ts, f"D1_Raw ready ({files} files)\n", force=True)
    logger.info("D1_Raw materialized files=%d", files)
    return {"path": str(tier_dir), "files": files}


def _materialize_d2(corpus_dir: Path, tier_dir: Path, tools_dir: Path | None, logger: logging.Logger) -> dict[str, Any]:
    if tier_dir.is_dir() and sum(1 for _ in tier_dir.rglob("*.c")) == 259:
        _rewrite_cdb_and_clangd(tier_dir)
        return {"path": str(tier_dir), "cFiles": 259, "preserved": True}
    src_r = corpus_dir / "readable"
    if src_r.is_dir() and sum(1 for _ in src_r.rglob("*.c")) == 259:
        _rmtree_force(tier_dir)
        shutil.copytree(src_r, tier_dir, ignore=shutil.ignore_patterns(".cache", "__pycache__"))
        _rewrite_cdb_and_clangd(tier_dir)
        logger.info("D2_Structured captured 259 chunks from readable/")
        return {"path": str(tier_dir), "cFiles": 259}
    reexp = corpus_dir / "work" / "reexported"
    if not reexp.is_dir() or not any(reexp.glob("*/functions.json")):
        raise FileNotFoundError(str(reexp))
    t_root = tools_dir.resolve() if tools_dir else (REPO_ROOT.parent.parent / "Personal" / "R&D" / "Dev" / "tools" / "decomp")
    sys.path.insert(0, str(t_root.parent if (t_root / "stage4_assembler.py").is_file() else t_root))
    s4 = importlib.import_module("decomp.stage4_assembler")
    with tempfile.TemporaryDirectory() as tmp:
        st = Path(tmp) / "track"
        (st / "Dev").mkdir(parents=True)
        shutil.copy2(DEV_DIR / "research.manifest.json", st / "Dev" / "research.manifest.json")
        shutil.copytree(DEV_DIR / "schemas", st / "Dev" / "schemas")
        s4.run_stage4_assemble(st, export_dir=reexp)
        _rmtree_force(tier_dir)
        shutil.copytree(st / "Corpus" / "readable", tier_dir)
    _rewrite_cdb_and_clangd(tier_dir)
    return {"path": str(tier_dir), "cFiles": sum(1 for _ in tier_dir.rglob("*.c"))}


def _sync_copy(src_dir: Path, dst_dir: Path) -> dict[str, Any]:
    _rmtree_force(dst_dir)
    shutil.copytree(src_dir, dst_dir, ignore=shutil.ignore_patterns(".cache", "__pycache__"))
    t_dst = dst_dir / "include" / "types"
    if t_dst.is_dir() and (t_src := DEV_DIR / "schemas" / "types").is_dir():
        for hp in t_src.glob("*.h"):
            shutil.copy2(hp, t_dst / hp.name)
    _rewrite_cdb_and_clangd(dst_dir)
    return {"path": str(dst_dir), "cFiles": sum(1 for _ in dst_dir.rglob("*.c"))}


def materialize_tiers(data_dir: Path | None = None, tools_dir: Path | None = None, tier: str = "all", offline_synthetic: bool = False, log_dir: Path | None = None) -> dict[str, Any]:
    """Materialize Corpus/tiers/{D1_Raw..D4_CleanSource} and sync cohesive Corpus/readable/."""
    logger = _setup_logger(log_dir)
    corpus = data_dir.resolve() if data_dir is not None else (Path(tempfile.mkdtemp(prefix="kf_tiers_syn_")) if offline_synthetic else (REPO_ROOT / "Corpus"))
    selected = list(TIER_NAMES) if tier == "all" else [tier]
    if offline_synthetic:
        samples = {
            "D1_Raw": ("SLUS_001.58/funcs/80010128_kf_slus_crt0_start.c", "void kf_slus_crt0_start(void) {}\n"),
            "D2_Structured": ("overlays/GAME.EXE/game_01.c", "void kf_game_math_step_linear_clamp(void) {}\n"),
            "D3_Mapped": ("src/game_core_and_math/game_fixed_math.c", "s32 kf_game_math_step_linear_clamp(s32 c, s32 t, s32 d) { return c; }\n"),
            "D4_CleanSource": ("src/game_core_and_math/game_fixed_math.c", "s32 kf_game_math_step_linear_clamp(s32 cur_val, s32 target_val, s32 step_delta) { return cur_val; }\n"),
        }
        out = {}
        for t in selected:
            td = corpus / "tiers" / t
            _rmtree_force(td)
            fp = td / samples[t][0]
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(samples[t][1], encoding="utf-8", newline="\n")
            out[t] = {"path": str(td), "cFiles": 1, "synthetic": True}
        return {"status": "OK", "mode": "offline-synthetic", "dataDir": str(corpus), "tiers": out}
    tiers_root, out = corpus / "tiers", {}
    if "D1_Raw" in selected:
        out["D1_Raw"] = _materialize_d1(corpus, tiers_root / "D1_Raw", logger)
    if any(t in selected for t in ("D2_Structured", "D3_Mapped", "D4_CleanSource")):
        out["D2_Structured"] = _materialize_d2(corpus, tiers_root / "D2_Structured", tools_dir, logger)
    if any(t in selected for t in ("D3_Mapped", "D4_CleanSource")):
        d3_info = coalesce_d3_modules(tiers_root / "D2_Structured", tiers_root / "D3_Mapped")
        out["D3_Mapped"] = {"path": str(tiers_root / "D3_Mapped"), **d3_info}
        out["readableSync"] = _sync_copy(tiers_root / "D3_Mapped", corpus / "readable")
    if "D4_CleanSource" in selected:
        d4_dir = tiers_root / "D4_CleanSource"
        _sync_copy(tiers_root / "D3_Mapped", d4_dir)
        c_info = coalesce_tier_dir(d4_dir, DEV_DIR / "schemas", apply_d4_rewrites=False, dedupe_sdk=True)
        out["D4_CleanSource"] = {"path": str(d4_dir), "cFiles": c_info["files"], "symbols": c_info["symbols"], "dedupedSdkStubs": c_info["dedupedSdkStubs"]}
    return {"status": "OK", "mode": "live", "dataDir": str(corpus), "tiers": out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Materialize multi-tier snapshots under Corpus/tiers/ and coalesce 27 modules.")
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--tools-dir", type=Path, default=None)
    ap.add_argument("--log-dir", type=Path, default=None)
    ap.add_argument("--tier", choices=["all", *TIER_NAMES], default="all")
    ap.add_argument("--offline-synthetic", action="store_true")
    args = ap.parse_args(argv)
    try:
        res = materialize_tiers(args.data_dir, args.tools_dir, args.tier, args.offline_synthetic, args.log_dir)
    except FileNotFoundError as exc:
        print(json.dumps({"status": "MISSING_CORPUS_MEDIA", "errorCode": "MISSING_CORPUS_MEDIA", "missingPath": str(exc)}, indent=2))
        return 2
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
