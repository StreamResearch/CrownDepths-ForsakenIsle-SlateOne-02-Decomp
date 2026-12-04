#!/usr/bin/env python3
# @module: CrownDepths.Dev.scripts.coalesce_d4_modules
# @purpose: Coalesce chunked C sources into cohesive modules via (program, address)-keyed d4_rewrites shards
# @depends-on: argparse, collections, json, logging, re, shutil, subprocess, sys, tempfile, pathlib, typing, craftsmanship_d4_helpers, craftsmanship_d4_c_parser
# @exports: load_rewrite_index, load_rewrite_symbol_map, coalesce_tier_dir, main

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import logging
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEV_DIR = SCRIPT_DIR.parent
REPO_ROOT = DEV_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from craftsmanship_d4_c_parser import parse_c_items  # noqa: E402
from craftsmanship_d4_helpers import DEFAULT_SCHEMAS_DIR, map_code  # noqa: E402

_SHIFT16_RE = re.compile(r"\(\s*s16\s*\)\s*\(\s*\(\s*u32\s*\)\s*\(\s*\(([^()]+)\)\s*\*\s*0x10000\s*\)\s*>>\s*0x10\s*\)")
_INC1_RE = re.compile(r"(?m)^([ \t]*)([A-Za-z_]\w*)\s*=\s*\2\s*\+\s*1\s*;")
_DEC1_RE = re.compile(r"(?m)^([ \t]*)([A-Za-z_]\w*)\s*=\s*\2\s*-\s*1\s*;")


def _setup_logger(log_dir: Path | None) -> logging.Logger:
    logger = logging.getLogger("coalesce_d4_modules")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_dir / "coalesce_d4_modules.log", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(fh)
    else:
        logger.addHandler(logging.NullHandler())
    return logger


def load_rewrite_index(schemas_dir: Path | None = None) -> dict[str, Any]:
    """Load clean-room rewrite metadata keyed by (program, address) and symbol from d4_rewrites/*.json."""
    sdir = schemas_dir or DEFAULT_SCHEMAS_DIR
    by_pa: dict[tuple[str, str], dict[str, Any]] = {}
    by_sym: dict[str, dict[str, Any]] = {}
    by_legacy: dict[str, dict[str, Any]] = {}
    rdir = sdir / "d4_rewrites"
    if not rdir.is_dir():
        return {"byProgramAddress": by_pa, "bySymbol": by_sym, "byLegacySymbol": by_legacy, "shardCount": 0}
    shards = sorted(rdir.glob("*.json"))
    for sp in shards:
        shard = json.loads(sp.read_text(encoding="utf-8"))
        for fobj in shard.get("files", []):
            rel = fobj.get("relpath", "")
            for sym in fobj.get("symbols", []):
                rec = {"relpath": rel, **sym}
                prog, addr = str(sym.get("program", "")), str(sym.get("address", "")).lower()
                if prog and addr:
                    by_pa[(prog, addr)] = rec
                if leg := sym.get("legacySymbol"):
                    by_legacy[leg] = rec
                if (nm := sym.get("symbol")) and (not sym.get("isDuplicateSdkStub") or nm not in by_sym):
                    by_sym[nm] = rec
    return {"byProgramAddress": by_pa, "bySymbol": by_sym, "byLegacySymbol": by_legacy, "shardCount": len(shards)}


