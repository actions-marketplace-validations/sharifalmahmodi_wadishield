#!/usr/bin/env python3
"""Gate-contract benchmark (0.7.0). Legacy measured live on unmodified
0.6.0, 2026-12-30, with the shipped examples/ci-gate fixtures (baseline
CLOSE p=0.5567 bound 0.5971 threshold 0.0476; regressed cost 20->1, ET0
dropped, WATCH, five violations): compare_scenarios validated the
scenarios but not its own gate parameters, so the regressed candidate
PASSED with zero violations under max_tier_drop=NaN,
max_threshold_increase_pp=NaN, max_bound_drop_pp=inf,
allow_protective_change="false" (the string is truthy and suppressed
both named protective weakenings: 5 -> 3 violations on its own). A
single NaN/inf threshold silently removed exactly its own check
(5 -> 4 violations, no refusal); string thresholds crashed with an
unnamed TypeError; max_tier_drop=True acted as 1 and 1.0 was accepted.
CLI: a single --max-threshold-increase-pp nan exited 1 (other
violations remained, that check silently disarmed), but the full
combination --allow-protective-change --max-tier-drop 99
--max-threshold-increase-pp nan --max-bound-drop-pp inf printed
GATE PASS, exit 0, on the regressed candidate.

Pre-registered bars for 0.7.0, fixed before the fix was written:
  B1  invalid gate parameters all refused by parameter name before
      scoring (NaN/inf/negative/string/bool thresholds, float/bool/
      string/negative max_tier_drop, non-bool allow_protective_change,
      incl. the full 0.6.0 disarm combination) — so the regressed
      candidate can never pass via invalid parameters.
  B2  CLI --max-threshold-increase-pp nan/inf, --max-bound-drop-pp
      nan/inf and negative thresholds exit 3 (refusal), including the
      full 0.6.0 disarm combination that exited 0.
  B3  controls unchanged: identical passes, regressed fails with the
      same five violations, allow_protective_change=True (real bool)
      still suppresses only the two protective violations, and
      explicit large finite thresholds remain an operator choice
      (regressed passes only when the operator says so in finite
      numbers).

Writes docs/gate-contract.json; exits 1 if any bar fails."""
import json
import math
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from wadishield.features import InputContractError  # noqa: E402
from wadishield.gate import compare_scenarios, load_scenario  # noqa: E402

BASE = load_scenario(os.path.join(ROOT, "examples/ci-gate/baseline.json"))
REG = load_scenario(os.path.join(ROOT, "examples/ci-gate/regressed.json"))


def outcome(cand, **kw):
    try:
        result = compare_scenarios(BASE, cand, **kw)
    except InputContractError as exc:
        return {"outcome": "refused", "error": str(exc)}
    return {"outcome": "pass" if result["passed"] else "fail",
            "violations": result["violations"]}


out = {"legacy_0.6.0_measured": {
           "regressed_control": "fail, 5 violations",
           "full_disarm_nan_nan_inf_string_false":
               "pass, 0 violations",
           "allow_protective_change_string_false":
               "fail, 3 violations (both protective weakenings "
               "silently suppressed)",
           "single_nan_or_inf_threshold":
               "fail, 4 violations (that check silently removed, "
               "no refusal)",
           "string_thresholds": "unnamed TypeError (all three)",
           "max_tier_drop_true": "acted as 1 (tier violation gone)",
           "max_tier_drop_1.0_float": "accepted",
           "cli_single_nan": "exit 1 (check silently disarmed)",
           "cli_full_disarm": "GATE PASS, exit 0"},
       "fixed_0.7.0": {}}
fixed = out["fixed_0.7.0"]

