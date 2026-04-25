"""
generate_data.py
Generates realistic synthetic data for a coal mine analytics project.
Based on typical KPC-scale open cut coal operations in Kalimantan, Indonesia.
All data is synthetic — no proprietary information included.

Key design decisions:
- MOHH = 24h (rest breaks, prayers, shift change all counted as delay)
- PA target: Excavator 83%, Truck 80%, Dozer 85%, Grader 88%
- PA actual: Excavator ~90%, Truck ~89% (above target — well maintained)
              Dozer ~76%, Grader ~74% (BELOW target — poor road maintenance fleet)
- UA actual: ~62% across all equipment
- R/S delay: ~15-16% of MOHH, calibrated from BMKG Balikpapan rainy day data
- Road condition index: derived daily from Grader+Dozer PA
  → Poor Grader/Dozer PA → no road grading/pushing → haul road degrades
  → Trucks forced to slow down → travel time rises → cycle time bengkak
"""

import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

random.seed(42)
np.random.seed(42)

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "mine_analytics.db")

PITS   = ["North_Pit", "South_Pit", "East_Pit"]
SHIFTS = ["Day", "Night"]
EQUIPMENT = {
    "Excavator": ["EX-01", "EX-02", "EX-03", "EX-04", "EX-05"],
    "Truck":     ["TR-01", "TR-02", "TR-03", "TR-04", "TR-05",
                  "TR-06", "TR-07", "TR-08", "TR-09", "TR-10"],
    "Dozer":     ["DZ-01", "DZ-02", "DZ-03"],
    "Grader":    ["GR-01", "GR-02"],
}
START_DATE = datetime(2024, 1, 1)
END_DATE   = datetime(2024, 12, 31)

# Rainy days per month — East Kalimantan (BMKG Balikpapan historical average)
RAINY_DAYS = {1:18, 2:16, 3:17, 4:18, 5:17, 6:15,
              7:14, 8:11, 9:12, 10:14, 11:17, 12:21}

# PA targets (benchmark/standard)
PA_TARGET = {"Excavator": 0.83, "Truck": 0.80, "Dozer": 0.85, "Grader": 0.88}

# PA actual means
PA_ACTUAL_MEAN = {
    "Excavator": 0.90,
    "Truck":     0.89,
    "Dozer":     0.76,   # below 85% target — road pushing fleet underperforming
    "Grader":    0.74,   # below 88% target — road grading fleet underperforming
}
PA_ACTUAL_STD = {
    "Excavator": 0.030,
    "Truck":     0.030,
    "Dozer":     0.048,
    "Grader":    0.052,
}


def date_range(start, end):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def build_daily_lookups(start, end):
    """
    Pre-computes per-day site conditions used by both equipment_log and haul_cycles.

    daily_rs   {date: hours} — R/S hours, site-wide (all units stop when it rains)
    daily_road {date: 0.58–1.00} — road condition index
               derived from Grader+Dozer simulated PA that day
               1.00 = freshly graded, perfect surface
               0.74 = rutted, soft shoulders, trucks slow significantly
               0.58 = severely degraded, near impassable sections
    """
    rng     = np.random.default_rng(seed=99)
    daily_rs   = {}
    daily_road = {}
    current = start

    while current <= end:
        ds = current.strftime("%Y-%m-%d")

        # R/S
        rain_prob = RAINY_DAYS[current.month] / 30
        rs = float(np.clip(rng.normal(7.1, 3.0), 0.5, 12.0)) if rng.random() < rain_prob else 0.0
        daily_rs[ds] = round(rs, 2)

        # Road condition from Grader & Dozer PA today
        g_pa = float(np.clip(rng.normal(PA_ACTUAL_MEAN["Grader"], PA_ACTUAL_STD["Grader"]), 0.55, 0.95))
        d_pa = float(np.clip(rng.normal(PA_ACTUAL_MEAN["Dozer"],  PA_ACTUAL_STD["Dozer"]),  0.55, 0.95))
        road_pa = g_pa * 0.60 + d_pa * 0.40   # grader weighted more (surface work)
        road_condition = float(np.clip(road_pa * 1.03, 0.58, 1.00))
        daily_road[ds] = round(road_condition, 4)

        current += timedelta(days=1)

    return daily_rs, daily_road


# ── 1. Production ──────────────────────────────────────────────────────────────

