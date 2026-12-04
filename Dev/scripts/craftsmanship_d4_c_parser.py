# @module: CrownDepths.Dev.scripts.craftsmanship_d4_c_parser
# @purpose: Top-level C item parser, program inference, and signature parameter rewriter
# @depends-on: pathlib, re, typing, craftsmanship_d4_helpers
# @exports: PARAM_SPLIT_RE, split_top_args, rewrite_signature_params, infer_program, parse_c_items

from __future__ import annotations

from pathlib import PurePosixPath
import re
from typing import Any

from craftsmanship_d4_helpers import C_KEYWORDS, match_back

PARAM_SPLIT_RE = re.compile(r"^\s*(.+?)\b([A-Za-z_][A-Za-z0-9_]*)\s*(\[[^\]]*\])?\s*$")
_ARG_PH_RE = re.compile(r"^(?:arg|param)_?\d+$")
_FN_HDR_RE = re.compile(r"^//\s*Function:\s+(\S+)\s+@\s+0x([0-9a-fA-F]+)(?:\s+\(([^)]+)\))?", re.M)


def split_top_args(raw: str) -> list[str]:
    """Split a top-level C parameter list respecting nested parentheses and brackets."""
    if not raw.strip() or raw.strip() == "void":
        return []
    out, cur, depth = [], [], 0
    for ch in raw:
        depth += 1 if ch in "([" else (-1 if ch in ")]" else 0)
        if ch == "," and depth <= 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur).strip())
    return out


def _sdk_param_candidates(fn: str, ptype: str, idx: int, sdk_maps: dict[str, Any]) -> str:
    if explicit := (sdk_maps.get("byFunction") or {}).get(fn):
        if idx < len(explicit):
            return explicit[idx]
    for pfx, hints in (sdk_maps.get("byObjPrefix") or {}).items():
        if fn.startswith(pfx) and idx < len(hints):
            return hints[idx]
    pt = ptype.lower()
    if "char *" in pt:
        return ("dst" if idx == 0 else "src") if idx < 2 else f"str_{idx + 1}"
    if "u8 *" in pt or "uchar *" in pt or "byte *" in pt:
        return "buf_ptr" if "*" in pt else "byte_val"
    if "*" in pt:
        return "out_ptr" if idx > 0 else "ctx_ptr"
    if "s16" in pt or "short" in pt:
        return ("val_lo", "val_hi", "idx", "mode")[idx % 4]
    if "u16" in pt or "ushort" in pt:
        return ("mask", "flags", "port", "count")[idx % 4]
    if "double" in pt or "f64" in pt or "f32" in pt:
        return "angle_val" if idx == 0 else f"fp_arg_{idx + 1}"
    return ("mode", "arg_val", "count", "flags", "extra_val")[idx % 5]


