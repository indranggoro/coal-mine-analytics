"""
run_analysis.py
Executes all SQL analytical queries against the mine database and
produces a full visual report (PNG charts + PDF summary).

Run:  python run_analysis.py
Output: reports/
"""

import sqlite3, os, textwrap
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch
import warnings
warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE   = os.path.dirname(os.path.abspath(__file__))
DB     = os.path.join(BASE, "data",    "mine_analytics.db")
QFILE  = os.path.join(BASE, "queries", "analysis.sql")
OUTDIR = os.path.join(BASE, "reports")
os.makedirs(OUTDIR, exist_ok=True)

# ── Palette ────────────────────────────────────────────────────────────────────
DARK_BG  = "#0f1923"
MID_BG   = "#1c2b38"
CARD_BG  = "#243447"
COAL     = "#4ea8de"      # cool blue  → coal / actual
PLAN     = "#f4a261"      # amber      → plan / target
GOOD     = "#52b788"      # green
WARN     = "#ffd166"      # yellow
DANGER   = "#ef476f"      # red
GRID     = "#2e4057"
TEXT     = "#dde3ea"
SUBTEXT  = "#8899aa"

plt.rcParams.update({
    "figure.facecolor":  DARK_BG,
    "axes.facecolor":    MID_BG,
    "axes.edgecolor":    GRID,
    "axes.labelcolor":   TEXT,
    "xtick.color":       SUBTEXT,
    "ytick.color":       SUBTEXT,
    "text.color":        TEXT,
    "grid.color":        GRID,
    "grid.linewidth":    0.6,
    "font.family":       "DejaVu Sans",
    "font.size":         9,
})

def q(conn, sql):
    return pd.read_sql_query(sql, conn)

def savefig(name):
    path = os.path.join(OUTDIR, f"{name}.png")
    plt.savefig(path, dpi=150, bbox_inches="tight", facecolor=DARK_BG)
    plt.close()
    print(f"  ✓ saved {name}.png")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 1 — Monthly Production vs Plan + Variance %
# ═══════════════════════════════════════════════════════════════════════════════
def chart_production_variance(conn):
    df = q(conn, """
        WITH monthly_actual AS (
            SELECT CAST(strftime('%m', date) AS INTEGER) AS month,
                   ROUND(SUM(actual_bcm), 0) AS actual_bcm
            FROM production WHERE material_type='Coal'
            GROUP BY CAST(strftime('%m', date) AS INTEGER)
        )
        SELECT mp.month,
               SUM(mp.planned_bcm)  AS plan_bcm,
               a.actual_bcm,
               ROUND((a.actual_bcm - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) * 100, 2) AS var_pct
        FROM monthly_plan mp
        JOIN monthly_actual a ON a.month = mp.month
        WHERE mp.material_type = 'Coal'
        GROUP BY mp.month ORDER BY mp.month
    """)

    months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    x = list(range(12))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 7),
                                    gridspec_kw={"height_ratios": [3, 1]},
                                    facecolor=DARK_BG)
    fig.suptitle("Monthly Coal Production vs Plan  ·  FY 2024",
                 fontsize=14, fontweight="bold", color=TEXT, y=1.01)

    # Top — plan vs actual bars
    w = 0.38
    ax1.bar([i - w/2 for i in x], df["plan_bcm"],   width=w, color=PLAN, alpha=0.85, label="Plan (Tonnes)")
    ax1.bar([i + w/2 for i in x], df["actual_bcm"], width=w, color=COAL, alpha=0.85, label="Actual (Tonnes)")
    ax1.set_xticks(x); ax1.set_xticklabels(months)
    ax1.set_ylabel("Coal Production (Tonnes)")
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    ax1.legend(framealpha=0.3, facecolor=MID_BG)
    ax1.grid(axis="y", linestyle="--"); ax1.set_axisbelow(True)

    # Bottom — variance % green/red
    var_colors = [GOOD if v >= 0 else DANGER for v in df["var_pct"]]
    ax2.bar(x, df["var_pct"], color=var_colors, alpha=0.88, width=0.65, zorder=3)
    ax2.axhline(0,  color=TEXT, linewidth=1.0, linestyle="-")
    ax2.axhline(-5, color=WARN, linewidth=0.8, linestyle=":", label="−5% threshold")
    for xi, val in zip(x, df["var_pct"]):
        offset = 0.4 if val >= 0 else -0.4
        va = "bottom" if val >= 0 else "top"
        ax2.text(xi, val + offset, f"{val:+.1f}%",
                 ha="center", va=va, fontsize=7, color=TEXT, fontweight="bold")
    ax2.set_xticks(x); ax2.set_xticklabels(months)
    ax2.set_ylabel("Variance (%)")
    ax2.legend(framealpha=0.3, facecolor=MID_BG, fontsize=7)
    ax2.grid(axis="y", linestyle="--"); ax2.set_axisbelow(True)

    plt.tight_layout()
    savefig("01_production_variance")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 2 — Pit-level Achievement + Seasonal Impact (side by side)
