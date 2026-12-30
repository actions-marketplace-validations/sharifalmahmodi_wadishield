# WadiShield — flash-flood danger nowcast & crossing-closure gate for arid basins

**A dry wadi crossing can become lethal from rain that fell upstream, out of
sight. WadiShield turns daily rain into a calibrated danger probability and a
CLOSE / WATCH / OPEN decision for crossings with no gauge — offline, in
English and Arabic.**

![CI](https://github.com/sharifalmahmodi/wadishield/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

## Measured result (real instrument labels, basin never seen)
Leave-one-basin-out over **24 arid gauges, 182,602 basin-days (2005–2025)**,
labels from USGS daily discharge, rain from Open-Meteo ERA5:

| Model (identical rows/labels) | AUC | Avg. precision |
|---|---:|---:|
| Climatology | 0.500 | 0.004 (base rate) |
| 3-day rain total | 0.883 | 0.056 |
| SCS-CN runoff, original fixed CN | 0.621 | 0.069 |
| SCS-CN runoff, antecedent-moisture modified | 0.667 | 0.083 |
| Logistic regression (from scratch) | 0.943 | 0.105 |
| **WadiShield** | **0.949** | **0.121** |

Median per-basin AUC **0.937**; temporal holdout (train ≤2018, test 2019+)
AUC **0.945**. Danger = flash surge today: discharge above the basin's
98th-percentile danger level (2005–2015 regime) **and** at least doubling vs
yesterday. Full tables, ablations, policy frontier and error analysis:
[docs/benchmarks.md](docs/benchmarks.md). Raw evaluation:
[docs/evaluation.json](docs/evaluation.json).

![CLI](docs/screenshots/01-cli-assess.png)
![Leave-one-basin-out AUC](docs/screenshots/02-lobo-auc.png)
![Baselines and policy frontier](docs/screenshots/03-baselines-policy.png)

## Quick start
```bash
pip install git+https://github.com/sharifalmahmodi/wadishield
wadishield assess --rain 0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,6,14,22,35,28,40 \
  --area-km2 250 --aridity 0.15 \
  --place "Wadi crossing" --html sheet.html   # Arabic/English crossing sheet
```
Rain = daily mm oldest..newest, last value = today (observed or forecast),
**21 days minimum** — antecedent wetness is a core input, and missing days
are not dry days (see 0.2.0 below).
`--fail-on-close` exits 2 on CLOSE for automation/CI. Zero runtime
dependencies; works offline on any laptop.

## 0.2.0 — missing history is not dry history
0.1.0 silently padded a short rain series with zeros: the documented
7-value example fabricated 14 dry antecedent days. Measured on 36,527 real
basin-days with the shipped model, giving only the last 7 days flipped
**1.91% of decisions — every flip a downgrade — and downgraded 25.4% of
WATCH/CLOSE alerts** (14 days: 0.93%/12.4%; 3 days: 3.22%/42.8%). 0.2.0
refuses fewer than 21 days unless `--assume-dry-history` explicitly declares
the unobserved days dry, and the assumption is printed in the output
(`assumed_dry_days`, `et0_assumed`). Negative/NaN/inf rain, misaligned ET0,
and out-of-range area/aridity/day-of-year are refused with the field named
(CLI exit 3); `decide()` refuses NaN/out-of-range probabilities. Full-21-day
predictions are unchanged; the misnamed `rain_30d` feature (a 21-day sum)
is renamed `rain_21d`. Evidence: [docs/history-contract.json](docs/history-contract.json),
rerun with `scripts/history_contract_benchmark.py`.

![History contract](docs/screenshots/04-history-contract.png)
*Rendering of real benchmark output (docs/history-contract.json).*

## 0.3.0 — a blank day is not a deleted day; the window is 21 days

Three silent-input defects, measured on 25,608 real basin-days with the
shipped model (legacy 0.2.0 behaviour reproduced in the benchmark script).
(1) The CLI parser **deleted empty comma tokens**: a 30-day series with 3
blank (missing) days was compressed, shifting every earlier day — **173
tier flips (0.68%), 96 dangerous downgrades, 5.19% of WATCH/CLOSE alerts
downgraded**. 0.3.0 refuses a blank token by position (exit 3). (2) Training
always used exactly 21 days, but longer supplied series fed all antecedent
days to WMI/dry-spell; measured impact was small (0 flips, max |dp| 0.0033
at 42/60/90 days — printed, not inflated), and 0.3.0 now uses exactly the
last 21 days and declares `window_days`/`days_ignored`, so the same last
21 days always give the identical probability. (3) `--cost-ratio nan`
silently produced threshold NaN and tier OPEN even at p=0.9 (automation
gate never trips); non-finite/non-positive costs, string/bool series and
NaN features are now refused by name. The Arabic/English sheet now prints
its assumptions (assumed-dry days, assumed ET0, ignored older days) instead
of showing a bare verdict. Clean 21-day predictions are unchanged.
Evidence: [docs/window-contract.json](docs/window-contract.json), rerun
with `scripts/window_contract_benchmark.py`.

![Window contract](docs/screenshots/05-window-contract.png)
*Rendering of real benchmark output (docs/window-contract.json).*

## 0.4.0 — a corrupted model file is not a model

The shipped `model.json` was loaded with **no validation**: its `features`
list was never compared with the runtime feature order, and no checksum
bound the artifact. Measured on a 26-case one-field mutation grid scored on
a wet CLOSE example (p=0.4647; legacy 0.3.0 load reproduced in the benchmark
script): **23/26 mutations were silently scored** and **6 dropped the tier
from CLOSE to OPEN** (negated Platt slope, negative/zero learning rates,
empty stumps, swapped left/right, shifted intercept). 0.4.0 validates the
artifact on load — schema, exact feature order, finite parameters, positive
Platt slope and learning rates, ACC delta in [0, 1], no unknown keys — and
verifies a `sha256` checksum over the canonical artifact, refusing by field
name (`ModelContractError`). Schema alone refuses 21/26; the remaining 5 are
schema-valid but wrong values, which the shipped checksum catches (25/26 in
the grid, the 26th being the tampered-checksum case itself). The crossing
sheet is now dated ("valid only for the assessed day") and its audit hash
binds the full decision record — inputs, assumptions, model version — not
only {probability, place, tier}. Clean probabilities are unchanged
(0.4647 before/after); headline LOBO metrics unchanged, declared not re-run.
Evidence: [docs/artifact-integrity.json](docs/artifact-integrity.json),
rerun with `scripts/artifact_integrity_benchmark.py`.

![Artifact integrity](docs/screenshots/06-artifact-integrity.png)
*Rendering of real benchmark output (docs/artifact-integrity.json).*

## 0.5.0 — the sheet must agree with its own numbers

Inputs (0.2.0), window/parsing (0.3.0) and the model artifact (0.4.0) were
validated, but the printed decision record was trusted. Measured live on
0.4.0 with 20 inconsistent/invalid records: **17 printed a sheet and 3
crashed unnamed** — including **"CROSSING OPEN" at probability 0.9**, CLOSE
at p=0.001, a 999% threshold, a safety bound below the probability, a
backdated `issued_at`, and a bare `KeyError` for a missing model version.
0.5.0 validates the whole record before printing (`SheetContractError`):
tier/close/probability/bound/threshold/cost-ratio must be mutually
consistent with `decide()` semantics, features must be finite numbers,
place/model/trained-basins/assumption counters well-formed, and a supplied
`issued_at` must be a real `%Y-%m-%d %H:%M UTC` timestamp. The fixed grid
refuses 20/20 by field name; the clean sheet is unchanged (p=0.4647, CLOSE).
Declared residual: a fully self-consistent fabricated record still prints —
the sheet is evidence, not a signature. Evidence:
[docs/sheet-contract.json](docs/sheet-contract.json), rerun with
`scripts/sheet_contract_benchmark.py`.

![Sheet contract](docs/screenshots/07-sheet-contract.png)
*Rendering of real benchmark output (docs/sheet-contract.json).*

## 0.6.0 — a config change must not silently open the crossing

`assess --fail-on-close` judges one configuration; it cannot see a
*regression*. Measured live on 0.5.0 with the storm example (p=0.4647):
lowering `--cost-ratio` 20→1 raised the Bayes threshold 0.0476→0.5 and
downgraded **CLOSE→WATCH with exit 0** even under `--fail-on-close`;
0.8 gave OPEN, also exit 0. 0.6.0 adds
`wadishield gate --baseline B.json --candidate C.json`: both scenarios
are assessed on the **identical storm, basin and day** (any difference
refused by name, exit 3), and the gate fails (exit 1) naming each
protective weakening — cost ratio lowered, measured ET0 dropped to the
assumed series, `assume_dry_history` newly declared — plus tier
downgrade, closure-threshold rise (>1pp) or safety-bound drop (>2pp)
beyond operator thresholds. Shipped fixtures: identical scenario passes
(CLOSE, p=0.5567, bound 0.5971); the weakened candidate (cost 20→1, ET0
dropped) fails with five named violations (CLOSE→WATCH, threshold
+45.24pp, bound −9.19pp). The composite GitHub Action gains the same
gate mode (`baseline:`/`candidate:` inputs; assess mode unchanged), and
CI runs the shipped action on the passing pair and asserts the weakened
pair exits 1. Declared residual: a policy gate over one crossing
scenario; thresholds are operator choice. Headline LOBO metrics
unchanged, declared not re-run. Evidence:
[docs/ci-gate.json](docs/ci-gate.json), rerun with
`scripts/ci_gate_benchmark.py`.

![CI gate](docs/screenshots/08-ci-gate.png)
*Rendering of real gate output (docs/ci-gate.json).*

## 0.7.0 — the gate's own parameters are part of the contract

The 0.6.0 gate validated the scenarios but not its own thresholds.
Measured live on 0.6.0: the weakened candidate **passed with zero
violations** under `max_tier_drop=NaN`,
`max_threshold_increase_pp=NaN`, `max_bound_drop_pp=inf`,
`allow_protective_change="false"` — the truthy string alone suppressed
both named protective weakenings (5→3 violations), a single NaN/inf
threshold silently removed its own check (5→4), string thresholds
crashed unnamed, and the CLI full-disarm combination printed
`GATE PASS`, exit 0. 0.7.0 validates the gate parameters before
scoring and refuses invalid values **by parameter name** (CLI exit 3):
`max_tier_drop` an integer ≥0, the pp thresholds finite numbers ≥0,
`allow_protective_change` a real bool. Invalid parameters 20/20
refused by name; controls unchanged (identical passes, weakened fails
with the same five violations). Declared residual: explicit large
*finite* thresholds remain an operator choice. Headline LOBO metrics
unchanged, declared not re-run. Evidence:
[docs/gate-contract.json](docs/gate-contract.json), rerun with
`scripts/gate_contract_benchmark.py`.

![Gate contract](docs/screenshots/09-gate-contract.png)
*Rendering of real benchmark/CLI output (docs/gate-contract.json).*

## 0.8.0 — a file must not say two things at once

Both JSON doors used plain `json.load`, which silently keeps only the
last of duplicate keys. Measured live on 0.7.0: a candidate scenario
carrying `"cost_ratio": 0.8` first and `"cost_ratio": 20` second
loaded as 20 and the CI gate **passed with zero violations** — the
weakened value an auditor reads first never reached the result (the
escaped spelling `"cost\u005fratio"` duplicated the same way). A
`model.json` with a duplicate `acc` (delta 0.0 first) or duplicate
`sha256` (bogus first) loaded with the checksum still verifying,
because the checksum covers the already-collapsed parsed dict.
5000-digit integers, depth-10000 nesting and invalid UTF-8 crashed
unnamed; a lone surrogate loaded silently; a duplicated `rain_1d`
CSV header exited 0 dropping the first column; and
`--cost-ratio 20 --cost-ratio 0.8` flipped CLOSE → OPEN, exit 0.
0.8.0 parses every text door strictly and refuses **by name**
(exit 3): duplicate keys at any depth (escaped and identical-value
included), `NaN`/`Infinity`/`1e999` tokens, oversized integers,
deep nesting, invalid UTF-8, lone surrogates, duplicate CSV headers
and repeated CLI options. Controls are byte-identical to 0.7.0
(canonical assess output sha256 `a5ee7ef7…`). Declared residuals:
identical-value duplicates are refused too, and the dict-level APIs
bypass the text door by construction. Headline LOBO metrics
unchanged, declared not re-run. Evidence:
[docs/text-door.json](docs/text-door.json), rerun with
`scripts/text_door_benchmark.py`.

![Text door](docs/screenshots/10-text-door.png)
*PIL rendering of real benchmark output (docs/text-door.json), labelled
in the image — not a terminal screenshot.*

## How it works
- **Modified known algorithm:** SCS Curve Number runoff with CN driven by a
  Wadi Memory Index (evaporation-decayed antecedent rain) — dry beds absorb,
  pre-wetted beds run off. Before/after above: AUC 0.621 → 0.667, AP +21%.
- **Model:** gradient-boosted stumps implemented from scratch (histogram
  splits, logistic loss), Platt-calibrated per fold, exported as auditable
  JSON. No ML library at training or runtime.
- **Original algorithm — ACC (Asymmetric Conformal Closure):** Bayes
  threshold from a declared missed-flood:false-closure cost ratio (default
  20:1) plus a probability inflation `delta` calibrated on held-out basins
  for missed-danger tolerance. CLOSE on the point probability, WATCH on the
  bound. Split-basin backtest: WATCH-or-CLOSE on 5.8–7.0% of days catches
  74–83% of flash surges. Provenance/ablations: [docs/algorithms.md](docs/algorithms.md).

## Honest limits (read before use)
Screening/decision aid, **not an official warning system**; official
warnings and eyes on the water override it, and never cross flowing water.
Daily resolution (not minute-scale), point/basin rain can miss upstream
cells, snowmelt and dam-release floods are out of scope, training basins are
arid US gauges — Arabian-wadi transfer is a pilot to validate, not a claim.
One basin (Manti Creek, UT) fails badly (AUC 0.382) and four snowmelt basins
had no surge events; both are printed, not hidden, in the benchmark.

## Who pays / roadmap
Municipalities, road authorities, civil defense and flood-season NGOs own
crossing decisions; paid basin-calibration packs (local fitting, thresholds,
training) sit around the open core — no customers/revenue claimed yet.
Roadmap by user value: basin-average satellite rain input, hourly nowcast
where data quality proves out, Arabian-wadi pilot with a local partner,
SMS/WhatsApp sheet delivery. Prior art & market: [docs/prior-art-and-market.md](docs/prior-art-and-market.md).

## Reproduce
```bash
python scripts/fetch_data.py   # USGS (public domain) + Open-Meteo (CC BY 4.0)
python scripts/train.py --workdir data-work --out docs/evaluation.json --export-model
```
Built with AI assistance; every number above is from the shipped evaluation
script on real data. MIT license.
