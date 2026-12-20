#!/usr/bin/env python3
"""
Synchronize multi-model MUSE benchmark galleries (`docs/`) and `README.md`.

Uses the official upstream MUSE 3-stage funnel (Stage 1 Sandbox -> Stage 2 OCCT
Watertight/Manifold/<=1% Interpenetration -> Stage 3 6-Category VLM Rubric) as
the primary scoring mechanism across all docs, paired with execution efficiency
metrics (Wall Time, Input Tokens, Output Tokens, Shell Cmds).
"""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from PIL import Image, ImageStat

REPO = Path(__file__).resolve().parents[1]
RESULTS_MUSE = REPO / "results" / "muse"
DOCS = REPO / "docs"
DOCS_MUSE = DOCS / "benchmarks" / "muse"
README = REPO / "README.md"

MODEL_ORDER = ["deepseek-v4.1-flash-1214"]
MODEL_SOURCE_DIR = {
    "deepseek-v4.1-flash-1214": "deepseek-v4.1-flash-1214-zero-imprint-v3-full106",
}
HARD14_SUBSET: str | None = None


def model_results_dir(model: str) -> Path:
    return RESULTS_MUSE / MODEL_SOURCE_DIR.get(model, model)

RUBRIC_CATEGORIES = [
    "Assembly Readiness",
    "Joint Design",
    "Tolerance",
    "Functional Adaptation",
    "Usage Stability",
    "Manufacturability",
]

SHOWCASE_17 = [
    ("chair_3_double_back", "Double-Back Dining Chair", "28 parts"),
    ("plant_shelf", "Multi-Tier Plant Shelf", "36 parts"),
    ("stool_octagon", "Octagonal Splayed Stool", "11 parts"),
    ("laptop_stand_2", "Slotted Ergonomic Laptop Stand", "5 parts"),
    ("vase_wave_twist", "Twisted Wave Organic Vase", "1 part"),
    ("bookshelf", "Tall Multi-Tier Bookshelf", "44 parts"),
    ("shoe_rack", "Three-Tier Slatted Shoe Rack", "38 parts"),
    ("workbench", "Heavy-Duty Timber Workbench", "39 parts"),
    ("chair_ladder", "Ladder-Back Dining Chair", "8 parts"),
    ("chair_2_rocker", "Curved Z-Cantilever Rocking Chair", "2 parts"),
    ("stool_hex_bar", "Hexagonal Tall Bar Stool", "13 parts"),
    ("stool_round_tripod", "Round Tripod Stool", "7 parts"),
    ("laptop_stand_1", "Compact Sloped Laptop Stand", "3 parts"),
    ("coat_rack", "Tall Frame Coat Rack with Bottom Shelf", "23 parts"),
    ("cnc_table_dining_trestle", "CNC Dining Trestle Table", "4 parts"),
    ("cnc_tv_stand_asym_media", "Asymmetric Multi-Bay CNC TV Stand", "9 parts"),
    ("over_the_door_hook", "Over-the-Door Hook Rack", "21 parts"),
]

SHOWCASE_4 = [
    ("bookshelf", "Tall Multi-Tier Bookshelf", "44 parts"),
    ("chair_3_double_back", "Double-Back Dining Chair", "28 parts"),
    ("over_the_door_hook", "Over-the-Door Hook Rack", "21 parts"),
    ("vase_wave_twist", "Twisted Wave Organic Vase", "1 part"),
]


def fmt_pct_delta(b: float, s: float) -> str:
    if b <= 0:
        return "0.0%"
    d = (s - b) / b * 100.0
    sign = "+" if d > 0 else ""
    return f"{sign}{d:.1f}%"


def fmt_pp(b: float, s: float) -> str:
    d = s - b
    sign = "+" if d >= 0 else ""
    return f"{sign}{d:.1f} pp"


def discover_completed_models() -> list[str]:
    if not RESULTS_MUSE.is_dir():
        return []
    ordered: list[str] = []
    for m in MODEL_ORDER:
        mdir = model_results_dir(m)
        sp = mdir / "summary.json"
        if sp.is_file():
            summ = json.loads(sp.read_text(encoding="utf-8"))
            if summ.get("completed_tasks") == 106:
                ordered.append(m)
    return ordered


def load_official_bundle(
    model: str,
) -> tuple[dict | None, dict | None, dict[str, dict[str, dict]], dict[str, dict[str, dict]]]:
    mdir = model_results_dir(model)
    s1_p = mdir / "official_sample1_summary.json"
    p3_p = mdir / "official_summary.json"
    r3_p = mdir / "official_results.jsonl"
    r1_p = mdir / "official_sample1_results.jsonl"
    s1 = json.loads(s1_p.read_text(encoding="utf-8")) if s1_p.is_file() else None
    p3 = json.loads(p3_p.read_text(encoding="utf-8")) if p3_p.is_file() else None
    off_p3_recs: dict[str, dict[str, dict]] = {}
    if r3_p.is_file():
        for line in r3_p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                off_p3_recs.setdefault(row["task_id"], {})[row["arm"]] = row
    off_s1_recs: dict[str, dict[str, dict]] = {}
    if r1_p.is_file():
        for line in r1_p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                off_s1_recs.setdefault(row["task_id"], {})[row["arm"]] = row
    return s1, p3, off_p3_recs, off_s1_recs


