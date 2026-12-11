"""Repair-cost inflation (ONS SPPI) and used-car valuation curve (Kaggle UK listings)."""
import csv
import zipfile
import numpy as np
import pandas as pd

# Rough UK parts+labour ranges (GBP, 2024 prices) for common failure categories.
# Seed values only -- replace with PriceMyRepair/ClickMechanic quotes for real use.
DEFAULT_REPAIR_COSTS = {
    "clutch": 650, "timing_belt": 450, "brakes": 220, "suspension": 320,
    "dpf": 900, "turbo": 1200, "alternator": 350, "gearbox": 1800,
    "tyres_steering": 150, "emissions_other": 400,
}


def load_sppi(csv_path):
    idx = {}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            if len(row) != 2:
                continue
            key = row[0].strip('"')
            if key.isdigit() and len(key) == 4:
                idx[int(key)] = float(row[1])
    return idx


def inflate_cost(cost, from_year, sppi):
    if not sppi:
        return cost
    latest_year = max(sppi)
    if from_year not in sppi:
        from_year = min(sppi, key=lambda y: abs(y - from_year))
    return cost * sppi[latest_year] / sppi[from_year]


def load_used_prices(zip_path, brand_file, model_contains=None):
    with zipfile.ZipFile(zip_path) as z:
        with z.open(brand_file) as f:
            df = pd.read_csv(f)
    df.columns = [c.strip() for c in df.columns]
    df["model"] = df["model"].astype(str).str.strip()
    if model_contains:
        df = df[df["model"].str.upper().str.contains(model_contains.upper())]
    df = df[["year", "price", "mileage"]].apply(pd.to_numeric, errors="coerce").dropna()
    return df


def fit_valuation_curve(df, current_year, floor_value=300.0):
    age = (current_year - df["year"]).to_numpy(dtype=float)
    mileage = df["mileage"].to_numpy(dtype=float)
    price = df["price"].to_numpy(dtype=float)
    X = np.column_stack([np.ones_like(age), age, mileage])
    coef, *_ = np.linalg.lstsq(X, price, rcond=None)

    def value(age_years, miles):
        return max(float(coef[0] + coef[1] * age_years + coef[2] * miles), floor_value)

    return value, coef
