import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from wadishield.hydrology import scs_runoff_fixed, scs_runoff_modified, wadi_memory_index
from wadishield.features import (build_features, FEATURE_NAMES, vector,
    InputContractError)
from wadishield.policy import bayes_threshold, decide, calibrate_delta
from wadishield.report import render_sheet, audit_hash

def test_scs_fixed_zero_below_abstraction():
    assert scs_runoff_fixed(0) == 0.0
    assert scs_runoff_fixed(5, cn=75) == 0.0  # Ia ~16.9mm

def test_scs_fixed_monotone_and_bounded():
    vals = [scs_runoff_fixed(p) for p in (20, 40, 80, 160)]
    assert vals == sorted(vals) and all(v < p for v, p in zip(vals, (20,40,80,160)))

def test_modified_runoff_wet_basin_runs_off_more():
    dry = scs_runoff_modified(30, wmi=0.0)
    wet = scs_runoff_modified(30, wmi=60.0)
    assert wet > dry * 3  # pre-wetted ephemeral channel: the core adaptation

def test_wmi_recent_rain_counts_more():
    recent = wadi_memory_index([0]*13 + [20])
    old = wadi_memory_index([20] + [0]*13)
    assert recent > old > 0

def test_wmi_evaporation_shortens_memory():
    cool = wadi_memory_index([20] + [0]*13, [1.0]*14)
    hot = wadi_memory_index([20] + [0]*13, [9.0]*14)
    assert cool > hot

def test_features_complete_and_finite():
    f = build_features([0]*16+[0,0,5,12,30], [5]*21, 220, 250.0, 0.15)
    assert set(f) == set(FEATURE_NAMES)
    assert all(math.isfinite(v) for v in vector(f))
    assert f["rain_3d"] == 47.0

def test_bayes_threshold_asymmetric():
    assert abs(bayes_threshold(1, 50) - 1/51) < 1e-12
    assert bayes_threshold(1, 1) == 0.5

def test_decide_watch_on_bound_close_on_point():
    d = decide(0.005, delta=0.03, cost_false_closure=1, cost_missed_flood=50)
    assert d["tier"] == "WATCH" and d["close"] is False and abs(d["safety_bound"] - 0.035) < 1e-12
    assert decide(0.05, delta=0.03, cost_missed_flood=50)["tier"] == "CLOSE"

def test_decide_open_when_bound_low():
    assert decide(0.001, delta=0.005)["tier"] == "OPEN"

def test_calibrate_delta_meets_alpha():
    probs = [i/100 for i in range(100)]
    labels = [1 if i >= 80 else 0 for i in range(100)]
    delta = calibrate_delta(probs, labels, alpha=0.10, threshold=0.5)
    caught = sum(1 for p, y in zip(probs, labels) if y and p + delta >= 0.5)
    assert caught >= 18  # >=90% of 20 danger days
    assert calibrate_delta(probs, labels, alpha=0.0, threshold=0.5) >= delta

def test_sheet_arabic_and_verdict():
    res = {"probability": 0.4, "safety_bound": 0.45, "features": {"rain_3d": 47.0},
           "model_version": "0.1.0", "trained_basins": 20}
    dec = {"close": True, "tier": "CLOSE", "threshold": 0.0476, "cost_ratio": 20.0}
    html = render_sheet(res, dec, "Test <crossing>")
    assert "أغلقوا المعبر" in html and "CLOSE" in html
    assert "<crossing>" not in html  # escaped

def test_audit_hash_stable():
    assert audit_hash({"a": 1}) == audit_hash({"a": 1})
    assert audit_hash({"a": 1}) != audit_hash({"a": 2})

def test_model_artifact_if_present():
    path = os.path.join(os.path.dirname(__file__), "..", "src", "wadishield", "data", "model.json")
    if not os.path.exists(path):
        return
    from wadishield.model import assess
    dry = assess([0]*21, [6]*21, 220, 250.0, 0.15)
    storm = assess([0]*14 + [8, 15, 22, 30, 18, 25, 40], [5]*21, 220, 250.0, 0.15)
    assert 0 <= dry["probability"] < storm["probability"] <= 1
    assert storm["safety_bound"] >= storm["probability"]


def _raises(fn):
    try:
        fn()
    except (InputContractError, ValueError):
        return True
    return False

