"""Sheet-contract benchmark (0.5.0).

Legacy numbers were measured live on unmodified 0.4.0 before the fix
(preregistered in the run notes): 20 inconsistent/invalid decision records
fed to render_sheet; 17 printed a sheet, 3 crashed unnamed. This script
re-runs the same grid against the fixed code and writes
docs/sheet-contract.json. Clean assess()->decide()->render_sheet must still
print the identical verdict numbers.
"""
import copy, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from wadishield.model import assess, model
from wadishield.policy import decide
from wadishield.report import render_sheet, SheetContractError

rain = [0] * 14 + [4, 8, 12, 6, 10, 18, 35]
res = assess(rain, None, 200, 250.0, 0.15)
dec = decide(res["probability"], model()["acc"]["delta"])

CASES = []
def case(name, mut, place="Wadi X", issued="2026-12-26 20:00 UTC"):
    r, d = copy.deepcopy(res), copy.deepcopy(dec)
    mut(r, d)
    CASES.append((name, r, d, place, issued))

case("tier OPEN at p=0.9", lambda r, d: (r.update(probability=0.9, safety_bound=0.95), d.update(tier="OPEN", close=False)))
case("tier CLOSE at p=0.001", lambda r, d: (r.update(probability=0.001, safety_bound=0.01), d.update(tier="CLOSE", close=True)))
case("safety_bound below probability", lambda r, d: r.update(safety_bound=0.01))
case("threshold 9.99", lambda r, d: d.update(threshold=9.99))
case("threshold -0.5", lambda r, d: d.update(threshold=-0.5))
case("cost_ratio -5", lambda r, d: d.update(cost_ratio=-5))
case("cost_ratio inconsistent with threshold", lambda r, d: d.update(cost_ratio=1.0))
case("close contradicts tier", lambda r, d: d.update(close=False))
case("WATCH although p>=threshold", lambda r, d: d.update(tier="WATCH", close=False))
case("feature NaN", lambda r, d: r["features"].update(rain_1d=float("nan")))
case("feature string", lambda r, d: r["features"].update(rain_1d="wet"))
case("features empty", lambda r, d: r.update(features={}))
case("missing model_version", lambda r, d: r.pop("model_version"))
case("trained_basins -3", lambda r, d: r.update(trained_basins=-3))
case("assumed_dry_days -2", lambda r, d: r.update(assumed_dry_days=-2))
case("et0_assumed 'false' string", lambda r, d: r.update(et0_assumed="false"))
case("place empty", lambda r, d: None, place="")
case("place int", lambda r, d: None, place=42)
case("issued_at backdated format", lambda r, d: None, issued="1999-01-01")
case("issued_at garbage", lambda r, d: None, issued="yesterday-ish")

rows, refused = [], 0
for name, r, d, place, issued in CASES:
    try:
        render_sheet(r, d, place, issued_at=issued)
        rows.append({"case": name, "fixed": "PRINTED"})
    except SheetContractError as e:
        refused += 1
        rows.append({"case": name, "fixed": f"refused: {e}"})

clean = render_sheet(res, dec, "Wadi X", issued_at="2026-12-26 20:00 UTC")
verdict = re.search(r'class="verdict">([^<]+)', clean).group(1)
out = {
    "release": "0.5.0",
    "legacy_0.4.0_measured_live": {
        "records": 20, "printed": 17, "unnamed_crashes": 3,
        "worst": "CROSSING OPEN printed at probability 0.9; CLOSE printed "
                 "at p=0.001; threshold 999% printed; backdated issued_at "
                 "accepted; missing model_version crashed with bare KeyError"},
    "fixed": {"records": len(CASES), "refused_by_name": refused, "rows": rows},
    "clean_control": {"probability": round(res["probability"], 4),
                      "safety_bound": round(res["safety_bound"], 4),
                      "tier": dec["tier"], "verdict": verdict},
    "residuals": ["a fully self-consistent fabricated record still prints "
                  "(the sheet is evidence, not a signature)",
                  "extra keys in result/decision are ignored",
                  "threshold/cost_ratio consistency allows 1e-3 rounding"],
}
path = os.path.join(os.path.dirname(__file__), "..", "docs", "sheet-contract.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2, ensure_ascii=False)
print(f"fixed refused {refused}/{len(CASES)} by name; clean verdict {verdict!r} "
      f"p={res['probability']:.4f} tier={dec['tier']}")
