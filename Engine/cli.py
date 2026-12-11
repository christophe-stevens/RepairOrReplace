"""Skeleton end-to-end run: MOT joint distribution -> Weibull fit -> defect-vs-
misuse split -> used-car valuation -> repair-vs-replace decision.

Example:
    python cli.py --make FORD --model FOCUS --age 7 --mileage 85000 \
        --diag-cost 80 --repair-quote 650
"""
import argparse
import os

import io_mot
import fleet
import prices
import weibull
import decision

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")
JOINT_CSV = os.path.join(DATA_DIR, "mot_joint_counts_2025.csv")
VEH_CSV = os.path.join(DATA_DIR, "df_VEH0120_GB.csv")
SPPI_CSV = os.path.join(
    DATA_DIR,
    "SPPI INDEX OUTPUT DOMESTIC - G4520 Maintenance and repair services of motor vehicles 2015=100-111226.csv",
)
USED_CAR_ZIP = os.path.join(DATA_DIR, "use_car_datasets.zip")

BRAND_FILES = {
    "FORD": "ford.csv", "AUDI": "audi.csv", "BMW": "bmw.csv", "VW": "vw.csv",
    "VAUXHALL": "vauxhall.csv", "TOYOTA": "toyota.csv", "SKODA": "skoda.csv",
    "HYUNDAI": "hyundi.csv", "MERCEDES": "merc.csv",
}


def run(make, model, age_years, mileage, diag_cost, repair_quote,
        horizon_years=3, current_year=2026):
    print(f"\n=== MOT joint distribution: {make} {model} (2025 full-year aggregate) ===")
    joint, n_seen = io_mot.build_joint_table(JOINT_CSV, make, model_contains=model)
    n_fail = sum(c for (_a, outcome), c in joint.items() if outcome == "fail")
    print(f"tests seen: {n_seen}, failed: {n_fail}")
    for age in sorted({a for a, _ in joint}):
        f, p = joint.get((age, "fail"), 0), joint.get((age, "pass"), 0)
        print(f"  age {age:>2}y  pass={p:<6} fail={f:<6} fail_rate={f / (f + p):.2%}" if f + p else "")

    hazard, curve = weibull.life_table(joint)
    k, lam = weibull.fit_weibull(curve)
    print(f"\nFitted Weibull: k={k:.2f} lambda={lam:.1f}  "
          f"({'wear-out dominated' if k > 1 else 'early-life/random dominated'})")

    misuse_rate = 0.03
    p_defect = weibull.defect_vs_misuse(age_years, misuse_rate)
    print(f"P(manufacturing defect | failure at age {age_years}y) ~= {p_defect:.0%}  "
          f"(vs. {1 - p_defect:.0%} misuse) -- toy prior, needs CPSC/ORDR-style labels for real calibration")

    print(f"\n=== DVLA fleet stock (sanity check) ===")
    counts = fleet.fleet_counts(VEH_CSV, make, model)
    for q, v in list(counts.items())[:4]:
        print(f"  {q}: {v} licensed+SORN")

    sppi = prices.load_sppi(SPPI_CSV)
    avg_future_repair_cost = prices.inflate_cost(
        sum(prices.DEFAULT_REPAIR_COSTS.values()) / len(prices.DEFAULT_REPAIR_COSTS),
        2024, sppi,
    )
    repair_quote_inflated = prices.inflate_cost(repair_quote, current_year, sppi)

    print(f"\n=== Used-car valuation curve: {make} {model} ===")
    brand_file = BRAND_FILES.get(make.upper())
    used_price = None
    if brand_file:
        df = prices.load_used_prices(USED_CAR_ZIP, brand_file, model_contains=model)
        if len(df) >= 5:
            value_fn, coef = prices.fit_valuation_curve(df, current_year)
            used_price = value_fn(3.0, 36000)
            print(f"  rows used: {len(df)}, value(age=3y, 36k mi) = GBP {used_price:.0f}")
    if used_price is None:
        used_price = 4000.0
        print("  not enough listings for a fit -- falling back to a flat GBP 4000 placeholder")

    inputs = decision.Inputs(
        age_years=age_years, mileage=mileage, diag_cost=diag_cost,
        repair_quote=repair_quote_inflated, used_price=used_price,
        horizon_years=horizon_years, k=k, lam=lam,
        avg_future_repair_cost=avg_future_repair_cost,
    )
    cost_repair = decision.net_cost_repair(inputs)
    cost_used = decision.net_cost_replace_used(inputs)
    breakeven = decision.breakeven_repair_cost(inputs)
    p_repair_wins, mean_savings = decision.monte_carlo_compare(inputs)

    print(f"\n=== Decision ({horizon_years}y horizon) ===")
    print(f"  Repair now:        GBP {cost_repair:,.0f}")
    print(f"  Replace (used):    GBP {cost_used:,.0f}")
    print(f"  Walk-away threshold on repair quote: GBP {breakeven:,.0f}")
    print(f"  Monte Carlo: repair cheaper in {p_repair_wins:.0%} of trials "
          f"(mean saving if repair: GBP {mean_savings:,.0f})")
    print(f"  Recommendation: {'REPAIR' if cost_repair < cost_used else 'REPLACE (used)'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--make", default="FORD")
    ap.add_argument("--model", default="FOCUS")
    ap.add_argument("--age", type=float, default=7.0)
    ap.add_argument("--mileage", type=float, default=85000)
    ap.add_argument("--diag-cost", type=float, default=80)
    ap.add_argument("--repair-quote", type=float, default=650)
    ap.add_argument("--horizon", type=int, default=3)
    args = ap.parse_args()
    run(args.make, args.model, args.age, args.mileage, args.diag_cost,
        args.repair_quote, horizon_years=args.horizon)
