# @module: CrownDepths.Dev.scripts.craftsmanship_d4_helpers
# @purpose: Parameterized C span scanners, override table loader, and Ghidra symbol/local mappers
# @depends-on: json, re, pathlib, typing
# @exports: DEFAULT_SCHEMAS_DIR, C_KEYWORDS, GHIDRA_SYM_RE, GHIDRA_LOCAL_RE, UNDEF_TYPE_RE, code_spans, map_code, mask_non_code, match_fwd, match_back, load_symbol_tables, map_ghidra_symbol, rewrite_code_casts, rename_local_token

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

DEV_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SCHEMAS_DIR = DEV_DIR / "schemas"

C_KEYWORDS = frozenset({
    "auto", "break", "case", "char", "const", "continue", "default", "do", "double", "else",
    "enum", "extern", "float", "for", "goto", "if", "inline", "int", "long", "register",
    "restrict", "return", "short", "signed", "sizeof", "static", "struct", "switch", "typedef",
    "union", "unsigned", "void", "volatile", "while", "bool", "true", "false", "NULL",
    "u8", "u16", "u32", "u64", "s8", "s16", "s32", "s64", "f32", "f64",
    "uint", "ushort", "ulong", "byte", "bool32", "code",
})

GHIDRA_SYM_RE = re.compile(
    r"\b(?:(?:_?(?:DAT|UNK|PTR|LAB|SUB|switchD)|FUN)_[A-Za-z0-9_]+|[usif]Ram[0-9a-fA-F]{6,8})\b"
)
GHIDRA_LOCAL_RE = re.compile(
    r"\b(?:[ap]*[A-Za-z]Var\d+|[A-Za-z_]*Stack[A-Za-z0-9_]*|stack0x[0-9a-fA-F]+"
    r"|_?local_[A-Za-z0-9_]+|unaff_[A-Za-z0-9_]+|extraout_[A-Za-z0-9_]+|param_\d+"
    r"|r0_\d+|_?in_(?:[vatks][0-9]+|gp|sp|fp|ra|hi|lo|zero|stack[A-Za-z0-9_]*|register[0-9A-Za-z_]+|0x[0-9a-fA-F]+))\b"
)
UNDEF_TYPE_RE = re.compile(r"\b(undefined(?:1|2|3|4|8)?)\b")
_VAR_PREFIX_MAP = {
    "uVar": "uval_", "iVar": "ival_", "lVar": "lval_", "sVar": "sval_", "bVar": "bval_",
    "cVar": "cval_", "wVar": "wval_", "dVar": "dval_", "fVar": "fval_", "CVar": "cvec_",
    "auVar": "uarr_", "puVar": "uptr_", "ppuVar": "upptr_", "piVar": "iptr_", "pbVar": "bptr_",
    "pcVar": "cptr_", "psVar": "sptr_", "ppsVar": "spptr_", "pvVar": "vptr_", "plVar": "lptr_",
    "pdVar": "dptr_", "pwVar": "wptr_", "pasVar": "asptr_", "pCVar": "cvec_ptr_",
    "pDVar": "dvec_ptr_", "pMVar": "mat_ptr_", "pVVar": "vec_ptr_",
}


def code_spans(text: str) -> list[tuple[int, int, bool]]:
    """Split C text into (start, end, is_code) spans excluding comments and string literals."""
    spans: list[tuple[int, int, bool]] = []
    i, n, cur = 0, len(text), 0
    while i < n:
        ch, nxt = text[i], text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt in ("/", "*"):
            if i > cur:
                spans.append((cur, i, True))
            j = text.find("\n" if nxt == "/" else "*/", i + 2)
            j = n if j < 0 else (j if nxt == "/" else j + 2)
            spans.append((i, j, False))
            i = cur = j
        elif ch in ('"', "'"):
            if i > cur:
                spans.append((cur, i, True))
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == ch:
                    j += 1
                    break
                j += 1
            spans.append((i, j, False))
            i = cur = j
        else:
            i += 1
    if cur < n:
        spans.append((cur, n, True))
    return spans