def test_short_history_refused_not_assumed_dry():
    # 0.1.0 silently padded missing antecedent days as dry; measured cost
    # in docs/history-contract.json (25.4% of alerts downgraded at 7 days).
    assert _raises(lambda: build_features([0]*6+[35], None, 220, 250.0, 0.15))
    f = build_features([0]*6+[35], None, 220, 250.0, 0.15,
                       assume_dry_history=True)
    assert f["rain_21d"] == 35.0 and f["dry_spell_days"] == 20.0

def test_invalid_values_refused_with_field_named():
    base = ([0]*21, [5]*21, 220, 250.0, 0.15)
    assert _raises(lambda: build_features([0]*20+[-1], *base[1:]))
    assert _raises(lambda: build_features([0]*20+[float("nan")], *base[1:]))
    assert _raises(lambda: build_features([0]*20+[float("inf")], *base[1:]))
    assert _raises(lambda: build_features(base[0], [5]*3, *base[2:]))
    assert _raises(lambda: build_features(base[0], base[1], 220, 0.0, 0.15))
    assert _raises(lambda: build_features(base[0], base[1], 220, 250.0, 5.0))
    assert _raises(lambda: build_features(base[0], base[1], 999, 250.0, 0.15))

def test_decide_refuses_nan_probability():
    assert _raises(lambda: decide(float("nan"), delta=0.04))
    assert _raises(lambda: decide(1.5, delta=0.04))

def test_assess_declares_assumptions():
    from wadishield.model import assess
    r = assess([0]*6+[35], None, 220, 250.0, 0.15, assume_dry_history=True)
    assert r["history_days"] == 7 and r["assumed_dry_days"] == 14
    assert r["et0_assumed"] is True
    r = assess([0]*21, [5]*21, 220, 250.0, 0.15)
    assert r["assumed_dry_days"] == 0 and r["et0_assumed"] is False

def test_longer_history_window_invariant_and_declared():
    # 0.3.0: training used exactly 21 days; extra supplied days are
    # ignored and declared, never fed to WMI/dry-spell.
    from wadishield.model import assess
    base = [0]*14 + [8, 15, 22, 30, 18, 25, 40]
    a = assess(base, [5]*21, 220, 250.0, 0.15)
    b = assess([50]*39 + base, [5]*60, 220, 250.0, 0.15)
    assert a["probability"] == b["probability"]
    assert b["window_days"] == 21 and b["days_ignored"] == 39
    assert a["days_ignored"] == 0

def test_blank_token_refused_not_deleted():
    from wadishield.cli import _floats, main
    assert _raises(lambda: _floats("0,0,,35", "rain"))
    assert main(["assess", "--rain", "0,0,,35"]) == 3
    assert main(["assess", "--rain", ",".join(["0"]*20 + ["40"]),
                 "--cost-ratio", "nan"]) == 3

def test_decide_refuses_nonfinite_costs():
    assert _raises(lambda: decide(0.9, 0.04, 1.0, float("nan")))
    assert _raises(lambda: decide(0.9, 0.04, 1.0, float("inf")))
    assert _raises(lambda: decide(True, 0.04))
    assert _raises(lambda: calibrate_delta([0.5], [2], 0.1, 0.5))
    assert _raises(lambda: calibrate_delta([0.5], [1], float("nan"), 0.5))

def test_string_and_bool_series_refused():
    assert _raises(lambda: build_features("0"*20 + "9", None, 220, 250, 0.15))
    assert _raises(lambda: build_features([True]*21, None, 220, 250, 0.15))
    assert _raises(lambda: build_features([0]*21, None, True, 250, 0.15))
    f = build_features([0]*21, [5]*21, 220, 250.0, 0.15)
    f["rain_1d"] = float("nan")
    assert _raises(lambda: vector(f))

def test_sheet_declares_assumptions():
    res = {"probability": 0.4, "safety_bound": 0.45,
           "features": {"rain_3d": 47.0}, "model_version": "0.3.0",
           "trained_basins": 24, "assumed_dry_days": 14,
           "et0_assumed": True, "days_ignored": 9}
    dec = {"close": True, "tier": "CLOSE", "threshold": 0.0476,
           "cost_ratio": 20.0}
    html = render_sheet(res, dec, "Wadi")
    assert "ASSUMED DRY" in html and "ET0 was assumed" in html
    assert "older" in html
    assert _raises(lambda: render_sheet(
        {**res, "probability": float("nan")}, dec, "Wadi"))

