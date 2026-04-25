-- ============================================================
-- Coal Mine Production Analytics — SQL Analysis Queries
-- Author : Indra Anggoro
-- Dataset: Synthetic data based on open-cut coal mine operations
--          (Kalimantan, Indonesia — KPC site scale)
-- Purpose: Demonstrate SQL-based data analytics for mine planning,
--          production variance, fleet performance, and business insights
-- ============================================================


-- ============================================================
-- SECTION 1: PRODUCTION vs PLAN VARIANCE ANALYSIS
-- ============================================================

-- 1.1  Monthly Production vs Plan — Coal (all pits combined)
-- Business use: Tracks if we're on pace for annual coal target.
--               Early warning for management if falling behind.
SELECT
    mp.year,
    mp.month,
    SUM(mp.planned_bcm)                                             AS plan_bcm,
    ROUND(SUM(p.actual_bcm), 0)                                     AS actual_bcm,
    ROUND(SUM(p.actual_bcm) - SUM(mp.planned_bcm), 0)              AS variance_bcm,
    ROUND(
        (SUM(p.actual_bcm) - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) * 100,
    2)                                                              AS variance_pct,
    CASE
        WHEN (SUM(p.actual_bcm) - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) >= 0
             THEN 'ON TARGET'
        WHEN (SUM(p.actual_bcm) - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) >= -0.05
             THEN 'MINOR SHORTFALL'
        ELSE 'CRITICAL SHORTFALL'
    END                                                             AS status
FROM monthly_plan mp
LEFT JOIN production p
    ON  p.material_type = mp.material_type
    AND CAST(strftime('%m', p.date) AS INTEGER) = mp.month
    AND CAST(strftime('%Y', p.date) AS INTEGER) = mp.year
    AND p.pit = mp.pit
WHERE mp.material_type = 'Coal'
GROUP BY mp.year, mp.month
ORDER BY mp.year, mp.month;


-- 1.2  Pit-level Variance — Which pit underperforms most?
-- Business use: Pinpoint where interventions are needed.
SELECT
    p.pit,
    ROUND(SUM(mp.planned_bcm), 0)                                   AS total_plan_bcm,
    ROUND(SUM(p.actual_bcm), 0)                                     AS total_actual_bcm,
    ROUND(
        (SUM(p.actual_bcm) - SUM(mp.planned_bcm)) / SUM(mp.planned_bcm) * 100,
    2)                                                              AS variance_pct,
    ROUND(AVG(p.actual_bcm / NULLIF(mp.planned_bcm, 0)) * 100, 2)  AS avg_achievement_pct
FROM production p
JOIN monthly_plan mp
    ON  mp.pit = p.pit
    AND mp.material_type = p.material_type
    AND CAST(strftime('%m', p.date) AS INTEGER) = mp.month
    AND CAST(strftime('%Y', p.date) AS INTEGER) = mp.year
WHERE p.material_type = 'Coal'
GROUP BY p.pit
ORDER BY variance_pct ASC;


-- 1.3  Day-of-Week Production Pattern — Are Mondays really worse?
-- Business use: Identify systematic scheduling gaps.
SELECT
    CASE CAST(strftime('%w', date) AS INTEGER)
        WHEN 0 THEN '7-Sunday'
        WHEN 1 THEN '1-Monday'
        WHEN 2 THEN '2-Tuesday'
        WHEN 3 THEN '3-Wednesday'
        WHEN 4 THEN '4-Thursday'
        WHEN 5 THEN '5-Friday'
        WHEN 6 THEN '6-Saturday'
    END                                                             AS day_of_week,
    ROUND(AVG(actual_bcm), 1)                                       AS avg_actual_bcm,
    ROUND(AVG(plan_bcm), 1)                                         AS avg_plan_bcm,
    ROUND(AVG(actual_bcm / NULLIF(plan_bcm, 0)) * 100, 2)          AS avg_achievement_pct
FROM production
WHERE material_type = 'Coal'
GROUP BY CAST(strftime('%w', date) AS INTEGER)
ORDER BY CAST(strftime('%w', date) AS INTEGER);


