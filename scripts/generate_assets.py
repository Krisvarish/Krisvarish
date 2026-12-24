#!/usr/bin/env python3
"""Generate dark Spider-Verse x cyber-terminal HUD SVG assets for Krisvarish's GitHub profile.

Pure Python standard library (zero pip dependencies).
Generates:
  - assets/hero.svg          (HUD header + Spider-Verse slice-glitch KRISVARISH title)
  - assets/link-*.svg        (clickable dark HUD channel tiles for ~/links)
  - assets/stats.svg         (~/stats live GitHub metrics + top languages bar)
  - assets/city.svg          (~/contribution-city: full 52-week 365-day dark isometric skyline)
  - assets/footer.svg        (minimal dark terminal sign-off)

When GITHUB_TOKEN is set (e.g. inside GitHub Actions), pulls real live data via
GitHub's GraphQL API. Offline/local runs use honest placeholders for stats and a
sculpted 365-day preview skyline (never prints fake stats).
"""

from __future__ import annotations

import json
import math
import os
import random
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

MONO = "ui-monospace, 'JetBrains Mono', 'Fira Code', SFMono-Regular, Menlo, Consolas, monospace"
SANS = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
DISPLAY = "'JetBrains Mono', 'Fira Code', 'Arial Black', ui-monospace, monospace"

# Dark Spider-Verse night palette (Earth-1610 midnight + electric cyan + hot crimson-magenta)
BG = "#070910"
BG_PANEL = "#0b0f19"
BG_CARD = "#0d1320"
BORDER = "#1c2d42"
BORDER_BRIGHT = "#294866"
TEXT = "#eef5ff"
MUTED = "#7c91ab"
DIM = "#4a5f78"
CYAN = "#00f0ff"
CYAN_SOFT = "#38d9f5"
BLUE_DEEP = "#124d78"
BLUE_MID = "#1977b3"
MAGENTA = "#ff2a6d"
PURPLE = "#7b2cbf"
GREEN = "#2de39b"
YELLOW = "#ffd166"
ORANGE = "#ff7b54"
LANG_COLORS = [CYAN, MAGENTA, "#9b5de5", "#2de39b", "#ffd166", "#5e81ac"]

WEEKS_CITY = 52
DAYS_CITY = 7


@dataclass
class ProfileStats:
    is_live: bool
    total_stars: int | None = None
    total_contribs_year: int | None = None
    total_contribs_all: int | None = None
    total_prs: int | None = None
    merged_prs: int | None = None
    current_streak: int | None = None
    longest_streak: int | None = None
    followers: int | None = None
    forks: int | None = None
    repos: int | None = None
    member_since: str | None = None
    languages: List[Tuple[str, float, str]] | None = None
    city_grid: List[List[int]] | None = None
    city_365_total: int | None = None
    busiest_day: Tuple[str, int] | None = None
    active_days: int | None = None


