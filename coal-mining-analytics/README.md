# ⛏️ Coal Mine Production Analytics
### SQL-Driven Operational Intelligence for Open-Cut Mining

![KPI Dashboard](reports/05_kpi_dashboard.png)

---

## About This Project

This project demonstrates how **SQL-based data analytics** can be applied to real-world mining operations to improve decision-making, reduce production losses, and optimise fleet performance.

The dataset simulates a full year (FY 2024) of operations at a KPC-scale open-cut coal mine in Kalimantan, Indonesia — covering three active pits, a mixed truck-excavator-dozer-grader fleet, and ~77,000 haul cycle records. All data is synthetic but calibrated to realistic operational parameters based on 4 years of field experience.

> **Data integrity note:** All data is synthetic — generated and calibrated using operational knowledge from field experience (PA benchmarks, seasonal R/S distribution, MOHH, fleet parameters). No proprietary or confidential data from any employer has been used.

> **Background:** I worked as a Mine Plan Engineer at PT. Pamapersada Nusantara (PAMA), site KPC, from 2022–2025. In that role I built KPI dashboards, performed variance analysis, and optimised production schedules. This project rebuilds that analytical workflow in SQL to make it reproducible, scalable, and shareable.

---

## Key Questions Answered

| # | Business Question | SQL Technique Used |
|---|-------------------|--------------------|
| 1 | Are we meeting monthly coal production targets? | CTE, aggregation, variance calculation |
| 2 | Which months underperform — and by how much? | Conditional aggregation, CASE |
| 3 | Is the shortfall consistent across all pits? | Per-pit seasonal breakdown, JOIN |
| 4 | Which equipment fleet is dragging down performance? | GROUP BY, ratio calculation |
| 5 | Is poor road maintenance causing longer haul cycles? | Cross-table correlation, road condition index |
| 6 | Which haul route has the longest cycle time? | Multi-column AVG, route breakdown |
| 7 | How much does wet season add to cycle time? | Seasonal filter, comparative aggregation |
| 8 | Is the strip ratio drifting from plan? | CTE pivot, month-on-month trend |
| 9 | What is the executive KPI summary? | UNION ALL scorecard query |

---

## Results & Business Insights

### 1 — Monthly Production Variance

![Production vs Plan](reports/01_production_variance.png)

**Finding:** Coal production falls short of plan **every month except December** (+4.1%), which is the only month that exceeds target. The worst months are August (−10.7%), July (−9.1%), September (−8.9%), and June (−8.2%) — all concentrated in the mid-year dry season window when plan targets are at their highest (360k–380k tonnes/month).

**Root cause:** The annual mine plan sets its most aggressive targets in June–August, but actual fleet productivity in those months cannot match the plan ambition — compounded by degraded haul road conditions from poor Dozer and Grader PA (see Section 3).

**Recommendation:** Reduce mid-year plan targets by 8–10% to reflect realistic fleet capability, or schedule major Dozer/Grader maintenance in Q1 so road condition is at its best entering the high-demand Q2–Q3 period.

---

### 2 — Pit Performance by Season

![Pit and Season](reports/02_pit_and_season.png)

**Finding:** All three pits show near-identical shortfall — annual variance is East Pit −5.28%, North Pit −5.26%, South Pit −5.34%. No single pit stands out as underperforming. This rules out pit-specific causes and points to a **site-wide systematic issue**.

**Finding:** Dry season shortfall (−6.0% to −6.5% per pit) is consistently worse than wet season (−3.3% to −4.0%). This is counter-intuitive — wet season is typically associated with lower productivity due to rain and slippery delays. The explanation is that dry season plan targets are set significantly higher (826k tonnes per pit vs 470k for wet season), creating a larger absolute gap to bridge even when daily productivity is similar.

**Finding:** Both seasons miss plan — wet season is not "good", it just misses by less. There is no period in FY 2024 where production is running on target.

**Recommendation:** Review the basis for seasonal plan targets. The current plan does not reflect actual achievable fleet output under current road conditions.

---

### 3 — Fleet Physical Availability (PA) & Road Condition

![Fleet Availability](reports/03_fleet_availability.png)

