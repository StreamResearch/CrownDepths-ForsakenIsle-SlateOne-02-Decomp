# @module: CrownDepths.Dev.scripts.craftsmanship_d4_compat
# @purpose: Parameterized PS1 compat-header generator and craftsmanship/tell artifact detectors
# @depends-on: re, pathlib, typing, craftsmanship_d4_helpers
# @exports: build_compat_block, find_craftsmanship_artifacts, find_d4_tell_artifacts

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from craftsmanship_d4_helpers import (
    GHIDRA_LOCAL_RE,
    GHIDRA_SYM_RE,
    UNDEF_TYPE_RE,
    code_spans,
    load_symbol_tables,
    map_ghidra_symbol,
    mask_non_code,
    match_fwd,
)

_GENERIC_G_RE = re.compile(
    r"\bg_(?:dat|unk)_[0-9A-Za-z_]+\b|\bg_[a-z0-9_]+_(?:u8|u16|u32|s8|s16|s32|ptr|table_base)_[0-9a-fA-F]{6,8}\b"
)
_MEMBER_PRE_RE = re.compile(r"(?:\.|->)\s*$")
_TELL_RX = (
    ("A_shift", re.compile(r"\*\s*0x10000(?:00)?\b|\b(?:<<|\*)\s*(?:16|24|0x10|0x18|0x10000|0x1000000)\b[^;\n]{0,24}>>\s*(?:16|24|0x10|0x18)")),
    ("B_ptr", re.compile(r"\(\s*&\s*g_[A-Za-z0-9_]+\s*\)\s*\[|\*\s*\([^)]+\*\)\s*\(\s*(?:\(\s*(?:s32|u32|uintptr_t)\s*\)\s*)?&\s*g_[A-Za-z0-9_]+|\*\s*\([^)]+\*\)\s*\([^;\n]*[+-]\s*0x[0-9a-fA-F]+\s*\)")),
    ("C_deref", re.compile(r"\*\s*\([^)]+\*\)\s*&\s*(?:\(|g_)|\(\s*u8\s*\*\s*\)\s*&\s*\([^)]+\)\s*\+")),
    ("D_goto", re.compile(r"\bgoto\s+[A-Za-z_]")),
    ("D_wtrue", re.compile(r"\bwhile\s*\(\s*(?:true|1)\s*\)")),
    ("D_inc", re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\1\s*[+-]\s*(?:0x[0-9a-fA-F]+|\d+)\b")),
    ("D_comma", re.compile(r"\b(?:if|while)\s*\([^;{}]*[^!=<>]=[^=][^;{}]*,")),
    ("E_yoda", re.compile(r"(?:^|[\(\{,;:?!]|&&|\|\|)\s*-?(?:0x[0-9a-fA-F]+|\d+)[uUlL]*\s*(?:<=|>=|<|>)\s*[A-Za-z_\(]", re.M)),
    ("E_bit", re.compile(r"\b\w+\s*<\s*(?:0x[0-9a-fA-F]+|\d+)[uUlL]*\s*\)\s*\^\s*1\b|\bif\s*\(\s*!\s*\([^;{}]*==[^;{}]*\)\s*\)|\b1\s*<\s*\(\s*u16\s*\)\s*\([^)]*\+\s*\d+\s*\)|\(\s*u16\s*\)\s*\([^)]*\+\s*\d+\s*\)\s*>\s*1\b")),
    ("E_ram", re.compile(r"-0x7[fF][0-9a-fA-F]{6}\b|\b(?:trap|halt_baddata)\s*\(")),
    ("F_ssa", re.compile(r"^\s+(?:const\s+|volatile\s+|unsigned\s+|signed\s+|struct\s+)*[A-Za-z_][A-Za-z0-9_]*\s+[*\s]*([A-Za-z_][A-Za-z0-9_]*_(?:0\d|[2-9]))\b", re.M)),
)
_TELL_STEM_RE = re.compile(
    r"\b(?:work_acc|work_word|word_cursor|frame_slot|status_flags|saved_ctx|caller_slot|abi_reg|"
    r"cond_flag|half_cursor|byte_cursor|carry_word|text_cursor|gte_reg|local_buf|fmt_arg|fmt_args|"
    r"cfg_stage|skip_branch|cond_ok|loop_active|loop_running|tmp_val|accum_val|step_val|reg_val|"
    r"hi_half|slot_buf|slot_base|cur_tmp_val)\b"
)


def _collect_compat_refs(
    c_texts: list[str],
    exact_map: dict[str, str],
    dat_by_sym: dict[str, str],
    ptr_globals: set[str],
    arr_unidx: set[str],
    scalar_unidx: set[str],
) -> tuple[set[str], set[str], set[str]]:
    ptr_syms, arr_syms, sc_syms = set(), set(), set()
    ptr_re = re.compile(r"\b(?:PTR_[A-Za-z0-9_]+|g_(?:jtbl_ptr|dat_ptr|fn_ptr|ptr)_[A-Za-z0-9_]+)\b")
    arr_re = re.compile(r"\b((?:LAB|SUB|switchD|loc|sub_loc|jmp_tbl|jtbl)_[A-Za-z0-9_]+)\b")
    tok_re = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
    for raw in c_texts:
        noc = mask_non_code(raw)
        ptr_syms.update(map_ghidra_symbol(p, exact_map, dat_by_sym) for p in ptr_re.findall(noc))
        if ptr_globals or arr_unidx or scalar_unidx:
            toks = set(tok_re.findall(noc))
            ptr_syms.update(toks & ptr_globals)
            arr_syms.update(toks & arr_unidx)
            sc_syms.update(toks & scalar_unidx)
        for m in arr_re.finditer(noc):
            pre, post = noc[max(0, m.start() - 16) : m.start()], noc[m.end() : m.end() + 4].lstrip()
            if not ((re.search(r"\bgoto\s+$", pre) and post.startswith(";")) or post.startswith(":")):
                arr_syms.add(map_ghidra_symbol(m.group(1), exact_map, dat_by_sym))
    return ptr_syms, arr_syms, sc_syms


def build_compat_block(
    globals_txt: str,
    readable_dir: Path | None = None,
    overrides: dict[str, Any] | None = None,
    c_texts: list[str] | None = None,
    schemas_dir: Path | None = None,
) -> str:
    """Build parameterized PS1 compatibility block for ghidra_compat.h using normalized symbols."""
    tables = load_symbol_tables(schemas_dir)
    ov = overrides if overrides is not None else tables["overrides"]
    hcfg = dict(ov.get("headerConfig") or tables["headerConfig"])
    m_begin = hcfg.get("compatMarkerBegin", "/* === BEGIN PS1_COMPAT_EXTS === */")
    m_end = hcfg.get("compatMarkerEnd", "/* === END PS1_COMPAT_EXTS === */")
    guard = hcfg.get("compatMacroGuard", "PS1_COMPAT_EXTS")
    cb_ty = hcfg.get("callbackType", "KfCallbackFn")
    cb_guard = hcfg.get("callbackGuard", "KF_CALLBACK_FN_DEFINED")
    pfx = hcfg.get("unalignedHelperPrefix", "kf")
    host_macro = hcfg.get("hostParityMacro", "KF_HOST_PARITY")
    gte_hdr = hcfg.get("gteHeader", "kf_gte_cop2.h")

    res_fns = dict(ov.get("residentFunctions") or tables["residentFunctions"])
    spill = dict(ov.get("spillGlobals") or tables["spillGlobals"])
    unidx = dict(ov.get("unindexedGlobals") or tables["unindexedGlobals"])
    exact_map, dat_by_sym = {**res_fns, **spill, **unidx}, tables["datBySym"]
    ptr_globals = {v for k, v in unidx.items() if k.startswith("PTR_")} | tables["ptrGlobals"]
    arr_unidx = {v for k, v in unidx.items() if k.startswith(("LAB_", "SUB_", "switchD_", "loc_", "sub_loc_", "jtbl_"))}
    scalar_unidx = set(unidx.values()) - ptr_globals - arr_unidx

    lines = [
        m_begin, f"#ifndef {guard}", f"#define {guard}",
        f"#ifndef {cb_guard}", f"#define {cb_guard}", f"typedef int32_t (*{cb_ty})(void);", "#endif",
        "#define ZEXT48(x) ((uint64_t)(uint32_t)(x))", "#define ZEXT44(x) ((uint32_t)(x))",
        "#define SEXT48(x) ((int64_t)(int32_t)(x))", "#define ABS(x) ((x) < 0 ? -(x) : (x))",
        f"#ifdef {host_macro}", f'#include "{gte_hdr}"', "#else",
        "#define setCopReg(c, r, ...) ((void)0)", "#define copFunction(c, fn) ((void)0)", "#endif",
        f"static inline int32_t {pfx}_read_unaligned_s32(const void *p){{const uint8_t*b=(const uint8_t*)p;return (int32_t)((uint32_t)b[0]|((uint32_t)b[1]<<8)|((uint32_t)b[2]<<16)|((uint32_t)b[3]<<24));}}",
        f"static inline void {pfx}_write_unaligned_u32(void *p,uint32_t v){{uint8_t*b=(uint8_t*)p;b[0]=(uint8_t)v;b[1]=(uint8_t)(v>>8);b[2]=(uint8_t)(v>>16);b[3]=(uint8_t)(v>>24);}}",
    ]
    seen = {
        map_ghidra_symbol(exact_map.get(s, s), exact_map, dat_by_sym)
        for s in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b(?:\[[^\]]*\])?;", mask_non_code(globals_txt))
    }
    mmio16 = list(ov.get("mmioRegs16") or tables["mmioRegs16"])
    mmio32 = list(ov.get("mmioRegs32") or tables["mmioRegs32"])
    misc_s = list(ov.get("miscStaticGlobals") or tables["miscStaticGlobals"])
    for tp, syms in (("volatile uint16_t", mmio16), ("volatile uint32_t", mmio32), ("uint32_t", (*misc_s, *spill.values()))):
        for s in syms:
            if s not in seen:
                lines.append(f"extern {tp} {s};")
                seen.add(s)
    for fn in sorted(res_fns.values()):
        if fn not in seen:
            lines.append(f"extern int {fn}();")
            seen.add(fn)
    texts = c_texts if c_texts is not None else (
        [p.read_text(encoding="utf-8", errors="replace") for p in readable_dir.rglob("*.c")]
        if readable_dir and readable_dir.is_dir() else []
    )
    ptr_syms, arr_syms, sc_syms = _collect_compat_refs(texts, exact_map, dat_by_sym, ptr_globals, arr_unidx, scalar_unidx)
    for s in sorted(ptr_syms):
        if s not in seen:
            lines.append(f"extern uint8_t *{s};")
            seen.add(s)
    for s in sorted(arr_syms):
        if s not in seen:
            lines.append(f"extern uint8_t {s}[];")
            seen.add(s)
    for s in sorted(sc_syms):
        if s not in seen:
            lines.append(f"extern uint32_t {s};")
            seen.add(s)
    return "\n".join([*lines, "#endif", m_end]) + "\n"