# --- 0.4.0 artifact & sheet integrity contract ---
import pytest
import copy as _copy
from wadishield.model import (validate_model, artifact_checksum,
                              ModelContractError, model as _model)

def _base():
    m = _copy.deepcopy(_model()); m.pop("sha256", None); return m

def test_shipped_artifact_valid_and_checksummed():
    m = _model(); assert m["sha256"] == artifact_checksum(m)

def test_feature_order_drift_refused():
    m = _base(); m["features"][0], m["features"][1] = \
        m["features"][1], m["features"][0]
    with pytest.raises(ModelContractError, match="features"):
        validate_model(m)

def test_inverted_platt_refused():
    m = _base(); m["platt"]["a"] = -m["platt"]["a"]
    with pytest.raises(ModelContractError, match="platt.a"):
        validate_model(m)

def test_nan_stump_and_bad_index_refused():
    m = _base(); m["stumps"][0]["threshold"] = float("nan")
    with pytest.raises(ModelContractError, match="threshold"):
        validate_model(m)
    m = _base(); m["stumps"][0]["feature"] = 99
    with pytest.raises(ModelContractError, match="feature"):
        validate_model(m)

def test_checksum_catches_plausible_edit():
    m = _base(); m["sha256"] = artifact_checksum(m)
    m["acc"]["delta"] = 0.0  # schema-valid, checksum-stale
    with pytest.raises(ModelContractError, match="checksum"):
        validate_model(m)

def test_sheet_dated_and_hash_binds_inputs():
    from wadishield.model import assess
    from wadishield.policy import decide
    from wadishield.report import render_sheet
    rain = [0]*14 + [4, 8, 12, 6, 10, 18, 35]
    res = assess(rain, None, 200, 250.0, 0.15)
    dec = decide(res["probability"], _model()["acc"]["delta"])
    html = render_sheet(res, dec, "Wadi X", issued_at="2026-12-25 15:30 UTC")
    assert "2026-12-25 15:30 UTC" in html and "valid only" in html
    res2 = dict(res, features=dict(res["features"], rain_1d=99.0))
    html2 = render_sheet(res2, dec, "Wadi X", issued_at="2026-12-25 15:30 UTC")
    import re
    h1 = re.search(r"Audit hash ([0-9a-f]+)", html).group(1)
    h2 = re.search(r"Audit hash ([0-9a-f]+)", html2).group(1)
    assert h1 != h2

# --- 0.5.0 sheet contract ---
from wadishield.report import SheetContractError

def _sheet_record():
    from wadishield.model import assess
    from wadishield.policy import decide
    rain = [0] * 14 + [4, 8, 12, 6, 10, 18, 35]
    res = assess(rain, None, 200, 250.0, 0.15)
    return res, decide(res["probability"], _model()["acc"]["delta"])

def test_sheet_refuses_verdict_contradicting_numbers():
    res, dec = _sheet_record()
    with pytest.raises(SheetContractError, match="tier"):
        render_sheet(dict(res, probability=0.9, safety_bound=0.95),
                     dict(dec, tier="OPEN", close=False), "Wadi")
    with pytest.raises(SheetContractError, match="safety_bound"):
        render_sheet(dict(res, safety_bound=0.01), dec, "Wadi")
    with pytest.raises(SheetContractError, match="close"):
        render_sheet(res, dict(dec, close=False), "Wadi")

def test_sheet_refuses_bad_threshold_cost_and_date():
    res, dec = _sheet_record()
    with pytest.raises(SheetContractError, match="threshold"):
        render_sheet(res, dict(dec, threshold=9.99), "Wadi")
    with pytest.raises(SheetContractError, match="cost_ratio"):
        render_sheet(res, dict(dec, cost_ratio=1.0), "Wadi")
    with pytest.raises(SheetContractError, match="issued_at"):
        render_sheet(res, dec, "Wadi", issued_at="1999-01-01")
    with pytest.raises(SheetContractError, match="place"):
        render_sheet(res, dec, "")

def test_sheet_clean_record_still_prints():
    res, dec = _sheet_record()
    html = render_sheet(res, dec, "Wadi X", issued_at="2026-12-26 20:00 UTC")
    assert "CLOSE THE CROSSING" in html and "46.5%" in html

