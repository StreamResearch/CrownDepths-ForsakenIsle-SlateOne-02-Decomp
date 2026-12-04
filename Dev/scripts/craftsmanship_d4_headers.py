# @module: CrownDepths.Dev.scripts.craftsmanship_d4_headers
# @purpose: Parameterized Doxygen banner, globals header, and functions header normalizers
# @depends-on: re, typing, craftsmanship_d4_helpers, craftsmanship_d4_c_parser, craftsmanship_d4_type_gates
# @exports: UNDEF_MAP, rewrite_stage2_addrs, normalize_headers_and_warnings, normalize_globals_header, normalize_functions_header

from __future__ import annotations

import re
from typing import Any

from craftsmanship_d4_c_parser import rewrite_signature_params
from craftsmanship_d4_helpers import GHIDRA_SYM_RE, UNDEF_TYPE_RE, map_code, map_ghidra_symbol
from craftsmanship_d4_type_gates import standardize_c_types

UNDEF_MAP = {
    "undefined": "u8", "undefined1": "u8", "undefined2": "u16",
    "undefined3": "u32", "undefined4": "u32", "undefined8": "u64",
}
_FN_LINE_RE = re.compile(r"^//\s*Function:\s+(\S+)\s+@\s+0x([0-9a-fA-F]+)[^\n]*(?:\r?\n)+", re.M)
_DOXY_RE = re.compile(r"/\*\*.*?\*/", re.S)
_EXTERN_NAME_RE = re.compile(r"^\s*extern\s+.+?\b([A-Za-z_][A-Za-z0-9_]*)\s*(?:\[[^\]]*\])?\s*;")
_STAGE2_ADDR_RE = re.compile(r"\b(_?)g_[A-Za-z0-9_]*_([0-9a-f]{8})\b")


def rewrite_stage2_addrs(text: str, addr_by_hex: dict[str, str] | None) -> str:
    """Replace Stage-2 hex-suffixed global identifiers using addr_by_hex."""
    if addr_by_hex:
        text = _STAGE2_ADDR_RE.sub(lambda m: addr_by_hex[m.group(2)] if m.group(2) in addr_by_hex else m.group(0), text)
    return re.sub(r"\b_(g_[A-Za-z0-9_]+)\b", r"\1", text)


def _rewrite_doxygen_blocks(
    text: str,
    exact_map: dict[str, str],
    dat_by_sym: dict[str, str],
    spill_re: re.Pattern[str] | None = None,
    addr_by_hex: dict[str, str] | None = None,
    alias_re: re.Pattern[str] | None = None,
    struct_aliases: dict[str, str] | None = None,
) -> str:
    def _clean_doc(m: re.Match[str]) -> str:
        doc = rewrite_stage2_addrs(m.group(0), addr_by_hex)
        if spill_re is not None:
            doc = spill_re.sub(lambda sm: exact_map[sm.group(0)], doc)
        doc = GHIDRA_SYM_RE.sub(lambda sm: map_ghidra_symbol(sm.group(0), exact_map, dat_by_sym), doc)
        return alias_re.sub(lambda sm: struct_aliases[sm.group(0)], doc) if (alias_re and struct_aliases) else doc

    return _DOXY_RE.sub(_clean_doc, text)


def normalize_headers_and_warnings(
    text: str,
    is_sdk: bool,
    default_exe: str,
    exact_map: dict[str, str],
    dat_by_sym: dict[str, str],
    spill_re: re.Pattern[str] | None = None,
    addr_by_hex: dict[str, str] | None = None,
    alias_re: re.Pattern[str] | None = None,
    struct_aliases: dict[str, str] | None = None,
) -> str:
    """Strip Ghidra WARNING comments and upgrade // Function: banners into Doxygen headers."""
    text = re.sub(r"^[ \t]*/\*\s*(?:WARNING:|(?:Possible|Probable)\b).*?\*/[ \t]*\r?\n", "", text, flags=re.M | re.S)
    text = re.sub(r"/\*\s*(?:WARNING:|(?:Possible|Probable)\b).*?\*/", "", text, flags=re.S)
    text = re.sub(r"^[ \t]*\*\s*@(?:callers|callees)\s+none[ \t]*\r?\n", "", text, flags=re.M)

    out, pos = [], 0
    for m in _FN_LINE_RE.finditer(text):
        fn, addr = m.group(1), m.group(2).lower()
        chunk = text[pos : m.start()]
        if is_sdk:
            doc = f"/**\n * PS1 SDK runtime routine ({fn}).\n * @symbol {fn}\n * @address 0x{addr} ({default_exe})\n */\n"
            out.extend((chunk.rstrip("\n") + "\n\n", doc))
        else:
            rstripped = chunk.rstrip()
            if rstripped.endswith("*/") and (d_start := rstripped.rfind("/**")) >= 0:
                doc_blk = rstripped[d_start:]
                if "* @symbol " not in doc_blk:
                    if " * @address " in doc_blk:
                        doc_blk = doc_blk.replace(" * @address ", f" * @symbol {fn}\n * @address ", 1)
                    else:
                        doc_blk = doc_blk[:-2].rstrip() + f"\n * @symbol {fn}\n */"
                out.append(rstripped[:d_start] + doc_blk + "\n")
            else:
                doc = f"/**\n * Decompiled routine ({fn}).\n * @symbol {fn}\n * @address 0x{addr} ({default_exe})\n * @domain core\n */\n"
                out.extend((chunk, doc))
        pos = m.end()
    out.append(text[pos:])
    return _rewrite_doxygen_blocks("".join(out), exact_map, dat_by_sym, spill_re, addr_by_hex, alias_re, struct_aliases)


