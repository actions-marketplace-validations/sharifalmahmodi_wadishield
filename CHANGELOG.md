# Changelog
## 0.6.0 — 2026-12-27
CI crossing-safety gate: `wadishield gate --baseline --candidate`
assesses both scenarios on the identical storm/basin/day (differences
refused by name, exit 3) and fails (exit 1) naming protective
weakenings (cost_ratio lowered, measured ET0 dropped,
assume_dry_history newly declared) plus tier downgrade,
closure-threshold rise >1pp or safety-bound drop >2pp. Measured live
on 0.5.0: cost_ratio 20->1 downgraded the storm example CLOSE->WATCH
with exit 0 even under --fail-on-close (0.8 -> OPEN, exit 0); no gate
command existed. Fixtures: identical passes (CLOSE p=0.5567 bound
0.5971), weakened fails with five named violations. Composite action
gains gate mode; CI runs the shipped action passing and asserts the
weakened pair exits 1. Residual declared: policy gate over one
crossing scenario, operator thresholds. Headline metrics unchanged,
declared not re-run. Evidence: docs/ci-gate.json.
## 0.5.0 — 2026-12-26
Sheet contract: render_sheet validates the whole decision record before
printing (SheetContractError by field name) — tier/close/probability/
safety-bound/threshold/cost-ratio mutually consistent with decide()
semantics, finite feature values, well-formed place/model_version/
trained_basins/assumption counters, issued_at a real "%Y-%m-%d %H:%M UTC"
timestamp. Measured live on 0.4.0: 17/20 inconsistent records printed
(including CROSSING OPEN at p=0.9) and 3 crashed unnamed; fixed grid
refuses 20/20, clean sheet unchanged (p=0.4647 CLOSE). Residual declared:
a fully self-consistent fabricated record still prints. Also fixed stale
__version__/CITATION version (0.3.0) to match the release.
## 0.4.0 — 2026-12-25
Artifact & sheet integrity contract: model.json validated on load (schema,
exact feature order vs FEATURE_NAMES, finite parameters, positive Platt
slope/learning rates, ACC delta in [0, 1], no unknown keys) with sha256
checksum over the canonical artifact verified; refusals named
(ModelContractError). Measured: 23/26 one-field mutations silently scored
under 0.3.0, 6 dropped a CLOSE example (p=0.4647) to OPEN; schema refuses
21/26, shipped checksum catches the schema-valid-but-wrong remainder.
Crossing sheet dated (valid only for the assessed day) and audit hash binds
the full decision record. Clean probabilities and headline metrics unchanged
(declared, not re-run). Preregistered bar B3 (schema alone refuses 26/26)
did not trip as written — recorded in docs/artifact-integrity.json.
## 0.3.0 — 2026-12-25
Window/parsing/decision contract: blank CLI tokens refused instead of
deleted (measured: 3 blanks in 30 days flipped 0.68% of tiers and
downgraded 5.19% of alerts on 25,608 real basin-days); series longer than
21 days use exactly the last 21 (training window) with `days_ignored`
declared (legacy impact small: 0 flips, max |dp| 0.0033, printed);
non-finite costs (NaN cost ratio silently forced OPEN), string/bool
series and NaN features refused by name; crossing sheet prints its
assumptions. Clean 21-day predictions unchanged.
## 0.2.0 — 2026-12-24
Input contract: rain series shorter than the 21-day training window are
refused instead of silently zero-padded as dry (measured: 7-day input
downgraded 25.4% of alerts on 36,527 real basin-days); explicit
`assume_dry_history` / `--assume-dry-history` opt-in, declared in output
(`history_days`, `assumed_dry_days`, `et0_assumed`). Negative/NaN/inf or
physically impossible rain/ET0, misaligned ET0, out-of-range
area/aridity/day-of-year refused with the field named (CLI exit 3);
`decide()` refuses NaN/out-of-range probability/delta. Feature `rain_30d`
renamed `rain_21d` (it always summed 21 days; model coefficients unchanged,
full-history predictions identical). Breaking: short-series callers must
supply 21 days or declare the dry-history assumption.
## 0.1.0 — 2026-12-20
First release: rain-only ungauged flash-flood danger model (stump boosting
from scratch), modified SCS-CN + Wadi Memory Index, ACC closure policy,
English/Arabic crossing sheet, LOBO + temporal evaluation, ablations.
Compatibility: CLI flags and JSON keys are stable within 0.x; model
artifact format versioned in `info`. Deprecations announced here one
minor release ahead.