-- 1.4  Wet Season vs Dry Season Production Impact
-- Business use: Quantifies how much wet season costs — input for annual plan buffer.
SELECT
    CASE
        WHEN CAST(strftime('%m', date) AS INTEGER) IN (11, 12, 1, 2, 3)
             THEN 'Wet Season (Nov-Mar)'
        ELSE 'Dry Season (Apr-Oct)'
    END                                                             AS season,
    COUNT(DISTINCT date)                                            AS days_count,
    ROUND(SUM(actual_bcm), 0)                                       AS total_actual_bcm,
    ROUND(AVG(actual_bcm), 1)                                       AS avg_daily_bcm,
    ROUND(AVG(actual_bcm / NULLIF(plan_bcm, 0)) * 100, 2)          AS avg_achievement_pct,
    ROUND(SUM(plan_bcm) - SUM(actual_bcm), 0)                      AS total_shortfall_bcm
FROM production
WHERE material_type = 'Coal'
GROUP BY season
ORDER BY season;


-- ============================================================
-- SECTION 2: EQUIPMENT & FLEET PRODUCTIVITY ANALYSIS
-- ============================================================

-- 2.1  Equipment Availability & Utilisation by Type
-- Business use: Benchmark which fleet category drags down overall OEE.
SELECT
    equipment_type,
    COUNT(DISTINCT equipment_id)                                    AS unit_count,
    ROUND(AVG(operating_hours / NULLIF(planned_hours, 0)) * 100, 2) AS avg_availability_pct,
    ROUND(AVG(idle_hours / NULLIF(planned_hours, 0)) * 100, 2)     AS avg_idle_pct,
    ROUND(AVG(maintenance_hours / NULLIF(planned_hours, 0)) * 100, 2) AS avg_maintenance_pct,
    ROUND(AVG(productivity_bcm_hr), 1)                             AS avg_productivity_bcm_hr,
    ROUND(AVG(fuel_used_liters / NULLIF(operating_hours, 0)), 1)   AS avg_fuel_per_hr
FROM equipment_log
GROUP BY equipment_type
ORDER BY avg_availability_pct ASC;


-- 2.2  Individual Unit Performance Ranking (Excavators)
-- Business use: Identify underperforming units needing maintenance review.
SELECT
    equipment_id,
    COUNT(*) AS shift_days,
    ROUND(AVG(operating_hours / NULLIF(planned_hours, 0)) * 100, 2) AS availability_pct,
    ROUND(AVG(idle_hours), 2)                                       AS avg_idle_hrs,
    ROUND(AVG(productivity_bcm_hr), 1)                             AS avg_productivity,
    ROUND(SUM(fuel_used_liters), 0)                                 AS total_fuel_L,
    ROUND(AVG(fuel_used_liters / NULLIF(productivity_bcm_hr, 0)), 3) AS fuel_per_bcm
FROM equipment_log
WHERE equipment_type = 'Excavator'
GROUP BY equipment_id
ORDER BY availability_pct ASC;


-- 2.3  Monthly Trend — Fleet Availability Over Time
-- Business use: Spot maintenance cycles and seasonal degradation trends.
SELECT
    strftime('%Y-%m', date)                                         AS month,
    equipment_type,
    ROUND(AVG(operating_hours / NULLIF(planned_hours, 0)) * 100, 2) AS avg_availability_pct,
    ROUND(AVG(idle_hours), 2)                                       AS avg_idle_hrs,
    ROUND(SUM(fuel_used_liters), 0)                                 AS total_fuel_L
FROM equipment_log
GROUP BY strftime('%Y-%m', date), equipment_type
ORDER BY month, equipment_type;


