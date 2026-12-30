#!/usr/bin/env python3
"""Text-door benchmark (0.8.0). Legacy measured live on unmodified
0.7.0, 2026-12-30: both JSON text doors used plain json.load, so
duplicate keys silently last-won. Gate scenario door: a candidate file
carrying "cost_ratio": 0.8 first and "cost_ratio": 20 second loaded as
20 and the gate PASSED with zero violations (the weakened value a
human auditor reads first never reached the parser's result); the
escaped spelling "cost\\u005fratio" duplicated the same way;
identical-value duplicates loaded; duplicate assume_dry_history
false->true loaded as true. Model door: a model.json text with a
duplicate "acc" ({"delta": 0.0} first, real acc second), a duplicate
"sha256" (bogus first, real second) or a nested duplicate acc.delta
(0.0 first, real second) all loaded AND the sha256 checksum still
verified, because the checksum is computed over the already-collapsed
parsed dict. Hostile text crashed unnamed: 5000-digit int ->
ValueError (int-conversion limit, no field named), depth-10000
nesting -> RecursionError traceback, invalid UTF-8 ->
UnicodeDecodeError, lone surrogate in place loaded silently. Other
text doors: backtest CSV with a duplicated rain_1d header exited 0
with the first column silently dropped (columns printed as
"rain_1d, place"), invalid UTF-8 and a missing file tracebacked
exit 1; assess with --cost-ratio 20 --cost-ratio 0.8 silently
last-won and flipped the storm example CLOSE -> OPEN, exit 0.
NaN/Infinity/1e999 in known numeric fields were already refused
downstream by the finite-number checks; 0.8.0 refuses them at the
text door by token name as well.

Pre-registered bars for 0.8.0, fixed before the fix was written:
  B1  gate scenario JSON door refuses duplicate keys by name at any
      depth, incl. escaped spellings and identical values, and
      refuses NaN/Infinity/-Infinity/1e999 tokens by name — so a
      weakening can no longer hide behind a duplicate key.
  B2  model artifact door refuses duplicate keys by name (top-level
      acc/sha256, nested acc.delta) and NaN/1e999 tokens, even when
      the collapsed dict would still pass the sha256 checksum.
  B3  hostile text at both JSON doors (5000-digit int, nesting
      deeper than 100, invalid UTF-8, lone surrogate) is refused by
      name; via the gate CLI that is exit 3, never a traceback.
  B4  other text doors: backtest CSV duplicate header column,
      invalid UTF-8 and missing file refused by name, exit 3;
      repeated CLI options (assess/gate) refused by name, exit 3.
  B5  controls byte-identical to 0.7.0: canonical assess output
      sha256 a5ee7ef7... (measured on 0.7.0), gate identical PASS,
      regressed fails with the same five violations, info output
      sha256 ed3af644..., shipped model loads.

Writes docs/text-door.json; exits 1 if any bar fails."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from wadishield.features import InputContractError  # noqa: E402
from wadishield.gate import compare_scenarios, load_scenario  # noqa: E402
from wadishield.model import ModelContractError, parse_model_artifact  # noqa: E402

BASE_PATH = os.path.join(ROOT, "examples/ci-gate/baseline.json")
REG_PATH = os.path.join(ROOT, "examples/ci-gate/regressed.json")
BASE_TEXT = open(BASE_PATH, encoding="utf-8").read()
BASE = json.loads(BASE_TEXT)
MODEL_TEXT = open(os.path.join(ROOT, "src/wadishield/data/model.json"),
                  encoding="utf-8").read()
TMP = tempfile.mkdtemp(prefix="wadishield-text-door-")


def write(name, data):
    path = os.path.join(TMP, name)
    with open(path, "wb" if isinstance(data, bytes) else "w") as fh:
        fh.write(data)
    return path


def dup_scenario(key, first, second):
    rest = {k: v for k, v in BASE.items() if k != key}
    return ("{" + json.dumps(key) + ": " + json.dumps(first) + ", "
            + json.dumps(rest)[1:-1] + ", " + json.dumps(key) + ": "
            + json.dumps(second) + "}")


def gate_outcome(text):
    try:
        cand = load_scenario(write("cand.json", text))
        result = compare_scenarios(load_scenario(BASE_PATH), cand)
    except InputContractError as exc:
        return {"outcome": "refused", "error": str(exc)}
    except Exception as exc:  # unnamed crash = bar failure, recorded
        return {"outcome": "crashed", "error": f"{type(exc).__name__}: {exc}"}
    return {"outcome": "pass" if result["passed"] else "fail",
            "violations": result["violations"]}


def model_outcome(text):
    raw = text if isinstance(text, bytes) else text.encode("utf-8")
    try:
        m = parse_model_artifact(raw)
    except ModelContractError as exc:
        return {"outcome": "refused", "error": str(exc)}
    except Exception as exc:
        return {"outcome": "crashed", "error": f"{type(exc).__name__}: {exc}"}
    return {"outcome": "loaded", "acc_delta": m["acc"]["delta"]}


def run_cli(*args):
    env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}
    r = subprocess.run([sys.executable, "-m", "wadishield", *args],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    return {"exit": r.returncode,
            "stdout_sha256": hashlib.sha256(r.stdout.encode()).hexdigest(),
            "output": (r.stdout + r.stderr).strip()}


out = {"legacy_0.7.0_measured": {
           "gate_dup_cost_ratio_0.8_then_20": "loaded as 20, GATE PASS, "
               "0 violations (weakening hidden)",
           "gate_dup_cost_ratio_20_then_0.8": "loaded as 0.8, fail, "
               "2 violations",
           "gate_escaped_dup_cost_ratio": "loaded as 0.8 silently",
           "gate_identical_dup_cost_ratio": "loaded silently",
           "gate_dup_assume_dry_history_false_true": "loaded as true",
           "model_dup_acc_delta0_then_real": "loaded, checksum verified",
           "model_dup_sha256_bogus_then_real": "loaded, checksum verified",
           "model_nested_dup_acc_delta_0_then_real":
               "loaded, checksum verified",
           "nan_infinity_1e999_known_fields":
               "already refused downstream by finite checks",
           "int_5000_digit": "unnamed ValueError (conversion limit)",
           "nesting_depth_10000": "RecursionError traceback",
           "invalid_utf8": "UnicodeDecodeError",
           "lone_surrogate_place": "loaded silently",
           "backtest_dup_header_rain_1d": "exit 0, first column dropped",
           "backtest_invalid_utf8_or_missing": "traceback, exit 1",
           "assess_dup_cost_ratio_20_then_0.8":
               "CLOSE -> OPEN, exit 0 (silent last-wins)"},
       "fixed_0.8.0": {}}
fixed = out["fixed_0.8.0"]


def swap(text, pattern, repl):
    """Regex swap that fails loudly if the fixture formatting differs
    (the GitHub copy of baseline.json is minified, local is pretty)."""
    out, n = re.subn(pattern, lambda m: repl, text, count=1)
    assert n == 1 and out != text, pattern
    return out

# B1: gate scenario door.
b1_cases = {
    "dup_cost_ratio_0.8_then_20": dup_scenario("cost_ratio", 0.8, 20),
    "dup_cost_ratio_20_then_0.8": dup_scenario("cost_ratio", 20, 0.8),
    "escaped_dup_cost_ratio":
        '{"cost_ratio": 20, '
        + json.dumps({k: v for k, v in BASE.items()
                      if k != "cost_ratio"})[1:-1]
        + ', "cost\\u005fratio": 0.8}',
    "identical_dup_cost_ratio": dup_scenario("cost_ratio", 20, 20),
    "dup_assume_dry_history": dup_scenario("assume_dry_history",
                                           False, True),
    "dup_et0_null_then_measured": dup_scenario("et0", None, BASE["et0"]),
    "nan_cost_ratio": swap(BASE_TEXT, r'"cost_ratio"\s*:\s*20', '"cost_ratio": NaN'),
    "infinity_cost_ratio": swap(BASE_TEXT, r'"cost_ratio"\s*:\s*20',
                                             '"cost_ratio": Infinity'),
    "overflow_cost_ratio": swap(BASE_TEXT, r'"cost_ratio"\s*:\s*20',
                                             '"cost_ratio": 1e999'),
}
b1 = {name: gate_outcome(text) for name, text in b1_cases.items()}
fixed["B1_gate_door"] = b1
bar1 = all(v["outcome"] == "refused" for v in b1.values())

# B2: model artifact door.
delta = json.loads(MODEL_TEXT)["acc"]["delta"]
b2_cases = {
    "dup_acc": '{"acc": {"delta": 0.0}, ' + MODEL_TEXT.strip()[1:],
    "dup_sha256": '{"sha256": "' + "0" * 64 + '", '
                  + MODEL_TEXT.strip()[1:],
    "nested_dup_acc_delta": MODEL_TEXT.replace(
        '"delta": ' + repr(delta), '"delta": 0.0, "delta": ' + repr(delta),
        1),
    "nan_init_log_odds": MODEL_TEXT.replace(
        repr(json.loads(MODEL_TEXT)["init_log_odds"]), "NaN", 1),
    "overflow_init_log_odds": MODEL_TEXT.replace(
        repr(json.loads(MODEL_TEXT)["init_log_odds"]), "1e999", 1),
}
b2 = {name: model_outcome(text) for name, text in b2_cases.items()}
fixed["B2_model_door"] = b2
bar2 = all(v["outcome"] == "refused" for v in b2.values())

# B3: hostile text at both doors + gate CLI exit 3.
big = "9" * 5000
deep = "[" * 10000 + "]" * 10000
b3_gate = {
    "int_5000_digit": gate_outcome(swap(BASE_TEXT, r'"cost_ratio"\s*:\s*20',
                          '"cost_ratio": ' + big)),
    "nesting_depth_10000": gate_outcome('{"rain": ' + deep + "}"),
    "lone_surrogate_place": gate_outcome(swap(BASE_TEXT, r'"place"\s*:\s*"Wadi crossing"',
                          r'"place": "\ud800"')),
}
# invalid UTF-8 needs a bytes file, not the str path above
try:
    load_scenario(write("bad.json", b'{"rain": [0], "place": "\xff\xfe"}'))
    b3_gate["invalid_utf8"] = {"outcome": "loaded"}
except InputContractError as exc:
    b3_gate["invalid_utf8"] = {"outcome": "refused", "error": str(exc)}
except Exception as exc:
    b3_gate["invalid_utf8"] = {"outcome": "crashed",
                               "error": f"{type(exc).__name__}: {exc}"}
b3_model = {
    "int_5000_digit": model_outcome(MODEL_TEXT.replace(
        '"trained_basins": 24', '"trained_basins": ' + big, 1)),
    "nesting_depth_10000": model_outcome('{"x": ' + deep + "}"),
    "invalid_utf8": model_outcome(b'{"version": "\xff"}'),
    "lone_surrogate": model_outcome(MODEL_TEXT.replace(
        '"version": "0.3.0"', '"version": "\\ud800"', 1)),
}
dup_path = write("dup.json", dup_scenario("cost_ratio", 0.8, 20))
b3_cli = run_cli("gate", "--baseline", "examples/ci-gate/baseline.json",
                 "--candidate", dup_path)
fixed["B3_hostile"] = {"gate": b3_gate, "model": b3_model,
                       "gate_cli_dup": b3_cli}
bar3 = (all(v["outcome"] == "refused" for v in b3_gate.values())
        and all(v["outcome"] == "refused" for v in b3_model.values())
        and b3_cli["exit"] == 3 and "Traceback" not in b3_cli["output"])

# B4: CSV + repeated CLI options.
rain_arg = ",".join(str(x) for x in BASE["rain"])
et0_arg = ",".join(str(x) for x in BASE["et0"])
b4 = {
    "backtest_dup_header": run_cli(
        "backtest", write("bt.csv", "rain_1d,rain_1d,place\n35,0,A\n")),
    "backtest_invalid_utf8": run_cli(
        "backtest", write("bt2.csv", b"rain_1d\n\xff\n")),
    "backtest_missing_file": run_cli("backtest",
                                     os.path.join(TMP, "nope.csv")),
    "assess_dup_cost_ratio": run_cli(
        "assess", "--rain", rain_arg, "--et0", et0_arg,
        "--cost-ratio", "20", "--cost-ratio", "0.8"),
    "gate_dup_baseline_flag": run_cli(
        "gate", "--baseline", "examples/ci-gate/baseline.json",
        "--baseline", "examples/ci-gate/regressed.json",
        "--candidate", "examples/ci-gate/baseline.json"),
}
fixed["B4_other_doors"] = b4
bar4 = all(v["exit"] == 3 and "Traceback" not in v["output"]
           for v in b4.values())

# B5: controls byte-identical to 0.7.0 measurements.
assess_ctl = run_cli("assess", "--rain", rain_arg, "--et0", et0_arg)
info_ctl = run_cli("info")
identical = compare_scenarios(load_scenario(BASE_PATH),
                              load_scenario(BASE_PATH))
regressed = compare_scenarios(load_scenario(BASE_PATH),
                              load_scenario(REG_PATH))
fixed["B5_controls"] = {
    "assess_stdout_sha256": assess_ctl["stdout_sha256"],
    "assess_sha256_0.7.0":
        "a5ee7ef7d16d6dbcc693aea5b7b692b553b6ca9dcedcb534fc90b2698ad46ce1",
    "info_stdout_sha256": info_ctl["stdout_sha256"],
    "info_sha256_0.7.0":
        "ed3af644fcd3934cbdfaea7e7809c0c611a97021f5515db9897848bde59bb838",
    "gate_identical_passed": identical["passed"],
    "gate_regressed_violations": len(regressed["violations"]),
    "shipped_model_loaded": model_outcome(MODEL_TEXT)["outcome"],
}
bar5 = (assess_ctl["stdout_sha256"]
        == fixed["B5_controls"]["assess_sha256_0.7.0"]
        and info_ctl["stdout_sha256"]
        == fixed["B5_controls"]["info_sha256_0.7.0"]
        and identical["passed"] and len(regressed["violations"]) == 5
        and fixed["B5_controls"]["shipped_model_loaded"] == "loaded")

fixed["bars"] = {"B1_gate_door_refuses_duplicates_and_tokens": bar1,
                 "B2_model_door_refuses_duplicates_and_tokens": bar2,
                 "B3_hostile_text_named_refusal_exit_3": bar3,
                 "B4_csv_and_cli_option_doors": bar4,
                 "B5_controls_byte_identical": bar5}
fixed["residual"] = (
    "Identical-value duplicate keys are refused too (a file that says "
    "the same thing twice is still ambiguous to other parsers). The "
    "dict-level APIs (compare_scenarios/validate_model on already-"
    "parsed dicts) bypass the text door by construction. Repeated "
    "CLI options are refused, including repeated boolean flags. "
    "Headline LOBO metrics unchanged, not re-run.")
with open(os.path.join(ROOT, "docs", "text-door.json"), "w",
          encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps(out, indent=1))
print("bars:", fixed["bars"])
sys.exit(0 if all(fixed["bars"].values()) else 1)
