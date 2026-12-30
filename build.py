"""Rebuild the project cards and project count from projects.json."""
import json, os, re
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

FONT = "Inter, Segoe UI, DejaVu Sans, Arial, sans-serif"
# Card widths per row, repeating. These match the original 3-row layout.
ROWS = [(615, 367), (367, 615), (491, 491)]

projects = json.loads(Path("projects.json").read_text(encoding="utf-8"))

def short(value, limit):
    return value if len(value) <= limit else value[:limit - 1].rstrip() + "…"


def tagged_repos():
    """Cards for public repos with the "showcase" topic that are not in projects.json."""
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not owner:
        return []
    listed = {p.get("repo", "").rstrip("/").lower() for p in projects}
    headers = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
    colors = ["#f472b6", "#c084fc", "#4ade80", "#fb923c", "#60a5fa", "#facc15"]
    found, page = [], 1
    while True:
        url = f"https://api.github.com/users/{owner}/repos?type=owner&sort=created&direction=asc&per_page=100&page={page}"
        with urlopen(Request(url, headers=headers), timeout=30) as res:
            batch = json.load(res)
        for r in batch:
            topics = r.get("topics") or []
            if "showcase" not in topics or r["html_url"].lower() in listed:
                continue
            tech = [t for t in topics if t != "showcase"] or [r.get("language") or "Project"]
            found.append({
                "name": short(r["name"].replace("-", " ").replace("_", " "), 20),
                "status": "Project",
                "description": short(r.get("description") or "No description yet", 40),
                "tech": [short("  /  ".join(tech[:3]), 36)],
                "color": colors[(len(projects) + len(found)) % len(colors)],
                "repo": r["html_url"],
            })
        if len(batch) < 100:
            return found
        page += 1


projects += tagged_repos()
count = len(projects)


def public_repos():
    """Repository count of the repo owner. Uses the card count when run locally."""
    token = os.environ.get("REPO_TOKEN")
    if token:  # Personal token: counts private repositories too.
        total, page = 0, 1
        while True:
            url = f"https://api.github.com/user/repos?affiliation=owner&per_page=100&page={page}"
            with urlopen(Request(url, headers={"Authorization": f"Bearer {token}"}), timeout=30) as res:
                batch = json.load(res)
            total += len(batch)
            if len(batch) < 100:
                return total
            page += 1
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not owner:
        return count
    headers = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
    with urlopen(Request(f"https://api.github.com/users/{owner}", headers=headers), timeout=30) as res:
        return json.load(res)["public_repos"]


repos = public_repos()


def text(x, y, size, fill, value, weight="normal", anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" letter-spacing="0">{escape(value, quote=False)}</text>')


def card(p, left, top, width):
    x, c = left + 30, p["color"]
    return (f'<rect x="{left}.5" y="{top}.5" width="{width}" height="189" rx="22" fill="#141417" stroke="#2a2a31"/>'
            f'<circle cx="{left + 36}" cy="{top + 38}" r="6" fill="{c}"/>'
            + text(left + 52, top + 43, 13, "#8b8b96", p["status"])
            + text(x, top + 92, 26, "#fafafa", p["name"], "bold")
            + text(x, top + 122, 15, "#a1a1aa", p["description"])
            + text(x, top + 164, 13, c, "  /  ".join(p["tech"]), "bold")
            + text(left + width - 30 + (1 if width % 2 else 0), top + 44, 20, "#52525b", "", anchor="end"))


# One SVG per card, because GitHub cannot put links inside a single image.
style = Path("assets/stack.svg").read_text(encoding="utf-8")
defs = style[:style.index("</style>") + len("</style>")]
defs = defs[defs.index("<defs>"):]
all_repos = "https://github.com/JustineBautista?tab=repositories"
links = []
for i in range(0, count, 2):
    pair = projects[i:i + 2]
    widths = ROWS[(i // 2) % 3] if len(pair) == 2 else (999,)
    row = ""
    for n, (p, w) in enumerate(zip(pair, widths)):
        # Each image includes half of the 16px gap, so a row adds up to 1000.
        if len(pair) == 1:
            left, size = 0, 1000
        else:
            size = w + 9
            left = 0 if n == 0 else 8
        name = f"card-{i + n + 1}.svg"
        Path("assets", name).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="206" viewBox="0 0 {size} 206">'
            + card(p, left, 0, w) + "</svg>", encoding="utf-8")
        url = escape(p.get("repo") or all_repos)
        alt = escape(p["name"])
        row += f'<a href="{url}"><img src="assets/{name}" width="{size / 10}%" alt="{alt}"/></a>'
    links.append(row)

readme = Path("README.md")
block = '<!-- projects:start -->\n<p align="center">\n' + "\n".join(links) + "\n</p>\n<!-- projects:end -->"
r = readme.read_text(encoding="utf-8")
r = re.sub(r"<!-- projects:start -->.*?<!-- projects:end -->", lambda m: block, r, flags=re.S)
readme.write_text(r, encoding="utf-8")

hero = Path("assets/hero.svg")
h = hero.read_text(encoding="utf-8")
h = re.sub(r'(font-size="60"[^>]*>)\d+(</text>)', rf'\g<1>{repos}\g<2>', h)
# Move the caption right when the number gets wider.
h = re.sub(r'<text x="\d+" y="(258|278)"( [^>]*font-size="15")',
           lambda m: f'<text x="{726 + 34 * len(str(repos))}" y="{m[1]}"{m[2]}', h)
h = h.replace(">PROJECTS<", ">REPOSITORIES<")
hero.write_text(h, encoding="utf-8")

print(f"Built {count} project cards")
