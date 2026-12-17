"""Build the static GitHub Pages site into _site/.

dashboard/index.html stays the one source of the page (it also runs as the Claude
artifact). This script wraps it in a full HTML document, loads site/dash-lite.js
in place of the Claude dashboard runtime, and copies the data files beside it.

    python3 scripts/build_site.py          # writes _site/
    python3 -m http.server -d _site 8000   # preview at http://localhost:8000
"""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"
REPO_URL = "https://github.com/SLarrick/mapc-parcels-profiles"

SHELL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Parcel profiles · MAPC</title>
<meta name="description" content="Parcel counts, sizes and density for MAPC municipalities: a North Shore Task Force pilot.">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<style>
  html {{ background: #F5F6F6; }}
  body {{ margin: 0; }}
  .site {{ max-width: 1200px; margin: 0 auto; padding: 16px; }}
  .site-foot {{ max-width: 1200px; margin: 0 auto; padding: 0 16px 24px; font: 13px/1.5 "Open Sans", "Helvetica Neue", Arial, sans-serif; color: #5E6364; }}
  .site-foot a {{ color: #104C90; }}
  .dash-skeleton {{ color: transparent; background: #E8EBEC; border-radius: 4px; }}
  @media (max-width: 480px) {{ .site {{ padding: 0; }} .site .pd {{ border-radius: 0; }} }}
</style>
<script src="vendor/d3.min.js"></script>
<script src="dash-lite.js"></script>
</head>
<body>
<main class="site">
{page}
</main>
<footer class="site-foot">Pilot for testing: figures may change. Built {built}. Methods, code and data: <a href="{repo}">GitHub</a>.</footer>
</body>
</html>
"""


def main():
    page = (ROOT / "dashboard" / "index.html").read_text()
    # the Claude runtime's page-level meta tags mean nothing here
    page = re.sub(r'<meta name="dash-[^"]*"[^>]*>\n?', "", page)
    meta = json.loads((ROOT / "data" / "town_metrics.json").read_text()).get("meta", {})
    built = str(meta.get("built", ""))[:10] or "unknown"

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "data" / "maps").mkdir(parents=True)
    (OUT / "vendor").mkdir()
    (OUT / "index.html").write_text(SHELL.format(page=page.strip(), built=built, repo=REPO_URL))
    shutil.copy(ROOT / "dashboard" / "fonts.css", OUT / "fonts.css")
    shutil.copy(ROOT / "site" / "dash-lite.js", OUT / "dash-lite.js")
    for f in (ROOT / "site" / "vendor").iterdir():
        shutil.copy(f, OUT / "vendor" / f.name)
    shutil.copy(ROOT / "assets" / "mapc-logo-galaxy.svg", OUT / "favicon.svg")
    shutil.copy(ROOT / "data" / "dashboard_towns.json", OUT / "data" / "dashboard_towns.json")
    for f in sorted((ROOT / "data" / "maps").glob("map_*.json")):
        shutil.copy(f, OUT / "data" / "maps" / f.name)
    (OUT / ".nojekyll").write_text("")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"wrote {OUT} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
