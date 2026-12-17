"""Render the contribution calendar that GitHub shows to signed-out visitors."""

import argparse
import re
from datetime import date, timedelta
from pathlib import Path


def read_calendar(html):
    cells = {}
    for tag in re.findall(r"<td\b[^>]*>", html):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        if attrs.get("id", "").startswith("contribution-day-component-"):
            cells[attrs["id"]] = date.fromisoformat(attrs["data-date"])

    counts = {}
    for target, count in re.findall(
        r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions? on ',
        html,
    ):
        if target in cells:
            counts[cells[target]] = int(count.replace(",", "")) if count != "No" else 0

    if len(counts) < 365 or len(counts) != len(cells):
        raise ValueError("GitHub returned an incomplete contribution calendar")

    start, end = min(counts), max(counts)
    if len(counts) != (end - start).days + 1 or abs((date.today() - end).days) > 2:
        raise ValueError("GitHub returned a stale or non-contiguous contribution calendar")

    return counts


def render_activity(counts):
    end = max(counts)
    recent = [counts[end - timedelta(days=offset)] for offset in range(29, -1, -1)]
    ceiling = max(4, ((max(recent) + 3) // 4) * 4)
    active = sum(count > 0 for count in recent)
    active_label = "active day" if active == 1 else "active days"
    total = sum(recent)
    contribution_label = "contribution" if total == 1 else "contributions"
    first = end - timedelta(days=29)
    calendar_start = end - timedelta(days=(end.weekday() + 1) % 7 + 77)
    calendar_counts = [counts[day] for day in sorted(counts) if day >= calendar_start]
    calendar_peak = max(1, max(calendar_counts))
    palette = ("#202b3c", "#1b4c55", "#216e72", "#329d93", "#62e6c8")

    svg = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 394" role="img" aria-labelledby="title details">
  <title id="title">GitHub activity for @iqbalz-wiz</title>
  <desc id="details">{total:,} {contribution_label} across {active} {active_label} in the last 30 days. The chart below shows the last 12 calendar weeks.</desc>
  <defs>
    <linearGradient id="bg" x2="1" y2="1">
      <stop stop-color="#102032"/><stop offset="1" stop-color="#111724"/>
    </linearGradient>
    <linearGradient id="bar" x2="0" y2="1">
      <stop stop-color="#7cf2d1"/><stop offset="1" stop-color="#329d93"/>
    </linearGradient>
  </defs>
  <style>
    text {{ font: 15px system-ui, sans-serif; fill: #aabbd0; }}
    .heading {{ font-size: 21px; font-weight: 650; fill: #f1f6fc; }}
    .metric {{ fill: #7cf2d1; font-weight: 650; }}
    .bar {{ animation: appear .4s ease-out both; }}
    .pulse {{ animation: glow 5s ease-in-out 3; }}
    @keyframes appear {{ from {{ opacity: .24; }} to {{ opacity: 1; }} }}
    @keyframes glow {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .56; }} }}
    @media (prefers-reduced-motion: reduce) {{ .bar, .pulse {{ animation: none; }} }}
  </style>
  <rect x="1" y="1" width="878" height="392" rx="23" fill="url(#bg)" stroke="#34455a"/>
  <text class="heading" x="32" y="41">Daily contributions</text>
  <text x="848" y="41" text-anchor="end"><tspan class="metric">{total:,}</tspan> in 30 days · <tspan class="metric">{active}</tspan> {active_label}</text>''']

    for step in range(5):
        y = 160 - step * 22
        svg.append(f'  <path d="M64 {y}H848" stroke="#2c3c50"/>')
        svg.append(f'  <text x="52" y="{y + 5}" text-anchor="end">{ceiling * step // 4:,}</text>')

    for index, count in enumerate(recent):
        height = max(2, round(88 * count / ceiling))
        fill = "url(#bar)" if count else "#35465d"
        day = first + timedelta(days=index)
        svg.append(
            f'  <rect class="bar" style="animation-delay:{index * 32}ms" '
            f'x="{68 + index * 26}" y="{160 - height}" width="16" height="{height}" '
            f'rx="3" fill="{fill}"><title>{day}: {count} contributions</title></rect>'
        )

    svg.extend([
        f'  <text x="64" y="188">{first:%b} {first.day}</text>',
        f'  <text x="848" y="188" text-anchor="end">{end:%b} {end.day}</text>',
        '  <path d="M32 207H848" stroke="#34455a"/>',
        '  <text class="heading" x="32" y="241">Contribution calendar</text>',
        '  <text x="848" y="241" text-anchor="end">Last 12 calendar weeks</text>',
    ])

    for row, label in enumerate(("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")):
        svg.append(f'  <text x="32" y="{265 + row * 15}">{label}</text>')

    for offset, count in enumerate(calendar_counts):
        day = calendar_start + timedelta(days=offset)
        week, row = divmod(offset, 7)
        level = (count * 4 + calendar_peak - 1) // calendar_peak
        pulse = f' class="pulse" style="animation-delay:{week * 150}ms"' if count else ""
        svg.append(
            f'  <rect{pulse} x="{82 + week * 65}" y="{253 + row * 15}" width="51" '
            f'height="12" rx="3" fill="{palette[level]}"><title>{day}: {count} contributions</title></rect>'
        )

    svg.append(f'  <text x="32" y="378">Through {end:%b} {end.day}, {end.year}</text>')
    svg.append('  <text x="677" y="378">Less</text>')
    for level, color in enumerate(palette):
        svg.append(f'  <rect x="{716 + level * 17}" y="367" width="13" height="13" rx="3" fill="{color}"/>')
    svg.extend(['  <text x="848" y="378" text-anchor="end">More</text>', '</svg>'])
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calendar", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render_activity(read_calendar(args.calendar.read_text())), encoding="utf-8")