def load_rewrite_symbol_map(schemas_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return symbol -> rewrite record map from Dev/schemas/d4_rewrites/*.json."""
    idx = load_rewrite_index(schemas_dir)
    return {**idx["byLegacySymbol"], **idx["bySymbol"]}


def _resolve_record(idx: dict[str, Any], prog: str, addr_hex: str, sym: str) -> dict[str, Any] | None:
    if "_dup_" in sym and (rec := idx["byLegacySymbol"].get(sym)):
        return rec
    key = (prog, f"0x{addr_hex.lower().removeprefix('0x')}")
    if (rec := idx["byProgramAddress"].get(key)) and sym in (rec.get("symbol"), rec.get("legacySymbol")):
        return rec
    if rec := idx["byLegacySymbol"].get(sym):
        return rec
    if rec := idx["byProgramAddress"].get(key):
        return rec
    return idx["bySymbol"].get(sym)


def _rename_idents(txt: str, mapping: dict[str, str]) -> str:
    if not mapping:
        return txt
    pat = re.compile(r"(?<!\.)(?<!->)\b(" + "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)) + r")\b")
    return map_code(txt, lambda seg: pat.sub(lambda m: mapping[m.group(1)], seg))


def _apply_recipe_transforms(doc: str, code: str, sym_info: dict[str, Any] | None) -> str:
    if sym_info and (sig := sym_info.get("signature")) and "{" in code:
        code = sig.rstrip(";").strip() + " " + code[code.find("{") :]
    if sym_info and (renames := sym_info.get("localRenames")):
        code = _rename_idents(code, renames)
    code = map_code(code, lambda seg: _DEC1_RE.sub(r"\1\2--;", _INC1_RE.sub(r"\1\2++;", _SHIFT16_RE.sub(r"(s16)(\1)", seg))))
    return f"{doc}\n{code}" if doc else code


def _rewrite_cdb(tree_dir: Path, strict_flags: bool) -> None:
    inc, compat = (tree_dir / "include").as_posix(), (tree_dir / "include" / "ghidra_compat.h").as_posix()
    warn_f = ["-Wall", "-Wextra", "-Wno-unused-parameter"] if strict_flags else ["-ferror-limit=0"]
    args = ["clang", "-target", "mipsel-unknown-none-elf", "-ffreestanding", "-std=gnu11", *warn_f, f"-I{inc}", "-include", compat, "-c"]
    entries = [{"directory": tree_dir.as_posix(), "file": c.as_posix(), "arguments": [*args, c.as_posix()]} for c in sorted(tree_dir.rglob("*.c"))]
    (tree_dir / "compile_commands.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8", newline="\n")


def coalesce_tier_dir(
    tier_dir: Path,
    schemas_dir: Path | None = None,
    style_file: Path | None = None,
    *,
    apply_d4_rewrites: bool = False,
    dedupe_sdk: bool = False,
) -> dict[str, Any]:
    """Coalesce .c files in tier_dir into cohesive modules via (program, address)-keyed d4_rewrites shards."""
    idx = load_rewrite_index(schemas_dir)
    old_files = sorted(tier_dir.rglob("*.c"))
    if not old_files or not idx["byProgramAddress"]:
        return {"files": len(old_files), "symbols": 0, "dedupedSdkStubs": 0, "dirCounts": {}}

    grouped: dict[str, list[tuple[dict[str, Any], dict[str, Any] | None]]] = defaultdict(list)
    deduped = 0
    for cf in old_files:
        rel = cf.relative_to(tier_dir).as_posix()
        for it in parse_c_items(cf.read_text(encoding="utf-8", errors="replace"), rel):
            if it["kind"] != "func":
                continue
            rec = _resolve_record(idx, it["program"], it["addr_hex"], it["name"])
            if dedupe_sdk and rec and rec.get("isDuplicateSdkStub"):
                deduped += 1
                continue
            dst = (rec or {}).get("relpath") or rel
            grouped[dst].append((it, rec))

    for cf in old_files:
        cf.unlink()

    sym_to_rel, dir_counts, out_files = {}, defaultdict(int), []
    for dst, fns in sorted(grouped.items()):
        prefix = "../include/" if dst.startswith("sdk/") else "../../include/"
        hdr = f'#include "{prefix}kingsfield_types.h"\n#include "{prefix}kingsfield_globals.h"\n#include "{prefix}kingsfield_functions.h"'
        fns.sort(key=lambda pair: (pair[0]["program"], pair[0]["addr"], pair[0]["name"]))
        blocks = [hdr]
        for fn, rec in fns:
            blk = _apply_recipe_transforms(fn["doc"], fn["code"], rec) if apply_d4_rewrites else (f"{fn['doc']}\n{fn['code']}" if fn["doc"] else fn["code"])
            blocks.append(blk)
            sym_to_rel[fn["name"]] = dst
        out_p = tier_dir / dst
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text("\n\n".join(blocks).rstrip() + "\n", encoding="utf-8", newline="\n")
        out_files.append(out_p)
        dst_parts = PurePosixPath(dst).parts
        if len(dst_parts) >= 2 and dst_parts[0] in ("src", "overlays"):
            dir_counts[dst_parts[1]] += 1

    if style_file and style_file.is_file() and (cf_exe := shutil.which("clang-format")):
        for i in range(0, len(out_files), 30):
            subprocess.run([cf_exe, f"--style=file:{style_file}", "-i", *[str(p) for p in out_files[i : i + 30]]], check=True, capture_output=True, text=True)

    if (sym_p := tier_dir / "SYMBOL_MAP.md").is_file():
        row_re = re.compile(r"^(\| `0x[0-9a-fA-F]+` \| `[^`]+` \| `[^`]+` \| \d+ \| `)([^`]+)(` \| )\[`[^`]+`\]\([^)]+\)( \| .*)$")
        rows = [f"{m.group(1)}{m.group(2)}{m.group(3)}[`{sym_to_rel[m.group(2)]}`]({sym_to_rel[m.group(2)]}){m.group(4)}" if (m := row_re.match(ln)) and m.group(2) in sym_to_rel else ln for ln in sym_p.read_text(encoding="utf-8").splitlines()]
        sym_p.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    _rewrite_cdb(tier_dir, strict_flags=apply_d4_rewrites)
    return {"files": len(out_files), "symbols": len(sym_to_rel), "dedupedSdkStubs": deduped, "dirCounts": dict(dir_counts)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Coalesce C translation units into cohesive modules using d4_rewrites shards.")
    ap.add_argument("--data-dir", type=Path, default=None, help="Target tier directory containing *.c sources.")
    ap.add_argument("--schemas-dir", type=Path, default=DEFAULT_SCHEMAS_DIR, help="Schemas directory containing d4_rewrites/.")
    ap.add_argument("--log-dir", type=Path, default=None, help="Optional diagnostic log directory.")
    ap.add_argument("--apply-d4", action="store_true", help="Apply d4_rewrites signatures and local renames.")
    ap.add_argument("--dedupe-sdk", action="store_true", help="Drop duplicate multi-EXE SDK stubs keyed by program+address.")
    ap.add_argument("--offline-synthetic", action="store_true", help="Run isolated synthetic coalescing check.")
    args = ap.parse_args(argv)
    logger = _setup_logger(args.log_dir)

    if args.offline_synthetic:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp) / "tier"
            (td / "overlays" / "GAME.EXE").mkdir(parents=True)
            (td / "overlays" / "GAME.EXE" / "chunk_01.c").write_text("// Function: kf_game_math_step_linear_clamp @ 0x80015000 (GAME.EXE)\ns32 kf_game_math_step_linear_clamp(s32 a, s32 b, s32 c) { return a; }\n", encoding="utf-8")
            res = coalesce_tier_dir(td, args.schemas_dir, apply_d4_rewrites=args.apply_d4, dedupe_sdk=args.dedupe_sdk)
            print(json.dumps({"status": "OK", "mode": "offline-synthetic", **res}, indent=2))
            return 0

    tier_dir = args.data_dir.resolve() if args.data_dir else (REPO_ROOT / "Corpus" / "tiers" / "D4_CleanSource")
    if not tier_dir.is_dir():
        print(json.dumps({"status": "MISSING_CORPUS_MEDIA", "errorCode": "MISSING_CORPUS_MEDIA", "missingPath": str(tier_dir)}, indent=2))
        return 2
    res = coalesce_tier_dir(tier_dir, args.schemas_dir, apply_d4_rewrites=args.apply_d4, dedupe_sdk=args.dedupe_sdk)
    logger.info("coalesce_d4_modules files=%d symbols=%d deduped=%d", res["files"], res["symbols"], res["dedupedSdkStubs"])
    print(json.dumps({"status": "OK", "mode": "live", "tierDir": str(tier_dir), **res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