def test_gate_passes_identical_and_fails_weakened():
    from wadishield.gate import compare_scenarios, load_scenario
    base = load_scenario(os.path.join(os.path.dirname(__file__), "..",
                                      "examples", "ci-gate", "baseline.json"))
    regr = load_scenario(os.path.join(os.path.dirname(__file__), "..",
                                      "examples", "ci-gate", "regressed.json"))
    ok = compare_scenarios(base, dict(base))
    assert ok["passed"] and ok["baseline"]["tier"] == "CLOSE"
    bad = compare_scenarios(base, regr)
    assert not bad["passed"]
    assert bad["candidate"]["tier"] == "WATCH"
    joined = " ".join(bad["violations"])
    assert "cost_ratio lowered" in joined and "ET0 dropped" in joined
    assert "tier downgrade CLOSE->WATCH" in joined

def test_gate_refuses_different_storm_and_missing_file():
    import pytest
    from wadishield.gate import compare_scenarios, load_scenario
    base = load_scenario(os.path.join(os.path.dirname(__file__), "..",
                                      "examples", "ci-gate", "baseline.json"))
    other = dict(base, rain=[0.0] * 21)
    with pytest.raises(InputContractError, match="rain differ"):
        compare_scenarios(base, other)
    with pytest.raises(InputContractError, match="not found"):
        load_scenario("examples/ci-gate/does-not-exist.json")

def test_gate_invalid_params_refused_by_name():
    import math
    import pytest
    from wadishield.gate import compare_scenarios, load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    base = load_scenario(os.path.join(root, "baseline.json"))
    regr = load_scenario(os.path.join(root, "regressed.json"))
    for kw, name in [
            ({"max_tier_drop": math.nan}, "max_tier_drop"),
            ({"max_tier_drop": -1}, "max_tier_drop"),
            ({"max_tier_drop": 1.0}, "max_tier_drop"),
            ({"max_tier_drop": True}, "max_tier_drop"),
            ({"max_threshold_increase_pp": math.inf},
             "max_threshold_increase_pp"),
            ({"max_threshold_increase_pp": "50"},
             "max_threshold_increase_pp"),
            ({"max_bound_drop_pp": math.nan}, "max_bound_drop_pp"),
            ({"max_bound_drop_pp": -1.0}, "max_bound_drop_pp")]:
        with pytest.raises(InputContractError, match=name):
            compare_scenarios(base, regr, **kw)

def test_gate_allow_flag_string_refused_not_truthy():
    import math
    import pytest
    from wadishield.gate import compare_scenarios, load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    base = load_scenario(os.path.join(root, "baseline.json"))
    regr = load_scenario(os.path.join(root, "regressed.json"))
    with pytest.raises(InputContractError,
                       match="allow_protective_change"):
        compare_scenarios(base, regr, allow_protective_change="false")
    # The full 0.6.0 disarm combination is refused, never a pass.
    with pytest.raises(InputContractError):
        compare_scenarios(base, regr, max_tier_drop=math.nan,
                          max_threshold_increase_pp=math.nan,
                          max_bound_drop_pp=math.inf,
                          allow_protective_change="false")

def test_gate_controls_unchanged_after_param_contract():
    from wadishield.gate import compare_scenarios, load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    base = load_scenario(os.path.join(root, "baseline.json"))
    regr = load_scenario(os.path.join(root, "regressed.json"))
    assert compare_scenarios(base, dict(base))["passed"]
    bad = compare_scenarios(base, regr)
    assert not bad["passed"] and len(bad["violations"]) == 5
    allowed = compare_scenarios(base, regr,
                                allow_protective_change=True)
    assert not allowed["passed"] and len(allowed["violations"]) == 3
    # Explicit large finite thresholds remain an operator choice.
    explicit = compare_scenarios(
        base, regr, max_tier_drop=99,
        max_threshold_increase_pp=1000.0, max_bound_drop_pp=1000.0,
        allow_protective_change=True)
    assert explicit["passed"]

def _scenario_text(tmp_path, text):
    p = tmp_path / "cand.json"
    p.write_bytes(text if isinstance(text, bytes) else text.encode())
    return str(p)

