"""Readers for the pre-aggregated DVSA/DfT 2025 MOT summary tables.

The original raw extracts (dft_test_result_extracts_2025.zip,
dft_test_item_extracts_2025.zip -- 8.7GB, every UK MOT test in 2025) were
collapsed once, across all makes/models, into small per-(make, model,
age_years) summary CSVs in datasets/ so the project fits a 500MB budget.
See datasets/README_datasets.md for provenance and
datasets/build_mot_aggregates.py for the exact aggregation performed.
Collapsing first by (make, model, age, outcome) and filtering by make/model
afterwards gives identical counts to filtering the raw rows first, so this
is a lossless cache of what the engine actually used, for every make/model.
"""
import csv

FAIL_RESULTS = {"F", "PRS"}
PASS_RESULTS = {"P"}


def _matches(row, make, model_contains):
    if row["make"].upper() != make:
        return False
    if model_contains and model_contains not in row["model"].upper():
        return False
    return True


def build_joint_table(joint_csv_path, make, model_contains=None, max_age=20):
    """Joint distribution of (age_bucket, outcome) -> count for one make/model,
    read from mot_joint_counts_2025.csv."""
    make = make.upper()
    model_contains = model_contains.upper() if model_contains else None
    joint = {}
    n_seen = 0
    with open(joint_csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not _matches(row, make, model_contains):
                continue
            bucket = max(0, min(max_age, int(row["age_years"])))
            count = int(row["count"])
            key = (bucket, row["outcome"])
            joint[key] = joint.get(key, 0) + count
            n_seen += count
    return joint, n_seen


def mileage_by_age(mileage_csv_path, make, model_contains=None, max_age=20):
    """Per-age-bucket summed test_mileage for one make/model, read from
    mot_mileage_2025.csv."""
    make = make.upper()
    model_contains = model_contains.upper() if model_contains else None
    mileage_sum = {}
    with open(mileage_csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not _matches(row, make, model_contains):
                continue
            bucket = max(0, min(max_age, int(row["age_years"])))
            mileage_sum[bucket] = mileage_sum.get(bucket, 0) + int(row["mileage_sum"])
    return mileage_sum


def summarize_rfr_types(rfr_csv_path, make, model_contains=None):
    """Reason-for-rejection type counts (A/F/M/P) for failed tests of one
    make/model, read from mot_rfr_counts_2025.csv."""
    make = make.upper()
    model_contains = model_contains.upper() if model_contains else None
    counts = {}
    with open(rfr_csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not _matches(row, make, model_contains):
                continue
            code = row["rfr_type_code"]
            counts[code] = counts.get(code, 0) + int(row["count"])
    return counts
