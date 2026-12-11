"""DVLA VEH0120 licensed-vehicle stock, as a coarse sanity check on fleet size.

This is a stock snapshot across many model years, not a single birth-year cohort,
so it is used only to eyeball how many of a make/model are still on the road /
SORN right now -- not as the primary survival estimator (that's weibull.py, fit
from the MOT pass/fail history instead).

Reads datasets/df_VEH0120_GB.csv, trimmed down from the full DVLA VEH0120
bulk table to just Make, Model and the most recent 8 quarters (Licensed and
SORN rows pre-summed) -- the only columns this module ever reads. See
datasets/README_datasets.md for provenance.
"""
import csv


def fleet_counts(csv_path, make, model_contains, n_quarters=8):
    make = make.upper()
    model_contains = model_contains.upper()
    totals = {}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        quarters = header[2:2 + n_quarters]
        for row in reader:
            if len(row) < 2 or row[0].upper() != make:
                continue
            if model_contains not in row[1].upper():
                continue
            for q, val in zip(quarters, row[2:2 + n_quarters]):
                v = int(val) if val.strip().isdigit() else 0
                totals[q] = totals.get(q, 0) + v
    return totals
