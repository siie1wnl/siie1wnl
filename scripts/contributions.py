"""Draws the contribution calendar as ASCII and writes two SVGs (dark and light).

Runs once a day in GitHub Actions, see .github/workflows/contributions.yml.
Letter shapes come from Geist Mono (SIL Open Font License), stored in glyphs.json.
"""
import json
import os
import urllib.request
from datetime import date
from pathlib import Path

USER = "siie1wnl"
ROOT = Path(__file__).parent.parent
GLYPHS = json.loads((Path(__file__).parent / "glyphs.json").read_text(encoding="utf-8"))

CELL, SIGN_SIZE = 16, 20
LEFT, TOP = 14, 60
SIGNS = ".:+*@"
THEMES = {
    "dark": {"text": "#f2f2f0", "muted": "#8c8c88", "ramp": ["#5a5a5a", "#8a1c2c", "#b3203a", "#dc3550", "#ff6478"]},
    "light": {"text": "#0b0b0b", "muted": "#5e5e5a", "ramp": ["#a4a4a0", "#d98a97", "#c04458", "#9c1428", "#660614"]},
}


def fetch_days():
    """Returns ([(date, count), ...] for the last year, number of private contributions)."""
    query = """query($user: String!) { user(login: $user) { contributionsCollection { restrictedContributionsCount contributionCalendar {
        weeks { contributionDays { date contributionCount } } } } } }"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"user": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    answer = json.load(urllib.request.urlopen(request))
    collection = answer["data"]["user"]["contributionsCollection"]
    weeks = collection["contributionCalendar"]["weeks"]
    days = [(date.fromisoformat(d["date"]), d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    return days, collection["restrictedContributionsCount"]


def level(count):
    """0 = nothing, 4 = a lot."""
    return sum(count >= border for border in (1, 3, 6, 12))


class Svg:
    """Collects letters as shapes, so no font has to be installed."""

    def __init__(self):
        self.used = set()

    def letter(self, sign, x, y, size):
        self.used.add(sign)
        scale = size / 1000
        return f'<use href="#c{ord(sign)}" transform="translate({x:.1f} {y:.1f}) scale({scale:.4f} -{scale:.4f})"/>'

    def text(self, words, x, y, size, color):
        step = GLYPHS["width"] * size / 1000
        letters = "".join(self.letter(s, x + i * step, y, size) for i, s in enumerate(words) if s != " ")
        return f'<g fill="{color}">{letters}</g>'

    def shapes(self):
        return "".join(f'<path id="c{ord(s)}" d="{GLYPHS["shapes"][s]}"/>' for s in sorted(self.used))


def draw(days, theme):
    colors, svg, parts = THEMES[theme], Svg(), []
    total = sum(count for _, count in days)
    letter_width = GLYPHS["width"] * 13 / 1000
    parts.append(svg.text(f"{total} contributions in the last year", LEFT, 20, 13, colors["text"]))

    first = days[0][0]
    offset = (first.weekday() + 1) % 7                       # weeks start on Sunday
    weeks = (len(days) + offset + 6) // 7
    right = LEFT + weeks * CELL
    legend_x = right - 5 * 14 - 2 * 5 * letter_width - 12
    parts.append(svg.text("less", legend_x, 20, 13, colors["muted"]))
    for i, sign in enumerate(SIGNS):
        parts.append(svg.text(sign, legend_x + 4 * letter_width + 12 + i * 14, 20, 15, colors["ramp"][i]))
    parts.append(svg.text("more", right - 4 * letter_width - 4, 20, 13, colors["muted"]))

    columns, last_label = [[] for _ in range(weeks)], -9
    for i, (day, count) in enumerate(days):
        week, weekday = divmod(i + offset, 7)
        strength = level(count)
        sign = SIGNS[strength]
        middle = GLYPHS["middles"][sign] * SIGN_SIZE / 1000          # puts every sign in the middle of its row
        sign = svg.letter(sign, LEFT + week * CELL, TOP + weekday * CELL + middle, SIGN_SIZE)
        columns[week].append(f'<g fill="{colors["ramp"][strength]}">{sign}</g>')
        if day.day <= 7 and weekday == 0 and week - last_label > 3 and week < weeks - 2:
            parts.append(svg.text(day.strftime("%b").lower(), LEFT + week * CELL, TOP - 18, 11, colors["muted"]))
            last_label = week
    for week, column in enumerate(columns):
        parts.append(f'<g class="w" style="animation-delay:{week * 0.045:.2f}s">{"".join(column)}</g>')

    width, height = right + LEFT - 8, TOP + 6 * CELL + 14
    style = ("@keyframes w{0%,9%,100%{opacity:1}4%{opacity:.35}}.w{animation:w 7s ease-in-out infinite}"
             "@media(prefers-reduced-motion:reduce){.w{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'role="img" aria-label="{total} contributions in the last year"><style>{style}</style>'
            f'<defs>{svg.shapes()}</defs>{"".join(parts)}</svg>')


def main():
    days, private = fetch_days()
    if private == 0:                                         # setting is off, the calendar would be almost empty
        print("'Private contributions' is switched off. Keeping the old picture.")
        return
    for theme in THEMES:
        (ROOT / "assets" / f"contributions-{theme}.svg").write_text(draw(days, theme), encoding="utf-8")


if __name__ == "__main__":
    main()