def map_code(text: str, fn: Callable[[str], str]) -> str:
    """Apply transform fn exclusively to C code spans outside comments and string literals."""
    return "".join(fn(text[s:e]) if is_c else text[s:e] for s, e, is_c in code_spans(text))


def mask_non_code(text: str) -> str:
    """Replace comments and literals with spaces while preserving line and character offsets."""
    chars = list(text)
    for s, e, is_c in code_spans(text):
        if not is_c:
            for k in range(s, e):
                if chars[k] != "\n":
                    chars[k] = " "
    return "".join(chars)


def match_fwd(text: str, open_idx: int) -> int:
    """Find matching closing ')' for text[open_idx] == '('."""
    depth = 0
    for idx in range(open_idx, len(text)):
        depth += 1 if text[idx] == "(" else (-1 if text[idx] == ")" else 0)
        if depth == 0:
            return idx
    return -1


def match_back(text: str, close_idx: int, lo: str, hi: str) -> int:
    """Find matching opening delimiter lo for text[close_idx] == hi."""
    depth = 0
    for idx in range(close_idx, -1, -1):
        depth += 1 if text[idx] == hi else (-1 if text[idx] == lo else 0)
        if depth == 0:
            return idx
    return -1


def load_symbol_tables(schemas_dir: Path | None = None) -> dict[str, Any]:
    """Load parameterized symbol tables from d4_symbol_overrides.json and globals_map.json."""
    sdir = schemas_dir or DEFAULT_SCHEMAS_DIR
    ov_p, gm_p = sdir / "d4_symbol_overrides.json", sdir / "globals_map.json"
    ov: dict[str, Any] = json.loads(ov_p.read_text(encoding="utf-8")) if ov_p.is_file() else {}
    hcfg = dict(ov.get("headerConfig") or {})
    res_fns = dict(ov.get("residentFunctions") or {})
    spill = dict(ov.get("spillGlobals") or {})
    unidx = dict(ov.get("unindexedGlobals") or {})
    legacy_renames = dict(ov.get("legacyGlobalRenames") or {})
    dup_sdk = dict(ov.get("duplicateSdkStubs") or {})
    mmio16 = list(ov.get("mmioRegs16") or [])
    mmio32 = list(ov.get("mmioRegs32") or [])
    misc_static = list(ov.get("miscStaticGlobals") or [])
    exact_map = {**res_fns, **spill, **unidx, **legacy_renames}
    ptr_globals = {v for k, v in unidx.items() if k.startswith("PTR_")}
    gmap = json.loads(gm_p.read_text(encoding="utf-8")) if gm_p.is_file() else []
    dat_by_sym: dict[str, str] = {}
    addr_by_hex: dict[str, str] = {}
    known = set(exact_map.values()) | set(mmio16) | set(mmio32) | set(misc_static)
    for g in gmap:
        sym, name = str(g.get("symbol", "")).lstrip("_").upper(), str(g.get("name", ""))
        addr8 = str(g.get("address", "")).lower().removeprefix("0x").zfill(8)
        if sym and name:
            dat_by_sym[sym] = name
            addr_by_hex[addr8] = name
            known.add(name)
    return {
        "schemasDir": sdir, "overrides": ov, "headerConfig": hcfg,
        "mmioRegs16": mmio16, "mmioRegs32": mmio32, "miscStaticGlobals": misc_static,
        "residentFunctions": res_fns, "spillGlobals": spill, "unindexedGlobals": unidx,
        "legacyGlobalRenames": legacy_renames, "duplicateSdkStubs": dup_sdk,
        "ptrGlobals": ptr_globals, "addrByHex": addr_by_hex, "exactMap": exact_map,
        "datBySym": dat_by_sym, "knownGlobals": known,
    }


