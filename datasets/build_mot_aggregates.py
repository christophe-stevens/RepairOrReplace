"""One-off aggregation job: collapses the full DVSA/DfT 2025 MOT result+item
extracts (8.7GB of raw per-test rows, every UK make/model) down to small
per-(make, model, age_bucket) summary tables that keep everything the engine
(Engine/io_mot.py, weibull.py) actually consumes, for every make/model, not
just the one the original CLI call happened to query.

Run once against the original zips, then the zips can be deleted; outputs are
checked into datasets/ instead. See datasets/README_aggregates.md.
"""
import sys
import os
import csv
import time

ENGINE_DIR = r"D:\CODE\RepairOrReplace\Engine"
DATA_DIR = r"D:\CODE\RepairOrReplace\datasets"
sys.path.insert(0, ENGINE_DIR)

import io_mot  # noqa: E402

RESULT_ZIP = os.path.join(DATA_DIR, "dft_test_result_extracts_2025.zip")
ITEM_ZIP = os.path.join(DATA_DIR, "dft_test_item_extracts_2025.zip")
MONTHS = [f"2025{m:02d}" for m in range(1, 13)]
MAX_AGE = 20

joint_counts = {}   # (make, model, age_bucket, outcome) -> count
mileage_sum = {}    # (make, model, age_bucket) -> sum of test_mileage
rfr_counts = {}     # (make, model, age_bucket, rfr_type_code) -> count

t_start = time.time()
for month in MONTHS:
    t0 = time.time()
    fail_meta = {}  # test_id -> (make, model, age_bucket), this month only
    n_result = 0
    for row in io_mot._iter_zip_csv(RESULT_ZIP, [month], "dft_test_result_extract_{}.csv"):
        result = row.get("test_result")
        if result not in io_mot.FAIL_RESULTS and result not in io_mot.PASS_RESULTS:
            continue
        try:
            age = io_mot._age_years(row["first_use_date"], row["test_date"])
        except (ValueError, KeyError):
            continue
        bucket = max(0, min(MAX_AGE, int(age)))
        outcome = "fail" if result in io_mot.FAIL_RESULTS else "pass"
        make = (row.get("make") or "").strip().upper()
        model = (row.get("model") or "").strip()
        key = (make, model, bucket, outcome)
        joint_counts[key] = joint_counts.get(key, 0) + 1
        try:
            mkey = (make, model, bucket)
            mileage_sum[mkey] = mileage_sum.get(mkey, 0) + int(row.get("test_mileage") or 0)
        except ValueError:
            pass
        n_result += 1
        if outcome == "fail":
            fail_meta[row["test_id"]] = (make, model, bucket)

    n_item = 0
    n_matched = 0
    for row in io_mot._iter_zip_csv(ITEM_ZIP, [month], "dft_test_item_extract_{}.csv"):
        n_item += 1
        meta = fail_meta.get(row.get("test_id"))
        if meta is None:
            continue
        make, model, bucket = meta
        code = row.get("rfr_type_code", "?")
        key = (make, model, bucket, code)
        rfr_counts[key] = rfr_counts.get(key, 0) + 1
        n_matched += 1

    print(f"{month}: result_rows={n_result} failed={len(fail_meta)} "
          f"item_rows={n_item} matched={n_matched} "
          f"({time.time() - t0:.1f}s, total joint_keys={len(joint_counts)})",
          flush=True)

print(f"\nDone in {time.time() - t_start:.1f}s")
print(f"joint_counts keys: {len(joint_counts)}")
print(f"mileage_sum keys: {len(mileage_sum)}")
print(f"rfr_counts keys: {len(rfr_counts)}")

out1 = os.path.join(DATA_DIR, "mot_joint_counts_2025.csv")
with open(out1, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["make", "model", "age_years", "outcome", "count"])
    for (mk, md, ab, outcome), c in sorted(joint_counts.items()):
        w.writerow([mk, md, ab, outcome, c])

out1b = os.path.join(DATA_DIR, "mot_mileage_2025.csv")
with open(out1b, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["make", "model", "age_years", "mileage_sum"])
    for (mk, md, ab), s in sorted(mileage_sum.items()):
        w.writerow([mk, md, ab, s])

out2 = os.path.join(DATA_DIR, "mot_rfr_counts_2025.csv")
with open(out2, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["make", "model", "age_years", "rfr_type_code", "count"])
    for (mk, md, ab, code), c in sorted(rfr_counts.items()):
        w.writerow([mk, md, ab, code, c])

print(f"wrote {out1}")
print(f"wrote {out2}")
