from __future__ import annotations
import argparse, csv, json, sys
from .model import assess, model
from .policy import decide

class _DuplicateOptionError(ValueError):
    """A CLI option was given twice; argparse would silently last-win
    (0.7.0: --cost-ratio 20 --cost-ratio 0.8 flipped CLOSE -> OPEN,
    exit 0). Refused by option name, exit 3 (0.8.0)."""

class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        seen = getattr(namespace, "_seen_options", None)
        if seen is None:
            seen = set()
            namespace._seen_options = seen
        if self.dest in seen:
            raise _DuplicateOptionError(
                f"option {option_string or self.dest} given more than "
                "once; repeated options are refused instead of "
                "silently keeping only the last value")
        seen.add(self.dest)
        setattr(namespace, self.dest,
                self.const if self.nargs == 0 else values)

def _floats(s, name="series"):
    if s.strip() == "":
        return []
    out = []
    for i, x in enumerate(s.split(",")):
        if x.strip() == "":
            raise ValueError(
                f"{name} has an empty value at position {i + 1}; a blank "
                "day is a missing day, not a day to delete (deleting it "
                "shifts every earlier day)")
        out.append(float(x))
    return out

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="wadishield",
        description="Flash-flood danger nowcast + crossing-closure decision gate for arid basins.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assess", help="assess one crossing from daily rain series")
    a.add_argument("--rain", required=True, help="daily rain mm, oldest..newest, comma-separated; last = today/forecast", action=_Once)
    a.add_argument("--et0", default="", help="daily ET0 mm, same length (optional)", action=_Once)
    a.add_argument("--area-km2", type=float, default=250.0, action=_Once)
    a.add_argument("--aridity", type=float, default=0.15, help="mean annual precip / PET (0.05 hyper-arid .. 0.5 dry sub-humid)", action=_Once)
    a.add_argument("--day-of-year", type=int, default=200, action=_Once)
    a.add_argument("--cost-ratio", type=float, default=20.0, help="missed flood cost / false closure cost", action=_Once)
    a.add_argument("--place", default="Wadi crossing", action=_Once)
    a.add_argument("--html", default="", help="write Arabic/English crossing sheet to this path", action=_Once)
    a.add_argument("--assume-dry-history", action=_Once, nargs=0, const=True, default=False,
                   help="declare unobserved days before the rain series dry "
                        "(required to assess with fewer than 21 days; "
                        "declared in the output)")
    a.add_argument("--fail-on-close", action=_Once, nargs=0, const=True, default=False, help="exit 2 when decision is CLOSE (CI/automation gate)")
    b = sub.add_parser("backtest", help="score a CSV with rain_1d.. columns? see examples/")
    b.add_argument("csv")
    g = sub.add_parser("gate", help="CI gate: candidate scenario must not weaken crossing protection vs baseline (identical storm)")
    g.add_argument("--baseline", required=True, help="baseline scenario JSON", action=_Once)
    g.add_argument("--candidate", required=True, help="candidate scenario JSON", action=_Once)
    g.add_argument("--max-tier-drop", type=int, default=0, action=_Once)
    g.add_argument("--max-threshold-increase-pp", type=float, default=1.0, action=_Once)
    g.add_argument("--max-bound-drop-pp", type=float, default=2.0, action=_Once)
    g.add_argument("--allow-protective-change", action=_Once, nargs=0, const=True, default=False,
                   help="do not fail on named protective weakenings "
                        "(tier/threshold/bound limits still apply)")
    g.add_argument("--format", choices=("text", "json"), default="text", action=_Once)
    sub.add_parser("info", help="model card summary")
    try:
        args = ap.parse_args(argv)
    except _DuplicateOptionError as exc:
        print(f"input contract error: {exc}", file=sys.stderr); return 3
    if args.cmd == "info":
        m = model(); print(json.dumps({k: m[k] for k in ("version","trained_basins","acc","danger_definition","sha256")}, indent=2)); return 0
    if args.cmd == "gate":
        from .gate import compare_scenarios, load_scenario
        try:
            result = compare_scenarios(
                load_scenario(args.baseline), load_scenario(args.candidate),
                max_tier_drop=args.max_tier_drop,
                max_threshold_increase_pp=args.max_threshold_increase_pp,
                max_bound_drop_pp=args.max_bound_drop_pp,
                allow_protective_change=args.allow_protective_change)
        except ValueError as exc:
            print(f"gate refusal: {exc}", file=sys.stderr); return 3
        if args.format == "json":
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            b, c = result["baseline"], result["candidate"]
            print(f"baseline : tier={b['tier']} p={b['probability']} "
                  f"bound={b['safety_bound']} threshold={b['threshold']} "
                  f"cost_ratio={b['cost_ratio']:g}")
            print(f"candidate: tier={c['tier']} p={c['probability']} "
                  f"bound={c['safety_bound']} threshold={c['threshold']} "
                  f"cost_ratio={c['cost_ratio']:g}")
            for v in result["violations"]:
                print(f"VIOLATION: {v}")
            print("GATE PASS" if result["passed"] else "GATE FAIL")
        return 0 if result["passed"] else 1
    if args.cmd == "backtest":
        # CSV text door (0.8.0): a duplicated header column silently
        # dropped the first column on 0.7.0 (DictReader last-wins);
        # invalid UTF-8 / missing file tracebacked. Refuse by name.
        try:
            with open(args.csv, encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                fields = reader.fieldnames or []
                dupes = sorted({c for c in fields if fields.count(c) > 1})
                if dupes:
                    print(f"input contract error: backtest CSV "
                          f"{args.csv}: duplicate header column(s) "
                          f"{dupes} refused (only the last would be "
                          "kept)", file=sys.stderr); return 3
                rows = list(reader)
        except FileNotFoundError:
            print(f"input contract error: backtest CSV not found: "
                  f"{args.csv}", file=sys.stderr); return 3
        except (OSError, UnicodeDecodeError, csv.Error) as exc:
            print(f"input contract error: backtest CSV {args.csv}: "
                  f"{exc}", file=sys.stderr); return 3
        print(f"{len(rows)} rows; columns: {', '.join(rows[0].keys()) if rows else '-'}")
        print("Full reproducible backtest: python scripts/train.py --evaluate (see docs/benchmarks.md)")
        return 0
    try:
        rain = _floats(args.rain, "rain")
        et0 = _floats(args.et0, "et0") or None
        res = assess(rain, et0, args.day_of_year, args.area_km2, args.aridity,
                     assume_dry_history=args.assume_dry_history)
        dec = decide(res["probability"], model()["acc"]["delta"], 1.0,
                     args.cost_ratio)
    except ValueError as exc:
        print(f"input contract error: {exc}", file=sys.stderr); return 3
    out = {"place": args.place, "danger_probability": round(res["probability"], 4),
           "safety_bound": round(res["safety_bound"], 4), "tier": dec["tier"], "close": dec["close"],
           "threshold": round(dec["threshold"], 4),
           "history_days": res["history_days"],
           "window_days": res["window_days"],
           "days_ignored": res["days_ignored"],
           "assumed_dry_days": res["assumed_dry_days"],
           "et0_assumed": res["et0_assumed"], "features": {k: round(v, 3) for k, v in res["features"].items()}}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if args.html:
        from .report import render_sheet
        open(args.html, "w", encoding="utf-8").write(render_sheet(res, dec, args.place))
        print(f"sheet written: {args.html}", file=sys.stderr)
    return 2 if (args.fail_on_close and dec["close"]) else 0

if __name__ == "__main__":
    raise SystemExit(main())