**Finding:** There is a clear two-tier split in fleet PA performance:
- **Excavators (89.98%) and Trucks (89.0%)** — both well above their respective PA targets. Well maintained.
- **Dozers (76.24%)** — **8.8 percentage points below** their 85% PA target.
- **Graders (74.36%)** — **13.6 percentage points below** their 88% PA target.

**This is the root cause of the haul cycle problem.** Dozers and Graders are the road maintenance fleet. When they are in breakdown, haul roads are not pushed or graded. Road surface degrades — ruts form, soft shoulders develop — and truck drivers reduce speed to protect tyres and avoid safety incidents.

**Finding:** Average road condition index for FY 2024 is **0.769 out of 1.0** — approximately 23% below optimal surface condition. Dozer breakdown hours average **23.76% of MOHH** and Grader breakdown hours **25.64% of MOHH**, compared to only 10.02% for Excavators and 11.01% for Trucks.

**Finding:** R/S (rain and slippery) delay averages **14.7% of MOHH** annually — within the expected 15–17% range for East Kalimantan operations and not the primary driver of cycle time inflation.

**Recommendation:** Prioritise Dozer and Grader scheduled maintenance. Recovering PA to target levels would raise the road condition index to approximately 0.87–0.90, with direct improvement to truck travel speed and haul cycle time across all routes.

---

### 4 — Haul Cycle Analysis

![Haul Cycles](reports/04_haul_cycles.png)

**Finding:** Average haul cycle time is **37.9 minutes** — 72% above the 22-minute design target. The primary driver is **travel time**, not queue or load time. Queue time is consistent at ~3.5 minutes across all routes and shifts, confirming the loader is not the bottleneck.

**Finding by route:**
| Route | Distance | Avg Cycle | Avg Travel Loaded |
|-------|----------|-----------|-------------------|
| East Pit → ROM Pad A | 6.3 km | **50.8 min** | 24.1 min |
| South Pit → Waste Dump 2 | 5.1 km | 43.1 min | 19.5 min |
| North Pit → Waste Dump 1 | 4.5 km | 39.2 min | 17.2 min |
| East Pit → Waste Dump 1 | 3.9 km | 35.3 min | 14.9 min |
| North Pit → ROM Pad A | 3.2 km | 30.9 min | 12.2 min |
| South Pit → ROM Pad B | 2.8 km | **28.3 min** | 10.7 min |

East Pit → ROM Pad A is the most critical route — longest distance combined with degraded road conditions results in travel loaded times that are approximately 35–40% above what a well-maintained road would allow.

**Finding:** Wet season adds approximately **3 minutes per cycle** on average (Dry: 36.7 min vs Wet: 39.7 min). However, the more persistent driver is the year-round road condition degradation from poor Dozer/Grader PA.

**Recommendation:** At ~200 cycles/day, recovering 3–4 minutes per cycle through improved road condition translates to **600–800 minutes of additional truck productivity daily** — equivalent to roughly 1–2 additional truck shifts without adding a single unit.

---

### 5 — Strip Ratio Trend

![Strip Ratio](reports/06_strip_ratio.png)

**Finding:** Strip ratio is highly consistent throughout FY 2024, tracking within ±0.07 of the plan ratio (4.50 BCM OB : BCM Coal) every month. Actual strip ratio ranges from 4.43 to 4.56 — no evidence of sequence drift or unplanned stripping.

**Recommendation:** No intervention required. Current pit sequencing is well-controlled and executing to plan on material ratios.

---

## Executive KPI Scorecard

| KPI | Actual | Target | Status |
|-----|--------|--------|--------|
| Coal Production Achievement | 94.7% | ≥ 95% | ⚠️ Just below target |
| Overburden Achievement | 94.6% | ≥ 95% | ⚠️ Just below target |
| Excavator PA | 90.0% | ≥ 83% | ✅ Above target |
| Truck PA | 89.0% | ≥ 80% | ✅ Above target |
| **Dozer PA** | **76.2%** | **≥ 85%** | **❌ −8.8pp below target** |
| **Grader PA** | **74.4%** | **≥ 88%** | **❌ −13.6pp below target** |
| Avg Coal Quality CV | 5,202 kcal/kg | ≥ 5,000 kcal/kg | ✅ Above spec |
| Avg Haul Cycle Time | 37.9 min | ≤ 22 min | ❌ +72% above target |
| Avg Road Condition Index | 0.769 / 1.0 | ≥ 0.90 | ❌ Degraded |
| Annual R/S Delay | 14.7% of MOHH | 15–17% | ✅ Within expected range |

