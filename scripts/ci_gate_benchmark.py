"""Reproduce docs/ci-gate.json: identical scenario passes, the weakened
candidate (cost_ratio 20->1, measured ET0 dropped) fails by name, and
malformed comparisons are refused by name (exit-3 class)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from wadishield.features import InputContractError
from wadishield.gate import compare_scenarios, load_scenario

ROOT = os.path.join(os.path.dirname(__file__), "..")
base = load_scenario(os.path.join(ROOT, "examples/ci-gate/baseline.json"))
regr = load_scenario(os.path.join(ROOT, "examples/ci-gate/regressed.json"))

refusals = {}
for name, cand in {
    "different_rain": dict(base, rain=[0.0] * 21),
    "different_place": dict(base, place="Other crossing"),
    "different_et0_values": dict(base, et0=[5.0] * 21),
    "different_area": dict(base, area_km2=500.0),
}.items():
    try:
        compare_scenarios(base, cand)
        refusals[name] = "NOT REFUSED"
    except InputContractError as exc:
        refusals[name] = str(exc)

out = {
    "legacy_0.5.0_measured": {
        "gate_command": "invalid choice, exit 2",
        "storm_p": 0.4647,
        "cost_20": "CLOSE, --fail-on-close exit 2",
        "cost_1": "WATCH, exit 0 even with --fail-on-close",
        "cost_0.8": "OPEN, exit 0 even with --fail-on-close",
    },
    "identical": compare_scenarios(base, dict(base)),
    "regressed": compare_scenarios(base, regr),
    "refusals_by_name": refusals,
    "residual": "Policy gate over one crossing scenario; thresholds are "
                "operator choice. Headline LOBO metrics unchanged, not re-run.",
}
path = os.path.join(ROOT, "docs", "ci-gate.json")
with open(path, "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print(json.dumps(out, indent=1))
