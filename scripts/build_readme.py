#!/usr/bin/env python3
"""Build README.md: an ASCII desk scene with live GitHub profile statistics.

Reads GITHUB_TOKEN (required) and GITHUB_LOGIN (optional) from the environment.
README.md is written only after the whole scene has been built successfully.
"""

import html
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any

API_URL = "https://api.github.com/graphql"
USER_AGENT = "profile-readme-builder"
DEFAULT_LOGIN = "ysftsdln0"
README_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "README.md")

QUERY = """
query($login:String!){ user(login:$login){
  followers{totalCount}
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){ totalCount }
  contributionsCollection{ contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount weekday date } } } }
}}
"""

HEATMAP_WEEKS = 24
# (lowest contribution count, glyph), highest threshold first
LEVELS = [(40, "@"), (15, "#"), (5, "+"), (1, ":"), (0, ".")]
LEGEND = ". none  : 1-4  + 5-14  # 15-39  @ 40+"

SCREEN = """$ whoami
Yusuf Efe Taşdelen
CS student at Eskişehir Osmangazi University
I build iOS apps, the Go services behind them,
and web tools

$ ls ~/projects
SarjEt           EV charging station finder
VisionCursor     hands-free cursor control
minesweeper-ai   minesweeper solver
my-portfolio     personal site

$ cat stack.txt
web       TypeScript React Next.js Vue Tailwind
ios       Swift SwiftUI
backend   Node.js Go PostgreSQL
tools     Git Docker

$ cat now.txt
Lumen, an AI document editor""".split("\n")

PROMPT = "$ _"

PHONE = """9:41

ysftsdln.com
personal site

understudy.ysftsdln.com
synthetic user testing
for Türkiye, in R&D

macsclub.com.tr
ESOGÜ math and CS
student club

x.com/ysftsdln""".split("\n")

LINKS = [
    (r"(?<![\w.])understudy\.ysftsdln\.com", "https://understudy.ysftsdln.com"),
    (r"(?<![\w./])ysftsdln\.com", "https://ysftsdln.com"),
    (r"macsclub\.com\.tr", "https://macsclub.com.tr"),
    (r"x\.com/ysftsdln", "https://twitter.com/ysftsdln"),
    (r"SarjEt", "https://github.com/ysftsdln0/SarjEt"),
    (r"VisionCursor", "https://github.com/ysftsdln0/VisionCursor"),
    (r"minesweeper-ai", "https://github.com/ysftsdln0/minesweeper-ai"),
    (r"my-portfolio", "https://github.com/ysftsdln0/my-portfolio"),
]


class BuildError(Exception):
    """A failure that must abort the build without touching README.md."""


