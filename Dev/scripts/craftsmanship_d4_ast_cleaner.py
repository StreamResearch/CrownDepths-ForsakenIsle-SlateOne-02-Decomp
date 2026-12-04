# @module: CrownDepths.Dev.scripts.craftsmanship_d4_ast_cleaner
# @purpose: Parameterized AST cleaner for ABI locals, labels, subpieces, and struct derefs
# @depends-on: re, typing, craftsmanship_d4_helpers, craftsmanship_d4_c_parser, craftsmanship_d4_type_gates
# @exports: rewrite_old_struct_fields, rewrite_signature_params, clean_function_ast

from __future__ import annotations

import re
from typing import Any

from craftsmanship_d4_c_parser import PARAM_SPLIT_RE, rewrite_signature_params, split_top_args
from craftsmanship_d4_helpers import C_KEYWORDS, code_spans, map_code, mask_non_code, match_back, match_fwd
from craftsmanship_d4_type_gates import (
    fix_unfolded_struct_exprs, is_scalar_type, lower_concat_and_sub_macros, lower_unaligned_mem_ops,
)

_MECH_LOCAL_RE = re.compile(
    r"\b(?:[iulsbcwdf]val_\d+|(?:uptr|iptr|bptr|cptr|sptr|vptr|lptr|dptr|wptr|upptr|spptr|asptr|uarr|cvec|dvec_ptr|cvec_ptr|mat_ptr|vec_ptr|var_[a-z]+)_\d+"
    r"|saved_s\d+|saved_retaddr|reg_[vat][0-9]+|reg_(?:hi|lo|ra|gp|sp|fp|zero|r0(?:_\d+)?|[0-9a-fA-F]{6,8})|r0(?:_\d+)?|stk_in_[0-9a-fA-F]+"
    r"|frame_(?:u_)?(?:res)?[0-9a-fA-F]+(?:_\d+)?|carry_[A-Za-z0-9_]+|stk_[A-Za-z0-9_]+|param_?\d+|arg_?\d+)\b"
)
_LOC_LBL_RE = re.compile(r"\b(?:(?:loc|sub_loc)_[0-9a-fA-F]+|code_r0x[0-9a-fA-F]+)\b")
_SUBPIECE_CAST_RE = re.compile(r"\(\s*\*\s*\(\s*\(\s*(?:(uint|int)(8|16|32|64)_t|([us])(8|16|32|64))\s*\*\s*\)\s*\(\s*\(?\s*(?:uint8_t|u8)\s*\*\s*\)\s*&\s*\(")
_SZ_MAP = {"u8": 1, "s8": 1, "char": 1, "u16": 2, "s16": 2, "short": 2, "ushort": 2, "u32": 4, "s32": 4, "int": 4, "uint": 4, "long": 4, "ulong": 4}
_BAD_STEMS = frozenset(C_KEYWORDS) | {"val", "u_val", "value", "slot_val", "ctx_val", "abi_val", "cop_reg", "stack_arg", "word_ptr", "byte_ptr", "half_ptr"}


def rewrite_old_struct_fields(code: str, field_renames: dict[str, str] | None = None) -> str:
    """Update legacy placeholder member names in C field accesses using d4_symbol_overrides.json."""
    if not field_renames:
        return code
    pat = re.compile(r"(\.|->)(\s*)(" + "|".join(re.escape(k) for k in sorted(field_renames, key=len, reverse=True)) + r")\b")
    return pat.sub(lambda m: f"{m.group(1)}{m.group(2)}{field_renames[m.group(3)]}", code)


def _rewrite_subpieces_clean(code: str, scalar_vars: set[str], helper_prefix: str) -> str:
    pos = 0
    while m := _SUBPIECE_CAST_RE.search(code, pos):
        bits = m.group(2) or m.group(4)
        sz_prefix = "u" if (m.group(1) == "uint" or m.group(3) == "u") else "s"
        if (expr_close := match_fwd(code, m.end() - 1)) < 0 or not (ct_m := re.match(r"\s*(?:\+\s*(\d+)\s*)?\)\s*\)\s*\)", code[expr_close + 1 :])):
            pos = m.end()
            continue
        full_end, off = expr_close + 1 + ct_m.end(), int(ct_m.group(1) or "0")
        expr = _rewrite_subpieces_clean(code[m.end() : expr_close].strip(), scalar_vars, helper_prefix)
        ty, simple = f"{sz_prefix}{bits}", bool(re.fullmatch(r"[A-Za-z_]\w*", expr) and expr in scalar_vars)
        is_lhs = bool(re.match(r"^\s*=(?!=)", code[full_end:]))
        if off == 0:
            rep = f"(({ty})({expr}))" if (simple and not is_lhs) else f"(*({ty} *)&({expr}))"
        else:
            rep = f"(({ty})(((u32)({expr})) >> {off * 8}))" if (simple and not is_lhs) else f"(*({ty} *)((u8 *)&({expr}) + {off}))"
        code = code[: m.start()] + rep + code[full_end:]
        pos = m.start() + len(rep)
    return lower_unaligned_mem_ops(lower_concat_and_sub_macros(code), helper_prefix)


