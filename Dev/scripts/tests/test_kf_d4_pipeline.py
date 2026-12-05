# @module: CrownDepths.Dev.scripts.tests.test_kf_d4_pipeline
# @purpose: Synthetic unit tests for T7 multi-tier materializer, d4_rewrites shards, overrides, and craftsmanship scripts
# @depends-on: json, re, subprocess, sys, tempfile, unittest, pathlib
# @exports: TestKfD4Pipeline

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent
DEV_DIR = SCRIPTS_DIR.parent
SCHEMAS_DIR = DEV_DIR / "schemas"
REWRITES_DIR = SCHEMAS_DIR / "d4_rewrites"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from coalesce_d4_modules import coalesce_tier_dir, load_rewrite_index  # noqa: E402
from craftsmanship_d4_compat import build_compat_block, find_d4_tell_artifacts  # noqa: E402
from craftsmanship_d4_helpers import load_symbol_tables  # noqa: E402
from craftsmanship_d4_normalizer import normalize_c_text, normalize_readable_tree  # noqa: E402
from craftsmanship_d4_type_gates import find_strict_craftsmanship_artifacts  # noqa: E402

_HEX_GLOBAL_RE = re.compile(r"_[0-9a-fA-F]{6,8}$")
_PIPELINE_SCRIPTS = (
    "materialize_decomp_tiers.py",
    "coalesce_d4_modules.py",
    "craftsmanship_d4_helpers.py",
    "craftsmanship_d4_compat.py",
    "craftsmanship_d4_c_parser.py",
    "craftsmanship_d4_headers.py",
    "craftsmanship_d4_type_gates.py",
    "craftsmanship_d4_ast_cleaner.py",
    "craftsmanship_d4_normalizer.py",
)