-- 2.4  High-Idle Units — Cost Impact Estimation
-- Business use: Idle time is wasted fuel + lost production. Quantify it.
SELECT
    equipment_id,
    equipment_type,
    ROUND(SUM(idle_hours), 1)                                       AS total_idle_hrs,
    ROUND(SUM(idle_hours) * 65, 0)                                  AS est_idle_fuel_cost_USD,
    -- Assumes avg 65 L/hr burn even when idle (engine running) at $0.60/L
    ROUND(SUM(idle_hours) * 65 * 0.60, 0)                          AS idle_fuel_cost_USD,
    ROUND(RANK() OVER (ORDER BY SUM(idle_hours) DESC), 0)          AS idle_rank
FROM equipment_log
WHERE equipment_type IN ('Excavator', 'Truck')
GROUP BY equipment_id, equipment_type
ORDER BY total_idle_hrs DESC
LIMIT 10;


-- ============================================================
-- SECTION 3: HAUL CYCLE & ROAD PERFORMANCE ANALYSIS
-- ============================================================

-- 3.1  Average Cycle Time by Route
-- Business use: Identify which routes are slowest — road condition or distance issue?
SELECT
    origin_pit,
    destination,
    ROUND(AVG(distance_km), 1)                                      AS distance_km,
    COUNT(*)                                                        AS total_cycles,
    ROUND(AVG(total_cycle_time_min), 2)                             AS avg_cycle_min,
    ROUND(AVG(queue_time_min), 2)                                   AS avg_queue_min,
    ROUND(AVG(load_time_min), 2)                                    AS avg_load_min,
    ROUND(AVG(travel_time_loaded_min), 2)                           AS avg_travel_loaded_min,
    ROUND(AVG(travel_time_unloaded_min), 2)                         AS avg_travel_unloaded_min,
    ROUND(AVG(payload_tonnes), 1)                                   AS avg_payload_t,
    -- Truck productivity: payload per hour
    ROUND(AVG(payload_tonnes / (total_cycle_time_min / 60.0)), 1)   AS avg_truckprod_t_hr
FROM haul_cycles
GROUP BY origin_pit, destination
ORDER BY avg_cycle_min DESC;


-- 3.2  Wet vs Dry Season Cycle Time Comparison
-- Business use: Quantify road speed loss in wet season → justify road maintenance budget.
SELECT
    CASE
        WHEN CAST(strftime('%m', date) AS INTEGER) IN (11, 12, 1, 2, 3)
             THEN 'Wet Season'
        ELSE 'Dry Season'
    END                                                             AS season,
    origin_pit,
    ROUND(AVG(total_cycle_time_min), 2)                             AS avg_cycle_min,
    ROUND(AVG(travel_time_loaded_min + travel_time_unloaded_min), 2) AS avg_travel_min,
    ROUND(AVG(queue_time_min), 2)                                   AS avg_queue_min,
    COUNT(*)                                                        AS cycles_count
FROM haul_cycles
GROUP BY season, origin_pit
ORDER BY origin_pit, season;


