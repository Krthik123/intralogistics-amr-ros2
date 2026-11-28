"""Writes the one-page HTML report: a loss-versus-chargers chart and the recommendation table."""
from __future__ import annotations

from html import escape

COLOURS = {"threshold": "#1f6feb", "opportunity": "#d97706", "scheduled": "#15803d"}


def _chart(curves: list[dict], tolerance: float, max_chargers: int) -> str:
    width, height, pad = 640, 320, 48
    max_loss = max([c["throughput_loss_pct_mean"] for c in curves] + [tolerance, 1.0])
    top = max_loss * 1.1

    def x(chargers: int) -> float:
        return pad + (chargers - 1) / max(max_chargers - 1, 1) * (width - 2 * pad)

    def y(loss: float) -> float:
        return height - pad - loss / top * (height - 2 * pad)

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Throughput loss by chargers">',
             f'<line x1="{pad}" y1="{height - pad}" x2="{width - pad}" y2="{height - pad}" stroke="#888"/>',
             f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height - pad}" stroke="#888"/>',
             f'<line x1="{pad}" y1="{y(tolerance):.1f}" x2="{width - pad}" y2="{y(tolerance):.1f}" '
             'stroke="#b91c1c" stroke-dasharray="6 4"/>',
             f'<text x="{width - pad}" y="{y(tolerance) - 6:.1f}" text-anchor="end" fill="#b91c1c" '
             f'font-size="12">tolerance {tolerance:g} %</text>']
    for chargers in range(1, max_chargers + 1):
        parts.append(f'<text x="{x(chargers):.1f}" y="{height - pad + 18}" text-anchor="middle" font-size="12">{chargers}</text>')
    parts.append(f'<text x="{width / 2}" y="{height - 6}" text-anchor="middle" font-size="12">chargers</text>')
    parts.append(f'<text x="12" y="{pad - 14}" font-size="12">loss %</text>')
    for policy, colour in COLOURS.items():
        rows = sorted((c for c in curves if c["policy"] == policy), key=lambda c: c["chargers"])
        if not rows:
            continue
        points = " ".join(f"{x(c['chargers']):.1f},{y(c['throughput_loss_pct_mean']):.1f}" for c in rows)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="2.5"/>')
        for c in rows:
            parts.append(f'<circle cx="{x(c["chargers"]):.1f}" cy="{y(c["throughput_loss_pct_mean"]):.1f}" r="3.5" fill="{colour}"/>')
    parts.append("</svg>")
    legend = " &middot; ".join(
        f'<span style="color:{colour}">&#9632;</span> {escape(name)}' for name, colour in COLOURS.items()
    )
    return "\n".join(parts) + f'\n<p class="legend">{legend}</p>'


def _input_text(value: float | list[float]) -> str:
    """One recorded input as text: a number, or a list of numbers (the scheduled window starts)."""
    if isinstance(value, list):
        return ", ".join(f"{item:g}" for item in value) or "none"
    return f"{value:g}"


def build_html(result: dict) -> str:
    """Return a standalone HTML page for one planner result (see contracts/output.schema.json)."""
    rec = result["recommendation"]
    tolerance = rec["tolerance_pct"]
    max_chargers = max((c["chargers"] for c in result["curves"]), default=0)
    if rec["policy"] is None or rec["throughput_loss_pct_mean"] is None:
        headline = f"No recommendation: no charger count up to {max_chargers} gave a result."
    elif rec["met"]:
        headline = (f"Buy <strong>{rec['chargers']}</strong> charger(s); run the "
                    f"<strong>{escape(rec['policy'])}</strong> policy. Throughput loss "
                    f"{rec['throughput_loss_pct_mean']:.2f} % (tolerance {tolerance:g} %).")
    else:
        headline = (f"No charger count up to {max_chargers} meets the {tolerance:g} % tolerance. "
                    f"Lowest loss: {rec['throughput_loss_pct_mean']:.2f} % with {escape(rec['policy'])} "
                    f"and {rec['chargers']} charger(s).")
    per_rows = ""
    for p in rec["per_policy"]:
        min_c = p["min_chargers"] if p["min_chargers"] is not None else "not met"
        loss = "" if p["throughput_loss_pct_mean"] is None else f"{p['throughput_loss_pct_mean']:.2f}"
        per_rows += f"<tr><td>{escape(p['policy'])}</td><td>{min_c}</td><td>{loss}</td></tr>"
    detail_rows = "".join(
        f"<tr><td>{escape(c['policy'])}</td><td>{c['chargers']}</td>"
        f"<td>{c['throughput_loss_pct_mean']:.2f}</td><td>{c['throughput_loss_pct_min']:.2f} to {c['throughput_loss_pct_max']:.2f}</td>"
        f"<td>{100 * c['charger_utilisation_mean']:.1f}</td><td>{c['mean_queue_wait_s']:.0f}</td>"
        f"<td>{100 * c['min_soc_mean']:.1f}</td><td>{c['depleted_robot_s_mean']:.0f}</td>"
        f"<td>{c['charges_per_run_mean']:.1f}</td></tr>"
        for c in result["curves"]
    )
    inputs = "".join(f"<li>{escape(k)} = {_input_text(v)}</li>" for k, v in sorted(result["inputs"].items()))
    notes = "".join(f"<li>{escape(n)}</li>" for n in result["notes"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Charger planner report</title>
<style>
:root {{ --fg:#111827; --muted:#6b7280; --card:#f9fafb; --line:#e5e7eb; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --fg:#e5e7eb; --muted:#9ca3af; --card:#111827; --line:#374151; }} }}
:root[data-theme="dark"] {{ --fg:#e5e7eb; --muted:#9ca3af; --card:#111827; --line:#374151; }}
body {{ margin:0; padding:16px; font-family:system-ui,sans-serif; color:var(--fg); background:#ffffff; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) body {{ background:#0b0f19; }} }}
h1 {{ font-size:1.4rem; }} h2 {{ font-size:1.1rem; margin-top:1.5rem; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px; margin:12px 0; }}
table {{ border-collapse:collapse; width:100%; font-size:0.85rem; }}
td, th {{ border-bottom:1px solid var(--line); padding:4px 6px; text-align:right; }}
td:first-child, th:first-child {{ text-align:left; }}
svg {{ width:100%; max-width:640px; height:auto; }} .legend {{ font-size:0.85rem; color:var(--muted); }}
.wrap {{ overflow-x:auto; }}
</style></head>
<body>
<h1>Robot charger and battery planner</h1>
<div class="card"><p>{headline}</p></div>
<h2>Loss to charging by charger count</h2>
<div class="card">{_chart(result["curves"], tolerance, max_chargers)}</div>
<h2>Recommendation per policy</h2>
<div class="card wrap"><table><tr><th>policy</th><th>min chargers</th><th>loss %</th></tr>{per_rows}</table></div>
<h2>All runs (mean over seeds)</h2>
<div class="card wrap"><table>
<tr><th>policy</th><th>chargers</th><th>loss %</th><th>loss range %</th><th>charger use %</th><th>queue wait s</th><th>min charge %</th><th>robot-s at 0 %</th><th>charges/run</th></tr>
{detail_rows}</table></div>
<h2>Inputs and notes</h2>
<div class="card"><ul>{inputs}</ul><ul>{notes}</ul></div>
</body></html>
"""
