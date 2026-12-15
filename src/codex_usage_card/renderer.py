from datetime import timedelta
from html import escape

COLORS = ("#4089ed", "#19b59b", "#a783ee", "#f0a342", "#eb7799")


def compact(value):
    for unit, scale in (("B", 10**9), ("M", 10**6), ("K", 1000)):
        if value >= scale:
            return f"{value / scale:.2f}{unit}"
    return str(value)


def render(models, totals, days, sessions):
    total = totals["total_tokens"]
    rows = sorted(models.items(), key=lambda item: (-item[1], item[0]))
    if len(rows) > len(COLORS):
        rows = rows[:4] + [("Other", sum(n for _, n in rows[4:]))]
    end = max(days)
    trend = [days[end - timedelta(days=i)] for i in reversed(range(30))]
    height = 215 + 28 * len(rows)
    svg = [
        f'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}" role="img">
<title>Codex usage · {total:,} tokens · {sessions} sessions</title>
<style>
  rect.bg {{fill:#ffffff;stroke:#d0d7de}}
  text {{font:14px system-ui,sans-serif;fill:#1f2937}}
  .label {{font-size:12px;fill:#596679}}
  .strong {{font-weight:600}}
  .big {{font-size:30px;font-weight:700}}
  @media (prefers-color-scheme:dark) {{
    rect.bg {{fill:#0d1117;stroke:#30363d}}
    text {{fill:#e6edf3}} .label {{fill:#9caec3}}
  }}
</style>
<rect class="bg" x=".5" y=".5" width="759" height="{height - 1}" rx="14"/>
<text class="strong" x="26" y="32">Codex usage</text>
<text class="label" x="734" y="32" text-anchor="end">LOCAL SESSIONS · {sessions}   /   {end} UTC</text>
<text class="big" x="25" y="78">{total:,}</text>
<text class="label" x="26" y="100">TOTAL TOKENS</text>
<text class="label" x="444" y="100">DAILY TOKENS · 30 DAYS</text>'''
    ]
    for i, count in enumerate(trend):
        h = max(2, 36 * count / max(trend))
        svg.append(
            f'<rect x="{444 + i * 9.7:.1f}" y="{81 - h:.1f}" width="7" height="{h:.1f}" rx="1" fill="{COLORS[0]}" opacity="{1 if count else 0.2}"/>'
        )
    x = 26
    for i, (name, count) in enumerate(rows):
        width = 708 * count / total
        y = 153 + i * 28
        label = escape(name if len(name) <= 36 else name[:35] + "…")
        svg.append(f'''<rect x="{x:.2f}" y="118" width="{width:.2f}" height="9" fill="{COLORS[i]}"/>
<circle cx="31" cy="{y - 5}" r="5" fill="{COLORS[i]}"/>
<text x="46" y="{y}">{label}</text>
<text x="620" y="{y}" text-anchor="end">{count:,}</text>
<text class="strong" x="734" y="{y}" text-anchor="end">{count / total:.2%}</text>''')
        x += width
    for i, (key, title) in enumerate(
        (
            ("input", "Input"),
            ("cached_input", "↳ Cached"),
            ("output", "Output"),
            ("reasoning_output", "↳ Reasoning"),
        )
    ):
        x = 26 + i * 180
        svg.append(f'''<text class="label" x="{x}" y="{height - 43}">{title}</text>
<text class="strong" x="{x}" y="{height - 20}">{compact(totals[key + "_tokens"])}</text>''')
    return "\n".join(svg + ["</svg>", ""])