# ═══════════════════════════════════════════════════════════════════════════════
def chart_pit_and_season(conn):
    df = q(conn, """
        WITH monthly_actual AS (
            SELECT pit,
                   CAST(strftime('%m', date) AS INTEGER) AS month,
                   SUM(actual_bcm) AS actual
            FROM production WHERE material_type='Coal'
            GROUP BY pit, CAST(strftime('%m', date) AS INTEGER)
        )
        SELECT a.pit,
               CASE WHEN a.month IN (11,12,1,2,3) THEN 'Wet Season\n(Nov–Mar)'
                    ELSE 'Dry Season\n(Apr–Oct)' END AS season,
               ROUND(SUM(mp.planned_bcm), 0)  AS plan,
               ROUND(SUM(a.actual), 0)         AS actual,
               ROUND((SUM(a.actual) - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) * 100, 2) AS var_pct
        FROM monthly_actual a
        JOIN monthly_plan mp ON mp.pit=a.pit AND mp.month=a.month AND mp.material_type='Coal'
        GROUP BY a.pit, season
        ORDER BY a.pit, season
    """)

    pits       = ["North_Pit", "South_Pit", "East_Pit"]
    pit_labels = {"North_Pit": "North Pit", "South_Pit": "South Pit", "East_Pit": "East Pit"}

    fig, axes = plt.subplots(1, 3, figsize=(13, 5), facecolor=DARK_BG)
    fig.suptitle("Coal Production Variance by Pit — Dry vs Wet Season  ·  FY 2024",
                 fontsize=13, fontweight="bold", color=TEXT)

    for ax, pit in zip(axes, pits):
        sub  = df[df["pit"] == pit].sort_values("season")
        vals = list(sub["var_pct"])
        seas = list(sub["season"])
        cols = [GOOD if v >= 0 else DANGER for v in vals]

        bars = ax.bar(range(len(vals)), vals, color=cols, alpha=0.88, width=0.45, zorder=3)

        # Value label on each bar
        for xi, val in zip(range(len(vals)), vals):
            offset = 0.15 if val >= 0 else -0.15
            va = "bottom" if val >= 0 else "top"
            ax.text(xi, val + offset, f"{val:+.1f}%",
                    ha="center", va=va, fontsize=10, color=TEXT, fontweight="bold")

        ax.axhline(0,  color=TEXT, linewidth=1.0, linestyle="-")
        ax.axhline(-5, color=WARN, linewidth=0.8, linestyle=":", alpha=0.8)

        ax.set_title(pit_labels[pit], color=TEXT, fontsize=10, fontweight="bold")
        ax.set_xticks(range(len(seas))); ax.set_xticklabels(seas, fontsize=8.5)
        ax.set_ylabel("Variance vs Plan (%)" if pit == "North_Pit" else "")

        # Dynamic Y with padding
        ymax = max(abs(v) for v in vals) + 3
        ax.set_ylim(-ymax, ymax)
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        ax.set_axisbelow(True)

        # Achievement annotation below each bar
        for xi, (_, row) in enumerate(sub.iterrows()):
            ax.text(xi, -ymax + 0.3,
                    f"Achievement:\n{row['achievement_pct'] if 'achievement_pct' in row else 100+row['var_pct']:.1f}%",
                    ha="center", va="bottom", fontsize=7.5, color=SUBTEXT)

    plt.tight_layout()
    savefig("02_pit_and_season")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 3 — Fleet Availability & Idle Time
