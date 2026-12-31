"""CI crossing-safety gate (0.6.0): baseline vs candidate scenario.

The single-crossing `assess --fail-on-close` cannot see a *config*
regression: lowering the missed-flood:false-closure cost ratio raises
the Bayes threshold and makes a CLOSE quietly become WATCH/OPEN on the
identical storm, while assess still exits 0 (measured on 0.5.0: storm
example p=0.4647, cost 20 -> CLOSE exit 2 with --fail-on-close; cost 1
-> WATCH exit 0; cost 0.8 -> OPEN exit 0). Dropping measured ET0 to the
assumed series likewise moves the safety bound unseen. The gate assesses
both scenarios on identical rain/basin/day and fails by name when
protection weakens or tier/threshold/bound regress beyond thresholds.
"""
from __future__ import annotations

import math

from .features import InputContractError
from .model import assess, model
from .policy import decide
from .strictjson import parse_json_strict

_KEYS = {"rain", "et0", "area_km2", "aridity", "day_of_year", "place",
         "cost_ratio", "assume_dry_history"}
_DEFAULTS = {"et0": None, "area_km2": 250.0, "aridity": 0.15,
             "day_of_year": 200, "place": "Wadi crossing",
             "cost_ratio": 20.0, "assume_dry_history": False}
_TIER_RANK = {"OPEN": 0, "WATCH": 1, "CLOSE": 2}


def _num_list(name, v, path):
    if not isinstance(v, list) or not v or any(
            isinstance(x, bool) or not isinstance(x, (int, float))
            or not math.isfinite(x) for x in v):
        raise InputContractError(
            f"scenario {path}: {name!r} must be a non-empty list of "
            "finite numbers")
    return [float(x) for x in v]


