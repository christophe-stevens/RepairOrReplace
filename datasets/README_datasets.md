# datasets/ — sources and provenance

This folder is capped at ~500MB, so the two raw DVSA/DfT MOT extracts
(8.7GB combined, originally `dft_test_result_extracts_2025.zip` and
`dft_test_item_extracts_2025.zip`) have been **deleted** and replaced with
small pre-aggregated summary tables that contain everything the engine
(`Engine/io_mot.py`) actually reads from them. See "Aggregated files" below.

## Files kept, but trimmed

- **`df_VEH0120_GB.csv`** (4.3MB, was 65MB) — DVLA VEH0120 licensed-vehicle
  stock by make/model/quarter. Used by `Engine/fleet.py` as a coarse "how
  many of these are still on the road" sanity check. Source: DVLA vehicle
  licensing statistics (VEH0120 table), published by the Department for
  Transport.

  The original bulk table has 92 columns (`BodyType, Make, GenModel, Model,
  Fuel, LicenceStatus` + one column per quarter back to 1994) and one row
  per `(make, model, licence status)`. `Engine/fleet.py` only ever reads
  `Make`, `Model` and the 8 most recent quarters, and sums Licensed+SORN
  together regardless. This file was reduced on 2025-12-11 to just those
  columns, with the `Licensed`/`SORN` row pairs pre-summed, dropping
  `BodyType`, `GenModel`, `Fuel`, `LicenceStatus` and every quarter older
  than the 8 most recent — verified to produce byte-identical
  `fleet_counts()` output to the original file for FORD/FOCUS before the
  original was replaced. `Engine/fleet.py`'s column indices were updated to
  match (`Make, Model, quarter1..quarter8` instead of the original 6
  metadata columns + quarters at offset 6). If a future use needs the
  dropped fields (e.g. splitting Licensed vs. SORN, or older quarters),
  re-download the VEH0120 bulk CSV from DVLA/DfT vehicle licensing
  statistics.
- **`use_car_datasets.zip`** (1.1MB) — per-brand UK used-car listing CSVs
  (year/price/mileage/model), used by `Engine/prices.py` to fit the
  age/mileage → used-price valuation curve. Source: a Kaggle "UK used car
  listings" dataset (per-brand CSVs such as `ford.csv`, `audi.csv`, etc.).
- **`SPPI INDEX OUTPUT DOMESTIC - G4520 ... .csv`** (3KB) — ONS Services
  Producer Price Index for "Maintenance and repair services of motor
  vehicles" (2015=100). Used by `Engine/prices.py` to inflate repair-cost
  estimates to current prices. Source: Office for National Statistics (ONS)
  SPPI series G4520.
- **`Euro_6_latest_11-12-2026.zip`** (124KB) — Euro 6 emissions standard
  reference data. Not currently read by any Engine module; kept for future
  use, negligible size.

## Aggregated files (replace the deleted raw MOT extracts)

**Original source (now deleted):** DVSA/DfT anonymised MOT testing data —
monthly "test result" and "test item" bulk extracts for calendar year 2025,
covering every MOT test carried out in Great Britain (one row per test /
per reason-for-rejection). Files were named
`dft_test_result_extract_YYYYMM.csv` and `dft_test_item_extract_YYYYMM.csv`,
zipped as `dft_test_result_extracts_2025.zip` (4.6GB, ~42.5M rows across
Jan–Dec 2025) and `dft_test_item_extracts_2025.zip` (4.1GB, ~88.5M rows).

**How the aggregates were produced:** `build_mot_aggregates.py` (kept in
this folder for reference/reproducibility — it will only run again if the
original zips are re-downloaded into this folder) streamed both zips month
by month and collapsed every row into per-`(make, model, age_years)`
summary counts, joining the item extract to the result extract via
`test_id` to attribute reason-for-rejection codes to the failed test's
make/model/age. This is lossless for everything the engine uses: grouping
by `(make, model, age, outcome)` first and filtering by make/model at query
time afterwards gives identical counts to filtering the raw rows first
(verified by an independent re-scan of the raw zip for FORD/FOCUS: both
paths produce exactly 1,104,839 matching rows). Generated 2025-12-11.

- **`mot_joint_counts_2025.csv`** — columns `make, model, age_years,
  outcome, count`. `age_years` is age at test date in completed years,
  clipped to 0-20. Outcome is pass or fail: fail results count as fail,
  pass results count as pass, and a few other result types are excluded
  entirely, matching the original filter. One row per
  `(make, model, age_years, outcome)` combination with count greater than
  zero, full 2025 calendar year, about 208 thousand rows, 6.5MB. One Moto
  Guzzi model row that previously had no separating spaces between its
  name parts has been merged into the equivalent row that already used
  spaces, for the same make, age and outcome, with counts and mileage
  summed.

`build_mot_aggregates.py` originally also wrote two further files,
`mot_mileage_2025.csv` (per-age mileage sums) and `mot_rfr_counts_2025.csv`
(reason-for-rejection type counts for failed tests). Neither was ever read
by any Engine code — `io_mot.py` had `mileage_by_age()` and
`summarize_rfr_types()` loaders for them, but `cli.py` never called either
— so both files (322K rows combined) were deleted on 2025-12-11 and the
two unused loader functions removed from `io_mot.py`, to keep this folder
small and quick for tooling to scan. If a future feature needs either, the
script still shows exactly how to rebuild them from the raw extracts (see
"How the aggregates were produced" above) — they'd just need the original
zips re-downloaded first.

## Code changes made to use these instead of the raw zips

`Engine/io_mot.py` was rewritten to read these three CSVs directly
(`build_joint_table`, `mileage_by_age`, `summarize_rfr_types`) instead of
streaming the zips month-by-month (`stream_results`/`stream_items` and the
old row-at-a-time `build_joint_table` are gone). `Engine/cli.py` was
updated to point at `mot_joint_counts_2025.csv` and dropped the `--months`
flag, since the aggregate is a single full-2025 total rather than
per-month files. No other engine logic (Weibull fit, decision math,
pricing) changed.