def generate_production(conn):
    # First generate monthly_plan so we can reference it
    monthly_coal_plan = {
        1:300000, 2:280000, 3:290000, 4:320000,
        5:350000, 6:360000, 7:370000, 8:380000,
        9:360000, 10:340000, 11:280000, 12:260000,
    }
    monthly_ob_plan = {m: v * 4.5 for m, v in monthly_coal_plan.items()}

    # Days per month for 2024 (leap year)
    days_in_month = {1:31,2:29,3:31,4:30,5:31,6:30,
                     7:31,8:31,9:30,10:31,11:30,12:31}

    rows = []
    MONTH_FACTOR = {
        1:0.97, 2:0.97, 3:0.98, 4:1.01, 5:1.01,
        6:0.94, 7:0.93, 8:0.91,
        9:0.94, 10:1.02, 11:0.98, 12:1.05
    }

    for d in date_range(START_DATE, END_DATE):
        m   = d.month
        dim = days_in_month[m]

        # Plan per shift per pit — derived from monthly_plan (single source of truth)
        coal_plan_shift = monthly_coal_plan[m] / len(PITS) / dim / 2
        ob_plan_shift   = monthly_ob_plan[m]   / len(PITS) / dim / 2

        mf  = MONTH_FACTOR[m]
        bdf = 0.78 if random.random() < 0.08 else 1.0
        eff = mf * bdf

        for pit in PITS:
            for shift in SHIFTS:
                coal_actual = round(coal_plan_shift * eff * np.random.uniform(0.91, 1.07), 1)
                ob_actual   = round(ob_plan_shift   * eff * np.random.uniform(0.90, 1.08), 1)

                rows.append({
                    "date": d.strftime("%Y-%m-%d"), "pit": pit, "shift": shift,
                    "material_type": "Coal",
                    "plan_bcm":      round(coal_plan_shift, 1),
                    "actual_bcm":    coal_actual,
                    "coal_quality_cv": round(np.random.normal(5200, 150), 0),
                    "strip_ratio":   round(ob_actual / max(coal_actual, 1), 2),
                })
                rows.append({
                    "date": d.strftime("%Y-%m-%d"), "pit": pit, "shift": shift,
                    "material_type": "Overburden",
                    "plan_bcm":      round(ob_plan_shift, 1),
                    "actual_bcm":    ob_actual,
                    "coal_quality_cv": None, "strip_ratio": None,
                })

    df = pd.DataFrame(rows)
    df["production_id"] = range(1, len(df) + 1)
    df.to_sql("production", conn, if_exists="replace", index=False)
    print(f"  ✓ production: {len(df):,} rows")


# ── 2. Equipment Log ───────────────────────────────────────────────────────────

def generate_equipment_log(conn, daily_rs, daily_road):
    rows  = []
    eq_id = 1
    UA_TARGET = 0.62
    MOHH      = 24.0

    fuel_rates = {"Excavator": 85, "Truck": 65, "Dozer": 55, "Grader": 40}
    prod_rates = {"Excavator": 450, "Truck": 180, "Dozer": 300, "Grader": 0}

    for d in date_range(START_DATE, END_DATE):
        ds           = d.strftime("%Y-%m-%d")
        rs_hrs_today = daily_rs[ds]

        for eq_type, units in EQUIPMENT.items():
            for unit in units:
                planned_hours = MOHH

                pa_actual = float(np.clip(
                    np.random.normal(PA_ACTUAL_MEAN[eq_type], PA_ACTUAL_STD[eq_type]),
                    0.55, 0.99
                ))
                bd_hours        = round(MOHH * (1 - pa_actual), 2)
                available_hours = MOHH - bd_hours

                rs_hrs = round(min(rs_hrs_today, available_hours * 0.6), 2)

                ua_actual = float(np.clip(
                    np.random.normal(UA_TARGET, 0.04), 0.48, 0.78
                ))
                operating_hours = round(available_hours * ua_actual, 2)
                other_delay_hrs = round(max(0, available_hours - operating_hours - rs_hrs), 2)
                operating_hours = round(max(0, MOHH - bd_hours - rs_hrs - other_delay_hrs), 2)

                fuel_used    = round(operating_hours * fuel_rates[eq_type] * np.random.uniform(0.92, 1.08), 1)
                productivity = round(prod_rates[eq_type] * np.random.uniform(0.85, 1.10), 1) \
                               if prod_rates[eq_type] > 0 else 0

                rows.append({
                    "log_id":               eq_id,
                    "date":                 ds,
                    "equipment_id":         unit,
                    "equipment_type":       eq_type,
                    "pit":                  random.choice(PITS),
                    "shift":                random.choice(SHIFTS),
                    "planned_hours":        planned_hours,
                    "operating_hours":      operating_hours,
                    "rs_delay_hours":       rs_hrs,
                    "other_delay_hours":    other_delay_hrs,
                    "breakdown_hours":      bd_hours,
                    "pa_actual":            round(pa_actual, 4),
                    "ua_actual":            round(ua_actual, 4),
                    "road_condition_index": daily_road[ds],
                    "fuel_used_liters":     fuel_used,
                    "productivity_bcm_hr":  productivity,
                })
                eq_id += 1

    df = pd.DataFrame(rows)
    df.to_sql("equipment_log", conn, if_exists="replace", index=False)
    print(f"  ✓ equipment_log: {len(df):,} rows")


# ── 3. Haul Cycles ─────────────────────────────────────────────────────────────