def rewrite_signature_params(head: str, sdk_maps: dict[str, Any]) -> tuple[str, dict[str, str], set[str]]:
    """Replace positional arg_N / param_N in a function head and return (new_head, renames, all_params)."""
    rpar = head.rfind(")")
    lpar = match_back(head, rpar, "(", ")") if rpar >= 0 else -1
    if lpar < 0 or rpar <= lpar:
        return head, {}, set()
    fn_m = re.search(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*$", head[:lpar])
    fn = fn_m.group(1) if fn_m else ""
    if not (parts := split_top_args(head[lpar + 1 : rpar])):
        return head, {}, set()
    renames, used, new_parts, parsed_p = {}, set(C_KEYWORDS) | {fn}, [], []
    for p in parts:
        if m := PARAM_SPLIT_RE.match(p):
            if not _ARG_PH_RE.match(m.group(2)):
                used.add(m.group(2))
            parsed_p.append((p, m.group(1).strip(), m.group(2), m.group(3) or ""))
        else:
            parsed_p.append((p, p, "", ""))
    for i, (orig, ptype, pnm, arr) in enumerate(parsed_p):
        if pnm and _ARG_PH_RE.match(pnm):
            base, n = _sdk_param_candidates(fn, ptype, i, sdk_maps), 2
            cand = base
            while cand in used:
                cand = f"{base}_{n}"
                n += 1
            used.add(cand)
            renames[pnm] = cand
            new_parts.append(f"{ptype}{'' if ptype.endswith('*') else ' '}{cand}{arr}")
        else:
            new_parts.append(orig)
    return head[: lpar + 1] + ", ".join(new_parts) + head[rpar:], renames, used - C_KEYWORDS - {fn}


_KNOWN_PROGS = frozenset({"SLUS_001.58", "OPEN.EXE", "GAME.EXE", "END.EXE"})


def infer_program(rel_posix: str, sym: str, doc: str) -> str:
    """Infer executable program name from Doxygen header, function banner, path, or symbol prefix."""
    if m := re.search(r"@address\s+0x[0-9a-fA-F]+\s+\(([^)]+)\)", doc):
        if (cand := m.group(1).strip()) in _KNOWN_PROGS:
            return cand
    if m := re.search(r"//\s*Function:\s+\S+\s+@\s+0x[0-9a-fA-F]+\s+\(([^)]+)\)", doc):
        if (cand := m.group(1).strip()) in _KNOWN_PROGS:
            return cand
    parts = PurePosixPath(rel_posix).parts
    for tok in ("SLUS_001.58", "OPEN.EXE", "GAME.EXE", "END.EXE"):
        if tok in parts:
            return tok
    if sym.startswith("kf_slus_") or "boot_slus" in parts:
        return "SLUS_001.58"
    if sym.startswith("kf_open_") or "open_title_and_fmv" in parts:
        return "OPEN.EXE"
    if sym.startswith("kf_end_") or "end_credits_and_str" in parts:
        return "END.EXE"
    return "GAME.EXE"


def _skip_ws_comments(txt: str, pos: int) -> tuple[int, str]:
    n, docs = len(txt), []
    while pos < n:
        if txt[pos].isspace():
            pos += 1
        elif txt.startswith("/**", pos) and (end := txt.find("*/", pos + 3)) >= 0:
            docs.append(txt[pos : end + 2])
            pos = end + 2
        elif txt.startswith("/*", pos) and (end := txt.find("*/", pos + 2)) >= 0:
            pos = end + 2
        elif txt.startswith("//", pos):
            nl = txt.find("\n", pos)
            line = txt[pos : (n if nl < 0 else nl)]
            if line.startswith("// Function:"):
                docs.append(line)
            pos = n if nl < 0 else nl + 1
        else:
            break
    return pos, "\n".join(docs)


def parse_c_items(txt: str, rel_posix: str) -> list[dict[str, Any]]:
    """Parse top-level C preprocessor lines, declarations, and function definitions with metadata."""
    items, pos, n = [], 0, len(txt)
    while pos < n:
        pos, doc = _skip_ws_comments(txt, pos)
        if pos >= n:
            break
        start = pos
        if txt[pos] == "#":
            cur = pos
            while cur < n and (nl := txt.find("\n", cur)) >= 0:
                cur = nl + 1
                if not txt[:nl].rstrip().endswith("\\"):
                    break
            else:
                cur = n
            code = txt[start:cur].strip()
            md = re.match(r"#\s*define\s+([A-Za-z_]\w*)", code)
            items.append({"kind": "include" if code.startswith("#include") else "define", "name": md.group(1) if md else "", "doc": doc, "code": code})
            pos = cur
            continue
        depth, in_s, in_c, has_b, i = 0, None, False, False, pos
        while i < n:
            ch = txt[i]
            if in_c:
                in_c, i = (False, i + 2) if txt.startswith("*/", i) else (True, i + 1)
                continue
            if in_s is not None:
                i, in_s = (i + 2, in_s) if ch == "\\" else (i + 1, None if ch == in_s else in_s)
                continue
            if txt.startswith("/*", i):
                in_c, i = True, i + 2
                continue
            if txt.startswith("//", i):
                nl = txt.find("\n", i)
                i = n if nl < 0 else nl + 1
                continue
            if ch in ('"', "'"):
                in_s = ch
            elif ch == "{":
                depth, has_b = depth + 1, True
            elif ch == "}":
                depth -= 1
                if depth == 0 and has_b:
                    j = i + 1
                    while j < n and txt[j].isspace():
                        j += 1
                    hk = txt[start:].lstrip()
                    if not (hk.startswith(("typedef ", "enum ", "enum{", "struct ", "union ")) or re.match(r"^static\b[^;{]*=", hk) or (j < n and txt[j] == ";")):
                        i += 1
                        break
            elif ch == ";" and depth == 0:
                i += 1
                break
            i += 1
        code, pos = txt[start:i].strip(), i
        if fm := _FN_HDR_RE.search(doc):
            nm, addr_s = fm.group(1), fm.group(2).lower()
            hdr_prog = fm.group(3).strip() if fm.group(3) else ""
            prog = hdr_prog if hdr_prog in _KNOWN_PROGS else infer_program(rel_posix, nm, doc)
            items.append({"kind": "func", "name": nm, "addr": int(addr_s, 16), "addr_hex": addr_s, "program": prog, "doc": doc, "code": code})
        elif sm := re.search(r"@symbol\s+([A-Za-z_]\w*)", doc):
            am = re.search(r"@address\s+0x([0-9a-fA-F]+)", doc)
            addr_s = am.group(1).lower() if am else "0"
            nm = sm.group(1)
            items.append({"kind": "func", "name": nm, "addr": int(addr_s, 16), "addr_hex": addr_s, "program": infer_program(rel_posix, nm, doc), "doc": doc, "code": code})
        elif code.startswith("typedef "):
            nm = re.search(r"([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*;$", code)
            items.append({"kind": "typedef", "name": nm.group(1) if nm else "", "doc": doc, "code": code})
        elif has_b and not re.match(r"^static\b[^={]*=", code):
            fm2 = re.search(r"\b([A-Za-z_]\w*)\s*\(", code.split("{", 1)[0])
            items.append({"kind": "static_fn", "name": fm2.group(1) if fm2 else "", "doc": doc, "code": code})
        else:
            vm = re.search(r"([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*;?$", code.split("=", 1)[0].strip())
            items.append({"kind": "static_var", "name": vm.group(1) if vm else "", "doc": doc, "code": code})
    return items
