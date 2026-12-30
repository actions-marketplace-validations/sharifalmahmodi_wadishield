# Changelog
## 0.8.0 — 2026-12-30
Strict text doors: both JSON doors (gate scenario, model artifact)
parse through strictjson.parse_json_strict and refuse by name
duplicate keys at any depth (incl. escaped spellings and identical
values), NaN/Infinity/-Infinity tokens, float overflow (1e999),
integers over 30 digits, nesting over 100, invalid UTF-8 and lone
surrogates; backtest CSV duplicate header columns / invalid UTF-8 /
missing file and repeated CLI options are refused by name (exit 3).
Measured live on unmodified 0.7.0: a candidate scenario carrying
"cost_ratio": 0.8 then "cost_ratio": 20 loaded as 20 and the gate
PASSED with zero violations (plain json.load last-wins; escaped
"cost\u005fratio" duplicated the same way); a model.json with a
duplicate acc (delta 0.0 first) or duplicate sha256 (bogus first)
loaded with the checksum still verifying, since it covers the
collapsed parsed dict; 5000-digit ints, depth-10000 nesting and
invalid UTF-8 crashed unnamed, a lone surrogate loaded silently;
backtest CSV duplicated rain_1d header exited 0 dropping the first
column; --cost-ratio 20 --cost-ratio 0.8 flipped CLOSE -> OPEN
exit 0. NaN/Infinity/1e999 in known fields were already refused
downstream and are now refused at the door by token name too.
After: bars B1-B5 pass, controls byte-identical (canonical assess
stdout sha256 a5ee7ef7... unchanged from 0.7.0, identical gate PASS,
regressed five violations). Residuals declared: identical-value
duplicates refused too; dict-level APIs bypass the text door by
construction; repeated boolean flags refused. Headline LOBO metrics
unchanged, declared not re-run. Evidence: docs/text-door.json.
## 0.7.0 — 2026-12-30
Gate contract: compare_scenarios validates its own gate parameters
before scoring and refuses invalid values by parameter name
(InputContractError, CLI exit 3) — max_tier_drop an integer >= 0
(bool/float/string refused), max_threshold_increase_pp and
max_bound_drop_pp finite numbers >= 0 (bool/NaN/inf/string refused),
allow_protective_change a real bool. Measured live on unmodified
0.6.0 with the shipped fixtures (baseline CLOSE p=0.5567, regressed
five violations): the regressed candidate passed with zero violations
under max_tier_drop=NaN, max_threshold_increase_pp=NaN,
max_bound_drop_pp=inf, allow_protective_change="false" (the truthy
string alone suppressed both protective weakenings, 5 -> 3); a single
NaN/inf threshold silently removed its own check (5 -> 4); string
thresholds crashed unnamed (TypeError); max_tier_drop=True acted as 1.
CLI: single --max-threshold-increase-pp nan exited 1 with that check
silently disarmed, the full disarm combination printed GATE PASS
exit 0. After: invalid parameters 20/20 refused by name, CLI nan/inf/
negative exit 3 including the full combination, controls unchanged
(identical passes, regressed fails with the same five violations,
allow_protective_change=True leaves three). Residual declared:
explicit large finite thresholds remain an operator choice and can
still pass a weakened candidate when declared in finite numbers.
Headline metrics unchanged, declared not re-run. Evidence:
docs/gate-contract.json.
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