**Key narrative:** The KPI table tells one coherent story. Dozer and Grader PA are well below target → road condition index is degraded at 0.769 → haul cycle time is 72% above design target → coal and OB production achievement both sit at ~94.7%, just below the 95% threshold. Fixing the road maintenance fleet is the single highest-leverage intervention available to simultaneously close all three performance gaps.

---

## Database Schema

```
mine_analytics.db
│
├── production          (4,392 rows)
│   date, pit, shift, material_type,
│   plan_bcm*, actual_bcm,
│   coal_quality_cv, strip_ratio
│   (* plan_bcm is derived from monthly_plan — single source of truth)
│
├── equipment_log       (7,320 rows)
│   date, equipment_id, equipment_type, pit, shift,
│   planned_hours, operating_hours, rs_delay_hours,
│   other_delay_hours, breakdown_hours,
│   pa_actual, ua_actual, road_condition_index,
│   fuel_used_liters, productivity_bcm_hr
│
├── haul_cycles         (77,252 rows)
│   date, truck_id, shift, origin_pit, destination, distance_km,
│   travel_time_loaded_min, travel_time_unloaded_min,
│   queue_time_min, load_time_min, spot_dump_time_min,
│   total_cycle_time_min, payload_tonnes,
│   road_condition_index, material_type
│
└── monthly_plan        (72 rows)
    year, month, pit, material_type, planned_bcm
```

**Data design note:** `road_condition_index` is stored in both `equipment_log` and `haul_cycles`. It is computed daily from simulated Grader and Dozer PA — lower PA → less road maintenance → lower road condition → slower truck travel speed. This creates a traceable causal chain that can be queried and validated across tables.

---

## How to Run

**Requirements:** Python 3.8+

```bash
# Clone the repo
git clone https://github.com/indranggoro/coal-mine-analytics
cd coal-mine-analytics

# Install dependencies
pip install pandas matplotlib

# Step 1: Generate the synthetic database
python generate_data.py

# Step 2: Run all SQL analysis and produce charts
python run_analysis.py

# Charts saved to: reports/
```

To explore queries interactively:
```bash
# Use DB Browser for SQLite (free GUI — recommended)
# https://sqlitebrowser.org/
# 1. Open:  data/mine_analytics.db
# 2. Go to: Execute SQL tab
# 3. Paste any query from: queries/analysis.sql
# 4. Hit Run (F5)
```

All analytical queries are in `queries/analysis.sql` — fully commented and organised by business area.

---

## Tech Stack

| Tool | Purpose |
|------|---------|
| **SQLite** | Database engine — all analysis done in SQL |
| **Python / Pandas** | Data generation + query execution layer |
| **Matplotlib** | Chart generation from SQL outputs |
| **SQL** | Core analytical language (CTE, aggregation, window functions, CASE, JOIN, UNION ALL) |

---

## Skills Demonstrated

- **SQL analytics:** CTEs, multi-table JOINs, conditional aggregation, variance calculations, UNION ALL scorecards, seasonal filters
- **Mining domain knowledge:** PA/UA/MOHH framework, strip ratio, haul cycle component breakdown, R/S delay, road condition impact on fleet productivity
- **Causal reasoning:** tracing Grader/Dozer PA → road condition index → haul cycle time across tables — root cause analysis, not just reporting
- **Data integrity:** single source of truth design for plan figures, cross-table consistency validated by query
- **Data storytelling:** translating raw SQL outputs into specific, quantified, actionable management recommendations

---

## About

**Indra Anggoro** — Mining Engineer → Data Analytics

4 years as Mine Plan Engineer at PT. Pamapersada Nusantara (PAMA), site KPC, Kalimantan. Pursuing MSc IT with Data Analytics at the University of the West of Scotland (UWS), London, starting 2026.

📧 ianggoro2026@gmail.com
🔗 [linkedin.com/in/indraanggoro](https://linkedin.com/in/indraanggoro)
💻 [github.com/indranggoro](https://github.com/indranggoro)
