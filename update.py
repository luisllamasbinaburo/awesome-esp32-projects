"""Build README.md from projects.json and the public repositories. Python 3.10+.

New ESP32 repositories show up on their own under "Just added", with a tile made
from their docs/images/demo.gif. Move them to a category in projects.json.
"""
import html
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

OWNER = "luisllamasbinaburo"
GH = f"https://github.com/{OWNER}/"
GALLERY = Path("assets/gallery")
NEW = "Just added"
COLUMNS = 3
# Repositories without a picture. They are listed at the end.
CODE = {
    "ESP32-Examples": "sketches for the ESP32 tutorials",
    "ESP8266-Examples": "sketches for the ESP8266 tutorials",
    "ESP32-Camera-Webserver": "camera feed over HTTP",
    "ESP32-Twitch-Pixel": "pixel display connected to Twitch",
    "Demo-ESP32-NET6-Connections": "ways to connect an ESP32 to a .NET app",
    "Demo-M5Stack-Core2-LVGL": "LVGL on the M5Stack Core2",
    "Demo-ESP32-TFT-2.8-LVGL": "LVGL on a 2.8\" TFT",
}


def fetch(url):
    headers = {"User-Agent": "awesome-esp32-projects"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read()


def repositories():
    result = {}
    for page in range(1, 50):
        url = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"
        batch = json.loads(fetch(url))
        result.update({r["name"]: r for r in batch if not (r["private"] or r["archived"] or r["fork"])})
        if len(batch) < 100:
            break
    if len(result) < 100:
        raise ValueError("Incomplete repository list")
    return result


def make_tile(name):
    target = GALLERY / f"{name}.webp"
    if target.exists():
        return True
    try:
        data = fetch(f"https://raw.githubusercontent.com/{OWNER}/{name}/HEAD/docs/images/demo.gif")
    except urllib.error.HTTPError:
        return False
    from tools.tiles import tile
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "demo.gif"
        source.write_bytes(data)
        tile(name, source, target)
    return True


def title(name):
    name = re.sub(r"^(DEMO-)?(ESP32|Arduino)[-_]|^Pocket-", "", name)
    fixed = {"TFT-Sprite-to-WS2812B-matrix": "Sprite to LED matrix", "PC-Resource-Monitor": "PC Monitor",
             "Dongle-S3-096-Demo": "Dongle S3", "NewtonsCradle": "Newton's Cradle", "Pseudo3DRacer": "Pseudo 3D Racer",
             "MCPServer": "MCP Server", "PIDHeater": "PID Heater", "PipBoy": "Pip-Boy", "EnterpriseD": "Enterprise-D",
             "TideLife": "TideLife", "RetroAmp": "RetroAmp", "NewYear2027": "New Year 2027", "Render3D": "Render 3D"}
    if name in fixed:
        return fixed[name]
    return re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name).replace("-", " ").replace("M5 Paper", "M5Paper")


def short(text):
    text = re.split(r"(?<=[.!?])\s|:\s", (text or "").strip())[0].rstrip(".")
    return text if len(text) <= 60 else text[:57].rsplit(" ", 1)[0] + "..."


def anchor(text):
    return re.sub(r"[^a-z0-9 -]", "", text.lower()).replace(" ", "-")


def table(items):
    rows = ["<table>"]
    for i in range(0, len(items), COLUMNS):
        rows.append("<tr>")
        for name, text in items[i:i + COLUMNS]:
            label = html.escape(title(name), quote=False)
            rows.append(f'<td width="33%" align="center" valign="top"><a href="{GH}{name}"><img src="{GALLERY.as_posix()}/{name}.webp" '
                        f'alt="{html.escape(title(name))}"><br><b>{label}</b></a><br><sub>{html.escape(text, quote=False)}</sub></td>')
        rows.append("</tr>")
    return "\n".join(rows + ["</table>"])


def render(repos):
    groups = json.loads(Path("projects.json").read_text(encoding="utf-8"))
    known = {n for items in groups.values() for n in items}
    sections = {g: [(n, t) for n, t in items.items() if n in repos and make_tile(n)] for g, items in groups.items()}
    fresh = sorted((n for n in repos if re.match(r"(ESP32|M5Paper)[-_]", n) and n not in known and n not in CODE),
                   key=lambda n: repos[n]["created_at"], reverse=True)
    fresh = [(n, short(repos[n]["description"])) for n in fresh if make_tile(n)]
    if fresh:
        sections = {NEW: fresh, **sections}
    sections = {g: items for g, items in sections.items() if items}
    total = sum(map(len, sections.values()))

    page = [
        '<img src="assets/header.webp" width="100%" alt="Awesome ESP32 projects, by Luis Llamas">\n',
        f"**{total} projects for the ESP32**, most of them for the M5StickC Plus and other M5Stack devices. "
        "Games, simulations, film props, clocks, robots and AI gadgets, all with their source code. Click on any of them to open its repository.\n",
        "The pictures come from the desktop simulators and previews of each project.\n",
        " · ".join(f"[{g}](#{anchor(g)})" for g in sections) + "\n",
    ]
    for g, items in sections.items():
        page.append(f"## {g}\n\n{table(items)}\n")
    code = [f"- [{n}]({GH}{n}): {t}" for n, t in CODE.items() if n in repos]
    page.append("## Examples and tutorials\n\n" + "\n".join(code) + "\n")
    page.append("I write about the ESP32, Arduino and programming at [luisllamas.es](https://www.luisllamas.es/en/), "
                "with a free [ESP32 course](https://www.luisllamas.es/en/esp8266-esp32-course/).\n")
    Path("README.md").write_text("\n".join(page), encoding="utf-8", newline="\n")
    print(total, "projects.", "New:", [n for n, _ in fresh])


if __name__ == "__main__":
    render(repositories())
