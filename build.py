"""Rebuild the project cards and project count from projects.json."""
import json, os, re
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

FONT = "Inter, Segoe UI, DejaVu Sans, Arial, sans-serif"
# Card widths per row, repeating. These match the original 3-row layout.
ROWS = [(615, 367), (367, 615), (491, 491)]

projects = json.loads(Path("projects.json").read_text(encoding="utf-8"))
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


cards = []
for i in range(0, count, 2):
    row, pair = i // 2, projects[i:i + 2]
    widths = ROWS[row % 3] if len(pair) == 2 else (999,)
    left = 0
    for p, w in zip(pair, widths):
        cards.append(card(p, left, row * 206, w))
        left += w + 17

height = max(1, (count + 1) // 2) * 206 - 16
svg = Path("assets/projects.svg")
old = svg.read_text(encoding="utf-8")
head = old[:old.index("</style>") + len("</style>")]
head = re.sub(r'height="\d+" viewBox="0 0 1000 \d+"', f'height="{height}" viewBox="0 0 1000 {height}"', head)
svg.write_text(head + "".join(cards) + "</svg>", encoding="utf-8")

hero = Path("assets/hero.svg")
h = hero.read_text(encoding="utf-8")
h = re.sub(r'(font-size="60"[^>]*>)\d+(</text>)', rf'\g<1>{repos}\g<2>', h)
# Move the caption right when the number gets wider.
h = re.sub(r'<text x="\d+" y="(258|278)"( [^>]*font-size="15")',
           lambda m: f'<text x="{726 + 34 * len(str(repos))}" y="{m[1]}"{m[2]}', h)
h = h.replace(">PROJECTS<", ">REPOSITORIES<")
hero.write_text(h, encoding="utf-8")

readme = Path("README.md")
names = escape(", ".join(p["name"].replace("&", "and") for p in projects))
r = readme.read_text(encoding="utf-8")
r = re.sub(r'(src="assets/projects\.svg"[^>]*alt=")[^"]*', lambda m: m[1] + names, r)
readme.write_text(r, encoding="utf-8")
print(f"Built {count} project cards")
