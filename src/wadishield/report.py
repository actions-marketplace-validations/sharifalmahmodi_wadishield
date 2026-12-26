"""English + Arabic RTL crossing sheets. Deterministic, offline, no external assets.

0.5.0 sheet contract: the whole decision record is validated before printing.
Tier, close flag, probability, safety bound, threshold and cost ratio must be
mutually consistent with decide() semantics; features must be finite numbers;
place/model_version/trained_basins/assumption counters must be well-formed;
a supplied issued_at must be a real "%Y-%m-%d %H:%M UTC" timestamp. Measured
cost of the old trusting sheet: docs/sheet-contract.json (an OPEN verdict
printed at p=0.9; 17/20 inconsistent records printed, 3 crashed unnamed).
"""
from __future__ import annotations
import datetime, hashlib, html, json, math

class SheetContractError(ValueError):
    """Decision record violates the sheet contract; message names the field."""

def _num(name, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) \
            or not math.isfinite(v):
        raise SheetContractError(f"{name}={v!r} is not a finite number")
    return float(v)

def _validate_record(result, decision, place, issued_at):
    if not isinstance(result, dict) or not isinstance(decision, dict):
        raise SheetContractError("result and decision must be objects")
    for k in ("probability", "safety_bound", "features", "model_version",
              "trained_basins"):
        if k not in result:
            raise SheetContractError(f"result is missing {k!r}")
    for k in ("close", "threshold", "cost_ratio"):
        if k not in decision:
            raise SheetContractError(f"decision is missing {k!r}")
    if not isinstance(place, str) or not place.strip():
        raise SheetContractError(f"place={place!r} must be a non-empty string")
    p = _num("probability", result["probability"])
    b = _num("safety_bound", result["safety_bound"])
    thr = _num("threshold", decision["threshold"])
    ratio = _num("cost_ratio", decision["cost_ratio"])
    if not 0.0 <= p <= 1.0:
        raise SheetContractError(f"probability={p} outside [0, 1]")
    if not 0.0 <= b <= 1.0:
        raise SheetContractError(f"safety_bound={b} outside [0, 1]")
    if b < p:
        raise SheetContractError(
            f"safety_bound={b} is below probability={p}; the bound must "
            "inflate, never deflate, the danger estimate")
    if not 0.0 < thr < 1.0:
        raise SheetContractError(f"threshold={thr} outside (0, 1)")
    if ratio <= 0:
        raise SheetContractError(f"cost_ratio={ratio} must be > 0")
    if abs(thr - 1.0 / (1.0 + ratio)) > 1e-3:  # rounding tolerance
        raise SheetContractError(
            f"threshold={thr} inconsistent with cost_ratio={ratio} "
            f"(Bayes threshold would be {1.0 / (1.0 + ratio):.6f})")
    tier = decision.get("tier", "CLOSE" if decision["close"] else "OPEN")
    if tier not in ("CLOSE", "WATCH", "OPEN"):
        raise SheetContractError(f"tier={tier!r} must be CLOSE, WATCH or OPEN")
    if not isinstance(decision["close"], bool):
        raise SheetContractError(
            f"close={decision['close']!r} must be a boolean")
    if decision["close"] != (tier == "CLOSE"):
        raise SheetContractError(
            f"close={decision['close']} contradicts tier={tier!r}")
    expected = "CLOSE" if p >= thr else ("WATCH" if b >= thr else "OPEN")
    if tier != expected:
        raise SheetContractError(
            f"tier={tier!r} contradicts its own numbers: probability={p}, "
            f"safety_bound={b}, threshold={thr} imply {expected!r}")
    feats = result["features"]
    if not isinstance(feats, dict) or not feats:
        raise SheetContractError("features must be a non-empty object")
    for k, v in feats.items():
        _num(f"features[{k!r}]", v)
    if not isinstance(result["model_version"], str) \
            or not result["model_version"].strip():
        raise SheetContractError(
            f"model_version={result['model_version']!r} must be a "
            "non-empty string")
    tb = result["trained_basins"]
    if isinstance(tb, bool) or not isinstance(tb, int) or tb <= 0:
        raise SheetContractError(
            f"trained_basins={tb!r} must be a positive integer")
    for k in ("assumed_dry_days", "days_ignored"):
        v = result.get(k)
        if v is not None and (isinstance(v, bool)
                              or not isinstance(v, int) or v < 0):
            raise SheetContractError(f"{k}={v!r} must be a non-negative integer")
    v = result.get("et0_assumed")
    if v is not None and not isinstance(v, bool):
        raise SheetContractError(f"et0_assumed={v!r} must be a boolean")
    if issued_at is not None:
        try:
            datetime.datetime.strptime(issued_at, "%Y-%m-%d %H:%M UTC")
        except (TypeError, ValueError):
            raise SheetContractError(
                f"issued_at={issued_at!r} must match "
                "'%Y-%m-%d %H:%M UTC'")
    return tier