def load_model_bundle(model: str) -> tuple[dict, dict[str, dict[str, dict]]]:
    mdir = model_results_dir(model)
    summary = json.loads((mdir / "summary.json").read_text(encoding="utf-8"))
    assert summary["completed_tasks"] == 106, f"{model}: expected 106 tasks, got {summary['completed_tasks']}"
    records: dict[str, dict[str, dict]] = {}
    for line in (mdir / "results.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        records.setdefault(r["task_id"], {})[r["arm"]] = r
    assert len(records) == 106, f"{model}: expected 106 task pairs, got {len(records)}"
    return summary, records


def load_subset_bundle(subset_name: str) -> dict | None:
    sdir = RESULTS_MUSE / subset_name
    if not sdir.is_dir():
        return None
    s1, p3, r3, r1 = load_official_bundle(subset_name)
    res_p = sdir / "results.jsonl"
    if not (s1 and p3 and r3 and r1 and res_p.is_file()):
        return None
    records: dict[str, dict[str, dict]] = {}
    for line in res_p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            records.setdefault(row["task_id"], {})[row["arm"]] = row
    if not records:
        return None
    eff: dict[str, dict[str, float]] = {}
    for arm in ("baseline", "with_skill"):
        recs = [records[tid][arm] for tid in records]
        n = len(recs)
        eff[arm] = {
            "n": n,
            "avg_attempts": sum(float(r.get("attempts_used", 1)) for r in recs) / n,
            "avg_wall_s_total": sum(float(r.get("wall_s_total", 0.0)) for r in recs) / n,
            "avg_in_tok_total": sum(float((r.get("tokens_total") or {}).get("input_tokens", 0.0)) for r in recs) / n,
            "avg_out_tok_total": sum(float((r.get("tokens_total") or {}).get("output_tokens", 0.0)) for r in recs) / n,
            "avg_cmds_total": sum(float((r.get("tokens_total") or {}).get("cmd_count", 0.0)) for r in recs) / n,
        }
    return {
        "name": subset_name,
        "s1": s1,
        "p3": p3,
        "r1": r1,
        "r3": r3,
        "records": records,
        "eff": eff,
    }


def _s2_ok(row: dict) -> bool:
    s12 = row.get("stage12") or {}
    return bool(s12.get("sandbox_ok") and s12.get("geometry_valid") and s12.get("interpenetration_free"))


def _s1_ok(row: dict) -> bool:
    return bool((row.get("stage12") or {}).get("sandbox_ok"))


def _gated_score(row: dict) -> float:
    return float((row.get("stage3") or {}).get("official_gated_score", 0.0))


def compute_official_slice_stats(
    tids: list[str],
    off_recs: dict[str, dict[str, dict]],
    arm: str,
) -> dict[str, float]:
    n = len(tids)
    if n == 0:
        return {"n": 0, "s1": 0, "s2": 0, "s2_pct": 0.0, "final_pct": 0.0}
    s1_cnt = sum(1 for t in tids if t in off_recs and _s1_ok(off_recs[t][arm]))
    s2_cnt = sum(1 for t in tids if t in off_recs and _s2_ok(off_recs[t][arm]))
    avg_final = 100.0 * sum(_gated_score(off_recs[t][arm]) for t in tids if t in off_recs) / n
    return {
        "n": n,
        "s1": s1_cnt,
        "s2": s2_cnt,
        "s2_pct": 100.0 * s2_cnt / n,
        "final_pct": avg_final,
    }


def verify_and_sync_model_docs(
    model: str,
    summary: dict,
    records: dict[str, dict[str, dict]],
    all_models: list[str],
) -> None:
    src_dir = model_results_dir(model)
    src_comp = src_dir / "comparisons"
    dst_dir = DOCS_MUSE / model
    dst_comp = dst_dir / "comparisons"
    dst_comp.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_dir / "summary.json", dst_dir / "summary.json")
    for off_f in ("official_summary.json", "official_sample1_summary.json"):
        if (src_dir / off_f).is_file():
            shutil.copy2(src_dir / off_f, dst_dir / off_f)

    for tid in sorted(records.keys()):
        png = src_comp / f"compare_{tid}.png"
        assert png.is_file(), f"Missing {png}"
        with Image.open(png) as im:
            assert im.size == (1800, 620), f"Unexpected size {im.size} on {png}"
            rgb = im.convert("RGB")
            for c_idx in range(3):
                x0 = 15 + c_idx * 595
                crop = rgb.crop((x0 + 5, 86, x0 + 575, 572))
                st = ImageStat.Stat(crop)
                assert max(st.stddev) > 3.5, f"Blank viewport col {c_idx} in {png} (stddev={st.stddev})"
        shutil.copy2(png, dst_comp / f"compare_{tid}.png")

    raw_html = (src_dir / "index.html").read_text(encoding="utf-8")
    nav_links = ['<a href="../../../index.html" style="font-weight:700;color:#1d4ed8;text-decoration:none;">← Multi-Model Hub</a>']
    for m in all_models:
        if m == model:
            nav_links.append(f'<span style="font-weight:700;color:#0f172a;">[{html.escape(m)}]</span>')
        else:
            nav_links.append(
                f'<a href="../{html.escape(m)}/index.html" style="color:#334155;text-decoration:none;">{html.escape(m)}</a>'
            )
    nav_bar = (
        '<div style="background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:10px 16px;'
        'margin-bottom:14px;display:flex;gap:16px;align-items:center;font-size:13px;">'
        + " · ".join(nav_links)
        + "</div>"
    )
    raw_html = raw_html.replace('<div class="wrap">', f'<div class="wrap">\n  {nav_bar}', 1)
    (dst_dir / "index.html").write_text(raw_html, encoding="utf-8")

    s_all = summary["slices"]["all"]
    bl_all, ws_all = s_all["baseline"], s_all["with_skill"]
    off_s1, off_p3, off_p3_recs, off_s1_recs = load_official_bundle(model)

    md_lines = [
        f"# MUSE 106-Task 3-Column Visual Comparison Gallery (`{model}`)",
        "",
        f"- **Model**: `{model}` (up to 3 independent attempts, stopping on first pass)",
    ]
    if off_s1 and off_p3:
        b1, w1 = off_s1["arms"]["baseline"], off_s1["arms"]["with_skill"]
        b3, w3 = off_p3["arms"]["baseline"], off_p3["arms"]["with_skill"]
        j_mdl = off_p3.get("judge_model") or "deepseek-v4.1-flash-1214"
        md_lines.extend([
            (
                f"- **Official MUSE 3-Stage — 1st Attempt (Judge: `{j_mdl}`)**: "
                f"Stage 1 Sandbox `{b1['stage1_sandbox_ok']}/106 → {w1['stage1_sandbox_ok']}/106` | "
                f"Stage 2 OCCT Valid `{b1['stage2_all_pass']}/106 → {w1['stage2_all_pass']}/106` | "
                f"**Official Final Score `{b1['official_final_gated_pct']:.1f}%` → `{w1['official_final_gated_pct']:.1f}%` "
                f"({fmt_pp(b1['official_final_gated_pct'], w1['official_final_gated_pct'])})**"
            ),
            (
                f"- **Official MUSE 3-Stage — Up to 3 Attempts (Judge: `{j_mdl}`)**: "
                f"Stage 1 Sandbox `{b3['stage1_sandbox_ok']}/106 → {w3['stage1_sandbox_ok']}/106` | "
                f"Stage 2 OCCT Valid `{b3['stage2_all_pass']}/106 → {w3['stage2_all_pass']}/106` | "
                f"**Official Final Score `{b3['official_final_gated_pct']:.1f}%` → `{w3['official_final_gated_pct']:.1f}%` "
                f"({fmt_pp(b3['official_final_gated_pct'], w3['official_final_gated_pct'])})**"
            ),
        ])
    md_lines.extend([
        (
            f"- **Execution Efficiency (Base → Skill)**: "
            f"Wall Time `{bl_all['avg_wall_s_total']:.1f}s → {ws_all['avg_wall_s_total']:.1f}s` "
            f"(**{fmt_pct_delta(bl_all['avg_wall_s_total'], ws_all['avg_wall_s_total'])}**) | "
            f"Input Tokens `{bl_all['avg_in_tok_total']/1000:.1f}k → {ws_all['avg_in_tok_total']/1000:.1f}k` "
            f"(**{fmt_pct_delta(bl_all['avg_in_tok_total'], ws_all['avg_in_tok_total'])}**) | "
            f"Output Tokens `{round(bl_all['avg_out_tok_total']):,} → {round(ws_all['avg_out_tok_total']):,}` "
            f"(**{fmt_pct_delta(bl_all['avg_out_tok_total'], ws_all['avg_out_tok_total'])}**) | "
            f"Shell Cmds `{bl_all['avg_cmds_total']:.2f} → {ws_all['avg_cmds_total']:.2f}` "
            f"(**{fmt_pct_delta(bl_all['avg_cmds_total'], ws_all['avg_cmds_total'])}**)"
        ),
        f"- **Interactive Offline HTML Gallery**: Open `docs/benchmarks/muse/{model}/index.html` or top-level `docs/index.html`.",
        "",
        "| # | Task ID | Split | Parts | Stage 2 OCCT (Base → Skill) | Official Rubric (`1-Try`) | Official Rubric (`≤3-Try`) | Wall Time (Base → Skill) | Input Tok (Base → Skill) | Actual BBox (mm) |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    ordered_tids = sorted(records.keys(), key=lambda t: (-int(records[t]["with_skill"]["expected_solids"]), t))
    for idx, tid in enumerate(ordered_tids, 1):
        bl = records[tid]["baseline"]
        ws = records[tid]["with_skill"]
        bb = ws.get("bbox_mm") or [0, 0, 0]
        bb_s = f"`{bb[0]:.1f} × {bb[1]:.1f} × {bb[2]:.1f}`"
        if tid in off_p3_recs:
            s2_b = "PASS" if _s2_ok(off_p3_recs[tid]["baseline"]) else "FAIL"
            s2_w = "PASS" if _s2_ok(off_p3_recs[tid]["with_skill"]) else "FAIL"
            s2_s = f"`{s2_b}` → **`{s2_w}`**"
            rb3 = round(_gated_score(off_p3_recs[tid]["baseline"]) * 6)
            rw3 = round(_gated_score(off_p3_recs[tid]["with_skill"]) * 6)
            rub3_s = f"`{rb3}/6` → **`{rw3}/6`**"
        else:
            s2_s = "—"
            rub3_s = "—"
        if tid in off_s1_recs:
            rb1 = round(_gated_score(off_s1_recs[tid]["baseline"]) * 6)
            rw1 = round(_gated_score(off_s1_recs[tid]["with_skill"]) * 6)
            rub1_s = f"`{rb1}/6` → **`{rw1}/6`**"
        else:
            rub1_s = "—"
        wt_s = f"`{bl['wall_s_total']:.0f}s → {ws['wall_s_total']:.0f}s`"
        it_s = f"`{(bl.get('tokens_total') or {}).get('input_tokens', 0)/1000:.0f}k → {(ws.get('tokens_total') or {}).get('input_tokens', 0)/1000:.0f}k`"
        md_lines.append(
            f"| {idx} | [`{tid}`](comparisons/compare_{tid}.png) | {ws['split']} | "
            f"{ws['expected_solids']} | {s2_s} | {rub1_s} | {rub3_s} | {wt_s} | {it_s} | {bb_s} |"
        )
    md_lines.extend(["", "## All 106 Visual Comparisons (Official Reference | Baseline | With-Skill)", ""])
    for idx, tid in enumerate(ordered_tids, 1):
        ws = records[tid]["with_skill"]
        rub3 = f" · Official Rubric (`≤3-Try`): `{round(_gated_score(off_p3_recs[tid]['baseline'])*6)}/6 → {round(_gated_score(off_p3_recs[tid]['with_skill'])*6)}/6`" if (off_p3_recs and tid in off_p3_recs) else ""
        md_lines.extend([
            f"### {idx}. `{tid}` ({ws['split']}, {ws['expected_solids']} parts{rub3})",
            "",
            f"![{tid}](comparisons/compare_{tid}.png)",
            "",
        ])
    (dst_dir / "GALLERY.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")


def write_multi_model_hub(
    models: list[str],
    summaries: dict[str, dict],
    records_by_model: dict[str, dict[str, dict[str, dict]]],
) -> None:
    first_m = models[0]
    ordered_tids = sorted(
        records_by_model[first_m].keys(),
        key=lambda t: (-int(records_by_model[first_m][t]["with_skill"]["expected_solids"]), t),
    )

    off_bundles = {m: load_official_bundle(m) for m in models}
    lb_rows_html = []
    for m in models:
        off_s1, off_p3, _, _ = off_bundles[m]
        s = summaries[m]["slices"]["all"]
        b_eff, w_eff = s["baseline"], s["with_skill"]
        if not (off_s1 and off_p3):
            continue
        for lbl, ob in (("1st Attempt", off_s1), ("Up to 3 Attempts", off_p3)):
            ab, aw = ob["arms"]["baseline"], ob["arms"]["with_skill"]
            dg = aw["official_final_gated_pct"] - ab["official_final_gated_pct"]
            cls = "green" if dg >= 0 else ""
            j_m = ob.get("judge_model") or "deepseek-v4.1-flash-1214"
            lb_rows_html.append(
                f"<tr>"
                f'<td><strong><code>{html.escape(m)}</code></strong> · {html.escape(lbl)} · '
                f'<a href="benchmarks/muse/{html.escape(m)}/index.html">Gallery</a></td>'
                f"<td>{ab['stage1_sandbox_ok']}/106 → {aw['stage1_sandbox_ok']}/106</td>"
                f"<td>{ab['stage2_all_pass']}/106 ({ab['stage2_all_pass_pct']:.1f}%) → "
                f"<strong>{aw['stage2_all_pass']}/106 ({aw['stage2_all_pass_pct']:.1f}%)</strong></td>"
                f"<td>{ab['official_final_gated_pct']:.1f}%</td>"
                f"<td class='{cls}'><strong>{aw['official_final_gated_pct']:.1f}% ({fmt_pp(ab['official_final_gated_pct'], aw['official_final_gated_pct'])})</strong></td>"
                f"<td>{b_eff['avg_wall_s_total']:.1f}s → {w_eff['avg_wall_s_total']:.1f}s ({fmt_pct_delta(b_eff['avg_wall_s_total'], w_eff['avg_wall_s_total'])})</td>"
                f"<td>{b_eff['avg_in_tok_total']/1000:.1f}k → {w_eff['avg_in_tok_total']/1000:.1f}k ({fmt_pct_delta(b_eff['avg_in_tok_total'], w_eff['avg_in_tok_total'])})</td>"
                f"<td>{b_eff['avg_cmds_total']:.1f} → {w_eff['avg_cmds_total']:.1f} ({fmt_pct_delta(b_eff['avg_cmds_total'], w_eff['avg_cmds_total'])})</td>"
                f"<td><code>{html.escape(j_m)}</code></td>"
                f"</tr>"
            )

    model_btns = [
        f'<button class="mbtn{" active" if i == 0 else ""}" onclick="setModel(\'{html.escape(m)}\', this)">Model: {html.escape(m)} (106)</button>'
        for i, m in enumerate(models)
    ]
    if len(models) >= 2:
        model_btns.append(
            '<button class="mbtn" onclick="setModel(\'__compare__\', this)">Side-by-Side All Models (106)</button>'
        )

    cards_html = []
    for idx, tid in enumerate(ordered_tids, 1):
        meta_ws = records_by_model[first_m][tid]["with_skill"]
        is_assy = meta_ws["mode"] == "assembly"
        is_hard = int(meta_ws["expected_solids"]) >= 10

        per_m_blocks = []
        any_skill_win = False
        any_ws_sub6 = False
        m_attrs = []
        for m in models:
            b = records_by_model[m][tid]["baseline"]
            w = records_by_model[m][tid]["with_skill"]
            off_p3_recs = off_bundles[m][2]
            if tid in off_p3_recs:
                rb = round(_gated_score(off_p3_recs[tid]["baseline"]) * 6)
                rw = round(_gated_score(off_p3_recs[tid]["with_skill"]) * 6)
                s2_b = _s2_ok(off_p3_recs[tid]["baseline"])
                s2_w = _s2_ok(off_p3_recs[tid]["with_skill"])
            else:
                rb, rw, s2_b, s2_w = 0, 0, False, False

            if rw > rb or (s2_w and not s2_b):
                any_skill_win = True
            if rw < 6 or not s2_w:
                any_ws_sub6 = True

            m_tags = ["all", "assembly" if is_assy else "single"]
            if is_hard:
                m_tags.append("hard10")
            if rw > rb or (s2_w and not s2_b):
                m_tags.append("skill_win")
            if rw < 6 or not s2_w:
                m_tags.append("ws_sub6")
            m_attrs.append(f'data-tags-{html.escape(m)}="{" ".join(m_tags)}"')

            s2_badge = (
                f'<span class="badge {"pass" if s2_w else "fail"}">Stage 2 OCCT: '
                f'Base {"PASS" if s2_b else "FAIL"} → Skill {"PASS" if s2_w else "FAIL"}</span>'
            )
            rub_cls = "pass" if rw >= rb and rw >= 5 else ("fail" if rw < 6 else "pass")
            rub_badge = (
                f'<span class="badge {rub_cls}">Official Rubric (≤3-Try): '
                f'Base {rb}/6 → Skill {rw}/6</span>'
            )
            eff_badge = (
                f'<span class="badge" style="background:#f1f5f9;color:#334155;">'
                f'Time {b["wall_s_total"]:.0f}s→{w["wall_s_total"]:.0f}s · '
                f'InTok {(b.get("tokens_total") or {}).get("input_tokens", 0)/1000:.0f}k→{(w.get("tokens_total") or {}).get("input_tokens", 0)/1000:.0f}k</span>'
            )
            img_rel = f"benchmarks/muse/{html.escape(m)}/comparisons/compare_{tid}.png"
            disp = "" if m == first_m else ' style="display:none;"'
            per_m_blocks.append(
                f'<div class="mview" data-model="{html.escape(m)}"{disp}>'
                f'<div class="mhdr"><span class="mpill">{html.escape(m)}</span> {s2_badge} {rub_badge} {eff_badge}</div>'
                f'<a href="{img_rel}" target="_blank"><img loading="lazy" src="{img_rel}" alt="{html.escape(tid)} - {html.escape(m)}" /></a>'
                f"</div>"
            )

        union_tags = ["all", "assembly" if is_assy else "single"]
        if is_hard:
            union_tags.append("hard10")
        if any_skill_win:
            union_tags.append("skill_win")
        if any_ws_sub6:
            union_tags.append("ws_sub6")

        cards_html.append(
            f'<div class="card" data-tid="{html.escape(tid)}" data-tags-union="{" ".join(union_tags)}" {" ".join(m_attrs)}>'
            f'<div class="card-hdr">'
            f'<div><strong>#{idx}. {html.escape(tid)}</strong> '
            f'<span class="meta">({meta_ws["mode"]}, {meta_ws["expected_solids"]} parts, split={meta_ws["split"]})</span></div>'
            f"</div>"
            + "".join(per_m_blocks)
            + "</div>"
        )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>CAD Engineering Skill — Official MUSE 106-Task Visual Hub</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 20px; }}
  .wrap {{ max-width: 1840px; margin: 0 auto; }}
  h1 {{ margin: 0 0 6px 0; font-size: 25px; }}
  .sub {{ color: #475569; font-size: 14px; margin-bottom: 14px; }}
  table.lb {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.06); margin-bottom: 16px; font-size: 13px; }}
  table.lb th, table.lb td {{ padding: 10px 12px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
  table.lb th {{ background: #f8fafc; color: #334155; font-weight: 700; }}
  td.green {{ color: #15803d; }}
  .controls {{ background: #fff; padding: 12px 16px; border-radius: 10px; border: 1px solid #e2e8f0; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 18px; position: sticky; top: 8px; z-index: 10; box-shadow: 0 2px 6px rgba(0,0,0,0.05); }}
  button.mbtn {{ border: 1px solid #93c5fd; background: #eff6ff; color: #1e40af; padding: 6px 13px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 700; }}
  button.mbtn.active {{ background: #1e40af; color: #fff; border-color: #1e40af; }}
  button.flt {{ border: 1px solid #cbd5e1; background: #f8fafc; color: #334155; padding: 6px 11px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }}
  button.flt.active {{ background: #0f766e; color: #fff; border-color: #0f766e; }}
  .sep {{ width: 1px; height: 24px; background: #cbd5e1; margin: 0 4px; }}
  input#q {{ margin-left: auto; padding: 7px 12px; border: 1px solid #cbd5e1; border-radius: 6px; min-width: 230px; font-size: 13px; }}
  .card {{ background: #fff; border-radius: 12px; border: 1px solid #e2e8f0; padding: 12px 14px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
  .card-hdr {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
  .mview {{ margin-top: 8px; }}
  .mhdr {{ display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 6px; }}
  .mpill {{ background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe; border-radius: 999px; padding: 2px 10px; font-size: 12px; font-weight: 700; }}
  .card img {{ width: 100%; height: auto; border-radius: 6px; border: 1px solid #e2e8f0; display: block; }}
  .meta {{ color: #64748b; font-size: 13px; margin-left: 6px; }}
  .badge {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .badge.pass {{ background: #dcfce7; color: #15803d; }}
  .badge.fail {{ background: #fef3c7; color: #b45309; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>CAD Engineering Skill — Official MUSE 106-Task VTK Visual Hub</h1>
  <div class="sub">Scored by the official upstream MUSE 3-stage funnel (Stage 1 Sandbox → Stage 2 OCCT Valid &amp; No-Overlap → Stage 3 6-Category VLM Rubric) plus Wall Time, Tokens &amp; Shell Commands (<code>Official MUSE GT | Baseline | With-Skill</code>, 1800×620 VTK renders).</div>
  <table class="lb">
    <thead>
      <tr>
        <th>Model · Protocol</th>
        <th>Stage 1 Sandbox</th>
        <th>Stage 2 OCCT Valid</th>
        <th>Baseline Final Score</th>
        <th>With-Skill Final Score</th>
        <th>Avg Wall Time</th>
        <th>Avg Input Tokens</th>
        <th>Avg Shell Cmds</th>
        <th>VLM Judge</th>
      </tr>
    </thead>
    <tbody>
      {"".join(lb_rows_html)}
    </tbody>
  </table>
  <div class="controls">
    {"".join(model_btns)}
    <div class="sep"></div>
    <button class="flt active" onclick="setFilter('all', this)">All (106)</button>
    <button class="flt" onclick="setFilter('skill_win', this)">Skill Rubric Wins</button>
    <button class="flt" onclick="setFilter('ws_sub6', this)">With-Skill &lt; 6/6</button>
    <button class="flt" onclick="setFilter('assembly', this)">Assemblies (69)</button>
    <button class="flt" onclick="setFilter('single', this)">Single Parts (37)</button>
    <button class="flt" onclick="setFilter('hard10', this)">Hard ≥10 Parts (21)</button>
    <input id="q" type="text" placeholder="Filter by task_id (e.g. chair, stool, vase)..." oninput="applyFilters()" />
  </div>
  <div id="gallery">
    {"".join(cards_html)}
  </div>
</div>
<script>
let curModel = '{html.escape(first_m)}';
let curTag = 'all';
function setModel(m, btn) {{
  curModel = m;
  document.querySelectorAll('button.mbtn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.mview').forEach(v => {{
    v.style.display = (m === '__compare__' || v.dataset.model === m) ? '' : 'none';
  }});
  applyFilters();
}}
function setFilter(tag, btn) {{
  curTag = tag;
  document.querySelectorAll('button.flt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  applyFilters();
}}
function applyFilters() {{
  const q = document.getElementById('q').value.trim().toLowerCase();
  document.querySelectorAll('.card').forEach(c => {{
    const attrName = curModel === '__compare__' ? 'data-tags-union' : ('data-tags-' + curModel);
    const tags = (c.getAttribute(attrName) || 'all').split(' ');
    const tid = c.dataset.tid.toLowerCase();
    const show = (curTag === 'all' || tags.includes(curTag)) && (!q || tid.includes(q));
    c.style.display = show ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""
    (DOCS / "index.html").write_text(page, encoding="utf-8")


def build_official_5slice_table_md(
    model: str,
    summary: dict,
    records: dict[str, dict[str, dict]],
    off_p3_recs: dict[str, dict[str, dict]],
    off_s1_recs: dict[str, dict[str, dict]],
    rel_prefix: str = "",
) -> str:
    all_tids = sorted(records.keys())
    slice_defs = [
        ("all", "All Tasks (106)", all_tids),
        ("assembly", "Assemblies (69)", [t for t in all_tids if records[t]["with_skill"]["mode"] == "assembly"]),
        ("single", "Single Parts (37)", [t for t in all_tids if records[t]["with_skill"]["mode"] != "assembly"]),
        ("hard_10plus", "Hard Assemblies ≥10p (21)", [t for t in all_tids if int(records[t]["with_skill"]["expected_solids"]) >= 10]),
        ("holdout", "Holdout Split (96)", [t for t in all_tids if records[t]["with_skill"]["split"] == "holdout"]),
    ]
    lines = [
        f"### `{model}` — 5-Slice Official MUSE & Efficiency Breakdown",
        "",
        "| Slice | Stage 2 OCCT (`≤3-Try`, Base → Skill) | Official Final Score (`1-Try`, Base → Skill) | Official Final Score (`≤3-Try`, Base → Skill) | Avg Attempts | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for skey, slabel, tids in slice_defs:
        sb = summary["slices"][skey]["baseline"]
        sw = summary["slices"][skey]["with_skill"]
        o1_b = compute_official_slice_stats(tids, off_s1_recs, "baseline")
        o1_w = compute_official_slice_stats(tids, off_s1_recs, "with_skill")
        o3_b = compute_official_slice_stats(tids, off_p3_recs, "baseline")
        o3_w = compute_official_slice_stats(tids, off_p3_recs, "with_skill")
        lines.append(
            f"| **{slabel}** | "
            f"`{o3_b['s2']}/{o3_b['n']}` → **`{o3_w['s2']}/{o3_w['n']}`** | "
            f"`{o1_b['final_pct']:.1f}%` → **`{o1_w['final_pct']:.1f}%`** ({fmt_pp(o1_b['final_pct'], o1_w['final_pct'])}) | "
            f"`{o3_b['final_pct']:.1f}%` → **`{o3_w['final_pct']:.1f}%`** ({fmt_pp(o3_b['final_pct'], o3_w['final_pct'])}) | "
            f"`{sb['avg_attempts']:.2f} → {sw['avg_attempts']:.2f}` | "
            f"`{sb['avg_wall_s_total']:.1f}s → {sw['avg_wall_s_total']:.1f}s` (**{fmt_pct_delta(sb['avg_wall_s_total'], sw['avg_wall_s_total'])}**) | "
            f"`{sb['avg_in_tok_total']/1000.0:.1f}k → {sw['avg_in_tok_total']/1000.0:.1f}k` (**{fmt_pct_delta(sb['avg_in_tok_total'], sw['avg_in_tok_total'])}**) | "
            f"`{round(sb['avg_out_tok_total']):,} → {round(sw['avg_out_tok_total']):,}` (**{fmt_pct_delta(sb['avg_out_tok_total'], sw['avg_out_tok_total'])}**) | "
            f"`{sb['avg_cmds_total']:.2f} → {sw['avg_cmds_total']:.2f}` (**{fmt_pct_delta(sb['avg_cmds_total'], sw['avg_cmds_total'])}**) |"
        )
    lines.extend([
        "",
        (
            f"- **Visual Galleries (`{model}`)**: "
            f"[Interactive HTML Gallery]({rel_prefix}{model}/index.html) · "
            f"[Full 106-Task Markdown Index]({rel_prefix}{model}/GALLERY.md)"
        ),
    ])
    return "\n".join(lines)


def build_hard14_section_md(subset: dict) -> str:
    s1, p3 = subset["s1"], subset["p3"]
    r1, r3 = subset["r1"], subset["r3"]
    recs, eff = subset["records"], subset["eff"]
    n = len(recs)
    eb, ew = eff["baseline"], eff["with_skill"]
    j_m = p3.get("judge_model") or "deepseek-v4.1-flash-1214"

    top_rows = [
        "| Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Official Final Score (Base → Skill) | Avg Attempts | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    cat_rows = [
        "| Protocol | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for lbl, ob in (("1st Attempt", s1), ("Up to 3 Attempts", p3)):
        ab, aw = ob["arms"]["baseline"], ob["arms"]["with_skill"]
        top_rows.append(
            f"| {lbl} | `{ab['stage1_sandbox_ok']}/{n} → {aw['stage1_sandbox_ok']}/{n}` | "
            f"`{ab['stage2_all_pass']}/{n}` ({ab['stage2_all_pass_pct']:.1f}%) → **`{aw['stage2_all_pass']}/{n}` ({aw['stage2_all_pass_pct']:.1f}%)** | "
            f"`{ab['official_final_gated_pct']:.1f}%` → **`{aw['official_final_gated_pct']:.1f}%`** ({fmt_pp(ab['official_final_gated_pct'], aw['official_final_gated_pct'])}) | "
            f"`{eb['avg_attempts']:.2f} → {ew['avg_attempts']:.2f}` | "
            f"`{eb['avg_wall_s_total']:.1f}s → {ew['avg_wall_s_total']:.1f}s` (**{fmt_pct_delta(eb['avg_wall_s_total'], ew['avg_wall_s_total'])}**) | "
            f"`{eb['avg_in_tok_total']/1000:.1f}k → {ew['avg_in_tok_total']/1000:.1f}k` (**{fmt_pct_delta(eb['avg_in_tok_total'], ew['avg_in_tok_total'])}**) | "
            f"`{round(eb['avg_out_tok_total']):,} → {round(ew['avg_out_tok_total']):,}` (**{fmt_pct_delta(eb['avg_out_tok_total'], ew['avg_out_tok_total'])}**) | "
            f"`{eb['avg_cmds_total']:.1f} → {ew['avg_cmds_total']:.1f}` (**{fmt_pct_delta(eb['avg_cmds_total'], ew['avg_cmds_total'])}**) |"
        )
        cb, cw = ab["category_gated_pct"], aw["category_gated_pct"]
        cat_rows.append(f"| {lbl} | " + " | ".join(f"`{cb[c]:.1f}%` → **`{cw[c]:.1f}%`**" for c in RUBRIC_CATEGORIES) + " |")

    task_rows = [
        "| Task ID | Parts | Split | Stage 2 OCCT (`≤3-Try`) | Official Rubric (`1-Try`) | Official Rubric (`≤3-Try`) | Wall Time (Base → Skill) | Input Tok (Base → Skill) | Output Tok (Base → Skill) | Shell Cmds |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for tid in sorted(recs.keys(), key=lambda t: (-int(recs[t]["with_skill"]["expected_solids"]), t)):
        b, w = recs[tid]["baseline"], recs[tid]["with_skill"]
        s2_b = "PASS" if _s2_ok(r3[tid]["baseline"]) else "FAIL"
        s2_w = "PASS" if _s2_ok(r3[tid]["with_skill"]) else "FAIL"
        rb1 = round(_gated_score(r1[tid]["baseline"]) * 6)
        rw1 = round(_gated_score(r1[tid]["with_skill"]) * 6)
        rb3 = round(_gated_score(r3[tid]["baseline"]) * 6)
        rw3 = round(_gated_score(r3[tid]["with_skill"]) * 6)
        task_rows.append(
            f"| `{tid}` | {w['expected_solids']} | {w['split']} | "
            f"`{s2_b}` → **`{s2_w}`** | `{rb1}/6` → **`{rw1}/6`** | `{rb3}/6` → **`{rw3}/6`** | "
            f"`{b['wall_s_total']:.0f}s → {w['wall_s_total']:.0f}s` | "
            f"`{(b.get('tokens_total') or {}).get('input_tokens', 0)/1000:.0f}k → {(w.get('tokens_total') or {}).get('input_tokens', 0)/1000:.0f}k` | "
            f"`{round((b.get('tokens_total') or {}).get('output_tokens', 0)):,} → {round((w.get('tokens_total') or {}).get('output_tokens', 0)):,}` | "
            f"`{(b.get('tokens_total') or {}).get('cmd_count', 0)} → {(w.get('tokens_total') or {}).get('cmd_count', 0)}` |"
        )

    return (
        f"## Pure-General Skill & Verifier — Hard-{n} Stress-Test Subset (`deepseek-v4.1-flash-1214`)\n\n"
        f"Evaluated with the **100% pure-general `SKILL.md` (`17.2 KB`)** and **pure-general `cq_probe.py`** "
        f"(`22` universal OCCT/physics checks, `0` domain-specific heuristic codes) inside isolated `/tmp` sandboxes "
        f"(`0/{n}` snooping calls) across all 13 DeepSeek baseline-failed MUSE tasks + 44-part `bookshelf` + 4 representative tasks "
        f"covering removed heuristic families (`chair_2_rocker`, `chair_3_double_back`, `laptop_stand_2`, `shoe_rack`), scored by the "
        f"official MUSE 3-stage funnel (VLM Judge: `{j_m}`):\n\n"
        + "\n".join(top_rows)
        + "\n\n"
        + "\n".join(cat_rows)
        + "\n\n"
        + "\n".join(task_rows)
    )


def write_muse_benchmark_readme(
    models: list[str],
    summaries: dict[str, dict],
    records_by_model: dict[str, dict[str, dict[str, dict]]],
    hard14: dict | None,
) -> None:
    primary = models[0]
    off_bundles = {m: load_official_bundle(m) for m in models}

    top_rows = [
        "| Model | Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid (Base → Skill) | Official Final Score (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) | VLM Judge | Gallery |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    cat_rows = [
        "| Model (Protocol) | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m in models:
        off_s1, off_p3, _, _ = off_bundles[m]
        if not (off_s1 and off_p3):
            continue
        s_all = summaries[m]["slices"]["all"]
        eb, ew = s_all["baseline"], s_all["with_skill"]
        for lbl, ob in (("1st Attempt", off_s1), ("Up to 3 Attempts", off_p3)):
            ab, aw = ob["arms"]["baseline"], ob["arms"]["with_skill"]
            j_m = ob.get("judge_model") or "deepseek-v4.1-flash-1214"
            top_rows.append(
                f"| **`{m}`** | {lbl} | `{ab['stage1_sandbox_ok']}/106 → {aw['stage1_sandbox_ok']}/106` | "
                f"`{ab['stage2_all_pass']}/106` ({ab['stage2_all_pass_pct']:.1f}%) → **`{aw['stage2_all_pass']}/106` ({aw['stage2_all_pass_pct']:.1f}%)** | "
                f"`{ab['official_final_gated_pct']:.1f}%` → **`{aw['official_final_gated_pct']:.1f}%`** ({fmt_pp(ab['official_final_gated_pct'], aw['official_final_gated_pct'])}) | "
                f"`{eb['avg_wall_s_total']:.1f}s → {ew['avg_wall_s_total']:.1f}s` (**{fmt_pct_delta(eb['avg_wall_s_total'], ew['avg_wall_s_total'])}**) | "
                f"`{eb['avg_in_tok_total']/1000:.1f}k → {ew['avg_in_tok_total']/1000:.1f}k` (**{fmt_pct_delta(eb['avg_in_tok_total'], ew['avg_in_tok_total'])}**) | "
                f"`{round(eb['avg_out_tok_total']):,} → {round(ew['avg_out_tok_total']):,}` (**{fmt_pct_delta(eb['avg_out_tok_total'], ew['avg_out_tok_total'])}**) | "
                f"`{eb['avg_cmds_total']:.1f} → {ew['avg_cmds_total']:.1f}` (**{fmt_pct_delta(eb['avg_cmds_total'], ew['avg_cmds_total'])}**) | "
                f"`{j_m}` | [HTML]({m}/index.html) · [MD]({m}/GALLERY.md) |"
            )
            cb, cw = ab["category_gated_pct"], aw["category_gated_pct"]
            cat_rows.append(
                f"| **`{m}`** ({lbl}) | "
                + " | ".join(f"`{cb[c]:.1f}%` → **`{cw[c]:.1f}%`**" for c in RUBRIC_CATEGORIES)
                + " |"
            )

    per_model_tables = "\n\n".join(
        build_official_5slice_table_md(m, summaries[m], records_by_model[m], off_bundles[m][2], off_bundles[m][3], rel_prefix="")
        for m in models
    )

    hard14_md = ("\n\n" + build_hard14_section_md(hard14)) if hard14 else ""

    off_primary_p3 = off_bundles[primary][2]
    show_cards = []
    for idx, (tid, title, part_lbl) in enumerate(SHOWCASE_17, 1):
        rub_note = ""
        if tid in off_primary_p3:
            rb = round(_gated_score(off_primary_p3[tid]["baseline"]) * 6)
            rw = round(_gated_score(off_primary_p3[tid]["with_skill"]) * 6)
            rub_note = f", Official Rubric `{rb}/6 → {rw}/6`"
        show_cards.extend([
            f"### {idx}. {title} (`{tid}`, {part_lbl}{rub_note})",
            "",
            f"![{title}]({primary}/comparisons/compare_{tid}.png)",
            "",
        ])

    detail_md = f"""# MUSE 106-Task Benchmark — Official 3-Stage & Efficiency Report

[← Back to Main README](../../../README.md) · [Open Interactive Visual Hub (`docs/index.html`)](../../index.html)

Evaluated across **all 106 official [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery tasks** using the upstream **3-stage funnel** (Stage 1 Sandbox Execution → Stage 2 OCCT Watertight / Manifold / `<= 1%` Interpenetration-Free Gate → Stage 3 Blind 6-Category `0/1` VLM Rubric Judge with Stage 1/2 zero-gating), paired with end-to-end execution efficiency metrics (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`).

## Official MUSE 3-Stage Funnel & Efficiency Summary (106 Tasks)

{chr(10).join(top_rows)}

## Official 6-Category VLM Rubric Breakdown (106 Tasks)

{chr(10).join(cat_rows)}

## Per-Model 5-Slice Official MUSE & Efficiency Breakdown

{per_model_tables}{hard14_md}

## 17-Task Representative Visual Showcase (`{primary}`)

Each `1800 × 620` card compares **Official MUSE Reference | Baseline | With-Skill**. Browse all 106 tasks per model in [`docs/index.html`](../../index.html).

{chr(10).join(show_cards).rstrip()}
"""
    (DOCS_MUSE / "README.md").write_text(detail_md, encoding="utf-8")


def update_readme(
    models: list[str],
    summaries: dict[str, dict],
    records_by_model: dict[str, dict[str, dict[str, dict]]],
    hard14: dict | None,
) -> None:
    write_muse_benchmark_readme(models, summaries, records_by_model, hard14)

    primary = models[0]
    summary_rows = [
        "| Model | Stage 1 Sandbox (`≤3-Try`) | Stage 2 OCCT Valid (`≤3-Try`) | Official Final Score (`1-Try`) | Official Final Score (`≤3-Try`) | Wall Time Δ | Input Tok Δ | Output Tok Δ | Shell Cmds Δ | Gallery |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    hl_parts = []
    for m in models:
        s = summaries[m]["slices"]["all"]
        b, w = s["baseline"], s["with_skill"]
        off_s1, off_p3, _, _ = load_official_bundle(m)
        if off_s1 and off_p3:
            b1, w1 = off_s1["arms"]["baseline"], off_s1["arms"]["with_skill"]
            b3, w3 = off_p3["arms"]["baseline"], off_p3["arms"]["with_skill"]
            s1_s = f"`{b3['stage1_sandbox_ok']}/106` → **`{w3['stage1_sandbox_ok']}/106`**"
            s2_s = f"`{b3['stage2_all_pass']}/106` → **`{w3['stage2_all_pass']}/106`**"
            f1_s = f"`{b1['official_final_gated_pct']:.1f}%` → **`{w1['official_final_gated_pct']:.1f}%`**"
            f3_s = f"`{b3['official_final_gated_pct']:.1f}%` → **`{w3['official_final_gated_pct']:.1f}%`**"
            hl_parts.append(
                f"**{w1['official_final_gated_pct']:.1f}%** `1-Try` / **{w3['official_final_gated_pct']:.1f}%** `≤3-Try` on `{m}`"
            )
        else:
            s1_s = s2_s = f1_s = f3_s = "—"

        dt = fmt_pct_delta(b["avg_wall_s_total"], w["avg_wall_s_total"])
        di = fmt_pct_delta(b["avg_in_tok_total"], w["avg_in_tok_total"])
        do = fmt_pct_delta(b["avg_out_tok_total"], w["avg_out_tok_total"])
        dc = fmt_pct_delta(b["avg_cmds_total"], w["avg_cmds_total"])
        summary_rows.append(
            f"| **`{m}`** | {s1_s} | {s2_s} | {f1_s} | {f3_s} | `{dt}` | `{di}` | `{do}` | `{dc}` | "
            f"[HTML](docs/benchmarks/muse/{m}/index.html) · [MD](docs/benchmarks/muse/{m}/GALLERY.md) |"
        )

    hard14_block = ""
    if hard14:
        s1, p3 = hard14["s1"], hard14["p3"]
        eb, ew = hard14["eff"]["baseline"], hard14["eff"]["with_skill"]
        n = len(hard14["records"])
        b1, w1 = s1["arms"]["baseline"], s1["arms"]["with_skill"]
        b3, w3 = p3["arms"]["baseline"], p3["arms"]["with_skill"]
        hard14_block = (
            f"\n### Pure-General Skill & Verifier — Hard-{n} Stress-Test (`deepseek-v4.1-flash-1214`, `0` Domain Heuristics, `0/{n}` Snooping)\n\n"
            f"| Protocol | Stage 1 Sandbox | Stage 2 OCCT Valid | Official Final Score (VLM Rubric) | Wall Time | Input Tokens | Output Tokens | Shell Cmds |\n"
            f"| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |\n"
            f"| 1st Attempt | `{b1['stage1_sandbox_ok']}/{n} → {w1['stage1_sandbox_ok']}/{n}` | "
            f"`{b1['stage2_all_pass']}/{n} → {w1['stage2_all_pass']}/{n}` | "
            f"`{b1['official_final_gated_pct']:.1f}%` → **`{w1['official_final_gated_pct']:.1f}%`** ({fmt_pp(b1['official_final_gated_pct'], w1['official_final_gated_pct'])}) | "
            f"`{eb['avg_wall_s_total']:.1f}s → {ew['avg_wall_s_total']:.1f}s` (`{fmt_pct_delta(eb['avg_wall_s_total'], ew['avg_wall_s_total'])}`) | "
            f"`{eb['avg_in_tok_total']/1000:.0f}k → {ew['avg_in_tok_total']/1000:.0f}k` (`{fmt_pct_delta(eb['avg_in_tok_total'], ew['avg_in_tok_total'])}`) | "
            f"`{round(eb['avg_out_tok_total']):,} → {round(ew['avg_out_tok_total']):,}` (`{fmt_pct_delta(eb['avg_out_tok_total'], ew['avg_out_tok_total'])}`) | "
            f"`{eb['avg_cmds_total']:.1f} → {ew['avg_cmds_total']:.1f}` (`{fmt_pct_delta(eb['avg_cmds_total'], ew['avg_cmds_total'])}`) |\n"
            f"| Up to 3 Attempts | `{b3['stage1_sandbox_ok']}/{n} → {w3['stage1_sandbox_ok']}/{n}` | "
            f"`{b3['stage2_all_pass']}/{n} → {w3['stage2_all_pass']}/{n}` | "
            f"`{b3['official_final_gated_pct']:.1f}%` → **`{w3['official_final_gated_pct']:.1f}%`** ({fmt_pp(b3['official_final_gated_pct'], w3['official_final_gated_pct'])}) | "
            f"`{eb['avg_wall_s_total']:.1f}s → {ew['avg_wall_s_total']:.1f}s` (`{fmt_pct_delta(eb['avg_wall_s_total'], ew['avg_wall_s_total'])}`) | "
            f"`{eb['avg_in_tok_total']/1000:.0f}k → {ew['avg_in_tok_total']/1000:.0f}k` (`{fmt_pct_delta(eb['avg_in_tok_total'], ew['avg_in_tok_total'])}`) | "
            f"`{round(eb['avg_out_tok_total']):,} → {round(ew['avg_out_tok_total']):,}` (`{fmt_pct_delta(eb['avg_out_tok_total'], ew['avg_out_tok_total'])}`) | "
            f"`{eb['avg_cmds_total']:.1f} → {ew['avg_cmds_total']:.1f}` (`{fmt_pct_delta(eb['avg_cmds_total'], ew['avg_cmds_total'])}`) |\n"
        )

    show_cards = []
    for tid, title, part_lbl in SHOWCASE_4:
        show_cards.extend([
            f"**{title}** (`{tid}`, {part_lbl})",
            "",
            f"![{title}](docs/benchmarks/muse/{primary}/comparisons/compare_{tid}.png)",
            "",
        ])

    readme_md = f"""# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery%20%7C%20FreeCAD-0A7E8C)](#quick-start)
[![Benchmark](https://img.shields.io/badge/MUSE%20Official-3--Stage%20Funnel-2EA44F)](#benchmark-summary-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#quick-start)

Self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents, paired with a deterministic OCCT geometry & physics verification CLI (`cad_kit.py`).

- **Drop-in Pure-General Agent Skill**: Compact, zero-overfitting `SKILL.md` (`17.2 KB`) + pure-general OCCT verifier (`22` universal checks, `0` domain-specific heuristics) + on-demand references; requires only Python stdlib and the host CAD kernel.
- **Deterministic OCCT Verification CLI**: Checks watertightness, manifoldness, pairwise interpenetration (`<= 1%`), disconnected components, coaxial mating holes, anti-tipping stability, and STEP round-trip validity, with optional `--render-views` visual self-audit.
- **Official MUSE 3-Stage Funnel Evaluation**: Scored strictly under the upstream [MUSE](https://dong7313.github.io/muse-benchmark/) 3-stage funnel (Stage 1 Sandbox → Stage 2 OCCT Geometry & No-Overlap → Stage 3 6-Category VLM Rubric) plus Wall Time, Input/Output Tokens, and Shell Commands — reaching {", ".join(hl_parts)}.

## Quick Start

Copy `skills/cad-engineering/` into your agent's skills directory (e.g., `.claude/skills/`, `.codex/skills/`, or `.agents/skills/`). No repo-specific packages are needed.

```bash
python3 skills/cad-engineering/scripts/cad_kit.py doctor                  # Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py       # Fast numeric geometry & assembly preflight
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render  # Include 4-view orthographic + isometric PNG
```

## Benchmark Summary (MUSE 106 Tasks)

Evaluated across all **106 official MUSE CadQuery tasks** (`baseline` vs. `with_skill`, max 10 workers) using the **official MUSE 3-stage funnel** (Stage 1 Sandbox → Stage 2 OCCT Watertight/Manifold/`<=1%` Overlap-Free → Stage 3 Blind 6-Category VLM Rubric with Stage 1/2 zero-gating) plus execution efficiency (`Wall Time`, `Input Tokens`, `Output Tokens`, `Shell Cmds`):

- **Interactive Visual Hub**: [`docs/index.html`](docs/index.html) (offline side-by-side 106-task viewer)
- **Full Official 6-Category Rubric & 5-Slice Breakdowns**: [`docs/benchmarks/muse/README.md`](docs/benchmarks/muse/README.md)

{chr(10).join(summary_rows)}
{hard14_block}
## Visual Highlights

Representative 3-column renders (**Official MUSE Reference | Baseline | With-Skill**). Browse all 106 tasks in [`docs/index.html`](docs/index.html).

{chr(10).join(show_cards).rstrip()}

## Reproducing Benchmarks

```bash
# Run 106-task MUSE generation (supports --runner codex or --runner claude)
python experiments/run_muse_model.py --runner claude --model deepseek-v4.1-flash-1214 --api-model deepseek/deepseek-v4.1-flash --workers 10

# Run official 3-stage MUSE evaluation & 6-category VLM rubric judge
python experiments/run_muse_official_eval.py --models deepseek-v4.1-flash-1214 --judge-runner claude --judge-model deepseek-v4.1-flash-1214 --judge-api-model deepseek/deepseek-v4.1-flash --workers 10

# Rebuild docs/ galleries & READMEs, then run lint & unit tests
python scripts/build_docs_galleries.py
make lint && make compile-check && make test
```

## Repository Layout

```text
cad-engineering-skill/
├── skills/cad-engineering/    # Self-contained agent skill (SKILL.md, references/, scripts/cad_kit.py)
├── docs/                      # Offline visual hub (index.html) & 106-task benchmark gallery
├── experiments/               # Multi-benchmark adapters, runners & official 3-stage MUSE evaluator
├── scripts/                   # VTK B-rep renderer, ISO 4-view drawing renderer & docs builder
├── data/                      # Task catalogs & release manifests
└── tests/                     # Unit tests for toolkit & benchmark agnosticism (35 tests)
```
"""
    README.write_text(readme_md, encoding="utf-8")


def main() -> None:
    models = discover_completed_models()
    assert models, f"No completed models found under {RESULTS_MUSE}"

    for legacy in (DOCS / "assets", DOCS / "gallery", DOCS / "MUSE_106_GALLERY.md"):
        if legacy.is_dir():
            shutil.rmtree(legacy)
        elif legacy.is_file():
            legacy.unlink()

    DOCS_MUSE.mkdir(parents=True, exist_ok=True)
    for stale in list(DOCS_MUSE.iterdir()):
        if stale.is_dir() and stale.name not in models:
            shutil.rmtree(stale)
    summaries: dict[str, dict] = {}
    records_by_model: dict[str, dict[str, dict[str, dict]]] = {}

    for m in models:
        summ, recs = load_model_bundle(m)
        summaries[m] = summ
        records_by_model[m] = recs

    for m in models:
        verify_and_sync_model_docs(m, summaries[m], records_by_model[m], models)

    hard14 = load_subset_bundle(HARD14_SUBSET) if HARD14_SUBSET else None
    write_multi_model_hub(models, summaries, records_by_model)
    update_readme(models, summaries, records_by_model, hard14)
    print(
        f"DOCS_SYNC_OK: synchronized models={models} hard14={'yes' if hard14 else 'no'} "
        "(106 PNGs each + docs/index.html + README.md + docs/benchmarks/muse/README.md)"
    )


if __name__ == "__main__":
    main()