# B1: invalid parameters refused by name (candidate = regressed scenario).
bad_params = {
    "max_tier_drop_nan": {"max_tier_drop": math.nan},
    "max_tier_drop_inf": {"max_tier_drop": math.inf},
    "max_tier_drop_negative": {"max_tier_drop": -1},
    "max_tier_drop_float": {"max_tier_drop": 1.0},
    "max_tier_drop_bool": {"max_tier_drop": True},
    "max_tier_drop_string": {"max_tier_drop": "0"},
    "max_threshold_increase_pp_nan":
        {"max_threshold_increase_pp": math.nan},
    "max_threshold_increase_pp_inf":
        {"max_threshold_increase_pp": math.inf},
    "max_threshold_increase_pp_negative":
        {"max_threshold_increase_pp": -1.0},
    "max_threshold_increase_pp_string":
        {"max_threshold_increase_pp": "50"},
    "max_threshold_increase_pp_bool":
        {"max_threshold_increase_pp": True},
    "max_bound_drop_pp_nan": {"max_bound_drop_pp": math.nan},
    "max_bound_drop_pp_inf": {"max_bound_drop_pp": math.inf},
    "max_bound_drop_pp_negative": {"max_bound_drop_pp": -1.0},
    "max_bound_drop_pp_string": {"max_bound_drop_pp": "10"},
    "max_bound_drop_pp_bool": {"max_bound_drop_pp": True},
    "allow_protective_change_string_false":
        {"allow_protective_change": "false"},
    "allow_protective_change_int": {"allow_protective_change": 1},
    "allow_protective_change_none": {"allow_protective_change": None},
    "full_disarm_0.6.0": {"max_tier_drop": math.nan,
                          "max_threshold_increase_pp": math.nan,
                          "max_bound_drop_pp": math.inf,
                          "allow_protective_change": "false"},
}
params = {name: outcome(REG, **kw) for name, kw in bad_params.items()}
fixed["B1_invalid_params"] = params
b1 = all(v["outcome"] == "refused" for v in params.values())

# B2: CLI exits 3 on nan/inf/negative thresholds, incl. full disarm.
env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}


def run_cli(*args):
    r = subprocess.run([sys.executable, "-m", "wadishield", *args],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    return {"exit": r.returncode, "output": (r.stdout + r.stderr).strip()}


base_path = "examples/ci-gate/baseline.json"
reg_path = "examples/ci-gate/regressed.json"
cli = {
    "max_threshold_increase_pp_nan": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-threshold-increase-pp", "nan"),
    "max_threshold_increase_pp_inf": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-threshold-increase-pp", "inf"),
    "max_bound_drop_pp_nan": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-bound-drop-pp", "nan"),
    "max_bound_drop_pp_inf": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-bound-drop-pp", "inf"),
    "max_tier_drop_negative": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-tier-drop", "-1"),
    "max_threshold_increase_pp_negative": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--max-threshold-increase-pp", "-1"),
    "full_disarm_0.6.0": run_cli(
        "gate", "--baseline", base_path, "--candidate", reg_path,
        "--allow-protective-change", "--max-tier-drop", "99",
        "--max-threshold-increase-pp", "nan",
        "--max-bound-drop-pp", "inf"),
}
fixed["B2_cli"] = cli
b2 = all(v["exit"] == 3 for v in cli.values())

# B3: controls unchanged; large finite thresholds stay operator choice.
controls = {
    "identical": outcome(dict(BASE)),
    "regressed": outcome(REG),
    "allow_protective_change_true": outcome(
        REG, allow_protective_change=True),
    "explicit_large_finite": outcome(
        REG, max_tier_drop=99, max_threshold_increase_pp=1000.0,
        max_bound_drop_pp=1000.0, allow_protective_change=True),
}
fixed["B3_controls"] = controls
b3 = (controls["identical"]["outcome"] == "pass"
      and controls["regressed"]["outcome"] == "fail"
      and len(controls["regressed"]["violations"]) == 5
      and controls["allow_protective_change_true"]["outcome"] == "fail"
      and len(controls["allow_protective_change_true"]["violations"]) == 3
      and controls["explicit_large_finite"]["outcome"] == "pass")

fixed["bars"] = {"B1_invalid_params_all_refused_by_name": b1,
                 "B2_cli_exit_3": b2,
                 "B3_controls_unchanged": b3}
fixed["residual"] = ("Explicit large finite thresholds remain an "
                     "operator choice and can still pass a weakened "
                     "candidate when the operator declares them; "
                     "invalid values can no longer do it silently. "
                     "Headline LOBO metrics unchanged, not re-run.")
with open(os.path.join(ROOT, "docs", "gate-contract.json"), "w",
          encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps(out, indent=1))
print("bars:", fixed["bars"])
sys.exit(0 if all(fixed["bars"].values()) else 1)
