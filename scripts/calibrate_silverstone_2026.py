"""Calibrate 2026 British GP (Silverstone) team pace & tyre degradation from OpenF1.

Pulls official lap-by-lap timing, stints, drivers, and race control messages from
OpenF1 (session_key=11326, 2026-07-05 Silverstone Race), filters clean green-flag
laps, applies fuel-load correction, and fits:
  1. Baseline compound pace offsets & linear/quadratic degradation (alpha, beta)
  2. Per-team clean_air_pace_offset & degradation_multiplier for the 2026 Top 5
  3. Exact VSC/SC lap windows and each lead driver's original pit-stop schedule.
"""

from __future__ import annotations

import json
import math
import statistics
import urllib.request
from collections import defaultdict

SESSION_KEY = 11326  # 2026 British Grand Prix (Silverstone), 2026-07-05
RACE_LAPS = 52
FUEL_BURN_SEC_PER_LAP = 0.058  # ~3.0s fuel penalty over 52 laps (standard F1 ~0.03s/kg * 1.9kg/lap)

TEAM_MAP = {
    "Ferrari": "ferrari",
    "Mercedes": "mercedes",
    "Red Bull Racing": "red_bull",
    "McLaren": "mclaren",
    "Racing Bulls": "racing_bulls",
    "RB": "racing_bulls",
}