def find_craftsmanship_artifacts(text: str, *, allow_undef_typedefs: bool = False) -> list[str]:
    """Return sorted unique Ghidra craftsmanship violations in C or header source text."""
    hits: set[str] = set(re.findall(r"/\*\s*WARNING:[^\n]*|^//\s*Function:[^\n]*|^\s*\*\s*@(?:callers|callees)\s+none\b", text, re.M))
    for dm in re.finditer(r"/\*\*.*?\*/", text, re.S):
        hits.update(GHIDRA_SYM_RE.findall(dm.group(0)) + _GENERIC_G_RE.findall(dm.group(0)))
    for s, e, is_c in code_spans(text):
        if not is_c:
            continue
        seg = text[s:e]
        hits.update(re.findall(r"\(\s*void\s*\*\s*\)\s*0x0\b|\(\*\(\s*code\s*\*", seg))
        hits.update(GHIDRA_SYM_RE.findall(seg) + _GENERIC_G_RE.findall(seg))
        hits.update(m.group(0) for m in GHIDRA_LOCAL_RE.finditer(seg) if not _MEMBER_PRE_RE.search(seg[: m.start()]))
        if not allow_undef_typedefs:
            hits.update(UNDEF_TYPE_RE.findall(seg))
    return sorted(hits)


def find_d4_tell_artifacts(text: str) -> list[str]:
    """Return sorted unique D4 decompiler-tell violations across all 6 tell families."""
    noc = re.sub(r'"(?:\\.|[^"\\])*"', '""', re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", text), flags=re.S))
    hits = {
        f"{k}:{m.group(0).strip()[:24]}"
        for k, rx in _TELL_RX
        for m in rx.finditer(noc)
        if not (k == "F_ssa" and m.group(1).startswith(("g_", "matrix_", "vec_")))
    }
    for ln in noc.splitlines():
        if (m := _TELL_STEM_RE.search(ln)) and not re.search(r"(?:\.|->)\s*$", ln[: m.start()]):
            hits.add(f"F_stem:{m.group(0)}")
    for sm in re.finditer(r"\bswitch\s*\([^)]*\)\s*\{", noc):
        if (end_i := match_fwd(noc, sm.end() - 1)) > sm.end() and (dm := re.search(r"\bdefault\s*:", noc[sm.end() : end_i])) and re.search(r"\bcase\b", noc[sm.end() + dm.end() : end_i]):
            hits.add("E_switch:mid_default")
    return sorted(hits)
