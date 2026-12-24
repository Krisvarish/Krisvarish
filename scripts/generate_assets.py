#!/usr/bin/env python3
"""Generate seamless, frameless dark Spider-Verse SVG assets for Krisvarish's GitHub profile.

Matches GitHub Dark (#0d1117) directly with NO stuck top accent lines and NO stacked
box-header chrome bars. Pure Python standard library (zero pip dependencies).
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

# Seamless GitHub Dark canvas (#0d1117) + Spider-Verse night accents
BG = "#0d1117"
SURFACE = "#131922"
SURFACE_ALT = "#161d28"
RULE = "#212a36"
RULE_SOFT = "#1a222d"
TEXT = "#f0f6fc"
MUTED = "#8b9cb3"
DIM = "#526378"
CYAN = "#00f0ff"
CYAN_SOFT = "#4adbf5"
MAGENTA = "#ff2a6d"
PURPLE = "#a371f7"
GREEN = "#2de39b"
YELLOW = "#ffd166"
ORANGE = "#ff7b54"
LANG_COLORS = [CYAN, MAGENTA, PURPLE, GREEN, YELLOW, "#6e7f96"]

WEEKS_CITY = 52
DAYS_CITY = 7


@dataclass
class ProfileStats:
    is_live: bool
    total_stars: int | None = None
    total_contribs_year: int | None = None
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
        year, month = u["createdAt"][:7].split("-")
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
            langs.append(("Other", others * 100.0 / total_bytes, "#526378"))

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
        if busiest[0] != "-" and len(busiest[0]) == 10:
            _, bm, bd = busiest[0].split("-")
            b_label = f"{months[int(bm)]} {int(bd)}"
        else:
            b_label = "-"

        longest = 0
        run = 0
        for _, c in all_days:
            if c > 0:
                run += 1
                if run > longest:
                    longest = run
            else:
                run = 0
        cur_streak = 0
        for _, c in reversed(all_days):
            if c > 0:
                cur_streak += 1
            elif cur_streak > 0:
                break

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
        print(f"[warn] Could not parse GraphQL response: {exc}")
        return None


def preview_city_grid() -> List[List[int]]:
    """Deterministic 52x7 skyline used only when run locally without GITHUB_TOKEN."""
    rng = random.Random(1610)
    grid: List[List[int]] = []
    peaks = [(8.5, 2.8, 1.15), (21.0, 3.0, 1.0), (37.5, 3.0, 1.5), (46.0, 2.5, 0.9)]
    for w in range(WEEKS_CITY):
        col: List[int] = []
        for d in range(DAYS_CITY):
            val = sum(amp * math.exp(-((w - pw) ** 2 / 8.0 + (d - pd) ** 2 / 7.0)) for pw, pd, amp in peaks)
            if rng.random() < 0.22 and val < 0.6:
                col.append(0)
                continue
            col.append(max(0, int(round(val * rng.uniform(0.65, 1.35) * 10.0))))
        grid.append(col)
    return grid


def section_header(x: float, y: float, w: float, title: str, idx: str) -> str:
    """Clean, open-canvas monospace divider (zero box, zero stuck top line)."""
    tx = x + len(title) * 7.6 + 16
    return (
        f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="11.2" font-weight="700" fill="{TEXT}" letter-spacing="0.4">{title}</text>'
        f'<line x1="{tx:.1f}" y1="{y - 3.5}" x2="{x + w - 42}" y2="{y - 3.5}" stroke="{RULE}" stroke-width="1"/>'
        f'<text x="{x + w}" y="{y}" text-anchor="end" font-family="{MONO}" font-size="9.6" font-weight="600" fill="{DIM}" letter-spacing="0.8">{idx}</text>'
    )


def generate_hero() -> str:
    """Frameless Spider-Verse night hero sitting directly on GitHub Dark (#0d1117)."""
    w, h = 900, 224
    title_attrs = f'font-family="{DISPLAY}" font-size="60" font-weight="900" letter-spacing="2.6"'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Krisvarish Venkatesan">
  <defs>
    <pattern id="h-dots" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(-18)">
      <circle cx="3" cy="3" r="1.25" fill="{MAGENTA}" opacity="0.14"/>
      <circle cx="9" cy="9" r="1.0" fill="{CYAN}" opacity="0.11"/>
    </pattern>
    <radialGradient id="h-dot-fade" cx="82%" cy="46%" r="54%">
      <stop offset="0%" stop-color="white" stop-opacity="0.95"/>
      <stop offset="62%" stop-color="white" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="white" stop-opacity="0"/>
    </radialGradient>
    <mask id="h-dots-mask">
      <rect x="0" y="0" width="{w}" height="{h}" fill="url(#h-dot-fade)"/>
    </mask>
    <radialGradient id="h-glow" cx="24%" cy="46%" r="42%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.09"/>
      <stop offset="52%" stop-color="{MAGENTA}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow-c" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="glow-m" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="sl-a"><rect x="0" y="42" width="620" height="24"/></clipPath>
    <clipPath id="sl-b"><rect x="0" y="66" width="620" height="22"/></clipPath>
    <clipPath id="sl-c"><rect x="0" y="88" width="620" height="30"/></clipPath>
  </defs>
  <style>
    @keyframes glitchA {{
      0%, 74%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      77% {{ transform: translate(-8px, 0px); opacity: 0.92; }}
      80% {{ transform: translate(6px, -1px); opacity: 0.84; }}
      83% {{ transform: translate(-3px, 1px); opacity: 0.65; }}
      86% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes glitchB {{
      0%, 70%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      73% {{ transform: translate(9px, 1px); opacity: 0.94; }}
      76% {{ transform: translate(-7px, 0px); opacity: 0.85; }}
      79% {{ transform: translate(3px, -1px); opacity: 0; }}
      89% {{ transform: translate(-6px, 0px); opacity: 0.78; }}
      92% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes glitchC {{
      0%, 78%, 100% {{ transform: translate(0px, 0px); opacity: 0; }}
      81% {{ transform: translate(7px, 0px); opacity: 0.88; }}
      85% {{ transform: translate(-4px, 1px); opacity: 0.70; }}
      88% {{ transform: translate(0px, 0px); opacity: 0; }}
    }}
    @keyframes chromaC {{
      0%, 74%, 100% {{ transform: translate(0px, 0px); opacity: 0.74; }}
      77% {{ transform: translate(-3.2px, 1.0px); opacity: 0.96; }}
      82% {{ transform: translate(1.2px, -0.8px); opacity: 0.78; }}
    }}
    @keyframes chromaM {{
      0%, 74%, 100% {{ transform: translate(0px, 0px); opacity: 0.74; }}
      77% {{ transform: translate(3.2px, -1.0px); opacity: 0.96; }}
      82% {{ transform: translate(-1.2px, 0.8px); opacity: 0.78; }}
    }}
    @keyframes blink {{
      0%, 48% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0.08; }}
    }}
    @keyframes webFade {{
      0%, 100% {{ opacity: 0.42; }}
      50% {{ opacity: 0.78; }}
    }}
    .ga {{ animation: glitchA 4.6s steps(2, end) infinite; }}
    .gb {{ animation: glitchB 4.6s steps(2, end) infinite; }}
    .gc {{ animation: glitchC 4.6s steps(2, end) infinite; }}
    .cc {{ animation: chromaC 4.6s steps(2, end) infinite; }}
    .cm {{ animation: chromaM 4.6s steps(2, end) infinite; }}
    .cur {{ animation: blink 1.05s steps(1) infinite; }}
    .web {{ animation: webFade 3.4s steps(3, end) infinite; }}
  </style>

  <!-- Seamless GitHub Dark canvas -->
  <rect width="{w}" height="{h}" fill="{BG}"/>
  <rect width="{w}" height="{h}" fill="url(#h-glow)"/>
  <rect width="{w}" height="{h}" fill="url(#h-dots)" mask="url(#h-dots-mask)"/>

  <!-- Delicate Spider-Verse corner web radiating cleanly on the right (no enclosing box) -->
  <g transform="translate(894, 8)" fill="none" class="web">
    <path d="M 0 0 L -260 32 M 0 0 L -230 112 M 0 0 L -158 176 M 0 0 L -62 212 M 0 0 L -264 -6" stroke="#243548" stroke-width="1"/>
    <path d="M -62 8 Q -58 26 -46 38 Q -30 50 -14 58" stroke="{CYAN}" stroke-width="0.95" opacity="0.6"/>
    <path d="M -124 15 Q -114 54 -88 80 Q -54 106 -26 118" stroke="{CYAN}" stroke-width="0.8" opacity="0.42"/>
    <path d="M -186 23 Q -170 84 -128 126 Q -78 162 -44 172" stroke="{MAGENTA}" stroke-width="0.8" opacity="0.44"/>
    <path d="M -248 31 Q -224 114 -164 170 Q -108 202 -62 212" stroke="#243548" stroke-width="0.8"/>
  </g>

  <!-- Minimal prompt -->
  <text x="12" y="34" font-family="{MONO}" font-size="11.5" fill="{MUTED}"><tspan fill="{CYAN}">$</tspan> whoami</text>

  <!-- Stepped Spider-Verse slice-glitch wordmark -->
  <g>
    <text x="9.0" y="103.6" {title_attrs} fill="{CYAN}" opacity="0.72" class="cc" filter="url(#glow-c)">KRISVARISH</text>
    <text x="15.0" y="102.4" {title_attrs} fill="{MAGENTA}" opacity="0.72" class="cm" filter="url(#glow-m)">KRISVARISH</text>
    <text x="12" y="103" {title_attrs} fill="{TEXT}">KRISVARISH</text>
    <g clip-path="url(#sl-a)" class="ga" opacity="0">
      <text x="12" y="103" {title_attrs} fill="{CYAN}">KRISVARISH</text>
    </g>
    <g clip-path="url(#sl-b)" class="gb" opacity="0">
      <text x="12" y="103" {title_attrs} fill="{MAGENTA}">KRISVARISH</text>
    </g>
    <g clip-path="url(#sl-c)" class="gc" opacity="0">
      <text x="12" y="103" {title_attrs} fill="{CYAN}">KRISVARISH</text>
    </g>
  </g>

  <!-- Clean, timeless intro -->
  <text x="12" y="140" font-family="{MONO}" font-size="12.5" fill="{MUTED}"><tspan fill="{CYAN_SOFT}">&gt;&gt;</tspan> ml systems · audio research · backend engineering</text>
  <text x="12" y="164" font-family="{MONO}" font-size="12.5" fill="{MUTED}"><tspan fill="{CYAN_SOFT}">&gt;&gt;</tspan> vit chennai <tspan fill="{DIM}">·</tspan> ex-samsung prism <tspan fill="{DIM}">·</tspan> chennai, india</text>
  <text x="12" y="188" font-family="{MONO}" font-size="12.5" fill="{MUTED}"><tspan fill="{MAGENTA}">&gt;&gt;</tspan> making machines smarter so humans can chill<tspan fill="{CYAN}" class="cur"> ▮</tspan></text>
</svg>'''


def generate_link_tile(label: str, handle: str, accent: str, tag: str) -> str:
    """Clean minimalist dark tile with NO stuck colored top line."""
    w, h = 144, 52
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label} {handle}">
  <rect x="0.8" y="0.8" width="{w - 1.6}" height="{h - 1.6}" rx="6" fill="{SURFACE}" stroke="{RULE}" stroke-width="1.1"/>
  <rect x="11" y="11" width="18" height="16" rx="3" fill="{accent}" fill-opacity="0.14" stroke="{accent}" stroke-width="0.9" stroke-opacity="0.7"/>
  <text x="20" y="22.5" text-anchor="middle" font-family="{MONO}" font-size="8.4" font-weight="800" fill="{accent}">{tag}</text>
  <text x="36" y="23" font-family="{SANS}" font-size="11.8" font-weight="700" fill="{TEXT}">{label}</text>
  <text x="11" y="40.5" font-family="{MONO}" font-size="9.0" fill="{MUTED}">{handle}</text>
</svg>'''


def generate_stats(st: ProfileStats) -> str:
    """Seamless open-canvas ~/stats band (no outer box, no stuck top lines)."""
    w, h = 900, 232
    stars = f"{st.total_stars:,}" if st.is_live and st.total_stars is not None else "—"
    contribs = f"{st.total_contribs_year:,}" if st.is_live and st.total_contribs_year is not None else "—"
    prs = f"{st.total_prs:,}" if st.is_live and st.total_prs is not None else "—"
    prs_sub = f"{st.merged_prs:,} merged" if st.is_live and st.merged_prs is not None else "syncing"
    streak = f"{st.current_streak}d" if st.is_live and st.current_streak is not None else "—"
    streak_sub = f"longest {st.longest_streak}d" if st.is_live and st.longest_streak is not None else "syncing"

    # Typographic 4-column metric strip separated by subtle vertical hairlines (zero clunky mini-boxes!)
    metrics = [
        ("TOTAL STARS", stars, "owned repos", CYAN),
        ("CONTRIBUTIONS", contribs, "last 365 days", CYAN_SOFT),
        ("PULL REQUESTS", prs, prs_sub, MAGENTA),
        ("CURRENT STREAK", streak, streak_sub, GREEN),
    ]
    col_w = 222
    kpi_parts = []
    for i, (lbl, val, sub, acc) in enumerate(metrics):
        kx = 12 + i * col_w
        if i > 0:
            kpi_parts.append(f'<line x1="{kx - 14}" y1="48" x2="{kx - 14}" y2="110" stroke="{RULE}" stroke-width="1"/>')
        kpi_parts.append(
            f'<text x="{kx}" y="60" font-family="{MONO}" font-size="8.8" font-weight="700" fill="{MUTED}" letter-spacing="0.9">{lbl}</text>'
            f'<text x="{kx}" y="94" font-family="{MONO}" font-size="28" font-weight="800" fill="{acc}">{val}</text>'
            f'<text x="{kx}" y="110" font-family="{MONO}" font-size="9.0" fill="{DIM}">{sub}</text>'
        )

    # Bottom split: quiet profile kv + top languages bar inside soft flat surface panels
    followers_s = f"{st.followers:,}" if st.is_live and st.followers is not None else "—"
    forks_s = f"{st.forks:,}" if st.is_live and st.forks is not None else "—"
    repos_s = f"{st.repos:,}" if st.is_live and st.repos is not None else "—"
    member_s = st.member_since if st.is_live and st.member_since else "github.com/Krisvarish"

    def kv(idx: int, k: str, v: str, vc: str = TEXT) -> str:
        ry = 156 + idx * 17
        dots = "." * max(3, 18 - len(k))
        return f'<text x="28" y="{ry}" font-family="{MONO}" font-size="10.0" fill="{MUTED}">{k} <tspan fill="{DIM}">{dots}</tspan> <tspan fill="{vc}" font-weight="700">{v}</tspan></text>'

    kv_panel = (
        f'<rect x="12" y="132" width="318" height="88" rx="6" fill="{SURFACE}" stroke="{RULE}" stroke-width="1"/>'
        + kv(0, "followers", followers_s)
        + kv(1, "public repos", repos_s)
        + kv(2, "total forks", forks_s)
        + kv(3, "member since", member_s, CYAN_SOFT)
    )

    langs = st.languages if (st.is_live and st.languages) else [
        ("Python", 0.0, CYAN),
        ("TypeScript", 0.0, MAGENTA),
        ("C++", 0.0, PURPLE),
        ("Rust", 0.0, GREEN),
    ]
    bx, by, bw, bh = 364, 160, 506, 7
    segs = []
    if st.is_live and st.languages:
        cx = bx
        for _, pct, col in langs:
            sw = max(2.0, bw * (pct / 100.0))
            segs.append(f'<rect x="{cx:.1f}" y="{by}" width="{sw:.1f}" height="{bh}" fill="{col}"/>')
            cx += sw
    else:
        sw = bw / 4.0
        for i, (_, _, col) in enumerate(langs):
            segs.append(f'<rect x="{bx + i * sw:.1f}" y="{by}" width="{sw - 3:.1f}" height="{bh}" fill="{col}" opacity="0.35"/>')

    leg = []
    for i, (name, pct, col) in enumerate(langs[:6]):
        ci, ri = i % 2, i // 2
        lx = 364 + ci * 258
        ly = 185 + ri * 15
        ptxt = f"{pct:.1f}%" if st.is_live and st.languages else "sync"
        leg.append(
            f'<rect x="{lx}" y="{ly - 7}" width="6.5" height="6.5" rx="1.2" fill="{col}"/>'
            f'<text x="{lx + 12}" y="{ly}" font-family="{MONO}" font-size="9.6" fill="{TEXT}">{name}</text>'
            f'<text x="{lx + 240}" y="{ly}" text-anchor="end" font-family="{MONO}" font-size="9.6" fill="{MUTED}">{ptxt}</text>'
        )

    lang_panel = (
        f'<rect x="346" y="132" width="542" height="88" rx="6" fill="{SURFACE}" stroke="{RULE}" stroke-width="1"/>'
        f'<text x="364" y="150" font-family="{MONO}" font-size="8.6" font-weight="700" fill="{MUTED}" letter-spacing="0.9">TOP LANGUAGES</text>'
        f'<clipPath id="lb"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="3"/></clipPath>'
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="3" fill="{BG}"/>'
        f'<g clip-path="url(#lb)">{"".join(segs)}</g>'
        + "".join(leg)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="GitHub Stats">
  <rect width="{w}" height="{h}" fill="{BG}"/>
  {section_header(12, 22, 876, "~/stats", "// 01")}
  {"".join(kpi_parts)}
  {kv_panel}
  {lang_panel}
</svg>'''


def generate_work_card(
    title: str,
    tag: str,
    line1: str,
    line2: str,
    stack: str,
    accent: str,
) -> str:
    """Clean frameless dark project card with NO stuck top accent line."""
    w, h = 438, 122
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">
  <rect x="0.8" y="0.8" width="{w - 1.6}" height="{h - 1.6}" rx="6" fill="{SURFACE}" stroke="{RULE}" stroke-width="1.1"/>
  <rect x="18" y="18" width="6" height="6" rx="1" fill="{accent}"/>
  <text x="31" y="24" font-family="{MONO}" font-size="8.8" font-weight="700" fill="{accent}" letter-spacing="0.9">{tag}</text>
  <text x="{w - 18}" y="26" text-anchor="end" font-family="{MONO}" font-size="14" font-weight="700" fill="{DIM}">↗</text>
  <text x="18" y="50" font-family="{SANS}" font-size="16.5" font-weight="700" fill="{TEXT}">{title}</text>
  <text x="18" y="70" font-family="{MONO}" font-size="10.0" fill="{MUTED}">{line1}</text>
  <text x="18" y="85" font-family="{MONO}" font-size="10.0" fill="{MUTED}">{line2}</text>
  <text x="18" y="106" font-family="{MONO}" font-size="9.0" fill="{DIM}">{stack}</text>
</svg>'''


def iso_proj(gx: float, gy: float, gz: float, ox: float, oy: float, tw: float, th: float) -> Tuple[float, float]:
    return ox + (gx - gy) * (tw * 0.5), oy + (gx + gy) * (th * 0.5) - gz


def pstr(pts: List[Tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def generate_city(st: ProfileStats) -> str:
    """Seamless open-canvas 365-day dark Spider-Verse Contribution City (zero box, zero top line)."""
    w, h = 900, 344
    grid = st.city_grid if st.city_grid is not None else preview_city_grid()
    max_c = max(max(col) for col in grid) or 1

    tw, th = 16.2, 8.1
    ox, oy = 112.0, 96.0
    slab = 11.0

    i_t = iso_proj(0, 0, 0, ox, oy, tw, th)
    i_r = iso_proj(WEEKS_CITY, 0, 0, ox, oy, tw, th)
    i_b = iso_proj(WEEKS_CITY, DAYS_CITY, 0, ox, oy, tw, th)
    i_l = iso_proj(0, DAYS_CITY, 0, ox, oy, tw, th)

    base = (
        f'<polygon points="{pstr([i_l, i_b, (i_b[0], i_b[1] + slab), (i_l[0], i_l[1] + slab)])}" fill="#101824" stroke="#1e2d40" stroke-width="0.9"/>'
        f'<polygon points="{pstr([i_b, i_r, (i_r[0], i_r[1] + slab), (i_b[0], i_b[1] + slab)])}" fill="#0a0f18" stroke="#1e2d40" stroke-width="0.9"/>'
        f'<polygon points="{pstr([i_t, i_r, i_b, i_l])}" fill="#111a28" stroke="#22344a" stroke-width="1"/>'
    )

    rng = random.Random(2099)
    bldgs: List[str] = []
    tall_peaks: List[Tuple[float, float]] = []

    for s in range(WEEKS_CITY + DAYS_CITY - 1):
        for gx in range(WEEKS_CITY):
            gy = s - gx
            if not (0 <= gy < DAYS_CITY):
                continue
            count = grid[gx][gy]
            if count <= 0:
                p = [
                    iso_proj(gx + 0.14, gy + 0.14, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.86, gy + 0.14, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.86, gy + 0.86, 0, ox, oy, tw, th),
                    iso_proj(gx + 0.14, gy + 0.86, 0, ox, oy, tw, th),
                ]
                bldgs.append(f'<polygon points="{pstr(p)}" fill="#162233" opacity="0.65"/>')
                # Subtle midnight streetlamp dot along main avenue for rich depth even in quiet weeks
                if gy == 3 and gx % 3 == 0:
                    lx, ly = iso_proj(gx + 0.5, gy + 0.5, 0.8, ox, oy, tw, th)
                    col = CYAN if gx % 6 == 0 else MAGENTA
                    bldgs.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="0.9" fill="{col}" opacity="0.45"/>')
                continue

            ratio = count / max_c
            norm = math.sqrt(ratio)
            bh = 14.0 + norm * 82.0
            is_hero = ratio >= 0.65
            is_mag = is_hero and ((gx + gy) % 2 == 0 or count == max_c)

            if is_mag:
                roof_c, left_c, right_c = "#ff7aa8", "#9e1f54", "#30123b"
                win_c = CYAN
            elif ratio >= 0.50:
                roof_c, left_c, right_c = "#7af5ff", "#176e9e", "#0e2c4c"
                win_c = "#cbfaff"
            elif ratio >= 0.25:
                roof_c, left_c, right_c = "#38c9eb", "#134e78", "#0a213a"
                win_c = CYAN_SOFT
            else:
                roof_c, left_c, right_c = "#2684b5", "#113a5e", "#0a1c31"
                win_c = "#74c8f0"

            x0, y0 = gx + 0.10, gy + 0.10
            x1, y1 = gx + 0.90, gy + 0.90
            bl = iso_proj(x0, y1, 0, ox, oy, tw, th)
            bb = iso_proj(x1, y1, 0, ox, oy, tw, th)
            br = iso_proj(x1, y0, 0, ox, oy, tw, th)
            tl = iso_proj(x0, y1, bh, ox, oy, tw, th)
            tb = iso_proj(x1, y1, bh, ox, oy, tw, th)
            tr = iso_proj(x1, y0, bh, ox, oy, tw, th)
            tt = iso_proj(x0, y0, bh, ox, oy, tw, th)

            bldgs.append(f'<polygon points="{pstr([tl, tb, bb, bl])}" fill="{left_c}" stroke="#080d14" stroke-width="0.55"/>')
            bldgs.append(f'<polygon points="{pstr([tb, tr, br, bb])}" fill="{right_c}" stroke="#080d14" stroke-width="0.55"/>')
            bldgs.append(f'<polygon points="{pstr([tt, tr, tb, tl])}" fill="{roof_c}" stroke="#080d14" stroke-width="0.55"/>')

            if bh >= 16:
                rows = max(1, int((bh - 5) // 6.4))
                for ri in range(rows):
                    zb = 3.0 + ri * 6.0
                    zt = zb + 2.6
                    if zt > bh - 2.0:
                        continue
                    for ci in range(2):
                        if rng.random() < 0.78:
                            u0 = x0 + (ci + 0.18) * (x1 - x0) / 2
                            u1 = x0 + (ci + 0.78) * (x1 - x0) / 2
                            wp = [
                                iso_proj(u0, y1, zt, ox, oy, tw, th),
                                iso_proj(u1, y1, zt, ox, oy, tw, th),
                                iso_proj(u1, y1, zb, ox, oy, tw, th),
                                iso_proj(u0, y1, zb, ox, oy, tw, th),
                            ]
                            cls = ' class="wf"' if rng.random() < 0.12 else ""
                            dl = f' style="animation-delay:{rng.uniform(0, 4.0):.2f}s"' if cls else ""
                            bldgs.append(f'<polygon points="{pstr(wp)}" fill="{win_c}" opacity="0.94"{cls}{dl}/>')
                        if rng.random() < 0.58:
                            v0 = y0 + (ci + 0.18) * (y1 - y0) / 2
                            v1 = y0 + (ci + 0.78) * (y1 - y0) / 2
                            wp = [
                                iso_proj(x1, v0, zt, ox, oy, tw, th),
                                iso_proj(x1, v1, zt, ox, oy, tw, th),
                                iso_proj(x1, v1, zb, ox, oy, tw, th),
                                iso_proj(x1, v0, zb, ox, oy, tw, th),
                            ]
                            bldgs.append(f'<polygon points="{pstr(wp)}" fill="{win_c}" opacity="0.60"/>')

            if is_hero:
                scx, scy = iso_proj(gx + 0.5, gy + 0.5, bh, ox, oy, tw, th)
                stx, sty = iso_proj(gx + 0.5, gy + 0.5, bh + 13.0, ox, oy, tw, th)
                bldgs.append(f'<line x1="{scx:.1f}" y1="{scy:.1f}" x2="{stx:.1f}" y2="{sty:.1f}" stroke="{MAGENTA if is_mag else CYAN}" stroke-width="1.0"/>')
                bldgs.append(f'<circle cx="{stx:.1f}" cy="{sty:.1f}" r="2.0" fill="{MAGENTA}" class="bp" style="animation-delay:{rng.uniform(0, 2.0):.2f}s"/>')
                tall_peaks.append((stx, sty))

    # Connect distant skyline clusters with a subtle Spider-Verse dashed web-arc!
    web_arcs = ""
    if len(tall_peaks) >= 2:
        pts = sorted(tall_peaks, key=lambda p: p[0])
        p_left, p_right = pts[0], pts[-1]
        if p_right[0] - p_left[0] >= 48:
            mx = (p_left[0] + p_right[0]) / 2
            my = max(p_left[1], p_right[1]) + 26
            web_arcs = (
                f'<path d="M {p_left[0]:.1f} {p_left[1]:.1f} Q {mx:.1f} {my:.1f} {p_right[0]:.1f} {p_right[1]:.1f}" '
                f'fill="none" stroke="{CYAN}" stroke-width="0.95" opacity="0.48" stroke-dasharray="4 4"/>'
            )

    srng = random.Random(42)
    stars = []
    for _ in range(42):
        sx = srng.uniform(28, 876)
        sy = srng.uniform(44, 178)
        r = srng.choice([0.8, 1.0, 1.3, 1.5])
        col = srng.choice(["#d9eeff", CYAN_SOFT, "#ffffff", MAGENTA])
        twk = ' class="tw"' if srng.random() < 0.35 else ""
        dl = f' style="animation-delay:{srng.uniform(0, 3.8):.2f}s"' if twk else ""
        stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" fill="{col}" opacity="{srng.uniform(0.32, 0.90):.2f}"{twk}{dl}/>')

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

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="365-Day Contribution City">
  <defs>
    <radialGradient id="c-glow" cx="44%" cy="68%" r="48%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.10"/>
      <stop offset="52%" stop-color="{MAGENTA}" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="c-streak" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{MAGENTA}" stop-opacity="0"/>
      <stop offset="65%" stop-color="{MAGENTA}" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="1"/>
    </linearGradient>
    <filter id="c-blur" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.6" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <mask id="m-cut">
      <rect x="-40" y="-40" width="80" height="80" fill="white"/>
      <circle cx="7" cy="-5" r="14" fill="black"/>
    </mask>
  </defs>
  <style>
    @keyframes wf {{ 0%, 72%, 100% {{ opacity: 0.94; }} 76% {{ opacity: 0.18; }} 88% {{ opacity: 0.94; }} }}
    @keyframes bp {{ 0%, 52%, 100% {{ opacity: 1; }} 60% {{ opacity: 0.15; }} }}
    @keyframes tw {{ 0%, 100% {{ opacity: 0.9; }} 50% {{ opacity: 0.2; }} }}
    @keyframes mh {{ 0%, 100% {{ opacity: 0.05; }} 50% {{ opacity: 0.13; }} }}
    @keyframes zip {{
      0%, 62% {{ transform: translate(-120px, 110px); opacity: 0; }}
      66% {{ opacity: 0.95; }}
      88% {{ transform: translate(860px, 46px); opacity: 0; }}
      100% {{ transform: translate(860px, 46px); opacity: 0; }}
    }}
    .wf {{ animation: wf 3.8s steps(1, end) infinite; }}
    .bp {{ animation: bp 1.9s steps(2, end) infinite; }}
    .tw {{ animation: tw 3.1s steps(2, end) infinite; }}
    .mh {{ animation: mh 4.6s steps(3, end) infinite; }}
    .streak {{ animation: zip 7.5s steps(14, end) infinite; }}
  </style>

  <rect width="{w}" height="{h}" fill="{BG}"/>
  <rect width="{w}" height="{h}" fill="url(#c-glow)"/>
  {section_header(12, 22, 876, "~/contribution-city", "// 03")}

  {"".join(stars)}

  <g transform="translate(808, 92)">
    <circle cx="0" cy="0" r="46" fill="{CYAN}" opacity="0.06" class="mh"/>
    <circle cx="0" cy="0" r="28" fill="#dbeeff" opacity="0.10"/>
    <circle cx="0" cy="0" r="16" fill="#eef6ff" mask="url(#m-cut)" filter="url(#c-blur)"/>
  </g>

  <g class="streak" opacity="0">
    <line x1="0" y1="0" x2="72" y2="-16" stroke="url(#c-streak)" stroke-width="2" stroke-linecap="round"/>
    <circle cx="72" cy="-16" r="2.2" fill="{CYAN}"/>
  </g>

  <text x="888" y="218" text-anchor="end" font-family="{MONO}" font-size="11.0" fill="{MUTED}"><tspan fill="{CYAN}" font-weight="800">{r_l1}</tspan> {r_l1b}</text>
  <text x="888" y="236" text-anchor="end" font-family="{MONO}" font-size="10.0" fill="{DIM}">{r_l2}</text>
  <text x="888" y="253" text-anchor="end" font-family="{MONO}" font-size="10.0" fill="{CYAN_SOFT}">{r_l3}</text>

  <g>
    {base}
    {"".join(bldgs)}
    {web_arcs}
  </g>
</svg>'''


def generate_footer() -> str:
    """Open, frameless footer matching GitHub Dark (#0d1117)."""
    w, h = 900, 48
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="krisvarish@github:~$ exit">
  <style>
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0.12; }} }}
    .fc {{ animation: blink 1.1s steps(1) infinite; }}
  </style>
  <rect width="{w}" height="{h}" fill="{BG}"/>
  <line x1="12" y1="6" x2="{w - 12}" y2="6" stroke="{RULE}" stroke-width="1"/>
  <rect x="12" y="24" width="6" height="6" rx="1" fill="{CYAN}"/>
  <rect x="22" y="24" width="6" height="6" rx="1" fill="{MAGENTA}"/>
  <text x="{w / 2:.0f}" y="31" text-anchor="middle" font-family="{MONO}" font-size="10.8" fill="{MUTED}">krisvarish@github:~$ <tspan fill="{TEXT}" font-weight="700">exit</tspan><tspan fill="{CYAN}" class="fc"> ▮</tspan></text>
  <text x="{w - 12}" y="30.5" text-anchor="end" font-family="{MONO}" font-size="8.8" font-weight="700" fill="{DIM}" letter-spacing="0.9">EARTH-1610 // EOF</text>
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
        print("No GITHUB_TOKEN; rendering seamless dark placeholders + preview 365-day skyline.")

    (ASSETS / "hero.svg").write_text(generate_hero(), encoding="utf-8")
    (ASSETS / "stats.svg").write_text(generate_stats(st), encoding="utf-8")
    (ASSETS / "city.svg").write_text(generate_city(st), encoding="utf-8")
    (ASSETS / "footer.svg").write_text(generate_footer(), encoding="utf-8")

    # Clickable ~/links tiles (zero stuck top lines)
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

    # Unified clickable ~/selected-work cards (zero stuck top lines)
    (ASSETS / "work-sputnik.svg").write_text(
        generate_work_card(
            "Sputnik Centinela",
            "ORBITAL ML",
            "Maneuver detection and conformal forecasting",
            "on public satellite telemetry.",
            "SGP4 · scikit-learn · FastAPI · React · Docker",
            CYAN,
        ),
        encoding="utf-8",
    )
    (ASSETS / "work-tts.svg").write_text(
        generate_work_card(
            "TTS Steering Audit",
            "AUDIO EVAL",
            "Evaluation study on speaker-identity",
            "suppression in zero-shot TTS.",
            "F5-TTS · X-Voice · Whisper · SpeechBrain",
            MAGENTA,
        ),
        encoding="utf-8",
    )

    (ASSETS / "work-header.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 30" width="900" height="30">'
        f'<rect width="900" height="30" fill="{BG}"/>'
        f'{section_header(12, 20, 876, "~/selected-work", "// 02")}</svg>',
        encoding="utf-8",
    )

    print(f"Generated seamless dark Spider-Verse SVGs in {ASSETS}")


if __name__ == "__main__":
    main()