def normalize_globals_header(
    text: str,
    tables: dict[str, Any],
    spill_pat: re.Pattern[str] | None,
    struct_aliases: dict[str, str] | None,
) -> str:
    """Normalize extern global declarations, typed arrays, and deduplicated aliases."""
    hcfg = tables["headerConfig"]
    exact_map, dat_by_sym, addr_by_hex = tables["exactMap"], tables["datBySym"], tables["addrByHex"]
    cb_ty, banner = hcfg.get("callbackType", "KfCallbackFn"), hcfg.get("globalsBanner", "/* Mapped global declarations. */")

    def _clean(seg: str) -> str:
        seg = rewrite_stage2_addrs(UNDEF_TYPE_RE.sub(lambda m: UNDEF_MAP[m.group(1)], seg), addr_by_hex)
        if spill_pat is not None:
            seg = spill_pat.sub(lambda m: exact_map[m.group(0)], seg)
        return GHIDRA_SYM_RE.sub(lambda m: map_ghidra_symbol(m.group(0), exact_map, dat_by_sym), seg)

    cleaned = re.sub(r"/\* Auto-generated globals \([^)]+\) \*/", banner, standardize_c_types(map_code(text, _clean), callback_type=cb_ty))
    seen_ext, deduped = set(), []
    for ln in cleaned.splitlines():
        if m := _EXTERN_NAME_RE.match(ln):
            nm = m.group(1)
            if nm in seen_ext:
                continue
            seen_ext.add(nm)
            if struct_aliases and nm in struct_aliases:
                deduped.append(f"/* alias -> {struct_aliases[nm]}: {ln.split('/*')[0].strip()} */")
                continue
        deduped.append(ln)
    return "\n".join(deduped) + "\n"


def normalize_functions_header(text: str, tables: dict[str, Any]) -> str:
    """Normalize function prototypes, remove duplicate SDK stub prototypes, and rename param_N."""
    hcfg = tables["headerConfig"]
    exact_map, dat_by_sym, addr_by_hex = tables["exactMap"], tables["datBySym"], tables["addrByHex"]
    cb_ty, sdk_maps = hcfg.get("callbackType", "KfCallbackFn"), (tables.get("overrides") or {}).get("sdkParamMaps") or {}
    dup_sdk = tables.get("duplicateSdkStubs") or {}

    def _clean(seg: str) -> str:
        seg = rewrite_stage2_addrs(re.sub(r"\(\s*void\s*\*\s*\)\s*0x0\b", "NULL", seg), addr_by_hex)
        seg = UNDEF_TYPE_RE.sub(lambda m: UNDEF_MAP[m.group(1)], seg)
        seg = re.sub(r"\bparam_(\d+)\b", r"arg_\1", seg)
        return GHIDRA_SYM_RE.sub(lambda m: map_ghidra_symbol(m.group(0), exact_map, dat_by_sym), seg)

    cleaned = standardize_c_types(map_code(text, _clean), callback_type=cb_ty)
    out = []
    for ln in cleaned.splitlines():
        if any(dup in ln for dup in dup_sdk):
            continue
        out.append(rewrite_signature_params(ln, sdk_maps)[0] if (";" in ln and "(" in ln and not ln.lstrip().startswith(("#", "/", "*"))) else ln)
    return "\n".join(out) + "\n"