def fetch_live_stats(username: str, token: str) -> ProfileStats | None:
    query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
          totalCount
          nodes {
            stargazerCount
            forkCount
            languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        pullRequests(first: 1) { totalCount }
        mergedPRs: pullRequests(states: MERGED) { totalCount }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "krisvarish-spiderverse-profile",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[warn] Live GitHub GraphQL fetch failed: {exc}")
        return None

    try:
        u = raw["data"]["user"]
        repos_nodes = u["repositories"]["nodes"]
        total_stars = sum(int(r["stargazerCount"]) for r in repos_nodes)
        total_forks = sum(int(r["forkCount"]) for r in repos_nodes)
        repos_count = int(u["repositories"]["totalCount"])
        followers = int(u["followers"]["totalCount"])
        total_prs = int(u["pullRequests"]["totalCount"])
        merged_prs = int(u["mergedPRs"]["totalCount"])
        created = u["createdAt"][:7]  # YYYY-MM
        year, month = created.split("-")
        months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        member_since = f"{months[int(month)]} {year}"

        lang_sizes: Dict[str, int] = {}
        for r in repos_nodes:
            for edge in r["languages"]["edges"]:
                name = edge["node"]["name"]
                lang_sizes[name] = lang_sizes.get(name, 0) + int(edge["size"])
        total_bytes = sum(lang_sizes.values()) or 1
        top = sorted(lang_sizes.items(), key=lambda kv: kv[1], reverse=True)[:5]
        others = total_bytes - sum(v for _, v in top)
        langs: List[Tuple[str, float, str]] = [
            (n, v * 100.0 / total_bytes, LANG_COLORS[i % len(LANG_COLORS)])
            for i, (n, v) in enumerate(top)
        ]
        if others > total_bytes * 0.01:
            langs.append(("Other", others * 100.0 / total_bytes, "#4a5f78"))

        cal = u["contributionsCollection"]["contributionCalendar"]
        total_365 = int(cal["totalContributions"])
        weeks_raw = cal["weeks"]

        all_days = [
            (d["date"], int(d["contributionCount"]))
            for wk in weeks_raw
            for d in wk["contributionDays"]
        ]
        active_days = sum(1 for _, c in all_days if c > 0)
        busiest = max(all_days, key=lambda x: x[1]) if all_days else ("-", 0)
        b_date = busiest[0]
        if b_date != "-" and len(b_date) == 10:
            _, bm, bd = b_date.split("-")
            b_label = f"{months[int(bm)]} {int(bd)}"
        else:
            b_label = "-"

        # Streaks
        longest = 0
        cur_run = 0
        for _, c in all_days:
            if c > 0:
                cur_run += 1
                if cur_run > longest:
                    longest = cur_run
            else:
                cur_run = 0
        cur_streak = 0
        for _, c in reversed(all_days):
            if c > 0:
                cur_streak += 1
            elif cur_streak > 0:
                break

        # 52-week grid
        recent = weeks_raw[-WEEKS_CITY:]
        grid: List[List[int]] = []
        for wk in recent:
            col = [int(d["contributionCount"]) for d in wk["contributionDays"]]
            if len(col) < DAYS_CITY:
                col += [0] * (DAYS_CITY - len(col))
            grid.append(col[:DAYS_CITY])
        while len(grid) < WEEKS_CITY:
            grid.insert(0, [0] * DAYS_CITY)

        return ProfileStats(
            is_live=True,
            total_stars=total_stars,
            total_contribs_year=total_365,
            total_contribs_all=total_365,
            total_prs=total_prs,
            merged_prs=merged_prs,
            current_streak=cur_streak,
            longest_streak=longest,
            followers=followers,
            forks=total_forks,
            repos=repos_count,
            member_since=member_since,
            languages=langs,
            city_grid=grid,
            city_365_total=total_365,
            busiest_day=(b_label, busiest[1]),
            active_days=active_days,
        )
    except (KeyError, TypeError, ValueError) as exc:
        print(f"[warn] Could not parse GitHub GraphQL payload: {exc}")
        return None


def preview_city_grid() -> List[List[int]]:
    """Deterministic 52x7 skyline silhouette for offline preview rendering."""
    rng = random.Random(1610)
    grid: List[List[int]] = []
    # Multiple authentic skyline peaks across the full year strip
    peaks = [(6.0, 2.2, 1.0), (15.5, 3.0, 1.45), (27.0, 2.5, 1.2), (38.0, 3.2, 1.65), (46.5, 2.4, 0.9)]
    for w in range(WEEKS_CITY):
        col: List[int] = []
        for d in range(DAYS_CITY):
            val = 0.0
            for pw, pd, amp in peaks:
                val += amp * math.exp(-((w - pw) ** 2 / 9.0 + (d - pd) ** 2 / 7.5))
            # Occasional downtown gaps and skyscrapers
            if rng.random() < 0.16 and val < 0.65:
                col.append(0)
                continue
            noise = rng.uniform(0.65, 1.35)
            h = int(round(val * noise * 14.0))
            if (w, d) in ((15, 2), (38, 3), (39, 2), (27, 4)):
                h += 8
            col.append(max(0, h))
        grid.append(col)
    return grid


def shared_defs(prefix: str) -> str:
    """Shared scanlines, halftone dots, and subtle glow filters."""
    return f'''
    <pattern id="{prefix}-scan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="#000000" opacity="0.22"/>
    </pattern>
    <pattern id="{prefix}-dots" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(-18)">
      <circle cx="2.5" cy="2.5" r="1.15" fill="{MAGENTA}" opacity="0.09"/>
      <circle cx="7.5" cy="7.5" r="0.95" fill="{CYAN}" opacity="0.08"/>
    </pattern>
    <filter id="{prefix}-glow-c" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.6" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="{prefix}-glow-m" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>'''


def frame_shell(w: int, h: int, prefix: str, top_left: str, top_right: str) -> Tuple[str, str]:
    """Return opening and closing SVG shell matching the dark HUD aesthetic."""
    head = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    {shared_defs(prefix)}
    <linearGradient id="{prefix}-top" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{CYAN}"/>
      <stop offset="65%" stop-color="{CYAN}" stop-opacity="0.35"/>
      <stop offset="86%" stop-color="{MAGENTA}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{MAGENTA}"/>
    </linearGradient>
    <clipPath id="{prefix}-clip">
      <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="6"/>
    </clipPath>
  </defs>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="6" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1.2"/>
  <g clip-path="url(#{prefix}-clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{prefix}-dots)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{prefix}-scan)"/>
    <rect x="0" y="0" width="{w}" height="2" fill="url(#{prefix}-top)"/>
    <!-- Subtle top telemetry chrome -->
    <rect x="0" y="2" width="{w}" height="26" fill="#06080f" opacity="0.88"/>
    <line x1="0" y1="28" x2="{w}" y2="28" stroke="{BORDER}" stroke-width="0.9"/>
    <text x="18" y="18.5" font-family="{MONO}" font-size="9.2" font-weight="600" fill="{DIM}" letter-spacing="1.0">{top_left}</text>
    <text x="{w - 18}" y="18.5" text-anchor="end" font-family="{MONO}" font-size="9.2" font-weight="600" fill="{CYAN_SOFT}" letter-spacing="1.0">{top_right}</text>'''
    tail = '''
  </g>
</svg>'''
    return head, tail


def generate_hero() -> str:
    w, h = 920, 268
    head, tail = frame_shell(
        w,
        h,
        "hero",
        "SYS://KRISVARISH // NODE:CHENNAI",
        "ONLINE · ALL SYSTEMS NOMINAL",
    )

    # Spider-Verse horizontal slice-glitch clip bands over KRISVARISH
    slice_clips = '''
    <clipPath id="sl-top"><rect x="0" y="54" width="660" height="22"/></clipPath>
    <clipPath id="sl-mid"><rect x="0" y="76" width="660" height="20"/></clipPath>
    <clipPath id="sl-bot"><rect x="0" y="96" width="660" height="28"/></clipPath>'''

    title_text = (
        f'font-family="{DISPLAY}" font-size="54" font-weight="900" letter-spacing="2.8"'
    )

    body = f'''
  <defs>{slice_clips}</defs>
  <style>
    /* Authentic Spider-Verse "on-twos" stepped dimensional glitch! */
    @keyframes glitchTop {{
      0%, 76%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      78% {{ transform: translate(-7px, 0px); opacity: 0.92; }}
      81% {{ transform: translate(5px, -1px); opacity: 0.85; }}
      84% {{ transform: translate(-3px, 1px); opacity: 0.65; }}
      87% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes glitchMid {{
      0%, 72%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      74% {{ transform: translate(8px, 1px); opacity: 0.95; }}
      77% {{ transform: translate(-6px, 0px); opacity: 0.88; }}
      80% {{ transform: translate(3px, -1px); opacity: 0; }}
      90% {{ transform: translate(-5px, 0px); opacity: 0.80; }}
      93% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes glitchBot {{
      0%, 79%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      81% {{ transform: translate(6px, 0px); opacity: 0.9; }}
      85% {{ transform: translate(-4px, 1px); opacity: 0.72; }}
      89% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes chromaC {{
      0%, 74%, 100% {{ transform: translate(-2.6px, 0px); opacity: 0.72; }}
      77% {{ transform: translate(-5.5px, 1.2px); opacity: 0.95; }}
      82% {{ transform: translate(-1.5px, -0.8px); opacity: 0.80; }}
      86% {{ transform: translate(-3.8px, 0.5px); opacity: 0.92; }}
    }}
    @keyframes chromaM {{
      0%, 74%, 100% {{ transform: translate(2.6px, 0px); opacity: 0.72; }}
      77% {{ transform: translate(5.5px, -1.2px); opacity: 0.95; }}
      82% {{ transform: translate(1.8px, 0.8px); opacity: 0.80; }}
      86% {{ transform: translate(3.8px, -0.5px); opacity: 0.92; }}
    }}
    @keyframes blink {{
      0%, 48% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0.08; }}
    }}
    @keyframes scanBar {{
      0% {{ transform: translateY(0px); opacity: 0; }}
      8% {{ opacity: 0.45; }}
      92% {{ opacity: 0.45; }}
      100% {{ transform: translateY(240px); opacity: 0; }}
    }}
    @keyframes glitchLine {{
      0%, 70%, 100% {{ opacity: 0; }}
      73% {{ opacity: 0.85; transform: translateX(0px); }}
      76% {{ opacity: 0.4; transform: translateX(18px); }}
      79% {{ opacity: 0; }}
    }}
    @keyframes webPulse {{
      0%, 100% {{ opacity: 0.35; }}
      50% {{ opacity: 0.78; }}
    }}
    .g-top {{ animation: glitchTop 4.8s steps(2, end) infinite; }}
    .g-mid {{ animation: glitchMid 4.8s steps(2, end) infinite; }}
    .g-bot {{ animation: glitchBot 4.8s steps(2, end) infinite; }}
    .c-c {{ animation: chromaC 4.8s steps(2, end) infinite; }}
    .c-m {{ animation: chromaM 4.8s steps(2, end) infinite; }}
    .cur {{ animation: blink 1.05s steps(1) infinite; }}
    .scanbar {{ animation: scanBar 6.5s steps(28, end) infinite; }}
    .gline {{ animation: glitchLine 4.8s steps(2, end) infinite; }}
    .webpulse {{ animation: webPulse 3.2s steps(3, end) infinite; }}
  </style>

  <!-- Subtle Spider-Verse radial web wireframe tucked delicately in upper-right dark corner -->
  <g transform="translate(888, 36)" fill="none" class="webpulse">
    <path d="M 0 0 L -210 38 M 0 0 L -185 118 M 0 0 L -115 178 M 0 0 L -38 205 M 0 0 L -220 -8" stroke="{BORDER_BRIGHT}" stroke-width="0.9"/>
    <path d="M -52 10 Q -48 26 -38 35 Q -24 44 -10 52" stroke="{CYAN}" stroke-width="0.85" opacity="0.55"/>
    <path d="M -102 18 Q -96 50 -74 72 Q -46 92 -20 104" stroke="{CYAN}" stroke-width="0.75" opacity="0.4"/>
    <path d="M -154 28 Q -144 76 -110 108 Q -68 138 -30 156" stroke="{MAGENTA}" stroke-width="0.75" opacity="0.38"/>
    <path d="M -204 37 Q -188 100 -144 146 Q -90 184 -38 205" stroke="{BORDER_BRIGHT}" stroke-width="0.75" opacity="0.5"/>
  </g>

  <!-- Subtle comic-terminal prompt -->
  <text x="34" y="54" font-family="{MONO}" font-size="11.5" fill="{MUTED}"><tspan fill="{CYAN}">$</tspan> whoami</text>

  <!-- Multi-layer Spider-Verse stepped chromatic & slice-glitch KRISVARISH -->
  <g>
    <!-- Base chromatic cyan & crimson-magenta split -->
    <text x="31.2" y="114.6" {title_text} fill="{CYAN}" opacity="0.72" class="c-c" filter="url(#hero-glow-c)">KRISVARISH</text>
    <text x="36.8" y="113.4" {title_text} fill="{MAGENTA}" opacity="0.72" class="c-m" filter="url(#hero-glow-m)">KRISVARISH</text>
    <!-- Crisp main face -->
    <text x="34" y="114" {title_text} fill="{TEXT}">KRISVARISH</text>
    <!-- Animated horizontal slice-glitch tearing frames (hidden at rest, bursts via CSS steps()) -->
    <g clip-path="url(#sl-top)" class="g-top" opacity="0">
      <text x="34" y="114" {title_text} fill="{CYAN}">KRISVARISH</text>
    </g>
    <g clip-path="url(#sl-mid)" class="g-mid" opacity="0">
      <text x="34" y="114" {title_text} fill="{MAGENTA}">KRISVARISH</text>
    </g>
    <g clip-path="url(#sl-bot)" class="g-bot" opacity="0">
      <text x="34" y="114" {title_text} fill="{CYAN}">KRISVARISH</text>
    </g>
    <!-- Tiny flash glitch bars (hidden at rest) -->
    <rect x="28" y="75" width="96" height="2" fill="{CYAN}" class="gline" opacity="0"/>
    <rect x="240" y="96" width="128" height="2.2" fill="{MAGENTA}" class="gline" opacity="0"/>
    <rect x="360" y="66" width="58" height="1.8" fill="{CYAN}" class="gline" opacity="0"/>
  </g>

  <!-- Monospace terminal intro matching the screenshot vibe -->
  <text x="34" y="152" font-family="{MONO}" font-size="12.2" fill="{MUTED}"><tspan fill="{CYAN_SOFT}">&gt;&gt;</tspan> ml systems · audio research · backend engineering</text>
  <text x="34" y="176" font-family="{MONO}" font-size="12.2" fill="{MUTED}"><tspan fill="{CYAN_SOFT}">&gt;&gt;</tspan> vit chennai <tspan fill="{DIM}">·</tspan> ex-samsung prism <tspan fill="{DIM}">·</tspan> chennai, india</text>
  <text x="34" y="200" font-family="{MONO}" font-size="12.2" fill="{MUTED}"><tspan fill="{MAGENTA}">&gt;&gt;</tspan> making machines smarter so humans can chill<tspan fill="{CYAN}" class="cur"> ▮</tspan></text>

  <!-- Crisp corner accent tag on bottom-right -->
  <rect x="744" y="220" width="144" height="26" rx="3" fill="{BG_CARD}" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
  <rect x="754" y="229" width="7" height="7" fill="{MAGENTA}" class="cur"/>
  <text x="769" y="236.5" font-family="{MONO}" font-size="9.5" font-weight="700" fill="{TEXT}" letter-spacing="0.9">EARTH · 1610/IN</text>

  <!-- Subtle bottom divider with stepped moving scanline (starts subtle) -->
  <rect x="0" y="28" width="{w}" height="2" fill="{CYAN}" opacity="0" class="scanbar"/>
  <rect x="34" y="228" width="10" height="16" fill="{CYAN}" class="cur"/>
  <text x="52" y="240" font-family="{MONO}" font-size="10" fill="{DIM}">ready</text>'''

    return head + body + tail


def generate_link_tile(label: str, handle: str, accent: str, tag: str) -> str:
    """Small clickable dark HUD card for ~/links (exact vibe of screenshot)."""
    w, h = 152, 54
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label} {handle}">
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="4" fill="{BG_CARD}" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  <rect x="1" y="1" width="{w - 2}" height="2" rx="1" fill="{accent}" opacity="0.85"/>
  <rect x="12" y="12" width="18" height="16" rx="2.5" fill="{accent}" opacity="0.18" stroke="{accent}" stroke-width="0.9"/>
  <text x="21" y="23.5" text-anchor="middle" font-family="{MONO}" font-size="8.6" font-weight="800" fill="{accent}">{tag}</text>
  <text x="38" y="24" font-family="{SANS}" font-size="12" font-weight="700" fill="{TEXT}">{label}</text>
  <text x="12" y="42" font-family="{MONO}" font-size="9.2" fill="{MUTED}">{handle}</text>
</svg>'''


def stat_card(x: float, y: float, w: float, h: float, title: str, value: str, sub: str, accent: str) -> str:
    return (
        f'<g>'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.1"/>'
        f'<line x1="{x + 1}" y1="{y + 1}" x2="{x + w - 1}" y2="{y + 1}" stroke="{accent}" stroke-width="1.6" opacity="0.85"/>'
        f'<text x="{x + 14}" y="{y + 20}" font-family="{MONO}" font-size="8.4" font-weight="700" fill="{MUTED}" letter-spacing="0.9">{title}</text>'
        f'<text x="{x + 14}" y="{y + 46}" font-family="{MONO}" font-size="21" font-weight="800" fill="{accent}">{value}</text>'
        f'<text x="{x + 14}" y="{y + 62}" font-family="{MONO}" font-size="8.6" fill="{DIM}">{sub}</text>'
        f'</g>'
    )


def generate_stats(st: ProfileStats) -> str:
    w, h = 920, 266
    head, tail = frame_shell(w, h, "stats", "~/stats", "// 02")

    stars = f"{st.total_stars:,}" if st.is_live and st.total_stars is not None else "—"
    contribs = f"{st.total_contribs_year:,}" if st.is_live and st.total_contribs_year is not None else "—"
    prs = f"{st.total_prs:,}" if st.is_live and st.total_prs is not None else "—"
    prs_sub = f"{st.merged_prs:,} merged" if st.is_live and st.merged_prs is not None else "live via actions"
    streak = f"{st.current_streak}d" if st.is_live and st.current_streak is not None else "—"
    streak_sub = f"longest: {st.longest_streak} days" if st.is_live and st.longest_streak is not None else "live via actions"
    contribs_sub = "last 365 days" if st.is_live else "run workflow to sync"
    stars_sub = "across owned repos" if st.is_live else "live via actions"

    cw = 204
    gap = 12
    x0 = 34
    cards = (
        stat_card(x0 + 0 * (cw + gap), 70, cw, 74, "TOTAL STARS", stars, stars_sub, CYAN)
        + stat_card(x0 + 1 * (cw + gap), 70, cw, 74, "CONTRIBUTIONS", contribs, contribs_sub, CYAN_SOFT)
        + stat_card(x0 + 2 * (cw + gap), 70, cw, 74, "PULL REQUESTS", prs, prs_sub, MAGENTA)
        + stat_card(x0 + 3 * (cw + gap), 70, cw, 74, "CURRENT STREAK", streak, streak_sub, GREEN)
    )

    # Bottom left profile kv box
    def kv_row(idx: int, k: str, v: str, vc: str = TEXT) -> str:
        ry = 180 + idx * 17
        dots = "." * max(3, 18 - len(k))
        return (
            f'<text x="48" y="{ry}" font-family="{MONO}" font-size="10.1" fill="{MUTED}">{k} <tspan fill="{DIM}">{dots}</tspan> <tspan fill="{vc}" font-weight="700">{v}</tspan></text>'
        )

    followers_s = f"{st.followers:,}" if st.is_live and st.followers is not None else "—"
    forks_s = f"{st.forks:,}" if st.is_live and st.forks is not None else "—"
    repos_s = f"{st.repos:,}" if st.is_live and st.repos is not None else "—"
    member_s = st.member_since if st.is_live and st.member_since else "github.com/Krisvarish"

    kv_box = (
        f'<rect x="34" y="156" width="320" height="90" rx="4" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.1"/>'
        + kv_row(0, "followers", followers_s)
        + kv_row(1, "public repos", repos_s)
        + kv_row(2, "total forks", forks_s)
        + kv_row(3, "member since", member_s, CYAN_SOFT)
    )

    # Bottom right top languages segmented bar
    langs = st.languages if (st.is_live and st.languages) else [
        ("Python", 0.0, CYAN),
        ("TypeScript", 0.0, MAGENTA),
        ("C++", 0.0, "#9b5de5"),
        ("Rust", 0.0, GREEN),
    ]
    bar_x, bar_y, bar_w, bar_h = 384, 184, 486, 8
    segs = []
    if st.is_live and st.languages:
        cx_bar = bar_x
        for _, pct, col in langs:
            sw = max(2.0, bar_w * (pct / 100.0))
            segs.append(f'<rect x="{cx_bar:.1f}" y="{bar_y}" width="{sw:.1f}" height="{bar_h}" fill="{col}"/>')
            cx_bar += sw
    else:
        # Clean evenly-segmented preview indicator until live Action runs
        seg_w = bar_w / 4.0
        for i, (_, _, col) in enumerate(langs):
            segs.append(f'<rect x="{bar_x + i * seg_w:.1f}" y="{bar_y}" width="{seg_w - 3:.1f}" height="{bar_h}" fill="{col}" opacity="0.35"/>')

    leg_items = []
    for i, (name, pct, col) in enumerate(langs[:6]):
        col_i = i % 2
        row_i = i // 2
        lx = 384 + col_i * 248
        ly = 209 + row_i * 15
        pct_txt = f"{pct:.1f}%" if st.is_live and st.languages else "sync"
        leg_items.append(
            f'<rect x="{lx}" y="{ly - 7.5}" width="7" height="7" rx="1" fill="{col}"/>'
            f'<text x="{lx + 13}" y="{ly}" font-family="{MONO}" font-size="9.8" fill="{TEXT}">{name}</text>'
            f'<text x="{lx + 228}" y="{ly}" text-anchor="end" font-family="{MONO}" font-size="9.8" fill="{MUTED}">{pct_txt}</text>'
        )

    lang_box = (
        f'<rect x="366" y="156" width="520" height="90" rx="4" fill="{BG_CARD}" stroke="{BORDER}" stroke-width="1.1"/>'
        f'<text x="384" y="175" font-family="{MONO}" font-size="8.4" font-weight="700" fill="{MUTED}" letter-spacing="0.9">TOP LANGUAGES</text>'
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2" fill="#060912"/>'
        + f'<clipPath id="lbar-clip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="2"/></clipPath>'
        + f'<g clip-path="url(#lbar-clip)">{"".join(segs)}</g>'
        + "".join(leg_items)
    )

    body = f'''
  <text x="34" y="54" font-family="{MONO}" font-size="11.2" fill="{MUTED}"><tspan fill="{CYAN}">$</tspan> gh stats --user Krisvarish</text>
  {cards}
  {kv_box}
  {lang_box}'''
    return head + body + tail


def iso_proj(gx: float, gy: float, gz: float, ox: float, oy: float, tw: float, th: float) -> Tuple[float, float]:
    return ox + (gx - gy) * (tw * 0.5), oy + (gx + gy) * (th * 0.5) - gz


def pstr(pts: List[Tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def generate_city(st: ProfileStats) -> str:
    """Full 52-week 365-day dark isometric Spider-Verse Contribution City."""
    w, h = 920, 392
    head, tail = frame_shell(w, h, "city", "~/contribution-city", "// 03")

    grid = st.city_grid if st.city_grid is not None else preview_city_grid()
    max_c = max(max(col) for col in grid) or 1

    # Long sweeping diagonal skyline across the entire dark canvas (like screenshot!)
    tw, th = 16.0, 8.0
    ox, oy = 118.0, 114.0

    # Deep isometric island base slab
    slab = 13.0
    i_t = iso_proj(0, 0, 0, ox, oy, tw, th)
    i_r = iso_proj(WEEKS_CITY, 0, 0, ox, oy, tw, th)
    i_b = iso_proj(WEEKS_CITY, DAYS_CITY, 0, ox, oy, tw, th)
    i_l = iso_proj(0, DAYS_CITY, 0, ox, oy, tw, th)

    base = (
        f'<polygon points="{pstr([i_l, i_b, (i_b[0], i_b[1] + slab), (i_l[0], i_l[1] + slab)])}" fill="#0c1322" stroke="#18273e" stroke-width="0.9"/>'
        f'<polygon points="{pstr([i_b, i_r, (i_r[0], i_r[1] + slab), (i_b[0], i_b[1] + slab)])}" fill="#070c17" stroke="#18273e" stroke-width="0.9"/>'
        f'<polygon points="{pstr([i_t, i_r, i_b, i_l])}" fill="#101a2d" stroke="#1f3654" stroke-width="1.0"/>'
    )

    rng = random.Random(2099)
    bldgs: List[str] = []
    spire_tips: List[Tuple[float, float]] = []

    # Painter's algorithm back-to-front
    for s in range(WEEKS_CITY + DAYS_CITY - 1):
        for gx in range(WEEKS_CITY):
            gy = s - gx
            if not (0 <= gy < DAYS_CITY):
                continue
            count = grid[gx][gy]
            if count <= 0:
                # Subtle dark street tile
                p = [
                    iso_proj(gx + 0.14, gy + 0.14, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.86, gy + 0.14, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.86, gy + 0.86, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.14, gy + 0.86, 0, ox, oy, tw, th),
                ]
                bldgs.append(f'<polygon points="{pstr(p)}" fill="#142238" opacity="0.55"/>')
                continue

            ratio = count / max_c
            norm = math.sqrt(ratio)
            bh = 10.0 + norm * 74.0
            is_hero = ratio >= 0.72
            is_magenta_tower = (is_hero and (gx + gy) % 3 == 0)

            if is_magenta_tower:
                roof_c, left_c, right_c = "#ff7aa8", "#8f1d4c", "#2a1236"
                win_c = CYAN
            elif ratio >= 0.55:
                roof_c, left_c, right_c = "#7af5ff", "#176e9e", "#0e2b4b"
                win_c = "#b8f7ff"
            elif ratio >= 0.28:
                roof_c, left_c, right_c = "#38c9eb", "#134e78", "#0a2038"
                win_c = CYAN_SOFT
            else:
                roof_c, left_c, right_c = "#1f78a8", "#0f3252", "#09182b"
                win_c = "#5ab4e6"

            x0, y0 = gx + 0.10, gy + 0.10
            x1, y1 = gx + 0.90, gy + 0.90
            bl = iso_proj(x0, y1, 0, ox, oy, tw, th)
            bb = iso_proj(x1, y1, 0, ox, oy, tw, th)
            br = iso_proj(x1, y0, 0, ox, oy, tw, th)
            tl = iso_proj(x0, y1, bh, ox, oy, tw, th)
            tb = iso_proj(x1, y1, bh, ox, oy, tw, th)
            tr = iso_proj(x1, y0, bh, ox, oy, tw, th)
            tt = iso_proj(x0, y0, bh, ox, oy, tw, th)

            bldgs.append(f'<polygon points="{pstr([tl, tb, bb, bl])}" fill="{left_c}" stroke="#060b14" stroke-width="0.55"/>')
            bldgs.append(f'<polygon points="{pstr([tb, tr, br, bb])}" fill="{right_c}" stroke="#060b14" stroke-width="0.55"/>')
            bldgs.append(f'<polygon points="{pstr([tt, tr, tb, tl])}" fill="{roof_c}" stroke="#060b14" stroke-width="0.55"/>')

            # Crisp glowing pixel window matrix
            if bh >= 16:
                rows = max(1, int((bh - 5) // 6.5))
                for ri in range(rows):
                    zb = 3.0 + ri * 6.0
                    zt = zb + 2.6
                    if zt > bh - 2.0:
                        continue
                    for ci in range(2):
                        if rng.random() < 0.72:
                            u0 = x0 + (ci + 0.18) * (x1 - x0) / 2
                            u1 = x0 + (ci + 0.78) * (x1 - x0) / 2
                            wp = [
                                iso_proj(u0, y1, zt, ox, oy, tw, th),
                                iso_proj(u1, y1, zt, ox, oy, tw, th),
                                iso_proj(u1, y1, zb, ox, oy, tw, th),
                                iso_proj(u0, y1, zb, ox, oy, tw, th),
                            ]
                            cls = ' class="wf"' if rng.random() < 0.11 else ""
                            dl = f' style="animation-delay:{rng.uniform(0, 4.0):.2f}s"' if cls else ""
                            bldgs.append(f'<polygon points="{pstr(wp)}" fill="{win_c}" opacity="0.92"{cls}{dl}/>')
                        if rng.random() < 0.56:
                            v0 = y0 + (ci + 0.18) * (y1 - y0) / 2
                            v1 = y0 + (ci + 0.78) * (y1 - y0) / 2
                            wp = [
                                iso_proj(x1, v0, zt, ox, oy, tw, th),
                                iso_proj(x1, v1, zt, ox, oy, tw, th),
                                iso_proj(x1, v1, zb, ox, oy, tw, th),
                                iso_proj(x1, v0, zb, ox, oy, tw, th),
                            ]
                            bldgs.append(f'<polygon points="{pstr(wp)}" fill="{win_c}" opacity="0.58"/>')

            if is_hero:
                scx, scy = iso_proj(gx + 0.5, gy + 0.5, bh, ox, oy, tw, th)
                stx, sty = iso_proj(gx + 0.5, gy + 0.5, bh + 12.0, ox, oy, tw, th)
                bldgs.append(f'<line x1="{scx:.1f}" y1="{scy:.1f}" x2="{stx:.1f}" y2="{sty:.1f}" stroke="{MAGENTA if is_magenta_tower else CYAN}" stroke-width="0.9"/>')
                bldgs.append(f'<circle cx="{stx:.1f}" cy="{sty:.1f}" r="1.8" fill="{MAGENTA}" class="bp" style="animation-delay:{rng.uniform(0, 2.0):.2f}s"/>')
                spire_tips.append((stx, sty))

    # Subtle Spider-Verse electric web-arcs between tall towers
    web_arcs = ""
    if len(spire_tips) >= 2:
        pts = sorted(spire_tips, key=lambda p: p[0])
        arcs = []
        for i in range(0, len(pts) - 1, 2):
            p1, p2 = pts[i], pts[min(i + 1, len(pts) - 1)]
            if 28 <= p2[0] - p1[0] <= 240:
                mx = (p1[0] + p2[0]) / 2
                my = max(p1[1], p2[1]) + 18
                arcs.append(
                    f'<path d="M {p1[0]:.1f} {p1[1]:.1f} Q {mx:.1f} {my:.1f} {p2[0]:.1f} {p2[1]:.1f}" '
                    f'fill="none" stroke="{CYAN}" stroke-width="0.85" opacity="0.45" stroke-dasharray="3 3"/>'
                )
        web_arcs = "".join(arcs[:4])

    # Starry night sky + glowing crescent moon halo (like screenshot!)
    srng = random.Random(42)
    stars = []
    for _ in range(46):
        sx = srng.uniform(36, 892)
        sy = srng.uniform(38, 225)
        r = srng.choice([0.8, 1.0, 1.3, 1.6])
        col = srng.choice(["#d9eeff", CYAN_SOFT, "#ffffff", MAGENTA])
        twk = ' class="tw"' if srng.random() < 0.35 else ""
        dl = f' style="animation-delay:{srng.uniform(0, 3.8):.2f}s"' if twk else ""
        stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" fill="{col}" opacity="{srng.uniform(0.35, 0.92):.2f}"{twk}{dl}/>')

    moon = f'''
    <defs>
      <mask id="moon-cut">
        <rect x="-40" y="-40" width="80" height="80" fill="white"/>
        <circle cx="7" cy="-5" r="14" fill="black"/>
      </mask>
    </defs>
    <g transform="translate(808, 114)">
      <circle cx="0" cy="0" r="46" fill="{CYAN}" opacity="0.06" class="mhalo"/>
      <circle cx="0" cy="0" r="28" fill="#dbeeff" opacity="0.10"/>
      <circle cx="0" cy="0" r="16" fill="#eef6ff" mask="url(#moon-cut)" filter="url(#city-glow-c)"/>
    </g>'''

    # Animated Spider-Verse dimensional comet/streak zipping across the night sky (hidden at rest)
    streak_svg = f'''
    <g class="streak" opacity="0">
      <line x1="0" y1="0" x2="72" y2="-16" stroke="url(#streak-g)" stroke-width="2" stroke-linecap="round"/>
      <circle cx="72" cy="-16" r="2.2" fill="{CYAN}"/>
    </g>'''

    # Honest right-side telemetry readout
    if st.is_live and st.city_365_total is not None and st.busiest_day is not None and st.active_days is not None:
        r_l1 = f"{st.city_365_total:,}"
        r_l1b = "contributions last 365 days"
        r_l2 = f"busiest  {st.busiest_day[0]} · {st.busiest_day[1]}"
        r_l3 = f"{st.active_days} active days"
    else:
        r_l1 = "52-WK"
        r_l1b = "isometric preview skyline"
        r_l2 = "syncs daily via GitHub Actions"
        r_l3 = "one building per day"

    body = f'''
  <defs>
    <linearGradient id="streak-g" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{MAGENTA}" stop-opacity="0"/>
      <stop offset="65%" stop-color="{MAGENTA}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="1"/>
    </linearGradient>
    <radialGradient id="city-glow-bg" cx="46%" cy="76%" r="52%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.11"/>
      <stop offset="55%" stop-color="{PURPLE}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="{BG_PANEL}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <style>
    @keyframes winFlick {{
      0%, 72%, 100% {{ opacity: 0.92; }}
      76% {{ opacity: 0.18; }}
      88% {{ opacity: 0.92; }}
    }}
    @keyframes beacon {{
      0%, 52%, 100% {{ opacity: 1; }}
      60% {{ opacity: 0.15; }}
    }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.9; }}
      50% {{ opacity: 0.2; }}
    }}
    @keyframes moonPulse {{
      0%, 100% {{ opacity: 0.05; }}
      50% {{ opacity: 0.13; }}
    }}
    @keyframes zip {{
      0%, 62% {{ transform: translate(-120px, 128px); opacity: 0; }}
      66% {{ opacity: 0.95; }}
      88% {{ transform: translate(860px, 52px); opacity: 0; }}
      100% {{ transform: translate(860px, 52px); opacity: 0; }}
    }}
    .wf {{ animation: winFlick 3.8s steps(1, end) infinite; }}
    .bp {{ animation: beacon 1.9s steps(2, end) infinite; }}
    .tw {{ animation: twinkle 3.1s steps(2, end) infinite; }}
    .mhalo {{ animation: moonPulse 4.6s steps(3, end) infinite; }}
    .streak {{ animation: zip 7.5s steps(14, end) infinite; }}
  </style>

  <rect x="0" y="28" width="{w}" height="{h - 28}" fill="url(#city-glow-bg)"/>
  <text x="34" y="54" font-family="{MONO}" font-size="11.2" fill="{MUTED}"><tspan fill="{CYAN}">$</tspan> render-city --last 365d <tspan fill="{DIM}"># one building per day</tspan></text>

  {"".join(stars)}
  {moon}
  {streak_svg}

  <!-- Right-side dark telemetry readout -->
  <text x="886" y="218" text-anchor="end" font-family="{MONO}" font-size="11.0" fill="{MUTED}"><tspan fill="{CYAN}" font-weight="800">{r_l1}</tspan> {r_l1b}</text>
  <text x="886" y="236" text-anchor="end" font-family="{MONO}" font-size="10.0" fill="{DIM}">{r_l2}</text>
  <text x="886" y="253" text-anchor="end" font-family="{MONO}" font-size="10.0" fill="{CYAN_SOFT}">{r_l3}</text>

  <!-- Sweeping 365-day isometric contribution city -->
  <g>
    {base}
    {"".join(bldgs)}
    {web_arcs}
  </g>'''
    return head + body + tail


def generate_footer() -> str:
    w, h = 920, 44
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="krisvarish@github:~$ exit">
  <style>
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0.12; }}
    }}
    .fc {{ animation: blink 1.1s steps(1) infinite; }}
  </style>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="5" fill="{BG_PANEL}" stroke="{BORDER}" stroke-width="1.2"/>
  <rect x="18" y="18.5" width="7" height="7" fill="{CYAN}"/>
  <rect x="30" y="18.5" width="7" height="7" fill="{MAGENTA}"/>
  <text x="{w / 2:.0f}" y="26" text-anchor="middle" font-family="{MONO}" font-size="10.8" fill="{MUTED}">krisvarish@github:~$ <tspan fill="{TEXT}" font-weight="700">exit</tspan><tspan fill="{CYAN}" class="fc"> ▮</tspan></text>
  <text x="{w - 18}" y="25.5" text-anchor="end" font-family="{MONO}" font-size="8.8" font-weight="700" fill="{DIM}" letter-spacing="1.0">EARTH-1610 // EOF</text>
</svg>'''


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    username = os.environ.get("GITHUB_USER", "Krisvarish")
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    live = fetch_live_stats(username, token) if token else None
    if live is not None:
        st = live
        print(f"Loaded live stats for {username}: {st.total_contribs_year} contribs, {st.total_stars} stars")
    else:
        st = ProfileStats(is_live=False, city_grid=preview_city_grid())
        print("No GITHUB_TOKEN; rendering dark HUD placeholders + preview 365-day skyline.")

    (ASSETS / "hero.svg").write_text(generate_hero(), encoding="utf-8")
    (ASSETS / "stats.svg").write_text(generate_stats(st), encoding="utf-8")
    (ASSETS / "city.svg").write_text(generate_city(st), encoding="utf-8")
    (ASSETS / "footer.svg").write_text(generate_footer(), encoding="utf-8")

    # Clickable ~/links dark HUD cards
    link_specs = [
        ("linkedin", "LinkedIn", "krisvarish-v", CYAN, "in"),
        ("orcid", "ORCID", "0009-0005-8582", GREEN, "ID"),
        ("hf", "Hugging Face", "audio-steering", YELLOW, "HF"),
        ("leetcode", "LeetCode", "@krisvarish", ORANGE, "LC"),
        ("codeforces", "Codeforces", "@_kv_10_", MAGENTA, "CF"),
        ("email", "Email", "kris7varish", CYAN_SOFT, "@"),
    ]
    for slug, label, handle, accent, tag in link_specs:
        (ASSETS / f"link-{slug}.svg").write_text(
            generate_link_tile(label, handle, accent, tag), encoding="utf-8"
        )

    print(f"Generated dark Spider-Verse HUD assets in {ASSETS}")


if __name__ == "__main__":
    main()