# ═══════════════════════════════════════════════════════════════════════════════
def chart_fleet(conn):
    df = q(conn, """
        SELECT equipment_type,
               -- Target operating % = MOHH × PA_target × UA_target
               -- Excavator: 24 × 83% × 62% = 12.35h = 51.5%
               -- Truck:     24 × 80% × 62% = 11.90h = 49.6%
               -- Dozer:     24 × 85% × 62% = 12.65h = 52.7%
               -- Grader:    24 × 88% × 62% = 13.10h = 54.6%
               ROUND(AVG(operating_hours / planned_hours * 100), 2)                         AS operating_pct,
               ROUND(AVG((rs_delay_hours + other_delay_hours) / planned_hours * 100), 2)    AS delay_idle_pct,
               ROUND(AVG(breakdown_hours / planned_hours * 100), 2)                         AS bd_maint_pct,
               ROUND(AVG(pa_actual * 100), 2)                                               AS pa_avg_pct,
               ROUND(AVG(ua_actual * 100), 2)                                               AS ua_avg_pct
        FROM equipment_log
        GROUP BY equipment_type ORDER BY operating_pct
    """)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), facecolor=DARK_BG)
    fig.suptitle("Fleet Physical Availability (PA) & Time Utilisation  ·  FY 2024",
                 fontsize=14, fontweight="bold", color=TEXT)

    # Target operating % = MOHH × PA_target × UA_target (62%)
    MOHH = 24.0
    UA_TGT = 0.62
    OP_TARGETS = {
        "Excavator": round(MOHH * 0.83 * UA_TGT / MOHH * 100, 1),  # 51.5%
        "Truck":     round(MOHH * 0.80 * UA_TGT / MOHH * 100, 1),  # 49.6%
        "Dozer":     round(MOHH * 0.85 * UA_TGT / MOHH * 100, 1),  # 52.7%
        "Grader":    round(MOHH * 0.88 * UA_TGT / MOHH * 100, 1),  # 54.6%
    }
    PA_TARGETS = {"Excavator": 83, "Truck": 80, "Dozer": 85, "Grader": 88}

    cats = list(df["equipment_type"])
    x    = range(len(cats))
    w    = 0.22

    # Stacked bar: operating (biru) + delay/idle (kuning) + BD/maint (merah) = 100%
    ax1.bar(list(x), df["operating_pct"],   width=0.5, color=COAL,   alpha=0.85, label="Operating %")
    ax1.bar(list(x), df["delay_idle_pct"],  width=0.5, color=WARN,   alpha=0.85,
            bottom=df["operating_pct"], label="Delay + R/S (→ UA)")
    ax1.bar(list(x), df["bd_maint_pct"],    width=0.5, color=DANGER, alpha=0.85,
            bottom=df["operating_pct"] + df["delay_idle_pct"], label="BD / Maintenance (→ PA)")

    # Target operating % line per equipment
    for i, eq_type in enumerate(cats):
        tgt = OP_TARGETS.get(eq_type, 50)
        ax1.plot([i - 0.3, i + 0.3], [tgt, tgt],
                 color=GOOD, linewidth=2.2, linestyle="--", zorder=5,
                 label="Target Operating %" if i == 0 else "")

    # Annotate actual PA & UA on each bar
    for i, row in df.iterrows():
        ax1.text(i, 101, f"PA {row['pa_avg_pct']:.1f}%\nUA {row['ua_avg_pct']:.1f}%",
                 ha="center", fontsize=7, color=SUBTEXT)

    ax1.set_xticks(list(x)); ax1.set_xticklabels(cats)
    ax1.set_ylim(0, 115)
    ax1.set_ylabel("% of MOHH (24 jam)")
    ax1.set_title("Time Distribution per Equipment  (100% = MOHH)\nTarget garis hijau = MOHH × PA_target × UA_target",
                  color=TEXT, fontsize=9)
    ax1.legend(framealpha=0.3, facecolor=MID_BG, fontsize=8)
    ax1.grid(axis="y", linestyle="--"); ax1.set_axisbelow(True)

    ex_df = q(conn, """
        SELECT equipment_id,
               ROUND(AVG(pa_actual * 100), 2)  AS pa_pct,
               ROUND(AVG(ua_actual * 100), 2)  AS ua_pct,
               ROUND(AVG(operating_hours / planned_hours * 100), 2) AS operating_pct,
               ROUND(AVG(rs_delay_hours), 2)   AS avg_rs_hrs
        FROM equipment_log WHERE equipment_type='Excavator'
        GROUP BY equipment_id ORDER BY pa_pct
    """)
    bar_colors = [GOOD if v >= 90 else WARN if v >= 85 else DANGER for v in ex_df["pa_pct"]]
    bars2 = ax2.barh(ex_df["equipment_id"], ex_df["pa_pct"], color=bar_colors, alpha=0.85, height=0.5)
    ax2.axvline(83, color=GOOD, linewidth=1.5, linestyle="--", label="PA Target 83%")
    for idx, row in ex_df.iterrows():
        ax2.text(row["pa_pct"] + 0.3,
                 list(ex_df["equipment_id"]).index(row["equipment_id"]),
                 f'PA {row["pa_pct"]:.1f}%  |  UA {row["ua_pct"]:.1f}%',
                 va="center", color=TEXT, fontsize=7.5)
    ax2.set_xlabel("Physical Availability / PA (%)")
    ax2.set_title("Excavator PA Ranking  (Target: ≥ 83%)", color=TEXT, fontsize=10)
    ax2.legend(framealpha=0.3, facecolor=MID_BG)
    ax2.grid(axis="x", linestyle="--")
    ax2.set_xlim(0, 105)

    plt.tight_layout()
    savefig("03_fleet_availability")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 4 — Haul Cycle Breakdown by Route