def map_ghidra_symbol(sym: str, exact_map: dict[str, str], dat_by_sym: dict[str, str]) -> str:
    """Map raw Ghidra FUN_/DAT_/UNK_/PTR_/LAB_/SUB_/switchD_ or spill token to a clean name."""
    bare = sym.lstrip("_")
    if sym in exact_map:
        return exact_map[sym]
    if bare in exact_map:
        return exact_map[bare]
    prefixes = (
        ("PTR_LAB_", "g_jtbl_ptr_"), ("PTR_DAT_", "g_dat_ptr_"), ("PTR_FUN_", "g_fn_ptr_"),
        ("PTR_", "g_ptr_"), ("UNK_", "g_unk_"), ("LAB_", "loc_"),
        ("SUB_", "sub_loc_"), ("switchD_", "jtbl_"),
    )
    for pfx, dst in prefixes:
        if bare.startswith(pfx):
            tail = bare[len(pfx) :]
            if pfx in ("switchD_", "PTR_LAB_"):
                tail = re.sub(r"^(?:[0-9a-fA-F]{6,8}_?|(?:switchdataD_)?[0-9a-fA-F]{6,8}_?)", "", tail)
            cand = dst + (tail or "entry")
            return exact_map.get(cand, cand)
    return dat_by_sym.get(bare.upper(), "g_dat_" + bare[4:]) if bare.startswith("DAT_") else sym


def rewrite_code_casts(code: str, callback_type: str = "KfCallbackFn") -> str:
    """Rewrite balanced (*(code *)...) call casts and *(code **) derefs to callback_type."""
    code = re.sub(r"\bcode\s*\*\*", f"{callback_type} *", code)
    out, i, cast_re = [], 0, re.compile(r"\(\s*\*\s*\(\s*code\s*\*\s*\)")
    while m := cast_re.search(code, i):
        if (ci := match_fwd(code, m.start())) < 0:
            break
        inner = rewrite_code_casts(code[m.end() : ci].strip(), callback_type)
        has_uptr = bool(re.match(r"^\(\s*uintptr_t\s*\)", inner))
        repl = f"(({callback_type}){inner})" if has_uptr else f"(({callback_type})(uintptr_t)({inner}))"
        out.extend((code[i : m.start()], repl))
        i = ci + 1
    out.append(code[i:])
    return "".join(out)


def rename_local_token(tok: str) -> str:
    """Map one raw Ghidra local/parameter identifier to a domain-neutral C name."""
    if tok.startswith("param_"):
        return "arg_" + tok[6:]
    if tok.startswith("extraout_"):
        return "carry_" + tok[9:]
    if tok.startswith("unaff_"):
        return "saved_" + tok[6:]
    if tok.startswith(("_in_stack_", "in_stack_")):
        return "stk_in_" + tok.split("in_stack_", 1)[1]
    if tok.startswith(("_in_", "in_")):
        rest = tok.lstrip("_")[3:]
        return "reg_" + (rest[9:] if rest.startswith("register_") else rest)
    if tok.startswith(("_local_", "local_")):
        return ("frame_u_" if tok.startswith("_") else "frame_") + tok.lstrip("_")[6:]
    if tok.startswith("r0_"):
        return "reg_" + tok
    if m := re.match(r"^stack0x([0-9a-fA-F]+)$", tok):
        return f"stk_0x{m.group(1)}"
    if m := re.match(r"^([A-Za-z_]*)Stack([A-Za-z0-9_]*)$", tok):
        return "_".join(p for p in ("stk", m.group(1).strip("_"), m.group(2).lstrip("_")) if p)
    if m := re.match(r"^([ap]*[A-Za-z]Var)(\d+)$", tok):
        return _VAR_PREFIX_MAP.get(m.group(1), f"var_{m.group(1)[:-3].lower()}_") + m.group(2)
    return tok