class TestKfD4Pipeline(unittest.TestCase):
    """Verify T7 schemas, rewrite shards, parameterized craftsmanship scripts, and coalescing."""

    def test_globals_map_zero_hex_names_and_typed_arrays(self) -> None:
        gmap = json.loads((SCHEMAS_DIR / "globals_map.json").read_text(encoding="utf-8"))
        self.assertEqual(len(gmap), 1549)
        names = [g["name"] for g in gmap]
        self.assertEqual(len(names), len(set(names)), "Duplicate global names in globals_map.json")
        hex_hits = [n for n in names if _HEX_GLOBAL_RE.search(n)]
        self.assertEqual(hex_hits, [], f"Hex-named globals remain: {hex_hits[:5]}")
        arr_globals = [g for g in gmap if "[" in g.get("c_type", "")]
        self.assertGreaterEqual(len(arr_globals), 280)
        lvl_tbl = next((g for g in gmap if g["address"].lower() == "0x8007682c"), None)
        self.assertIsNotNone(lvl_tbl)
        self.assertEqual(lvl_tbl["c_type"], "KfLevelUpGrowth[100]")

    def test_type_headers_typed_structs_and_no_unguarded_placeholders(self) -> None:
        prim = (SCHEMAS_DIR / "types" / "primitives_and_sdk.h").read_text(encoding="utf-8")
        io_h = (SCHEMAS_DIR / "types" / "kf_containers_and_io.h").read_text(encoding="utf-8")
        self.assertIn("KfCallbackFn", prim)
        self.assertIn("#ifdef KF_LEGACY_GHIDRA_TYPES", prim)
        for struct_name in ("KfLevelUpGrowth", "KfStrDecEnv", "KfVabHeader", "KfByteLut256"):
            self.assertIn(struct_name, io_h)

    def test_d4_rewrites_shards_keyed_by_program_and_address(self) -> None:
        shards = sorted(REWRITES_DIR.glob("*.json"))
        self.assertEqual(len(shards), 7)
        idx = load_rewrite_index(SCHEMAS_DIR)
        self.assertEqual(idx["shardCount"], 7)
        self.assertEqual(len(idx["byProgramAddress"]), 1757)
        dups = [r for r in idx["byProgramAddress"].values() if r.get("isDuplicateSdkStub")]
        self.assertEqual(len(dups), 59)
        # Verify cross-EXE address collision disambiguation (0x80015364 in END.EXE vs GAME.EXE)
        end_rec = idx["byProgramAddress"][("END.EXE", "0x80015364")]
        game_rec = idx["byProgramAddress"][("GAME.EXE", "0x80015364")]
        self.assertEqual(end_rec["symbol"], "kf_end_gpu_read_gp1_cached")
        self.assertEqual(game_rec["symbol"], "kf_game_math_is_angle_cw_halfplane")
        vendor_word = "psy" + "q"
        for sp in shards:
            txt = sp.read_text(encoding="utf-8")
            self.assertNotIn(vendor_word, txt.lower())
            self.assertIsNone(re.search(r"\bundefined[12348]?\b|\bparam_\d+\b", txt))

    def test_symbol_overrides_parameterization_and_sloc_caps(self) -> None:
        tables = load_symbol_tables(SCHEMAS_DIR)
        self.assertGreaterEqual(len(tables["legacyGlobalRenames"]), 1264)
        self.assertEqual(len(tables["duplicateSdkStubs"]), 59)
        self.assertEqual(tables["headerConfig"]["callbackType"], "KfCallbackFn")
        for name in _PIPELINE_SCRIPTS:
            fp = SCRIPTS_DIR / name
            self.assertTrue(fp.is_file(), f"Missing {name}")
            lines = fp.read_text(encoding="utf-8").splitlines()
            sloc = sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("#"))
            self.assertLessEqual(len(lines), 400, f"{name} raw lines {len(lines)} > 400")
            self.assertLessEqual(sloc, 250, f"{name} code SLOC {sloc} > 250")
        mat_txt = (SCRIPTS_DIR / "materialize_decomp_tiers.py").read_text(encoding="utf-8")
        self.assertIn("PurePosixPath(target).parts", mat_txt)

    def test_coalesce_dedupes_sdk_and_resolves_collisions_synthetically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp) / "tier"
            (td / "sdk").mkdir(parents=True)
            (td / "overlays" / "END.EXE").mkdir(parents=True)
            (td / "overlays" / "GAME.EXE").mkdir(parents=True)
            (td / "sdk" / "sdk_01.c").write_text(
                "// Function: bcopy @ 0x800128f4 (size=0xc, sdk=true)\nvoid bcopy(void *s, void *d, u32 n) {}\n\n"
                "// Function: bcopy_dup_80060154 @ 0x80060154 (size=0xc, sdk=true)\nvoid bcopy_dup_80060154(void *s, void *d, u32 n) {}\n",
                encoding="utf-8",
            )
            (td / "overlays" / "END.EXE" / "end_01.c").write_text(
                "// Function: kf_end_gpu_read_gp1_cached @ 0x80015364\nu32 kf_end_gpu_read_gp1_cached(void) { return 0; }\n",
                encoding="utf-8",
            )
            (td / "overlays" / "GAME.EXE" / "game_01.c").write_text(
                "// Function: kf_game_math_is_angle_cw_halfplane @ 0x80015364\nbool kf_game_math_is_angle_cw_halfplane(s32 a, s32 b) { return a < b; }\n",
                encoding="utf-8",
            )
            res = coalesce_tier_dir(td, SCHEMAS_DIR, apply_d4_rewrites=True, dedupe_sdk=True)
            self.assertEqual(res["symbols"], 3)
            self.assertEqual(res["dedupedSdkStubs"], 1)
            self.assertTrue((td / "sdk" / "ps1_bios_kernel_and_events.c").is_file())
            self.assertTrue((td / "src" / "end_credits_and_str" / "end_gpu_and_draw.c").is_file())
            self.assertTrue((td / "src" / "game_core_and_math" / "game_fixed_math.c").is_file())

    def test_normalizer_and_cli_fail_closed_synthetic(self) -> None:
        tables = load_symbol_tables(SCHEMAS_DIR)
        raw_c = "// Function: kf_game_math_demo @ 0x80015000\nint kf_game_math_demo(int param_1) { undefined4 uVar1 = g_kf_end_bss_u32_8009d774; return (int)(uVar1 + param_1); }\n"
        clean_c = normalize_c_text(
            raw_c, is_sdk=False, exact_map=tables["exactMap"], dat_by_sym=tables["datBySym"],
            reserved_globals=tables["knownGlobals"], addr_by_hex=tables["addrByHex"], tables=tables,
        )
        self.assertIn("g_kf_end_str_dec_vlcid", clean_c)
        self.assertEqual(find_strict_craftsmanship_artifacts(clean_c, check_raw_types=True), [])
        self.assertEqual(find_d4_tell_artifacts("s32 add_pair(s32 a, s32 b) { return a + b; }\n"), [])
        compat = build_compat_block("", None, tables["overrides"], [], SCHEMAS_DIR)
        self.assertIn("KF_PS1_COMPAT_EXTS", compat)

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "absent"
            for script in ("coalesce_d4_modules.py", "craftsmanship_d4_normalizer.py", "materialize_decomp_tiers.py"):
                r_ok = subprocess.run([sys.executable, "-B", str(SCRIPTS_DIR / script), "--offline-synthetic"], capture_output=True, text=True, timeout=30)
                self.assertEqual(r_ok.returncode, 0, f"{script} synthetic failed: {r_ok.stderr}")
                r_miss = subprocess.run([sys.executable, "-B", str(SCRIPTS_DIR / script), "--data-dir", str(missing)], capture_output=True, text=True, timeout=30)
                self.assertEqual(r_miss.returncode, 2, f"{script} must fail closed on missing data")
                self.assertIn("MISSING_CORPUS_MEDIA", r_miss.stdout)
            td = Path(tmp) / "tree"
            (td / "include").mkdir(parents=True)
            (td / "src").mkdir(parents=True)
            (td / "src" / "clean.c").write_text("s32 kf_clean_fn(s32 cur_val) { return cur_val; }\n", encoding="utf-8")
            chk = normalize_readable_tree(td, SCHEMAS_DIR, verify_clean=True)
            self.assertTrue(chk["isPassed"])


if __name__ == "__main__":
    unittest.main()