# ═══════════════════════════════════════════════════════════════════════════════
def chart_haul_cycles(conn):
    df = q(conn, """
        SELECT origin_pit || ' → ' || destination AS route,
               ROUND(AVG(queue_time_min),2)              AS queue,
               ROUND(AVG(load_time_min),2)               AS load,
               ROUND(AVG(travel_time_loaded_min),2)      AS travel_loaded,
               ROUND(AVG(travel_time_unloaded_min),2)    AS travel_empty,
               ROUND(AVG(spot_dump_time_min),2)          AS spot_dump,
               ROUND(AVG(total_cycle_time_min),2)        AS total_cycle
        FROM haul_cycles
        GROUP BY route ORDER BY total_cycle DESC
    """)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), facecolor=DARK_BG)
    fig.suptitle("Haul Cycle Time Analysis by Route  ·  FY 2024",
                 fontsize=14, fontweight="bold", color=TEXT)

    # Stacked bar
    components = ["queue", "load", "travel_loaded", "travel_empty", "spot_dump"]
    comp_labels = ["Queue", "Load", "Travel (Loaded)", "Travel (Empty)", "Spot/Dump"]
    comp_colors = [DANGER, WARN, COAL, GOOD, "#a8dadc"]

    bottom = [0] * len(df)
    for col, label, color in zip(components, comp_labels, comp_colors):
        ax1.barh(df["route"], df[col], left=bottom, color=color, alpha=0.85, label=label, height=0.55)
        bottom = [b + v for b, v in zip(bottom, df[col])]

    ax1.set_xlabel("Minutes")
    ax1.set_title("Cycle Time Breakdown (Stacked)", color=TEXT, fontsize=10)
    ax1.legend(framealpha=0.3, facecolor=MID_BG, loc="lower right")
    ax1.grid(axis="x", linestyle="--"); ax1.set_axisbelow(True)

    # Wet vs Dry — properly grouped by pit, x-axis = pit, two bars (wet/dry) per pit
    sea_df = q(conn, """
        SELECT
            origin_pit,
            CASE WHEN CAST(strftime('%m',date) AS INTEGER) IN (11,12,1,2,3)
                 THEN 'Wet' ELSE 'Dry' END AS season,
            ROUND(AVG(total_cycle_time_min),2) AS avg_cycle
        FROM haul_cycles
        GROUP BY origin_pit, season
        ORDER BY origin_pit, season
    """)

    pit_colors  = {"North_Pit": COAL, "South_Pit": GOOD, "East_Pit": PLAN}
    pits        = sea_df["origin_pit"].unique()
    x_pos       = list(range(len(pits)))
    bar_w       = 0.35

    for j, (season, hatch, alpha) in enumerate([("Wet", "//", 0.95), ("Dry", "", 0.65)]):
        sub = sea_df[sea_df["season"] == season].set_index("origin_pit")
        vals   = [sub.loc[p, "avg_cycle"] if p in sub.index else 0 for p in pits]
        colors = [pit_colors[p] for p in pits]
        offset = (j - 0.5) * bar_w
        bars   = ax2.bar([xi + offset for xi in x_pos], vals,
                         width=bar_w, color=colors, alpha=alpha,
                         hatch=hatch, edgecolor=DARK_BG, linewidth=0.5,
                         label=f"{season} Season")
        for xi, val in zip(x_pos, vals):
            if val > 0:
                ax2.text(xi + offset, val + 0.2, f"{val:.1f}", ha="center",
                         fontsize=7.5, color=TEXT)

    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(pits, fontsize=9)
    ax2.set_ylabel("Avg Cycle Time (min)")
    ax2.set_title("Cycle Time per Pit: Wet vs Dry Season\n(Wet = hatched bars, higher = worse)",
                  color=TEXT, fontsize=9)
    ax2.grid(axis="y", linestyle="--"); ax2.set_axisbelow(True)

    from matplotlib.patches import Patch
    legend_seasons = [
        Patch(facecolor="white", alpha=0.9, hatch="//", edgecolor="grey", label="Wet Season"),
        Patch(facecolor="white", alpha=0.6, edgecolor="grey", label="Dry Season"),
    ]
    legend_pits = [Patch(facecolor=c, label=p, alpha=0.85)
                   for p, c in pit_colors.items()]
    ax2.legend(handles=legend_seasons + legend_pits,
               framealpha=0.3, facecolor=MID_BG, fontsize=8)

    plt.tight_layout()
    savefig("04_haul_cycles")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 5 — Executive KPI Dashboard
