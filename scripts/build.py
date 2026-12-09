#!/usr/bin/env python3
"""Build the profile card from profile.toml.

    python scripts/build.py              # fetch live stats, write everything
    python scripts/build.py --offline    # no network: placeholder stats (for previews)

Writes dark_mode.svg, light_mode.svg and README.md in the repo root.
If live stats can't be fetched, nothing is written and the exit code is 1,
so a bad API day never publishes wrong numbers.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import tomllib
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).parent))
import ascii_art  # noqa: E402
import github_stats  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# SVG metrics. Columns are placed by absolute x, so the card stays aligned in
# any monospace font; CHAR_W is a generous per-character width at FONT_SIZE.
FONT = "ConsolasFallback,Consolas,'DejaVu Sans Mono',Menlo,'Courier New',monospace"
FONT_SIZE = 16
CHAR_W = 9.65
LINE_H = 20
PAD = 15
GAP = 25

# A panel line is a list of (text, css-class) segments.
Seg = tuple[str, str]


def uptime(since: dt.date, today: dt.date) -> str:
    y, m, d = today.year - since.year, today.month - since.month, today.day - since.day
    if d < 0:
        m -= 1
        d += (today.replace(day=1) - dt.timedelta(days=1)).day
    if m < 0:
        y, m = y - 1, m + 12

    def unit(n: int, u: str) -> str:
        return f"{n} {u}{'' if n == 1 else 's'}"

    return f"{unit(y, 'year')}, {unit(m, 'month')}, {unit(d, 'day')}"


def row(key: str, value: list[Seg] | str, width: int) -> list[Seg]:
    """'. Key: ........ value', padded with dots to exactly `width`."""
    if isinstance(value, str):
        value = [(value, "value")]
    vlen = sum(len(t) for t, _ in value)
    dots = width - (2 + len(key) + 1) - vlen - 2
    if dots < 1:
        raise SystemExit(
            f"row too long for layout.width={width}: {key!r}. Shorten the value "
            f"by {1 - dots} chars or raise [layout] width in profile.toml.")
    return [(". ", "dots"), (key, "key"), (":", "text"), (" " + "." * dots + " ", "dots"), *value]


def divider(title: str, width: int) -> list[Seg]:
    if not title:
        return [("", "text")]
    return [("- ", "dots"), (title, "text"), (" " + "-" * (width - len(title) - 3), "dots")]


def num(n: int) -> str:
    return f"{n:,}"


def stats_lines(cfg: dict, s: dict, width: int) -> list[list[Seg]]:
    show = cfg.get("show", [])
    half = (width - 3) // 2
    rhalf = width - half - 3

    def pair(a: tuple[str, int] | None, b: tuple[str, int] | None) -> list[list[Seg]]:
        if a and b:
            left = row(a[0], num(a[1]), half)
            right = row(b[0], num(b[1]), rhalf + 2)[1:]  # drop the leading ". "
            return [left + [(" | ", "dots")] + right]
        one = a or b
        return [row(one[0], num(one[1]), width)] if one else []

    pick = lambda k, label: (label, s[k]) if k in show else None  # noqa: E731
    out = [divider(cfg.get("title", "GitHub Stats"), width)]
    out += pair(pick("repos", "Repos"), pick("stars", "Stars"))
    out += pair(pick("contributions", "Contributions (1y)"), pick("followers", "Followers"))
    if "loc" in show:
        a, d = s["loc_added"], s["loc_deleted"]
        value = [(num(a - d), "value"), (" ( ", "text"), (f"{num(a)}++", "added"),
                 (", ", "text"), (f"{num(d)}--", "deleted"), (" )", "text")]
        out.append(row("Lines of Code on GitHub", value, width))
    return out


def panel(cfg: dict, stats: dict, today: dt.date) -> list[list[Seg]]:
    width = cfg["layout"]["width"]
    prompt = cfg["user"]["prompt"]
    since_s = cfg["user"].get("uptime_since") or ""
    since = dt.date.fromisoformat(since_s) if since_s else stats["created"]
    lines = [[(prompt, "text"), (" " + "-" * (width - len(prompt) - 1), "dots")]]
    for sec in cfg.get("panel", []):
        if sec.get("title"):
            lines.append([("", "text")])
        lines.append(divider(sec.get("title", ""), width))
        for key, val in sec.get("rows", []):
            if val:
                lines.append(row(key, val.replace("{uptime}", uptime(since, today)), width))
    if cfg.get("stats", {}).get("show"):
        lines.append([("", "text")])
        lines += stats_lines(cfg["stats"], stats, width)
    return lines


def art(cfg: dict, stats: dict, height: int) -> tuple[list[str], list[str]]:
    """(dark-theme art, light-theme art); currently the same art for both."""
    a = cfg["art"]
    w, src = a["width"], a["source"]
    if src == "blackhole":
        rows = ascii_art.blackhole(w, height)
        return rows, rows
    if src == "file":
        rows = ascii_art.fit((ROOT / a["file"]).read_text(encoding="utf-8").splitlines(), w, height)
        return rows, rows
    where = stats["avatar_url"] if src == "avatar" else str(ROOT / a["photo"])
    img = ascii_art.load_image(where)
    rows = ascii_art.from_image(img, w, height, contrast=a.get("contrast", 1.25),
                                crop=a.get("crop", 1.0), bright_is_dense=not a.get("invert", False))
    return rows, rows


def svg(theme: dict, art_rows: list[str], lines: list[list[Seg]], art_w: int, width: int) -> str:
    n = max(len(art_rows), len(lines))
    panel_x = PAD + art_w * CHAR_W + GAP
    w = round(panel_x + width * CHAR_W + PAD)
    h = n * LINE_H + 2 * PAD
    y0 = PAD + LINE_H - 5
    t = theme
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'font-family="{FONT}" font-size="{FONT_SIZE}px">',
        "<style>",
        f".text{{fill:{t['text']}}} .key{{fill:{t['key']}}} .value{{fill:{t['value']}}} "
        f".dots{{fill:{t['dots']}}} .added{{fill:{t['added']}}} .deleted{{fill:{t['deleted']}}}",
        "text,tspan{white-space:pre}",
        "</style>",
        f'<rect width="{w}" height="{h}" rx="15" fill="{t["background"]}"/>',
        f'<text x="{PAD}" y="{y0}" class="text" xml:space="preserve">',
    ]
    for i, r in enumerate(art_rows):
        out.append(f'<tspan x="{PAD}" y="{y0 + i * LINE_H}">{escape(r)}</tspan>')
    out.append("</text>")
    out.append(f'<text x="{panel_x:.0f}" y="{y0}" xml:space="preserve">')
    for i, segs in enumerate(lines):
        parts = "".join(f'<tspan class="{c}">{escape(s)}</tspan>' for s, c in segs if s)
        out.append(f'<tspan x="{panel_x:.0f}" y="{y0 + i * LINE_H}">{parts}</tspan>')
    out += ["</text>", "</svg>", ""]
    return "\n".join(out)


def readme(cfg: dict) -> str:
    alt = escape(f"{cfg['user']['prompt']}: profile card", {'"': "&quot;"})
    links = cfg.get("footer", {}).get("links", [])
    foot = " &middot; ".join(f'<a href="{escape(u)}">{escape(n)}</a>' for n, u in links)
    # Anything in extra.md is appended under the card, as-is.
    extra_file = ROOT / "extra.md"
    extra = extra_file.read_text(encoding="utf-8").strip() if extra_file.exists() else ""
    return (
        "<!-- generated by scripts/build.py from profile.toml; edit those, not this file -->\n"
        '<a href="https://github.com/' + escape(cfg["user"]["github"]) + '">\n'
        "  <picture>\n"
        '    <source media="(prefers-color-scheme: dark)" srcset="dark_mode.svg">\n'
        '    <source media="(prefers-color-scheme: light)" srcset="light_mode.svg">\n'
        f'    <img alt="{alt}" src="dark_mode.svg">\n'
        "  </picture>\n"
        "</a>\n"
        + (f'\n<p align="center"><sub>{foot}</sub></p>\n' if foot else "")
        + (f"\n{extra}\n" if extra else "")
    )


def placeholder_stats(cfg: dict) -> dict:
    return {"login": cfg["user"]["github"], "avatar_url": "", "created": dt.date(2021, 1, 1),
            "repos": 0, "stars": 0, "followers": 0, "contributions": 0,
            "loc_added": 0, "loc_deleted": 0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="skip the network; placeholder stats")
    ap.add_argument("--config", default=str(ROOT / "profile.toml"))
    args = ap.parse_args()

    cfg = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.offline:
        stats = placeholder_stats(cfg)
    else:
        try:
            stats = github_stats.fetch(cfg["user"]["github"], set(cfg.get("stats", {}).get("show", [])),
                                       ROOT / "cache" / "loc.json")
        except Exception as e:
            raise SystemExit(f"could not fetch GitHub stats, nothing written: {e}")

    width = cfg["layout"]["width"]
    lines = panel(cfg, stats, dt.date.today())
    dark_art, light_art = art(cfg, stats, len(lines))
    art_w = cfg["art"]["width"]
    (ROOT / "dark_mode.svg").write_text(svg(cfg["theme"]["dark"], dark_art, lines, art_w, width),
                                        encoding="utf-8", newline="\n")
    (ROOT / "light_mode.svg").write_text(svg(cfg["theme"]["light"], light_art, lines, art_w, width),
                                         encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme(cfg), encoding="utf-8", newline="\n")
    shown = {k: v for k, v in stats.items() if k != "avatar_url"}
    print(f"wrote dark_mode.svg, light_mode.svg, README.md  ({len(lines)} lines)  {shown}")


if __name__ == "__main__":
    main()