def _rewrite_raw_struct_offsets(
    body: str,
    ptr_types: dict[str, str],
    orig_decls: dict[str, str],
    field_by_struct: dict[str, dict[int, tuple[str, int, bool]]],
) -> str:
    off_re = re.compile(r"\*\s*\(\s*([A-Za-z_]\w*(?:\s*\*+)?)\s*\*\s*\)\s*\(\s*([A-Za-z_]\w*)\s*\+\s*(0x[0-9a-fA-F]+|\d+)\s*\)")
    byte_like = {"u8 *", "s8 *", "char *", "void *", "s32", "u32", "int", "uint", "long", "ulong"}

    def _sub(m: re.Match[str]) -> str:
        cast_ty, ptr, off = re.sub(r"\s+", " ", m.group(1)), m.group(2), int(m.group(3), 0)
        st, decl = ptr_types.get(ptr, ""), orig_decls.get(ptr, "")
        sz = 4 if "*" in cast_ty else _SZ_MAP.get(cast_ty, -1)
        if not (st and (fmap := field_by_struct.get(st)) and off in fmap and fmap[off][1] == sz):
            return m.group(0)
        if decl and decl not in byte_like and f"{st} *" not in decl:
            return m.group(0)
        fld, _, f_sig = fmap[off]
        acc = f"{ptr}->{fld}" if "*" in decl and st in decl else f"(({st} *)(uintptr_t){ptr})->{fld}"
        is_lhs = bool(re.match(r"^\s*(?:=(?!=)|[+\-*/&|^]=)", body[m.end() :]))
        c_sig = cast_ty in ("s8", "s16", "s32", "char", "short", "int", "long")
        return acc if (is_lhs or "*" in cast_ty or c_sig == f_sig) else f"(({cast_ty}){acc})"

    return off_re.sub(_sub, body)


def _infer_local_base(
    tok: str,
    ctype: str,
    body_masked: str,
    abi_vars: dict[str, Any],
    struct_nouns: dict[str, str],
    fn_strip_pat: str,
) -> tuple[str, str | None, str | None]:
    if tok in abi_vars:
        r = abi_vars[tok]
        return r["name"], r.get("init"), r.get("note")
    tlow = ctype.lower()
    for sk, noun in struct_nouns.items():
        if sk in tlow:
            return (f"{noun}_slot" if "*" in ctype else noun), None, None
    etok = re.escape(tok)
    if re.search(rf"\bfor\s*\(\s*{etok}\s*=|\b{etok}\s*=\s*{etok}\s*[+\-]\s*1\b", body_masked):
        return ("idx" if "*" not in ctype else "scan_cursor"), None, None
    if cm := re.search(rf"(?<!\.)(?<!->)\b{etok}\s*=\s*(?:\([^;{{}})]+\)\s*)*([A-Za-z_]\w{{2,}})\s*\(", body_masked):
        parts = [w for w in re.sub(fn_strip_pat, "", cm.group(1)).split("_") if w and w not in ("in", "local", "unaff", "extraout")]
        stem = "_".join(parts[-2:]) if parts else ""
        if stem and not stem[0].isdigit() and stem not in _BAD_STEMS and not _MECH_LOCAL_RE.fullmatch(stem):
            return stem, None, None
    if fm := re.search(rf"(?<!\.)(?<!->)\b{etok}\s*=\s*(?:\([^;{{}})]+\)\s*)*&?(?:[A-Za-z_]\w*(?:->|\.))?([A-Za-z_]\w+)\b(?!\s*\()", body_masked):
        raw_r = fm.group(1)
        if not raw_r.startswith(("0x", "local_", "frame_", "in_", "unaff_")) and not _MECH_LOCAL_RE.fullmatch(raw_r):
            parts = [w for w in re.sub(r"^g_[a-z0-9]+_", "", raw_r).split("_") if w and not w.isdigit() and w not in ("in", "local", "unaff", "extraout")]
            stem = "_".join(parts[-2:]) if len(parts) > 1 else (parts[0] if parts else "")
            if stem and not stem[0].isdigit() and stem not in _BAD_STEMS:
                return f"{stem}_ptr" if "*" in ctype and not stem.endswith("_ptr") else stem, None, None
    if re.search(rf"\b{etok}\s*&\s*0x", body_masked):
        return "bit_mask", None, None
    if "char *" in tlow:
        return ("fmt_str" if tok.startswith("param") else "str_ptr"), None, None
    if "*" in ctype:
        return "byte_ptr" if "u8" in tlow or "s8" in tlow else ("half_ptr" if "16" in tlow or "short" in tlow else "word_ptr"), None, None
    if "[" in ctype:
        return "buf_arr", None, None
    if "bool" in tlow:
        return "is_ready", None, None
    return ("word_val" if tok.startswith("uval_") or tlow.startswith("u") else "acc_val"), None, None