def fetch_user(login: str, token: str) -> dict[str, Any]:
    """Return the GraphQL `user` object for `login`."""
    request = urllib.request.Request(
        API_URL,
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode("utf-8"),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        raise BuildError(f"GitHub API returned HTTP {error.code} {error.reason}") from error
    except urllib.error.URLError as error:
        raise BuildError(f"network error reaching GitHub API: {error.reason}") from error
    except (OSError, http.client.HTTPException) as error:
        raise BuildError(f"network error reading GitHub API response: {error!r}") from error
    except ValueError as error:
        raise BuildError(f"GitHub API response is not valid JSON: {error}") from error

    if not isinstance(payload, dict):
        raise BuildError("GitHub API response is not a JSON object")
    if payload.get("errors"):
        messages = "; ".join(str(item.get("message", item)) for item in payload["errors"])
        raise BuildError(f"GraphQL error: {messages}")
    data = payload.get("data")
    if not isinstance(data, dict) or data.get("user") is None:
        raise BuildError(f"GitHub user {login!r} not found (user is null)")
    return data["user"]


def plural(count: int, noun: str) -> str:
    """Format a count with thousands separators and a matching noun."""
    return f"{count:,} {noun}{'' if count == 1 else 's'}"


def glyph(count: int) -> str:
    """Return the heatmap glyph for a day's contribution count."""
    return next(mark for lowest, mark in LEVELS if count >= lowest)


def heatmap(weeks: list[dict[str, Any]]) -> list[str]:
    """Return 7 rows (Sunday first) covering the last HEATMAP_WEEKS weeks."""
    columns = [
        {day["weekday"]: glyph(day["contributionCount"]) for day in week["contributionDays"]}
        for week in weeks[-HEATMAP_WEEKS:]
    ]
    return [
        "".join(column.get(weekday, " ") + " " for column in columns).rstrip()
        for weekday in range(7)
    ]


def stats_lines(user: dict[str, Any]) -> list[str]:
    """Return the terminal lines for the `./stats` and `./activity` blocks."""
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days:
        raise BuildError("GitHub API returned an empty contribution calendar")
    active = sum(1 for day in days if day["contributionCount"] > 0)

    return [
        "$ ./stats",
        f"{plural(user['repositories']['totalCount'], 'public repo')}, "
        f"{plural(user['followers']['totalCount'], 'follower')}",
        f"{plural(calendar['totalContributions'], 'contribution')} in the last year",
        f"active on {active:,} of the last {plural(len(days), 'day')}",
        "",
        f"$ ./activity --weeks {HEATMAP_WEEKS}",
        *heatmap(weeks),
        LEGEND,
    ]


def draw_scene(screen: list[str]) -> str:
    """Draw the monitor, the phone next to it and the monitor stand."""
    mw = max(len(line) for line in screen) + 2  # monitor inner width
    pw = max(len(line) for line in PHONE) + 2  # phone inner width

    mon = ["." + "-" * (mw + 2) + "."]
    title = "yusuf@eskisehir"
    mon.append("| o o o" + title.center(mw - 10) + " " * 5 + " |")
    mon.append("|" + "-" * (mw + 2) + "|")
    mon += ["|  " + line.ljust(mw) + "|" for line in screen]
    mon.append("'" + "-" * (mw + 2) + "'")
    stand = ["___|____|___".center(mw + 4).rstrip(), "/____________\\".center(mw + 4).rstrip()]
    assert all(len(line) == mw + 4 for line in mon), [len(line) for line in mon]

    ph = ["." + "-" * (pw + 2) + "."]
    ph.append("|" + "====".center(pw + 2) + "|")
    ph += ["|  " + line.ljust(pw) + "|" for line in PHONE]
    ph.append("|" + " " * (pw + 2) + "|")
    ph.append("|" + "________".center(pw + 2) + "|")
    ph.append("'" + "-" * (pw + 2) + "'")
    assert all(len(line) == pw + 4 for line in ph)

    pad = len(mon) - len(ph)  # phone stands on the desk line
    ph = [""] * pad + ph
    rows = [(m + "   " + p).rstrip() for m, p in zip(mon, ph)] + stand
    return "\n".join(rows)


def add_links(plain: str) -> str:
    """HTML-escape the scene and turn each known name into a link."""
    out = html.escape(plain, quote=False)
    # two-phase so an inserted href is never matched by a later pattern
    for i, (pattern, _) in enumerate(LINKS):
        out, n = re.subn(pattern, lambda m, i=i: f"\x00{i}\x01{m.group(0)}\x02", out)
        assert n == 1, (pattern, n)
    for i, (_, url) in enumerate(LINKS):
        out = out.replace(f"\x00{i}\x01", f'<a href="{url}">')
    return out.replace("\x02", "</a>")


def build_readme(user: dict[str, Any]) -> str:
    """Return the complete README.md contents for a GraphQL `user` object."""
    screen = [*SCREEN, "", *stats_lines(user), PROMPT]
    return "<pre>\n" + add_links(draw_scene(screen)) + "\n</pre>\n"


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    login = os.environ.get("GITHUB_LOGIN", "").strip() or DEFAULT_LOGIN
    try:
        if not token:
            raise BuildError("GITHUB_TOKEN is not set")
        content = build_readme(fetch_user(login, token))
        with open(README_PATH, "w", encoding="utf-8", newline="\n") as readme:
            readme.write(content)
    except (BuildError, OSError) as error:
        print(f"build_readme: {' '.join(str(error).split())}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
