# Examples
Storm over a pre-wetted basin (expect CLOSE):
`wadishield assess --rain 0,2,6,14,22,18,35 --area-km2 250 --aridity 0.15 --place "Wadi crossing" --html sheet.html`
Dry spell (expect OPEN): `wadishield assess --rain 0,0,0,0,1,0,2`
Automation gate: add `--fail-on-close` (exit 2 on CLOSE).

CI gate (0.6.0): `wadishield gate --baseline examples/ci-gate/baseline.json --candidate examples/ci-gate/baseline.json` passes (exit 0);
`--candidate examples/ci-gate/regressed.json` (cost_ratio 20->1, measured ET0 dropped) fails by name (exit 1).