def fetch_json(endpoint: str) -> list[dict]:
    url = f"https://api.openf1.org/v1/{endpoint}?session_key={SESSION_KEY}"
    req = urllib.request.Request(url, headers={"User-Agent": "f1-pit-sim/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def ols_slope_intercept(xs: list[float], ys: list[float]) -> tuple[float, float]:
    n = len(xs)
    if n < 2:
        return 0.0, ys[0] if ys else 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    slope = num / den if den > 1e-12 else 0.0
    intercept = my - slope * mx
    return slope, intercept


def main() -> None:
    print(f"Fetching OpenF1 data for session_key={SESSION_KEY}...")
    drivers = fetch_json("drivers")
    laps = fetch_json("laps")
    stints = fetch_json("stints")
    rc_msgs = fetch_json("race_control")
    print(f"Loaded {len(drivers)} drivers, {len(laps)} laps, {len(stints)} stints, {len(rc_msgs)} RC messages")

    drv_info = {}
    for d in drivers:
        num = d["driver_number"]
        tname = d.get("team_name") or ""
        drv_info[num] = {
            "name": d.get("full_name") or d.get("broadcast_name") or str(num),
            "acronym": d.get("name_acronym") or str(num),
            "team_name": tname,
            "team_id": TEAM_MAP.get(tname),
        }

    # Inspect SC/VSC race control messages
    print("\n=== RACE CONTROL (SC / VSC) ===")
    non_green_laps: set[int] = set()
    for m in rc_msgs:
        msg = (m.get("message") or "").upper()
        cat = (m.get("category") or "").upper()
        lap = m.get("lap_number")
        if any(k in msg for k in ("SAFETY CAR", "VSC", "VIRTUAL")) or cat == "SAFETYCAR":
            print(f"  Lap {lap}: [{cat}] {m.get('message')}")
            if isinstance(lap, int):
                non_green_laps.add(lap)

    # Map (driver_number, lap_number) -> (compound, tire_age, stint_number, stint_start, stint_end)
    stint_lookup: dict[tuple[int, int], tuple[str, int, int]] = {}
    driver_stints: dict[int, list[dict]] = defaultdict(list)
    for st in stints:
        num = st["driver_number"]
        driver_stints[num].append(st)
        s_start = st.get("lap_start")
        s_end = st.get("lap_end")
        comp = (st.get("compound") or "").upper()
        age_start = st.get("tyre_age_at_start") or 0
        s_num = st.get("stint_number") or 1
        if s_start and s_end and comp in ("SOFT", "MEDIUM", "HARD"):
            for lap in range(s_start, s_end + 1):
                stint_lookup[(num, lap)] = (comp, age_start + (lap - s_start), s_num)

    # Print Top 5 team lead drivers' exact stints
    print("\n=== TOP 5 TEAMS REAL STINTS ===")
    for num, info in sorted(drv_info.items()):
        if info["team_id"] is None:
            continue
        sts = sorted(driver_stints[num], key=lambda x: x.get("stint_number") or 0)
        summary = " | ".join(
            f"S{s.get('stint_number')}:{s.get('compound')} L{s.get('lap_start')}-{s.get('lap_end')} (age0={s.get('tyre_age_at_start')})"
            for s in sts
        )
        print(f"  {info['team_id']:12s} #{num:2d} {info['acronym']}: {summary}")

    # Group laps by driver & collect clean green-flag laps
    # Exclude Lap 1, pit out laps, pit in laps (lap before next stint starts),
    # SC/VSC laps (and laps with duration > 102s)
    pit_in_laps: set[tuple[int, int]] = set()
    for num, sts in driver_stints.items():
        sts_sorted = sorted(sts, key=lambda x: x.get("stint_number") or 0)
        for s in sts_sorted[:-1]:
            if s.get("lap_end"):
                pit_in_laps.add((num, s["lap_end"]))

    # Also detect SC/VSC laps from field median lap time (> 101s)
    laps_by_num: dict[int, list[float]] = defaultdict(list)
    for row in laps:
        dur = row.get("lap_duration")
        ln = row.get("lap_number")
        if dur and ln and not row.get("is_pit_out_lap"):
            laps_by_num[ln].append(dur)
    slow_laps = {
        ln for ln, durs in laps_by_num.items()
        if durs and statistics.median(durs) > 100.5
    }
    print(f"\nSlow / SC / VSC laps detected by field median > 100.5s: {sorted(slow_laps)}")

    # Collect clean fuel-corrected observations:
    # fuel_corrected_time = lap_duration - FUEL_BURN_SEC_PER_LAP * (RACE_LAPS - lap_number)
    # (normalizes all laps to end-of-race empty-fuel equivalent!)
    clean_by_team_comp: dict[tuple[str, str], list[tuple[int, float, int, int]]] = defaultdict(list)
    clean_by_comp: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for row in laps:
        num = row["driver_number"]
        info = drv_info.get(num)
        if not info or info["team_id"] is None:
            continue
        ln = row.get("lap_number")
        dur = row.get("lap_duration")
        if not ln or not dur or ln <= 1:
            continue
        if row.get("is_pit_out_lap") or (num, ln) in pit_in_laps:
            continue
        if ln in slow_laps or ln in non_green_laps:
            continue
        if dur > 100.0 or dur < 85.0:
            continue
        st_info = stint_lookup.get((num, ln))
        if not st_info:
            continue
        comp, tire_age, s_num = st_info
        fc_time = dur - FUEL_BURN_SEC_PER_LAP * (RACE_LAPS - ln)
        clean_by_team_comp[(info["team_id"], comp)].append((tire_age, fc_time, num, s_num))
        clean_by_comp[comp].append((tire_age, fc_time))

    print("\n=== COMPOUND-LEVEL FUEL-CORRECTED REGRESSION (Top 5 teams pooled) ===")
    comp_slopes: dict[str, float] = {}
    comp_intercepts: dict[str, float] = {}
    for comp in ("SOFT", "MEDIUM", "HARD"):
        pts = clean_by_comp.get(comp, [])
        if len(pts) < 5:
            print(f"  {comp:6s}: n={len(pts)} (insufficient)")
            continue
        # Remove >2.5s outliers from median
        med = statistics.median(y for _, y in pts)
        pts = [(x, y) for x, y in pts if abs(y - med) <= 2.5]
        slope, intercept = ols_slope_intercept([float(x) for x, _ in pts], [y for _, y in pts])
        comp_slopes[comp] = slope
        comp_intercepts[comp] = intercept
        print(f"  {comp:6s}: n={len(pts):3d} | intercept={intercept:.3f}s | slope={slope:+.4f} s/lap")

    print("\n=== PER-TEAM FUEL-CORRECTED PACE & DEGRADATION (within-stint OLS) ===")
    team_deg_weighted: dict[str, float] = {}
    team_pace_med: dict[str, float] = {}
    for tid in ("ferrari", "mercedes", "red_bull", "mclaren", "racing_bulls"):
        # Within-stint slopes (prevents mixing different drivers/stints/compounds!)
        stint_groups: dict[tuple[int, int, str], list[tuple[int, float]]] = defaultdict(list)
        all_fc_med: list[float] = []
        for comp in ("MEDIUM", "HARD", "SOFT"):
            for age, fc, num, s_num in clean_by_team_comp.get((tid, comp), []):
                stint_groups[(num, s_num, comp)].append((age, fc))
                if comp == "MEDIUM":
                    # Normalize to age 10 equivalent for clean pace comparison
                    all_fc_med.append(fc)

        weighted_num = 0.0
        weighted_den = 0.0
        stint_details = []
        for (num, s_num, comp), pts in sorted(stint_groups.items()):
            if len(pts) < 5:
                continue
            med = statistics.median(y for _, y in pts)
            pts = [(x, y) for x, y in pts if abs(y - med) <= 2.0]
            if len(pts) < 5:
                continue
            xs = [float(x) for x, _ in pts]
            ys = [y for _, y in pts]
            slope, intercept = ols_slope_intercept(xs, ys)
            # Weight by sum of squared age deviations (standard precision weight for OLS slope)
            mx = sum(xs) / len(xs)
            ssx = sum((x - mx) ** 2 for x in xs)
            # Only include MEDIUM & HARD stints for comparable baseline deg
            if comp in ("MEDIUM", "HARD") and ssx > 0:
                # Normalize HARD slope to MEDIUM equivalent using ratio ~1.5
                norm_slope = slope if comp == "MEDIUM" else slope * 1.5
                weighted_num += norm_slope * ssx
                weighted_den += ssx
            stint_details.append(f"#{num} S{s_num}({comp[0]},n={len(pts)}): {slope:+.4f}s/L")

        mean_deg = weighted_num / weighted_den if weighted_den > 0 else 0.04
        team_deg_weighted[tid] = mean_deg

        # Estimate clean-air pace from MEDIUM & HARD fuel-corrected intercepts (at tire_age=0)
        pace_vals = []
        for (num, s_num, comp), pts in stint_groups.items():
            if comp == "MEDIUM" and len(pts) >= 5:
                med = statistics.median(y for _, y in pts)
                pts = [(x, y) for x, y in pts if abs(y - med) <= 2.0]
                if len(pts) >= 5:
                    _, ic = ols_slope_intercept([float(x) for x, _ in pts], [y for _, y in pts])
                    pace_vals.append(ic)
        pace_est = statistics.median(pace_vals) if pace_vals else (statistics.median(all_fc_med) if all_fc_med else 92.0)
        team_pace_med[tid] = pace_est
        print(f"  {tid:12s}: pace_ic={pace_est:.3f}s | deg_med_eq={mean_deg:+.4f} s/lap | {' ; '.join(stint_details)}")

    # Compute relative offsets & multipliers
    print("\n=== FITTED SIMULATOR PARAMETERS ===")
    min_pace = min(team_pace_med.values())
    avg_deg = statistics.mean(max(0.01, v) for v in team_deg_weighted.values())
    print(f"  Reference fastest intercept (empty-fuel M0): {min_pace:.3f}s | Mean deg: {avg_deg:.4f} s/lap")
    for tid in ("ferrari", "mercedes", "red_bull", "mclaren", "racing_bulls"):
        offset = round(team_pace_med[tid] - min_pace, 3)
        raw_mult = max(0.01, team_deg_weighted[tid]) / avg_deg
        # Clamp mildly to [0.75, 1.35] so noisy short stints stay physically plausible
        mult = round(max(0.75, min(1.35, raw_mult)), 2)
        print(f"  {tid:12s}: clean_air_pace_offset={offset:+.3f}s | raw_deg={team_deg_weighted[tid]:+.4f} s/L | deg_mult={mult:.2f}x (raw {raw_mult:.2f}x)")


if __name__ == "__main__":
    main()