def test_gate_duplicate_keys_refused_by_name(tmp_path):
    import json as _json
    import pytest
    from wadishield.gate import load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    base = _json.load(open(os.path.join(root, "baseline.json")))
    rest = {k: v for k, v in base.items() if k != "cost_ratio"}
    # Weakening hidden behind a duplicate (0.7.0: loaded as 20, PASS).
    dup = ('{"cost_ratio": 0.8, ' + _json.dumps(rest)[1:-1]
           + ', "cost_ratio": 20}')
    with pytest.raises(InputContractError, match="cost_ratio"):
        load_scenario(_scenario_text(tmp_path, dup))
    escaped = ('{"cost_ratio": 20, ' + _json.dumps(rest)[1:-1]
               + ', "cost\\u005fratio": 0.8}')
    with pytest.raises(InputContractError, match="duplicate"):
        load_scenario(_scenario_text(tmp_path, escaped))
    identical = ('{"cost_ratio": 20, ' + _json.dumps(rest)[1:-1]
                 + ', "cost_ratio": 20}')
    with pytest.raises(InputContractError, match="duplicate"):
        load_scenario(_scenario_text(tmp_path, identical))

def test_model_duplicate_keys_refused_despite_checksum():
    import pytest
    from wadishield.model import ModelContractError, parse_model_artifact
    path = os.path.join(os.path.dirname(__file__), "..", "src",
                        "wadishield", "data", "model.json")
    text = open(path, encoding="utf-8").read()
    dup_acc = '{"acc": {"delta": 0.0}, ' + text.strip()[1:]
    with pytest.raises(ModelContractError, match="acc"):
        parse_model_artifact(dup_acc.encode())
    dup_sha = '{"sha256": "' + "0" * 64 + '", ' + text.strip()[1:]
    with pytest.raises(ModelContractError, match="sha256"):
        parse_model_artifact(dup_sha.encode())
    assert parse_model_artifact(text.encode())["acc"]["delta"] > 0

def test_hostile_json_text_refused_by_name(tmp_path):
    import pytest
    from wadishield.gate import load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    text = open(os.path.join(root, "baseline.json"),
                encoding="utf-8").read()
    import re as _re
    def swap(pattern, repl):
        out, n = _re.subn(pattern, lambda m: repl, text, count=1)
        assert n == 1 and out != text, pattern
        return out
    cases = [
        swap(r'"cost_ratio"\s*:\s*20', '"cost_ratio": NaN'),
        swap(r'"cost_ratio"\s*:\s*20', '"cost_ratio": 1e999'),
        swap(r'"cost_ratio"\s*:\s*20', '"cost_ratio": ' + "9" * 5000),
        '{"rain": ' + "[" * 10000 + "]" * 10000 + "}",
        swap(r'"place"\s*:\s*"Wadi crossing"', r'"place": "\ud800"'),
        b'{"rain": [0], "place": "\xff\xfe"}',
    ]
    for case in cases:
        with pytest.raises(InputContractError):
            load_scenario(_scenario_text(tmp_path, case))

def test_csv_and_cli_option_doors_refused(tmp_path, capsys):
    from wadishield.cli import main
    dup_csv = tmp_path / "bt.csv"
    dup_csv.write_text("rain_1d,rain_1d,place\n35,0,A\n")
    assert main(["backtest", str(dup_csv)]) == 3
    assert "rain_1d" in capsys.readouterr().err
    assert main(["backtest", str(tmp_path / "nope.csv")]) == 3
    rain = ",".join(["0"] * 20 + ["35"])
    # 0.7.0: silently last-won, CLOSE -> OPEN exit 0.
    assert main(["assess", "--rain", rain, "--cost-ratio", "20",
                 "--cost-ratio", "0.8"]) == 3
    assert "cost-ratio" in capsys.readouterr().err

def test_text_door_controls_unchanged(tmp_path, capsys):
    import hashlib
    from wadishield.cli import main
    from wadishield.gate import compare_scenarios, load_scenario
    root = os.path.join(os.path.dirname(__file__), "..", "examples",
                        "ci-gate")
    base = load_scenario(os.path.join(root, "baseline.json"))
    regr = load_scenario(os.path.join(root, "regressed.json"))
    assert compare_scenarios(base, dict(base))["passed"]
    assert len(compare_scenarios(base, regr)["violations"]) == 5
    rain = ",".join(str(x) for x in base["rain"])
    et0 = ",".join(str(x) for x in base["et0"])
    assert main(["assess", "--rain", rain, "--et0", et0]) == 0
    out = capsys.readouterr().out
    assert hashlib.sha256(out.encode()).hexdigest() == (
        "a5ee7ef7d16d6dbcc693aea5b7b692b553b6ca9dcedcb534fc90b2698ad46ce1")