def audit_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]

def render_sheet(result: dict, decision: dict, place: str = "Wadi crossing",
                 issued_at: str | None = None) -> str:
    tier = _validate_record(result, decision, place, issued_at)
    verdicts = {"CLOSE": ("CLOSE THE CROSSING", "أغلقوا المعبر", "#b3261e"),
                "WATCH": ("WATCH — PREPARE TO CLOSE", "حذر — استعدوا للإغلاق", "#b26a00"),
                "OPEN": ("CROSSING OPEN", "المعبر مفتوح", "#137333")}
    verdict_en, verdict_ar, color = verdicts[tier]
    p, b = result["probability"], result["safety_bound"]
    _notes = []
    if result.get("assumed_dry_days"):
        _notes.append(f"{result['assumed_dry_days']} antecedent day(s) were "
                      "ASSUMED DRY, not observed — treat this sheet as "
                      "weaker evidence. / أيام سابقة افتُرضت جافة ولم تُرصد.")
    if result.get("et0_assumed"):
        _notes.append("ET0 was assumed (4 mm/day), not supplied.")
    if result.get("days_ignored"):
        _notes.append(f"{result['days_ignored']} supplied day(s) older "
                      "than the 21-day model window were ignored.")
    _notes_html = "".join(
        f'<p class="muted"><b>Assumption:</b> {html.escape(n)}</p>'
        for n in _notes)
    f = result["features"]
    rows = "".join(f"<tr><td>{html.escape(k)}</td><td>{v:.3f}</td></tr>" for k, v in f.items())
    if issued_at is None:
        issued_at = datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%d %H:%M UTC")
    # 0.4.0: the audit hash binds the full decision record (inputs,
    # assumptions, model), not only {p, place, tier}; the sheet is dated so
    # a stale sheet cannot pass as today's.
    h = audit_hash({"p": round(p, 6), "safety_bound": round(b, 6),
                    "threshold": decision["threshold"],
                    "cost_ratio": decision["cost_ratio"], "place": place,
                    "tier": tier, "issued_at": issued_at,
                    "model_version": result.get("model_version"),
                    "assumed_dry_days": result.get("assumed_dry_days"),
                    "et0_assumed": result.get("et0_assumed"),
                    "days_ignored": result.get("days_ignored"),
                    "features": {k: round(v, 6) for k, v in f.items()}})
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>WadiShield — {html.escape(place)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#1a1a1a;max-width:760px}}
.verdict{{background:{color};color:#fff;padding:1.2rem;border-radius:12px;font-size:1.6rem;font-weight:700}}
.ar{{direction:rtl;text-align:right;font-size:1.4rem}}table{{border-collapse:collapse;width:100%}}
td{{border-bottom:1px solid #ddd;padding:.35rem}} .muted{{color:#555;font-size:.9rem}}</style></head>
<body><h1>WadiShield — {html.escape(place)}</h1>
<div class="verdict">{verdict_en}<div class="ar" lang="ar">{verdict_ar}</div></div>
<p>Danger probability (next 24 h): <b>{p:.1%}</b> &nbsp;|&nbsp; safety bound: <b>{b:.1%}</b>
&nbsp;|&nbsp; closure threshold at {decision['cost_ratio']:.0f}:1 missed-flood:false-closure cost:
<b>{decision['threshold']:.1%}</b></p>
<p class="muted">Screening aid only — not an official warning. Local observation and official
warnings override this sheet. Never cross flowing water. Audit hash {h}.</p>
<p class="muted">Issued {html.escape(issued_at)} — valid only for the assessed
day; re-assess before reuse. / صدرت هذه الورقة في التاريخ أعلاه وتصلح ليوم
التقييم فقط.</p>
{_notes_html}<h2>Inputs that drove this decision</h2><table>{rows}</table>
<p class="muted">Model {html.escape(str(result['model_version']))}, trained on
{result['trained_basins']} real arid-basin gauges (leave-one-basin-out evaluated).</p>
</body></html>"""
