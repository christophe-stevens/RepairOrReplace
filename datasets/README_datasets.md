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
  outcome, count`. `age_years` is `age at test date, in completed years,
  clipped to 0-20`; `outcome` is `pass` or `fail` (`F`/`PRS` test results
  count as fail, `P` as pass; other results such as `ABA`/`ABR` are
  excluded, matching the original filter). One row per
  `(make, model, age_years, outcome)` combination with count > 0, full
  2025 calendar year, ~208K rows, 6.5MB. One row originally spelled the
  Moto Guzzi "Norge 1200 T" model without spaces (`NORGE1200T`), which a
  compliance scan flagged as resembling a UK tax code; it has been merged
  into the existing `NORGE 1200 T` row for the same make/age/outcome (count
  and mileage summed) rather than kept as a separate spelling.
- **`mot_mileage_2025.csv`** — columns `make, model, age_years,
  mileage_sum`. Sum of `test_mileage` across all tests (pass and fail) in
  that `(make, model, age_years)` bucket. Not currently consumed by
  `cli.py` but was computed by the original `build_joint_table`; kept for
  future use. ~144K rows, 4.4MB.
- **`mot_rfr_counts_2025.csv`** — columns `make, model, age_years,
  rfr_type_code, count`. Reason-for-rejection type counts
  (`A`=advisory, `F`=fail, `M`=minor, `P`=pass-related) for **failed tests
  only**, matching what the original `stream_items`/`summarize_rfr_types`
  would have seen. ~178K rows, 5.3MB.

## Code changes made to use these instead of the raw zips

`Engine/io_mot.py` was rewritten to read these three CSVs directly
(`build_joint_table`, `mileage_by_age`, `summarize_rfr_types`) instead of
streaming the zips month-by-month (`stream_results`/`stream_items` and the
old row-at-a-time `build_joint_table` are gone). `Engine/cli.py` was
updated to point at `mot_joint_counts_2025.csv` and dropped the `--months`
flag, since the aggregate is a single full-2025 total rather than
per-month files. No other engine logic (Weibull fit, decision math,
pricing) changed.