def clean_function_ast(
    seg: str,
    addr_hex: str,
    ov_cfg: dict[str, Any],
    reserved_globals: set[str],
    struct_roots: set[str],
    field_by_struct: dict[str, dict[int, tuple[str, int, bool]]],
    struct_aliases: dict[str, str] | None = None,
) -> str:
    """Rewrite params, ABI/uninit locals, mechanical locals/labels, subpieces, and struct derefs."""
    del struct_roots
    if (b_open := mask_non_code(seg).find("{")) < 0:
        return seg
    hcfg = dict(ov_cfg.get("headerConfig") or {})
    extra_sc = frozenset(hcfg.get("extraScalarTypes") or ())
    helper_pfx = hcfg.get("unalignedHelperPrefix", "kf")
    field_renames = dict(ov_cfg.get("structFieldRenames") or {})
    unfolded_rules = list(ov_cfg.get("unfoldedStructRules") or [])
    struct_nouns = dict(ov_cfg.get("structNounMap") or {})
    fn_strip_pat = str(ov_cfg.get("fnPrefixStripPattern") or r"^(?:get|set|calc|check|find|load|read|poll|step|update|init|is)_+")

    head, p_renames, param_names = rewrite_signature_params(seg[: b_open + 1], ov_cfg.get("sdkParamMaps") or {})
    body = seg[b_open + 1 :]
    if p_renames:
        pat = re.compile(r"\b(" + "|".join(re.escape(k) for k in sorted(p_renames)) + r")\b")
        body = map_code(body, lambda c: pat.sub(lambda m: p_renames[m.group(1)] if not re.search(r"(?:\.|->)\s*$", c[: m.start()]) else m.group(1), c))

    body_m = mask_non_code(body)
    abi_vars = ((ov_cfg.get("abiContextRules") or {}).get(addr_hex.lower()) or {}).get("vars") or {}
    decl_types, arr_locals = {}, set()
    for m in re.finditer(r"^[ \t]*([A-Za-z_][A-Za-z0-9_\s\*]*?)(?:\s+|(?<=\*))([A-Za-z_]\w*)(\s*\[[^\]]*\])?\s*(?:=\s*[^;]+)?;", body_m, re.M):
        if (ty := re.sub(r"\s+", " ", m.group(1)).strip()) not in ("return", "goto", "else", "case"):
            decl_types[m.group(2)] = ty
            if m.group(3):
                arr_locals.add(m.group(2))
    orig_decls = dict(decl_types)
    ptr_types = {vn: vt.replace("*", "").strip() for vn, vt in decl_types.items() if "*" in vt}
    scalar_vars = {vn for vn, vt in decl_types.items() if vn not in arr_locals and is_scalar_type(vt, extra_sc)}
    h_rpar = head.rfind(")")
    h_lpar = match_back(head, h_rpar, "(", ")") if h_rpar >= 0 else -1
    for pm in split_top_args(head[h_lpar + 1 : h_rpar] if h_lpar >= 0 else ""):
        if m := PARAM_SPLIT_RE.match(pm):
            orig_decls[m.group(2)] = re.sub(r"\s+", " ", m.group(1)).strip()
            ptr_types[m.group(2)] = m.group(1).replace("*", "").strip()
            if not m.group(3) and is_scalar_type(m.group(1), extra_sc):
                scalar_vars.add(m.group(2))
    for k, st in (ov_cfg.get("defaultPtrTypes") or {}).items():
        ptr_types.setdefault(k, st)

    body = map_code(body, lambda c: fix_unfolded_struct_exprs(_rewrite_raw_struct_offsets(_rewrite_subpieces_clean(rewrite_old_struct_fields(c, field_renames), scalar_vars, helper_pfx), ptr_types, orig_decls, field_by_struct), struct_aliases, unfolded_rules))
    body_m = mask_non_code(body)
    decl_inits: dict[str, tuple[str, str, str | None]] = {}
    for m in re.finditer(r"^[ \t]*([A-Za-z_][A-Za-z0-9_\s\*]*?)(?:\s+|(?<=\*))([A-Za-z_]\w*)(\s*\[[^\]]*\])?\s*(=\s*[^;]+)?;", body_m, re.M):
        ty, vn, is_arr = re.sub(r"\s+", " ", m.group(1)).strip(), m.group(2), bool(m.group(3))
        if m.group(4) or ty in ("return", "goto", "else", "case") or vn in abi_vars:
            continue
        if fm := re.search(rf"(?<!\.)(?<!->)\b{re.escape(vn)}\b", body_m[m.end() :]):
            pre, post = body_m[m.end() : m.end() + fm.start()], body_m[m.end() + fm.end() :]
            asg = re.match(r"^\s*=(?!=)([^;]+);", post)
            if not (pre.count("{") == pre.count("}") and asg and not re.search(rf"\b{re.escape(vn)}\b", asg.group(1))):
                decl_inits[vn] = (vn, "{0}" if (is_arr or not is_scalar_type(ty, extra_sc)) else ("NULL" if "*" in ty else "0"), None)

    used = set(reserved_globals) | C_KEYWORDS | param_names
    for s, e, is_c in code_spans(body):
        if is_c:
            used.update(tok for tok in re.findall(r"\b[A-Za-z_]\w*\b", body[s:e]) if not _MECH_LOCAL_RE.fullmatch(tok) and not _LOC_LBL_RE.fullmatch(tok))
    local_map, lbl_map = {}, {}
    for m in _MECH_LOCAL_RE.finditer(body_m):
        if (tok := m.group(0)) in local_map or tok in param_names or re.search(r"(?:\.|->)\s*$", body_m[: m.start()]):
            continue
        base, init_expr, note = _infer_local_base(tok, decl_types.get(tok, ""), body_m, abi_vars, struct_nouns, fn_strip_pat)
        cand, idx = ("i" if base == "idx" and "i" not in used else (next((c for c in ("j", "k", "idx") if c not in used), "idx") if base == "idx" else base)), 2
        while cand in used:
            cand = f"{base}_{idx}"
            idx += 1
        used.add(cand)
        local_map[tok] = cand
        if init_expr is not None:
            decl_inits[tok] = (cand, init_expr, note)
        elif tok in decl_inits:
            decl_inits[tok] = (cand, decl_inits[tok][1], None)

    for lm in re.finditer(r"\b((?:loc|sub_loc)_[0-9a-fA-F]+|code_r0x[0-9a-fA-F]+)\s*:", body_m):
        if (rl := lm.group(1)) not in lbl_map:
            lbase = "lbl_done" if body_m[lm.end() : lm.end() + 40].lstrip().startswith("return") else f"lbl_step_{len(lbl_map) + 1}"
            lcand, ln = lbase, 2
            while lcand in used:
                lcand = f"{lbase}_{ln}"
                ln += 1
            used.add(lcand)
            lbl_map[rl] = lcand
    if comb := {**local_map, **lbl_map}:
        pat = re.compile(r"\b(" + "|".join(re.escape(k) for k in sorted(comb, key=len, reverse=True)) + r")\b")
        body = map_code(body, lambda c: pat.sub(lambda m: m.group(1) if re.search(r"(?:\.|->)\s*$", c[: m.start()]) else comb[m.group(1)], c))
    for _, (new_nm, init_expr, note) in decl_inits.items():
        tail_n = f" {note}" if note else ""
        body = re.sub(rf"^([ \t]*[A-Za-z_][A-Za-z0-9_\s\*]*?\b{re.escape(new_nm)}(?:\s*\[[^\]]*\])?)\s*;", rf"\1 = {init_expr};{tail_n}", body, count=1, flags=re.M)
    return head + body
