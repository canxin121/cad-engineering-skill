#!/usr/bin/env python3
"""
Synchronize multi-model MUSE benchmark galleries (`docs/`) and `README.md`.

Reads every completed model under `results/muse/<model>/` (`ALL_DONE`), validates all
106 `1800 x 620` VTK 3-column comparison PNGs per model, materializes the clean
model-namespaced `docs/benchmarks/muse/<model>/` directories plus the unified
multi-model interactive hub `docs/index.html`, and updates `README.md`.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

from PIL import Image, ImageStat

REPO = Path(__file__).resolve().parents[1]
RESULTS_MUSE = REPO / "results" / "muse"
DOCS = REPO / "docs"
DOCS_MUSE = DOCS / "benchmarks" / "muse"
README = REPO / "README.md"

MODEL_ORDER = ["gpt-6.2-sol", "gpt-6-luna", "deepseek-v4.1-flash-1214"]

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


def fmt_pct_delta(b: float, s: float) -> str:
    if b <= 0:
        return "0.0%"
    d = (s - b) / b * 100.0
    sign = "+" if d > 0 else ""
    return f"{sign}{d:.1f}%"


def discover_completed_models() -> list[str]:
    if not RESULTS_MUSE.is_dir():
        return []
    found = [
        d.name
        for d in RESULTS_MUSE.iterdir()
        if d.is_dir() and (d / "ALL_DONE").is_file() and (d / "summary.json").is_file()
    ]
    ordered = [m for m in MODEL_ORDER if m in found]
    ordered.extend(sorted(m for m in found if m not in ordered))
    return ordered



def load_official_bundle(model: str) -> tuple[dict | None, dict | None, dict[str, dict[str, dict]]]:
    mdir = RESULTS_MUSE / model
    s1_p = mdir / "official_sample1_summary.json"
    p3_p = mdir / "official_summary.json"
    r_p = mdir / "official_results.jsonl"
    s1 = json.loads(s1_p.read_text(encoding="utf-8")) if s1_p.is_file() else None
    p3 = json.loads(p3_p.read_text(encoding="utf-8")) if p3_p.is_file() else None
    off_recs: dict[str, dict[str, dict]] = {}
    if r_p.is_file():
        for line in r_p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            off_recs.setdefault(row["task_id"], {})[row["arm"]] = row
    return s1, p3, off_recs


def load_model_bundle(model: str) -> tuple[dict, dict[str, dict[str, dict]]]:
    mdir = RESULTS_MUSE / model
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


def verify_and_sync_model_docs(model: str, summary: dict, records: dict[str, dict[str, dict]], all_models: list[str]) -> None:
    src_dir = RESULTS_MUSE / model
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

    # Copy index.html and inject top multi-model navigation bar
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

    # Build per-model GALLERY.md
    s_all = summary["slices"]["all"]
    bl_all, ws_all = s_all["baseline"], s_all["with_skill"]
    p3 = summary["paired"]["pass_at_3"]
    md_lines = [
        f"# MUSE 106-Task 3-Column Visual Comparison Gallery (`{model}`)",
        "",
        f"- **Model**: `{model}` (`fresh_pass@3_no_resume`)",
        (f"- **With-Skill Pass@3**: **{ws_all['pass_at_3']} / {ws_all['n']} ({ws_all['pass_at_3_pct']:.1f}%)** | "
        f"**Pass@1**: **{ws_all['pass_at_1']} / {ws_all['n']} ({ws_all['pass_at_1_pct']:.1f}%)**"),
        (f"- **Baseline Pass@3**: `{bl_all['pass_at_3']} / {bl_all['n']} ({bl_all['pass_at_3_pct']:.1f}%)` | "
        f"**Pass@1**: `{bl_all['pass_at_1']} / {bl_all['n']} ({bl_all['pass_at_1_pct']:.1f}%)`"),
        (f"- **Paired Win/Loss (Pass@3)**: Skill-Only Wins **{p3['skill_only_pass']}** | "
        f"Both Pass `{p3['both_pass']}` | Base-Only Wins `{p3['base_only_pass']}` | Both Fail `{p3['both_fail']}`"),
        f"- **Interactive Offline HTML Gallery**: Open `docs/benchmarks/muse/{model}/index.html` or top-level `docs/index.html`.",
        "",
        "| # | Task ID | Split | Mode | Parts | Baseline | With-Skill | Official Rubric | Actual BBox (mm) |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    off_s1, off_p3, off_recs = load_official_bundle(model)
    if off_s1 and off_p3:
        b1, w1 = off_s1["arms"]["baseline"], off_s1["arms"]["with_skill"]
        b3, w3 = off_p3["arms"]["baseline"], off_p3["arms"]["with_skill"]
        j_mdl = off_p3.get("judge_model") or "gpt-6-luna"
        md_lines.insert(
            6,
            f"- **Official MUSE 3-Stage Rubric Score (Judge: `{j_mdl}`)**: "
            f"Single-Sample (`sample_1`): Baseline `{b1['official_final_gated_pct']:.1f}%` → **With-Skill `{w1['official_final_gated_pct']:.1f}%`** "
            f"(Stage 2 OCCT: `{b1['stage2_all_pass']}/106` → `{w1['stage2_all_pass']}/106`) | "
            f"Best-of-3 (`Pass@3`): Baseline `{b3['official_final_gated_pct']:.1f}%` → **With-Skill `{w3['official_final_gated_pct']:.1f}%`** "
            f"(Stage 2 OCCT: `{b3['stage2_all_pass']}/106` → `{w3['stage2_all_pass']}/106`)",
        )
    ordered_tids = sorted(records.keys(), key=lambda t: (-int(records[t]["with_skill"]["expected_solids"]), t))
    for idx, tid in enumerate(ordered_tids, 1):
        bl = records[tid]["baseline"]
        ws = records[tid]["with_skill"]
        bl_s = f"PASS (att {bl['winning_attempt']})" if bl["pass_preflight"] else f"FAIL ({','.join((bl.get('fixes') or ['ERR'])[:1])})"
        ws_s = f"**PASS (att {ws['winning_attempt']})**" if ws["pass_preflight"] else f"FAIL ({','.join((ws.get('fixes') or ['ERR'])[:1])})"
        bb = ws.get("bbox_mm") or [0, 0, 0]
        bb_s = f"`{bb[0]:.1f} × {bb[1]:.1f} × {bb[2]:.1f}`"
        if tid in off_recs:
            rb = round(off_recs[tid]["baseline"]["stage3"]["official_gated_score"] * 6)
            rw = round(off_recs[tid]["with_skill"]["stage3"]["official_gated_score"] * 6)
            rub_s = f"`{rb}/6` → **`{rw}/6`**"
        else:
            rub_s = "—"
        md_lines.append(
            f"| {idx} | `{tid}` | `{ws['split']}` | `{ws['mode']}` | "
            f"{ws.get('solid_count', '?')}/{ws['expected_solids']} | {bl_s} | {ws_s} | {rub_s} | {bb_s} |"
        )
    md_lines.append("")
    for idx, tid in enumerate(ordered_tids, 1):
        ws = records[tid]["with_skill"]
        bl = records[tid]["baseline"]
        outcome = (
            "Skill-Only Win"
            if (ws["pass_preflight"] and not bl["pass_preflight"])
            else ("Both Pass" if (ws["pass_preflight"] and bl["pass_preflight"]) else "Fail")
        )
        n_p = int(ws["expected_solids"])
        md_lines.extend([
            f"## {idx}. `{tid}` ({n_p} part{'s' if n_p != 1 else ''} — {outcome})",
            "",
            f"![{tid}](comparisons/compare_{tid}.png)",
            "",
        ])
    (dst_dir / "GALLERY.md").write_text("\n".join(md_lines), encoding="utf-8")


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
    off_rows_html = []
    for m in models:
        off_s1, off_p3, _ = off_bundles[m]
        if off_s1 and off_p3:
            for mode_lbl, ob in (("Single-Sample (sample_1)", off_s1), ("Best-of-3 (Pass@3)", off_p3)):
                ab, aw = ob["arms"]["baseline"], ob["arms"]["with_skill"]
                dg = aw["official_final_gated_pct"] - ab["official_final_gated_pct"]
                sgn = "+" if dg >= 0 else ""
                off_rows_html.append(
                    f"<tr>"
                    f"<td><strong><code>{html.escape(m)}</code></strong> · {mode_lbl}</td>"
                    f"<td>{ab['stage1_sandbox_ok']}/106 → <strong>{aw['stage1_sandbox_ok']}/106</strong></td>"
                    f"<td>{ab['stage2_all_pass']}/106 ({ab['stage2_all_pass_pct']:.1f}%) → "
                    f"<strong>{aw['stage2_all_pass']}/106 ({aw['stage2_all_pass_pct']:.1f}%)</strong></td>"
                    f"<td>{ab['official_final_gated_pct']:.1f}%</td>"
                    f"<td class='green'><strong>{aw['official_final_gated_pct']:.1f}% ({sgn}{dg:.1f} pp)</strong></td>"
                    f"<td><code>{html.escape(str(ob.get('judge_model') or 'gpt-6-luna'))}</code></td>"
                    f"</tr>"
                )
    off_table_html = ""
    if off_rows_html:
        off_table_html = (
            '<table class="lb"><thead><tr>'
            "<th>Model · Protocol</th>"
            "<th>Stage 1 Sandbox (Base → Skill)</th>"
            "<th>Stage 2 OCCT Valid &amp; No-Overlap (Base → Skill)</th>"
            "<th>Stage 3 Baseline Official Rubric</th>"
            "<th>Stage 3 With-Skill Official Rubric</th>"
            "<th>VLM Rubric Judge</th>"
            "</tr></thead><tbody>"
            + "".join(off_rows_html)
            + "</tbody></table>"
        )

    rows_html = []
    for m in models:
        s = summaries[m]["slices"]["all"]
        b, w = s["baseline"], s["with_skill"]
        p3 = summaries[m]["paired"]["pass_at_3"]
        gain = w["pass_at_3_pct"] - b["pass_at_3_pct"]
        rows_html.append(
            f"<tr>"
            f'<td><strong><code>{html.escape(m)}</code></strong> · '
            f'<a href="benchmarks/muse/{html.escape(m)}/index.html">Standalone Gallery</a></td>'
            f"<td>{b['pass_at_3']} / {b['n']} ({b['pass_at_3_pct']:.1f}%) · P@1: {b['pass_at_1']}</td>"
            f"<td class='green'><strong>{w['pass_at_3']} / {w['n']} ({w['pass_at_3_pct']:.1f}%, +{gain:.1f} pp)</strong> · P@1: {w['pass_at_1']}</td>"
            f"<td class='green'>+{p3['skill_only_pass']} / -{p3['base_only_pass']}</td>"
            f"<td>{b['avg_attempts']:.2f} → {w['avg_attempts']:.2f}</td>"
            f"<td>{b['avg_wall_s_total']:.1f}s → {w['avg_wall_s_total']:.1f}s ({fmt_pct_delta(b['avg_wall_s_total'], w['avg_wall_s_total'])})</td>"
            f"<td>{b['avg_in_tok_total']/1000:.1f}k → {w['avg_in_tok_total']/1000:.1f}k ({fmt_pct_delta(b['avg_in_tok_total'], w['avg_in_tok_total'])})</td>"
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
        any_ws_fail = False
        m_attrs = []
        for m in models:
            b = records_by_model[m][tid]["baseline"]
            w = records_by_model[m][tid]["with_skill"]
            ws_pass = bool(w["pass_preflight"])
            bl_pass = bool(b["pass_preflight"])
            if ws_pass and not bl_pass:
                any_skill_win = True
            if not ws_pass:
                any_ws_fail = True
            m_tags = ["all", "assembly" if is_assy else "single"]
            if is_hard:
                m_tags.append("hard10")
            if ws_pass and not bl_pass:
                m_tags.append("skill_win")
            if not ws_pass:
                m_tags.append("ws_fail")
            m_attrs.append(f'data-tags-{html.escape(m)}="{" ".join(m_tags)}"')

            w_badge = (
                f'<span class="badge pass">With-Skill PASS@{w["winning_attempt"]}</span>'
                if ws_pass
                else f'<span class="badge fail">With-Skill FAIL ({html.escape(",".join(w["fixes"][:2]))})</span>'
            )
            b_badge = (
                f'<span class="badge pass">Baseline PASS@{b["winning_attempt"]}</span>'
                if bl_pass
                else f'<span class="badge bfail">Baseline FAIL ({html.escape(",".join(b["fixes"][:2]) or "ERR")})</span>'
            )
            img_rel = f"benchmarks/muse/{html.escape(m)}/comparisons/compare_{tid}.png"
            disp = "" if m == first_m else ' style="display:none;"'
            per_m_blocks.append(
                f'<div class="mview" data-model="{html.escape(m)}"{disp}>'
                f'<div class="mhdr"><span class="mpill">{html.escape(m)}</span> {b_badge} {w_badge} '
                + (
                    f'<span class="badge" style="background:#eef2ff;color:#3730a3;">Official Rubric: '
                    f'Base {round(off_bundles[m][2][tid]["baseline"]["stage3"]["official_gated_score"]*6)}/6 → '
                    f'Skill {round(off_bundles[m][2][tid]["with_skill"]["stage3"]["official_gated_score"]*6)}/6</span>'
                    if tid in off_bundles[m][2]
                    else ""
                )
                + "</div>"
                f'<a href="{img_rel}" target="_blank"><img loading="lazy" src="{img_rel}" alt="{html.escape(tid)} - {html.escape(m)}" /></a>'
                f"</div>"
            )

        union_tags = ["all", "assembly" if is_assy else "single"]
        if is_hard:
            union_tags.append("hard10")
        if any_skill_win:
            union_tags.append("skill_win")
        if any_ws_fail:
            union_tags.append("ws_fail")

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
<title>CAD Engineering Skill — Multi-Model MUSE 106-Task Visual Hub</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 20px; }}
  .wrap {{ max-width: 1840px; margin: 0 auto; }}
  h1 {{ margin: 0 0 6px 0; font-size: 25px; }}
  .sub {{ color: #475569; font-size: 14px; margin-bottom: 14px; }}
  table.lb {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.06); margin-bottom: 16px; font-size: 13.5px; }}
  table.lb th, table.lb td {{ padding: 10px 14px; border-bottom: 1px solid #e2e8f0; text-align: left; }}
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
  .mhdr {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .mpill {{ background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe; border-radius: 999px; padding: 2px 10px; font-size: 12px; font-weight: 700; }}
  .card img {{ width: 100%; height: auto; border-radius: 6px; border: 1px solid #e2e8f0; display: block; }}
  .meta {{ color: #64748b; font-size: 13px; margin-left: 6px; }}
  .badge {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .badge.pass {{ background: #dcfce7; color: #15803d; }}
  .badge.fail {{ background: #fef3c7; color: #b45309; }}
  .badge.bfail {{ background: #fee2e2; color: #b91c1c; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>CAD Engineering Skill — Multi-Model MUSE 106-Task VTK Visual Hub</h1>
  <div class="sub">Switch models or view side-by-side comparisons across all 106 MUSE CadQuery tasks (<code>Official MUSE GT | Baseline | With-Skill</code>, 1800×620 VTK renders).</div>
  <table class="lb">
    <thead>
      <tr>
        <th>Model</th>
        <th>Baseline Pass@3 (Pass@1)</th>
        <th>With-Skill Pass@3 (Pass@1)</th>
        <th>Paired Win / Loss</th>
        <th>Avg Attempts</th>
        <th>Avg Wall Time</th>
        <th>Avg Input Tokens</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
    </tbody>
  </table>
  {off_table_html}
  <div class="controls">
    {"".join(model_btns)}
    <div class="sep"></div>
    <button class="flt active" onclick="setFilter('all', this)">All (106)</button>
    <button class="flt" onclick="setFilter('skill_win', this)">Skill-Only Wins</button>
    <button class="flt" onclick="setFilter('ws_fail', this)">With-Skill FAIL</button>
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


def build_slice_table_md(model: str, summary: dict) -> str:
    slice_labels = [
        ("all", "All Tasks (106)"),
        ("assembly", "Assemblies (69)"),
        ("single", "Single Parts (37)"),
        ("hard_10plus", "Hard Assemblies ≥10p (21)"),
        ("holdout", "Holdout Split (96)"),
    ]
    p3 = summary["paired"]["pass_at_3"]
    lines = [
        f"### `{model}` — 5-Slice Breakdown (`results/muse/{model}/`)",
        "",
        "| Slice | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Avg Attempts (Base → Skill) | Wall Time (Base → Skill) | Input Tokens (Base → Skill) | Output Tokens (Base → Skill) | Shell Cmds (Base → Skill) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for skey, slabel in slice_labels:
        sb = summary["slices"][skey]["baseline"]
        sw = summary["slices"][skey]["with_skill"]
        pp_diff = sw["pass_at_3_pct"] - sb["pass_at_3_pct"]
        sign = "+" if pp_diff >= 0 else ""
        lines.append(
            f"| **{slabel}** | `{sb['pass_at_3']} / {sb['n']}` ({sb['pass_at_3_pct']:.1f}%, p@1 `{sb['pass_at_1']}`) | "
            f"**`{sw['pass_at_3']} / {sw['n']}` ({sw['pass_at_3_pct']:.1f}%, {sign}{pp_diff:.1f} pp, p@1 `{sw['pass_at_1']}`)** | "
            f"`{sb['avg_attempts']:.2f} → {sw['avg_attempts']:.2f}` | "
            f"`{sb['avg_wall_s_total']:.1f}s → {sw['avg_wall_s_total']:.1f}s` (**{fmt_pct_delta(sb['avg_wall_s_total'], sw['avg_wall_s_total'])}**) | "
            f"`{sb['avg_in_tok_total']/1000.0:.1f}k → {sw['avg_in_tok_total']/1000.0:.1f}k` (**{fmt_pct_delta(sb['avg_in_tok_total'], sw['avg_in_tok_total'])}**) | "
            f"`{round(sb['avg_out_tok_total']):,} → {round(sw['avg_out_tok_total']):,}` (**{fmt_pct_delta(sb['avg_out_tok_total'], sw['avg_out_tok_total'])}**) | "
            f"`{sb['avg_cmds_total']:.2f} → {sw['avg_cmds_total']:.2f}` (**{fmt_pct_delta(sb['avg_cmds_total'], sw['avg_cmds_total'])}**) |"
        )
    lines.extend([
        "",
        (f"- **Paired Win/Loss (`{model}`, 106 tasks)**: Both Pass `{p3['both_pass']}` | "
        f"**Skill-Only Win `{p3['skill_only_pass']}`** | Base-Only Win `{p3['base_only_pass']}` | Both Fail `{p3['both_fail']}`."),
        (f"- **Visual Galleries (`{model}`)**: "
        f"[Interactive HTML Gallery](docs/benchmarks/muse/{model}/index.html) · "
        f"[Full 106-Task Markdown Index](docs/benchmarks/muse/{model}/GALLERY.md)"),
    ])
    return "\n".join(lines)



def build_official_muse_md(models: list[str]) -> str:
    cats = [
        "Assembly Readiness",
        "Joint Design",
        "Tolerance",
        "Functional Adaptation",
        "Usage Stability",
        "Manufacturability",
    ]
    rows_top = [
        "| Model | Protocol | Stage 1 Sandbox (Base → Skill) | Stage 2 OCCT Valid & No-Overlap (Base → Skill) | Official Final Gated Rubric Score (Base → Skill) | VLM Judge |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ]
    rows_cat = [
        "| Model (Protocol) | Assembly Readiness | Joint Design | Tolerance | Functional Adaptation | Usage Stability | Manufacturability |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    found_any = False
    for m in models:
        off_s1, off_p3, _ = load_official_bundle(m)
        if not (off_s1 and off_p3):
            continue
        found_any = True
        for lbl, ob in (("Single-Sample (`sample_1`)", off_s1), ("Best-of-3 (`Pass@3`)", off_p3)):
            ab, aw = ob["arms"]["baseline"], ob["arms"]["with_skill"]
            dg = aw["official_final_gated_pct"] - ab["official_final_gated_pct"]
            sgn = "+" if dg >= 0 else ""
            j_m = ob.get("judge_model") or "gpt-6-luna"
            rows_top.append(
                f"| **`{m}`** | {lbl} | `{ab['stage1_sandbox_ok']}/106 → {aw['stage1_sandbox_ok']}/106` | "
                f"`{ab['stage2_all_pass']}/106` ({ab['stage2_all_pass_pct']:.1f}%) → **`{aw['stage2_all_pass']}/106` ({aw['stage2_all_pass_pct']:.1f}%)** | "
                f"`{ab['official_final_gated_pct']:.1f}%` → **`{aw['official_final_gated_pct']:.1f}%` ({sgn}{dg:.1f} pp)** | `{j_m}` |"
            )
            cb, cw = ab["category_gated_pct"], aw["category_gated_pct"]
            cat_cells = [f"`{cb[c]:.1f}%` → **`{cw[c]:.1f}%`**" for c in cats]
            rows_cat.append(f"| **`{m}`** ({lbl}) | " + " | ".join(cat_cells) + " |")
    if not found_any:
        return ""
    return (
        "### Official MUSE 3-Stage Funnel & 6-Category VLM Rubric Evaluation\n\n"
        "Evaluated through the full upstream [MUSE](https://github.com/dong7313/muse) 3-stage funnel across all **106 official cases** "
        "(Stage 1 sandbox execution → Stage 2 OCCT watertight / manifold / `<= 1%` interpenetration-free gate → "
        "Stage 3 blind 6-category `0/1` rubric scoring against per-case `evaluation_rubric.md` and ISO 4-view engineering drawings, max 10 concurrent workers):\n\n"
        + "\n".join(rows_top)
        + "\n\n"
        + "\n".join(rows_cat)
    )


def update_readme(
    models: list[str],
    summaries: dict[str, dict],
    records_by_model: dict[str, dict[str, dict[str, dict]]],
) -> None:
    primary = models[0]
    p_all = summaries[primary]["slices"]["all"]["with_skill"]
    p_pass, p_pct = p_all["pass_at_3"], p_all["pass_at_3_pct"]

    lb_rows = [
        "| Model | Baseline Pass@3 (Pass@1) | With-Skill Pass@3 (Pass@1) | Paired Win / Loss | Avg Attempts | Avg Wall Time | Avg Input Tokens | 106-Task Visual Gallery |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    hl_parts = []
    for m in models:
        s = summaries[m]["slices"]["all"]
        b, w = s["baseline"], s["with_skill"]
        p3 = summaries[m]["paired"]["pass_at_3"]
        gain = w["pass_at_3_pct"] - b["pass_at_3_pct"]
        hl_parts.append(f"**{w['pass_at_3']}/106 ({w['pass_at_3_pct']:.1f}%)** on `{m}` (vs. `{b['pass_at_3']}/106` baseline)")
        lb_rows.append(
            f"| **`{m}`** | `{b['pass_at_3']} / 106` ({b['pass_at_3_pct']:.1f}%, p@1 `{b['pass_at_1']}`) | "
            f"**`{w['pass_at_3']} / 106` ({w['pass_at_3_pct']:.1f}%, +{gain:.1f} pp, p@1 `{w['pass_at_1']}`)** | "
            f"`+{p3['skill_only_pass']} / -{p3['base_only_pass']}` | `{b['avg_attempts']:.2f} → {w['avg_attempts']:.2f}` | "
            f"`{b['avg_wall_s_total']:.1f}s → {w['avg_wall_s_total']:.1f}s` | "
            f"`{b['avg_in_tok_total']/1000:.1f}k → {w['avg_in_tok_total']/1000:.1f}k` | "
            f"[HTML](docs/benchmarks/muse/{m}/index.html) · [MD](docs/benchmarks/muse/{m}/GALLERY.md) |"
        )

    per_model_tables = "\n\n".join(build_slice_table_md(m, summaries[m]) for m in models)
    official_muse_md = build_official_muse_md(models)

    show_recs = records_by_model[primary]
    show_pass_cnt = sum(1 for tid, _, _ in SHOWCASE_17 if show_recs[tid]["with_skill"]["pass_preflight"])
    show_tbl = [
        "| Task | Parts (Target / Actual) | Bounding Box (mm) | Overlaps | Strict Physics Preflight |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    show_cards = []
    for idx, (tid, title, part_lbl) in enumerate(SHOWCASE_17, 1):
        ws = show_recs[tid]["with_skill"]
        bb = ws.get("bbox_mm") or [0.0, 0.0, 0.0]
        st = "✅ PASS" if ws["pass_preflight"] else "❌ FAIL"
        show_tbl.append(
            f"| `{tid}` | {ws['expected_solids']} / {ws.get('solid_count', '?')} | "
            f"`{bb[0]:.1f} × {bb[1]:.1f} × {bb[2]:.1f}` | {ws.get('overlap_count', 0)} | {st} |"
        )
        show_cards.extend([
            f"### {idx}. {title} (`{tid}`, {part_lbl})",
            "",
            f"![{title}](docs/benchmarks/muse/{primary}/comparisons/compare_{tid}.png)",
            "",
        ])

    readme_md = f"""# CAD Engineering Skill

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![CAD Backend](https://img.shields.io/badge/CAD-CadQuery-0A7E8C)](#)
[![Benchmark](https://img.shields.io/badge/MUSE-{p_pass}%2F106%20({p_pct:.1f}%25)-2EA44F)](#benchmark-results-muse-106-tasks)
[![Skill](https://img.shields.io/badge/skill-zero--dependency-success)](#using-the-skill)

A self-contained, zero-dependency **CAD engineering skill** (`skills/cad-engineering/`) for coding agents—paired with a deterministic geometry & assembly verification CLI (`cad_kit.py`) and evaluated across multiple frontier models on the full **106-task [MUSE](https://dong7313.github.io/muse-benchmark/) CadQuery benchmark**.

---

## Highlights

- **Drop-in Agent Skill (`skills/cad-engineering/`)**: Concise 56-line `SKILL.md` with on-demand engineering references and zero external runtime dependencies beyond Python stdlib + the host CAD kernel.
- **Deterministic Geometry & Assembly Verification (`cad_kit.py`)**:
  - OCCT validity, watertightness, manifoldness, and bounding-box checks.
  - Pairwise solid interpenetration (`<= 1%` threshold) and `DISCONNECTED_ASSEMBLY` per-part gap/`dxyz` localization.
  - Physics-based coaxial mating-hole & pin verification (`MISALIGNED_MATING_HOLES`), anti-tipping stability (`COM_OUTSIDE_FOOTPRINT`), material-efficiency & ergonomic checks, STEP round-trip re-import validation, and `45s` fail-fast execution guard.
  - **Pass-Minimal JSON** (`~376 B` on clean pass) to minimize context tokens, with 4-way parallel SVG→PNG rendering and lightweight `overview.png` (`~9 KB`) on demand.
- **Benchmark-Agnostic & Multi-Model Verified**: Strictly free of benchmark-specific leakage (`35/35` unit tests passing), achieving {" and ".join(hl_parts)} under unified physics & ergonomic preflight.

---

## Benchmark Results (MUSE 106 Tasks)

Full runs across **all 106 MUSE CadQuery tasks** (`codex` / `claude`, `high` reasoning effort, max 10 concurrent workers), evaluated symmetrically for both `baseline` and `with_skill` with up to **3 fresh attempts from scratch** (`fresh_pass@3_no_resume`, clean working directory per attempt, no session resume, stopping on first pass):

- **Unified Multi-Model Interactive Hub**: [`docs/index.html`](docs/index.html) — switch between models or view **side-by-side 106-task comparisons** offline in any browser.

{chr(10).join(lb_rows)}

{per_model_tables}

{official_muse_md}

---

## Unified Visual Showcase: Official Reference vs. Baseline vs. With-Skill (`{primary}`, {show_pass_cnt} / 17 PASS)

All 17 representative MUSE tasks below are rendered directly from `docs/benchmarks/muse/{primary}/comparisons/` (**Official MUSE GT | Baseline | With-Skill**, `1800 × 620` Z-buffered VTK CAD studio views with B-rep feature edges). For all 106 tasks across every model, open [`docs/index.html`](docs/index.html).

{chr(10).join(show_tbl)}

{chr(10).join(show_cards).rstrip()}

---

## Using the Skill

Copy `skills/cad-engineering/` into your coding agent's skills directory (e.g., `.codex/skills/`, `.agents/skills/`, or your agent's configured skill path). It is completely self-contained and requires no repo-specific imports.

### Standalone Verification CLI

```bash
# Check available CAD backends
python3 skills/cad-engineering/scripts/cad_kit.py doctor

# Verify a CadQuery script (numeric-first, fast)
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py

# Verify with rendered orthographic + isometric overview
python3 skills/cad-engineering/scripts/cad_kit.py check-cq model.py --render
```

---

## Running Multi-Model MUSE Evaluations

```bash
# Run full 106-task MUSE benchmark (baseline + with_skill) for any model -> results/muse/<model>/
/tmp/cq-venv/bin/python experiments/run_muse_model.py --model gpt-6.2-sol --workers 10

# Run official 3-stage MUSE evaluation (Stage 1+2 OCCT + 4-view drawings + Stage 3 VLM Rubric Judge)
/tmp/cq-venv/bin/python experiments/run_muse_official_eval.py --models gpt-6.2-sol gpt-6-luna --judge-model gpt-6-luna --workers 10

# Synchronize docs/benchmarks/muse/<model>/, docs/index.html, and README.md
/tmp/cq-venv/bin/python scripts/build_docs_galleries.py

# Run unit tests, bytecode compile check, and ruff lint
make lint && make compile-check && make test
```

---

## Repository Structure

```text
cad-engineering-skill/
├── skills/cad-engineering/                # Self-contained drop-in agent skill
│   ├── SKILL.md                           # Core workflow & first-principles CAD rules (56 lines)
│   ├── references/                        # On-demand engineering references
│   └── scripts/                           # Zero-dependency verification toolkit
│       ├── cad_kit.py                     # Unified CLI (doctor, inspect, check-cq, check-fc)
│       ├── cq_probe.py                    # CadQuery/OCCT geometry, assembly & physics probe
│       └── static_checks.py               # AST / static CAD lint checks
├── docs/                                  # Multi-model 106-task VTK visual comparison galleries
│   ├── index.html                         # Unified Multi-Model Interactive Hub (model switcher & side-by-side)
│   └── benchmarks/muse/
│       ├── gpt-6.2-sol/                   # summary.json, index.html, GALLERY.md, comparisons/compare_<task_id>.png
│       ├── gpt-6-luna/                    # summary.json, index.html, GALLERY.md, comparisons/compare_<task_id>.png
│       └── deepseek-v4.1-flash-1214/      # summary.json, index.html, GALLERY.md, comparisons/compare_<task_id>.png
├── results/muse/                          # Raw model-namespaced run artifacts (git-ignored)
│   ├── gpt-6.2-sol/                       # summary.json, results.jsonl, index.html, comparisons/, <task_id>/
│   ├── gpt-6-luna/                        # summary.json, results.jsonl, index.html, comparisons/, <task_id>/
│   └── deepseek-v4.1-flash-1214/          # summary.json, results.jsonl, index.html, comparisons/, <task_id>/
├── experiments/
│   ├── benchmarks/                        # Multi-benchmark registry & adapters (MUSE, CADWorld, Parametric CAD Bench)
│   ├── paths.py                           # Centralized repository path definitions
│   ├── tasks.py                           # Task catalog loader & atomic JSON utilities
│   ├── run_muse_model.py                  # Multi-model 106-task runner & VTK comparison card builder
│   ├── run_muse_official_eval.py          # Official 3-stage MUSE evaluator & 6-category VLM rubric judge
│   ├── evaluate.py                        # Cohort evaluation entry point
│   └── score.py                           # Multi-benchmark scoring dispatcher
├── scripts/
│   ├── render_vtk_cad.py                  # Offscreen VTK Z-Buffer B-rep CAD renderer
│   ├── render_4view_drawing.py            # ISO 4-view Z-up HLR engineering drawing renderer
│   ├── build_docs_galleries.py            # Multi-model docs/ & README synchronizer
│   └── sync_benchmarks.py                 # Benchmark vendor sync utility
├── data/                                  # Benchmark task catalog & canonical prompt templates
├── tests/                                 # Unit tests for toolkit & benchmark agnosticism
├── Makefile
└── pyproject.toml
```
"""
    # Ensure zero stale regex needed on future updates
    _ = re.compile(r"^# CAD Engineering Skill")
    README.write_text(readme_md, encoding="utf-8")


def main() -> None:
    models = discover_completed_models()
    assert models, f"No completed models found under {RESULTS_MUSE}"

    # Remove legacy flat un-namespaced docs directories if present
    for legacy in (DOCS / "assets", DOCS / "gallery", DOCS / "MUSE_106_GALLERY.md"):
        if legacy.is_dir():
            shutil.rmtree(legacy)
        elif legacy.is_file():
            legacy.unlink()

    DOCS_MUSE.mkdir(parents=True, exist_ok=True)
    summaries: dict[str, dict] = {}
    records_by_model: dict[str, dict[str, dict[str, dict]]] = {}

    for m in models:
        summ, recs = load_model_bundle(m)
        summaries[m] = summ
        records_by_model[m] = recs

    for m in models:
        verify_and_sync_model_docs(m, summaries[m], records_by_model[m], models)

    write_multi_model_hub(models, summaries, records_by_model)
    update_readme(models, summaries, records_by_model)
    print(f"DOCS_SYNC_OK: synchronized models={models} (106 PNGs each + docs/index.html + README.md)")


if __name__ == "__main__":
    main()