def generate_haul_cycles(conn, daily_road):
    """
    Speed factor = road_condition_index × weather_factor × per-cycle noise

    road_condition_index comes from Grader/Dozer PA:
      - Good day (road=0.92): trucks run near base speed → shorter cycle
      - Bad day  (road=0.72): trucks slow ~22% → travel time +25-30% → cycle bengkak

    This creates a traceable, data-backed narrative:
    Grader/Dozer PA low → road degrades → speed drops → cycle time rises
    """
    rows     = []
    cycle_id = 1

    hauling_routes = [
        ("North_Pit", "ROM_Pad_A",    3.2),
        ("North_Pit", "Waste_Dump_1", 4.5),
        ("South_Pit", "ROM_Pad_B",    2.8),
        ("South_Pit", "Waste_Dump_2", 5.1),
        ("East_Pit",  "ROM_Pad_A",    6.3),
        ("East_Pit",  "Waste_Dump_1", 3.9),
    ]

    base_speed_loaded   = 22.0
    base_speed_unloaded = 32.0

    for d in date_range(START_DATE, END_DATE):
        ds        = d.strftime("%Y-%m-%d")
        road_cond = daily_road[ds]

        wet = d.month in [11, 12, 1, 2, 3]
        weather_factor = np.random.uniform(0.82, 0.94) if wet else np.random.uniform(0.93, 1.02)

        # Road condition is the primary speed limiter
        combined_speed_factor = road_cond * weather_factor

        n_cycles = random.randint(180, 240)
        for _ in range(n_cycles):
            truck = random.choice(EQUIPMENT["Truck"])
            pit, destination, distance_km = random.choice(hauling_routes)
            shift = random.choice(SHIFTS)

            sf = combined_speed_factor * np.random.uniform(0.95, 1.05)

            travel_loaded   = (distance_km / (base_speed_loaded   * sf)) * 60
            travel_unloaded = (distance_km / (base_speed_unloaded * sf)) * 60
            queue_time      = max(0, np.random.exponential(3.5))
            spot_dump_time  = np.random.uniform(1.5, 3.5)
            load_time       = np.random.uniform(3.0, 5.5)
            total_cycle     = travel_loaded + travel_unloaded + queue_time + spot_dump_time + load_time

            rows.append({
                "cycle_id":                 cycle_id,
                "date":                     ds,
                "truck_id":                 truck,
                "shift":                    shift,
                "origin_pit":               pit,
                "destination":              destination,
                "distance_km":              round(distance_km, 1),
                "travel_time_loaded_min":   round(travel_loaded, 2),
                "travel_time_unloaded_min": round(travel_unloaded, 2),
                "queue_time_min":           round(queue_time, 2),
                "spot_dump_time_min":       round(spot_dump_time, 2),
                "load_time_min":            round(load_time, 2),
                "total_cycle_time_min":     round(total_cycle, 2),
                "payload_tonnes":           round(np.random.normal(95, 8), 1),
                "road_condition_index":     round(road_cond, 4),
                "material_type":            "Coal" if "ROM" in destination else "Overburden",
            })
            cycle_id += 1

    df = pd.DataFrame(rows)
    df.to_sql("haul_cycles", conn, if_exists="replace", index=False)
    print(f"  ✓ haul_cycles: {len(df):,} rows")


# ── 4. Monthly Plan ────────────────────────────────────────────────────────────

def generate_monthly_plan(conn):
    monthly_coal_plan = {
        1:300000, 2:280000, 3:290000, 4:320000,
        5:350000, 6:360000, 7:370000, 8:380000,
        9:360000, 10:340000, 11:280000, 12:260000,
    }
    monthly_ob_plan = {m: v * 4.5 for m, v in monthly_coal_plan.items()}
    rows = []
    for month, coal_plan in monthly_coal_plan.items():
        for pit in PITS:
            rows.append({"year":2024,"month":month,"pit":pit,"material_type":"Coal",
                         "planned_bcm": round(coal_plan / len(PITS), 0)})
            rows.append({"year":2024,"month":month,"pit":pit,"material_type":"Overburden",
                         "planned_bcm": round(monthly_ob_plan[month] / len(PITS), 0)})
    df = pd.DataFrame(rows)
    df["plan_id"] = range(1, len(df) + 1)
    df.to_sql("monthly_plan", conn, if_exists="replace", index=False)
    print(f"  ✓ monthly_plan: {len(df):,} rows")


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    print("Building daily site condition lookups...")
    daily_rs, daily_road = build_daily_lookups(START_DATE, END_DATE)

    avg_road = sum(daily_road.values()) / len(daily_road)
    avg_rs   = sum(daily_rs.values()) / len(daily_rs)
    print(f"  Avg road condition index : {avg_road:.3f}  (1.0=perfect, <0.80=degraded)")
    print(f"  Avg daily R/S hours      : {avg_rs:.2f}h  ({avg_rs/24*100:.1f}% of MOHH)")

    conn = sqlite3.connect(DB_PATH)
    print("\nGenerating synthetic mining data...")
    generate_production(conn)
    generate_equipment_log(conn, daily_rs, daily_road)
    generate_haul_cycles(conn, daily_road)
    generate_monthly_plan(conn)
    conn.commit()
    conn.close()
    print(f"\nDatabase created: {DB_PATH}")


if __name__ == "__main__":
    main()
