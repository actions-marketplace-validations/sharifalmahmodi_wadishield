# CLI reference
- `wadishield assess --rain <21+ daily mm> [--et0 ...] [--area-km2 250]
  [--aridity 0.15] [--day-of-year 220] [--cost-ratio 50] [--place NAME]
  [--assume-dry-history] [--html sheet.html] [--fail-on-close]` — JSON
  decision incl. `history_days`/`window_days`/`days_ignored`/`assumed_dry_days`/`et0_assumed`; exit 2 on
  CLOSE with the flag (automation/CI gate); exit 3 on input-contract
  violations (short history without `--assume-dry-history`, negative/NaN
  values, misaligned ET0, out-of-range area/aridity/day-of-year), with the
  offending field named on stderr.
- `wadishield gate --baseline B.json --candidate C.json
  [--max-tier-drop 0] [--max-threshold-increase-pp 1]
  [--max-bound-drop-pp 2] [--allow-protective-change]
  [--format text|json]` — CI gate over scenario JSONs (rain, et0,
  area_km2, aridity, day_of_year, place, cost_ratio,
  assume_dry_history): identical storm/basin/day required (exit 3 by
  name otherwise); exit 1 naming protective weakenings (cost_ratio
  lowered, measured ET0 dropped, assume_dry_history newly declared),
  tier downgrade, threshold rise or safety-bound drop beyond limits;
  exit 0 on pass. Scenario JSON is parsed strictly (0.8.0): duplicate
  keys, NaN/Infinity/overflow tokens, oversized integers, deep nesting,
  invalid UTF-8 and lone surrogates are refused by name, exit 3; repeated
  CLI options are refused by name, exit 3 (all commands).
- `wadishield info` — model version, basins, ACC parameters, danger def.
- `wadishield backtest file.csv` — row/column sanity; duplicate header
  columns, invalid UTF-8 and a missing file are refused by name, exit 3
  (0.8.0); full reproducible backtest is `scripts/train.py` (see benchmarks).
Rain series: daily mm oldest..newest, last value = today/forecast day.