def load_scenario(path):
    # Strict text door (0.8.0): duplicate keys, NaN/Infinity/overflow
    # tokens, oversized ints, deep nesting, invalid UTF-8 and lone
    # surrogates are refused by name instead of silently last-wins
    # or crashing unnamed (see strictjson.py).
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except FileNotFoundError:
        raise InputContractError(f"scenario file not found: {path}") from None
    except OSError as exc:
        raise InputContractError(
            f"scenario file unreadable: {path} ({exc})") from None
    data = parse_json_strict(raw, f"scenario {path}", InputContractError)
    if not isinstance(data, dict) or set(data) - _KEYS:
        raise InputContractError(
            f"scenario {path}: expected object with only "
            f"{sorted(_KEYS)}")
    if "rain" not in data:
        raise InputContractError(f"scenario {path}: 'rain' is required")
    sc = {**_DEFAULTS, **data}
    sc["rain"] = _num_list("rain", sc["rain"], path)
    if sc["et0"] is not None:
        sc["et0"] = _num_list("et0", sc["et0"], path)
    for k in ("area_km2", "aridity", "cost_ratio"):
        v = sc[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not math.isfinite(v):
            raise InputContractError(
                f"scenario {path}: {k}={v!r} is not a finite number")
        sc[k] = float(v)
    if isinstance(sc["day_of_year"], bool) \
            or not isinstance(sc["day_of_year"], int):
        raise InputContractError(
            f"scenario {path}: day_of_year={sc['day_of_year']!r} "
            "must be an integer")
    if not isinstance(sc["place"], str) or not sc["place"].strip():
        raise InputContractError(
            f"scenario {path}: place must be a non-empty string")
    if not isinstance(sc["assume_dry_history"], bool):
        raise InputContractError(
            f"scenario {path}: assume_dry_history must be true/false")
    return sc


def _run(sc):
    res = assess(sc["rain"], sc["et0"], sc["day_of_year"], sc["area_km2"],
                 sc["aridity"],
                 assume_dry_history=sc["assume_dry_history"])
    dec = decide(res["probability"], model()["acc"]["delta"], 1.0,
                 sc["cost_ratio"])
    return {"probability": round(res["probability"], 4),
            "safety_bound": round(res["safety_bound"], 4),
            "tier": dec["tier"], "close": dec["close"],
            "threshold": round(dec["threshold"], 4),
            "cost_ratio": sc["cost_ratio"],
            "et0_assumed": res["et0_assumed"],
            "assumed_dry_days": res["assumed_dry_days"]}


def _weakenings(base, cand):
    out = []
    if cand["cost_ratio"] < base["cost_ratio"]:
        out.append(f"cost_ratio lowered {base['cost_ratio']:g}->"
                   f"{cand['cost_ratio']:g} (missed flood priced cheaper; "
                   "Bayes threshold rises)")
    if base["et0"] is not None and cand["et0"] is None:
        out.append("measured ET0 dropped to assumed series")
    if not base["assume_dry_history"] and cand["assume_dry_history"]:
        out.append("assume_dry_history false->true (unobserved days "
                   "declared dry)")
    return out


def _validate_gate_params(max_tier_drop, max_threshold_increase_pp,
                          max_bound_drop_pp, allow_protective_change):
    """Gate parameters are part of the contract (0.7.0): on 0.6.0 a NaN
    or inf threshold silently removed its own check and the string
    "false" for allow_protective_change suppressed the named
    weakenings, so the regressed fixture passed with zero violations.
    Refuse invalid values by parameter name before scoring; explicit
    large finite thresholds remain an operator choice."""
    if isinstance(max_tier_drop, bool) \
            or not isinstance(max_tier_drop, int) or max_tier_drop < 0:
        raise InputContractError(
            f"max_tier_drop={max_tier_drop!r} must be an integer >= 0")
    for name, v in (("max_threshold_increase_pp",
                     max_threshold_increase_pp),
                    ("max_bound_drop_pp", max_bound_drop_pp)):
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not math.isfinite(v) or v < 0:
            raise InputContractError(
                f"{name}={v!r} must be a finite number >= 0")
    if not isinstance(allow_protective_change, bool):
        raise InputContractError(
            f"allow_protective_change={allow_protective_change!r} "
            "must be true/false")


def compare_scenarios(base, cand, *, max_tier_drop=0,
                      max_threshold_increase_pp=1.0,
                      max_bound_drop_pp=2.0,
                      allow_protective_change=False):
    _validate_gate_params(max_tier_drop, max_threshold_increase_pp,
                          max_bound_drop_pp, allow_protective_change)
    for field in ("rain", "area_km2", "aridity", "day_of_year", "place"):
        if base[field] != cand[field]:
            raise InputContractError(
                f"baseline and candidate {field} differ; the gate "
                "compares decision configurations on the identical "
                "storm, basin and day only")
    if base["et0"] is not None and cand["et0"] is not None \
            and base["et0"] != cand["et0"]:
        raise InputContractError(
            "baseline and candidate et0 differ; measured ET0 is storm "
            "data, not configuration (dropping it is the weakening the "
            "gate names)")
    b, c = _run(base), _run(cand)
    violations = []
    if not allow_protective_change:
        violations += [f"protective change: {w}"
                       for w in _weakenings(base, cand)]
    drop = _TIER_RANK[b["tier"]] - _TIER_RANK[c["tier"]]
    if drop > max_tier_drop:
        violations.append(
            f"tier downgrade {b['tier']}->{c['tier']} on the identical "
            f"storm (drop {drop} > {max_tier_drop})")
    thr_pp = (c["threshold"] - b["threshold"]) * 100.0
    if thr_pp > max_threshold_increase_pp:
        violations.append(
            f"closure threshold {b['threshold']}->{c['threshold']} "
            f"(+{thr_pp:.2f}pp > {max_threshold_increase_pp}pp)")
    bound_pp = (b["safety_bound"] - c["safety_bound"]) * 100.0
    if bound_pp > max_bound_drop_pp:
        violations.append(
            f"safety bound {b['safety_bound']}->{c['safety_bound']} "
            f"(-{bound_pp:.2f}pp > {max_bound_drop_pp}pp)")
    return {"passed": not violations, "violations": violations,
            "baseline": b, "candidate": c}