-- 3.3  Queue Time Analysis by Shift
-- Business use: Long queues at loader = loader is the bottleneck, not trucks.
SELECT
    shift,
    origin_pit,
    ROUND(AVG(queue_time_min), 2)                                   AS avg_queue_min,
    ROUND(MAX(queue_time_min), 2)                                   AS max_queue_min,
    ROUND(
        SUM(CASE WHEN queue_time_min > 8 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
    2)                                                              AS pct_high_queue_cycles,
    COUNT(*)                                                        AS total_cycles
FROM haul_cycles
GROUP BY shift, origin_pit
ORDER BY avg_queue_min DESC;


-- 3.4  Trucks with Consistently Low Payload (Overloading Risk or Under-loading Loss)
-- Business use: Under-loaded trucks = wasted trips. Over 100t = tyre/structure risk.
SELECT
    truck_id,
    COUNT(*)                                                        AS total_trips,
    ROUND(AVG(payload_tonnes), 1)                                   AS avg_payload_t,
    ROUND(MIN(payload_tonnes), 1)                                   AS min_payload_t,
    ROUND(MAX(payload_tonnes), 1)                                   AS max_payload_t,
    ROUND(
        SUM(CASE WHEN payload_tonnes < 85 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
    1)                                                              AS pct_underloaded,
    ROUND(
        SUM(CASE WHEN payload_tonnes > 105 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
    1)                                                              AS pct_overloaded
FROM haul_cycles
GROUP BY truck_id
ORDER BY pct_underloaded DESC;


-- ============================================================
-- SECTION 4: STRIP RATIO & COAL QUALITY MONITORING
-- ============================================================

-- 4.1  Monthly Strip Ratio Trend
-- Business use: Rising strip ratio = more waste to mine per tonne of coal = cost goes up.
SELECT
    strftime('%Y-%m', date)                                         AS month,
    pit,
    ROUND(
        SUM(CASE WHEN material_type = 'Overburden' THEN actual_bcm ELSE 0 END) /
        NULLIF(SUM(CASE WHEN material_type = 'Coal'       THEN actual_bcm ELSE 0 END), 0),
    2)                                                              AS actual_strip_ratio,
    ROUND(
        SUM(CASE WHEN material_type = 'Overburden' THEN plan_bcm ELSE 0 END) /
        NULLIF(SUM(CASE WHEN material_type = 'Coal'       THEN plan_bcm ELSE 0 END), 0),
    2)                                                              AS planned_strip_ratio
FROM production
GROUP BY strftime('%Y-%m', date), pit
ORDER BY month, pit;


-- 4.2  Average Coal Quality (CV) by Pit and Month
-- Business use: Quality degradation below contract spec triggers penalties.
SELECT
    pit,
    strftime('%Y-%m', date)                                         AS month,
    ROUND(AVG(coal_quality_cv), 0)                                  AS avg_cv_kcal_kg,
    MIN(coal_quality_cv)                                            AS min_cv,
    MAX(coal_quality_cv)                                            AS max_cv,
    SUM(CASE WHEN coal_quality_cv < 5000 THEN 1 ELSE 0 END)        AS shifts_below_spec,
    COUNT(*)                                                        AS total_shifts
FROM production
WHERE material_type = 'Coal'
  AND coal_quality_cv IS NOT NULL
GROUP BY pit, strftime('%Y-%m', date)
ORDER BY month, pit;


-- ============================================================
-- SECTION 5: EXECUTIVE KPI SUMMARY
-- ============================================================

-- 5.1  Annual KPI Scorecard
-- Business use: Single-page summary for management reporting.
SELECT
    'Coal Production Achievement'                                   AS kpi,
    ROUND(
        SUM(CASE WHEN material_type='Coal' THEN actual_bcm ELSE 0 END) /
        NULLIF(SUM(CASE WHEN material_type='Coal' THEN plan_bcm ELSE 0 END), 0) * 100,
    2)                                                             AS value_pct,
    '≥ 95%'                                                        AS target
FROM production

UNION ALL

SELECT
    'Overburden Achievement',
    ROUND(
        SUM(CASE WHEN material_type='Overburden' THEN actual_bcm ELSE 0 END) /
        NULLIF(SUM(CASE WHEN material_type='Overburden' THEN plan_bcm ELSE 0 END), 0) * 100,
    2),
    '≥ 95%'
FROM production

UNION ALL

SELECT
    'Avg Fleet Availability (Excavators)',
    ROUND(AVG(operating_hours / NULLIF(planned_hours,0)) * 100, 2),
    '≥ 80%'
FROM equipment_log WHERE equipment_type = 'Excavator'

UNION ALL

SELECT
    'Avg Fleet Availability (Trucks)',
    ROUND(AVG(operating_hours / NULLIF(planned_hours,0)) * 100, 2),
    '≥ 75%'
FROM equipment_log WHERE equipment_type = 'Truck'

UNION ALL

SELECT
    'Avg Coal Quality CV (kcal/kg)',
    ROUND(AVG(coal_quality_cv), 0),
    '≥ 5000 kcal/kg'
FROM production
WHERE material_type = 'Coal' AND coal_quality_cv IS NOT NULL

UNION ALL

SELECT
    'Avg Haul Cycle Time (min)',
    ROUND(AVG(total_cycle_time_min), 2),
    '≤ 22 min'
FROM haul_cycles;