# ═══════════════════════════════════════════════════════════════════════════════
def chart_kpi_dashboard(conn):
    kpis = q(conn, """
        SELECT 'Coal Production Achievement' AS kpi,
               ROUND(SUM(CASE WHEN material_type='Coal' THEN actual_bcm ELSE 0 END)/
               NULLIF(SUM(CASE WHEN material_type='Coal' THEN plan_bcm ELSE 0 END),0)*100,2) AS value,
               95 AS target_val, '≥ 95%' AS target_label
        FROM production
        UNION ALL
        SELECT 'Overburden Achievement',
               ROUND(SUM(CASE WHEN material_type='Overburden' THEN actual_bcm ELSE 0 END)/
               NULLIF(SUM(CASE WHEN material_type='Overburden' THEN plan_bcm ELSE 0 END),0)*100,2),
               95, '≥ 95%'
        FROM production
        UNION ALL
        SELECT 'Excavator Availability %',
               ROUND(AVG(operating_hours/NULLIF(planned_hours,0))*100,2), 82, '≥ 82%'
        FROM equipment_log WHERE equipment_type='Excavator'
        UNION ALL
        SELECT 'Truck Availability %',
               ROUND(AVG(operating_hours/NULLIF(planned_hours,0))*100,2), 78, '≥ 78%'
        FROM equipment_log WHERE equipment_type='Truck'
        UNION ALL
        SELECT 'Avg Coal CV (kcal/kg)',
               ROUND(AVG(coal_quality_cv),0), 5000, '≥ 5000 kcal/kg'
        FROM production WHERE material_type='Coal' AND coal_quality_cv IS NOT NULL
        UNION ALL
        SELECT 'Avg Haul Cycle (min)',
               ROUND(AVG(total_cycle_time_min),2), NULL, '≤ 22 min'
        FROM haul_cycles
    """)

    fig = plt.figure(figsize=(14, 7), facecolor=DARK_BG)
    fig.suptitle("Executive KPI Dashboard  ·  FY 2024  ·  Open Cut Coal Mine",
                 fontsize=15, fontweight="bold", color=TEXT, y=1.01)

    gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.55, wspace=0.35)

    for idx, (_, row) in enumerate(kpis.iterrows()):
        ax = fig.add_subplot(gs[idx // 3, idx % 3])
        ax.set_facecolor(CARD_BG)
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.axis("off")

        val  = row["value"]
        tgt  = row["target_val"]
        name = row["kpi"]

        # Determine colour based on target
        if name == "Avg Haul Cycle (min)":
            status_color = GOOD if val <= 22 else DANGER
            hit = val <= 22
        elif tgt:
            hit = val >= tgt
            status_color = GOOD if hit else (WARN if val >= tgt * 0.95 else DANGER)
        else:
            status_color = COAL
            hit = True

        # Status dot
        ax.add_patch(plt.Circle((0.08, 0.82), 0.055, color=status_color, zorder=5, transform=ax.transAxes))

        # KPI name
        ax.text(0.18, 0.80, textwrap.fill(name, 22), transform=ax.transAxes,
                fontsize=9, color=SUBTEXT, va="top")

        # Big value
        ax.text(0.5, 0.42, f"{val:,.1f}", transform=ax.transAxes,
                fontsize=26, fontweight="bold", color=status_color, ha="center", va="center")

        # Target label
        ax.text(0.5, 0.12, f"Target: {row['target_label']}", transform=ax.transAxes,
                fontsize=8, color=SUBTEXT, ha="center")

        # Progress bar
        if tgt and name != "Avg Haul Cycle (min)":
            bar_val = min(val / 100, 1.0)
            ax.add_patch(FancyBboxPatch((0.08, 0.06), 0.84, 0.055,
                                        boxstyle="round,pad=0.01",
                                        facecolor=GRID, transform=ax.transAxes, zorder=3))
            ax.add_patch(FancyBboxPatch((0.08, 0.06), 0.84 * bar_val, 0.055,
                                        boxstyle="round,pad=0.01",
                                        facecolor=status_color, alpha=0.7,
                                        transform=ax.transAxes, zorder=4))

    plt.tight_layout()
    savefig("05_kpi_dashboard")


# ═══════════════════════════════════════════════════════════════════════════════
# CHART 6 — Strip Ratio Trend
# ═══════════════════════════════════════════════════════════════════════════════
def chart_strip_ratio(conn):
    df = q(conn, """
        WITH monthly_prod AS (
            SELECT strftime('%Y-%m', date) AS month,
                   material_type,
                   SUM(actual_bcm) AS actual_bcm,
                   SUM(plan_bcm) AS plan_bcm
            FROM production
            GROUP BY month, material_type
        )
        SELECT ob.month,
               ROUND(ob.actual_bcm / NULLIF(co.actual_bcm, 0), 2) AS actual_sr,
               ROUND(ob.plan_bcm   / NULLIF(co.plan_bcm, 0), 2)   AS plan_sr
        FROM monthly_prod ob
        JOIN monthly_prod co ON co.month = ob.month AND co.material_type = 'Coal'
        WHERE ob.material_type = 'Overburden'
        ORDER BY ob.month
    """)

    fig, ax = plt.subplots(figsize=(13, 5), facecolor=DARK_BG)
    fig.suptitle("Strip Ratio Trend — Actual vs Plan  ·  FY 2024",
                 fontsize=14, fontweight="bold", color=TEXT)

    x = range(len(df))
    ax.plot(list(x), df["plan_sr"],   color=PLAN, linewidth=2, linestyle="--",
            marker="o", markersize=5, label="Planned SR")
    ax.plot(list(x), df["actual_sr"], color=COAL, linewidth=2,
            marker="o", markersize=5, label="Actual SR")
    ax.fill_between(list(x), df["plan_sr"], df["actual_sr"],
                    where=df["actual_sr"] > df["plan_sr"],
                    alpha=0.15, color=DANGER, label="Worse than plan")
    ax.fill_between(list(x), df["plan_sr"], df["actual_sr"],
                    where=df["actual_sr"] <= df["plan_sr"],
                    alpha=0.15, color=GOOD, label="Better than plan")

    ax.set_xticks(list(x))
    ax.set_xticklabels(df["month"], rotation=45, ha="right")
    ax.set_ylabel("Strip Ratio (BCM OB : BCM Coal)")
    ax.legend(framealpha=0.3, facecolor=MID_BG)
    ax.grid(linestyle="--"); ax.set_axisbelow(True)

    plt.tight_layout()
    savefig("06_strip_ratio")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    conn = sqlite3.connect(DB)
    print("Running analysis & generating charts...")
    chart_production_variance(conn)
    chart_pit_and_season(conn)
    chart_fleet(conn)
    chart_haul_cycles(conn)
    chart_kpi_dashboard(conn)
    chart_strip_ratio(conn)
    conn.close()
    print(f"\nAll charts saved to: {OUTDIR}/")

if __name__ == "__main__":
    main()
